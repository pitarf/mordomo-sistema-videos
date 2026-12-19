"""Conector HTTPS de saída: comandos administrativos sem SSH no caminho normal.

O painel (mordomo.digital, porta 443 que já existe) guarda uma fila
persistente de comandos administrativos. Um executor na VPS faz polling /
long polling de saída para a API do painel, pega o próximo comando da
allowlist fechada, confere a assinatura HMAC, executa sem shell livre e
devolve o resultado. Nenhuma porta de entrada nova, nenhum shell remoto:
SSH fica só para emergência/bootstrap.

Segredos só em env do servidor, nunca em chat, recado ou log:
- CONECTOR_TOKEN: autentica o executor no polling/resultado/heartbeat.
- CONECTOR_SEGREDO: assina cada comando (HMAC-SHA256). O executor só
  executa comando com assinatura válida e dentro da validade.

Idempotência: cada comando tem chave única de quem pediu. Repetir o mesmo
pedido devolve o comando existente, não executa duas vezes. Resultado
repetido também não duplica. Comando travado (lease vencido sem resultado)
volta para a fila com espera crescente e não bloqueia comandos de leitura
nem, depois do lease, os próximos de escrita.
"""
import hashlib
import hmac
import json
import os
import re
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone

from .db import agora

_lock = threading.Lock()

# Allowlist fechada. Nada fora daqui é aceito, nem com assinatura válida.
TIPOS = {
    "status": {"rotulo": "Status do serviço", "escrita": False},
    "logs_resumidos": {"rotulo": "Logs resumidos", "escrita": False},
    "backup": {"rotulo": "Backup validado", "escrita": True},
    "deploy_commit": {"rotulo": "Deploy de commit aprovado",
                      "escrita": True},
    "rollback": {"rotulo": "Rollback para a versão anterior",
                 "escrita": True},
    "restart_servico": {"rotulo": "Reiniciar o serviço do painel",
                        "escrita": True},
}
QUEM_PODE_PEDIR = ("rafael", "muse-rafael", "muse-matheus", "admin")
SERVICO_PERMITIDO = "novo-sistema-videos.service"
MAX_TENTATIVAS = 3
LEASE_MIN = 15
VALIDADE_HORAS = 24


def _segredo() -> str:
    return os.environ.get("CONECTOR_SEGREDO", "")


def token_conector_ok(recebido) -> bool:
    esperado = os.environ.get("CONECTOR_TOKEN", "")
    return bool(esperado) and bool(recebido) and hmac.compare_digest(
        str(recebido), esperado)


def configurado() -> bool:
    return bool(os.environ.get("CONECTOR_TOKEN")) and bool(_segredo())


def validar_params(tipo: str, params) -> dict:
    """Parâmetros por tipo, fechados. Qualquer campo extra é recusado."""
    if tipo not in TIPOS:
        raise ValueError(
            "Comando fora da lista permitida. Permitidos: "
            + ", ".join(sorted(TIPOS)) + ".")
    params = dict(params or {})
    if tipo == "deploy_commit":
        if set(params) != {"commit"}:
            raise ValueError("Deploy pede só o commit aprovado.")
        commit = str(params["commit"]).strip().lower()
        if not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise ValueError(
                "Commit precisa ser o SHA completo de 40 caracteres "
                "do GitHub.")
        return {"commit": commit}
    if tipo == "logs_resumidos":
        if set(params) - {"linhas"}:
            raise ValueError("Logs aceita só o número de linhas.")
        try:
            linhas = int(params.get("linhas") or 100)
        except (TypeError, ValueError):
            raise ValueError("Linhas precisa ser número.")
        return {"linhas": max(10, min(200, linhas))}
    if tipo == "restart_servico":
        if set(params) - {"servico"}:
            raise ValueError("Restart aceita só o serviço permitido.")
        servico = str(params.get("servico") or SERVICO_PERMITIDO)
        if servico != SERVICO_PERMITIDO:
            raise ValueError(
                f"Só o serviço {SERVICO_PERMITIDO} pode ser reiniciado.")
        return {"servico": servico}
    if params:
        raise ValueError(f"O comando {tipo} não aceita parâmetros.")
    return {}


def _canonico(comando: dict) -> bytes:
    return json.dumps({
        "id": comando["id"], "tipo": comando["tipo"],
        "params": comando["params"], "quem": comando["quem"],
        "criado_em": comando["criado_em"],
        "expira_em": comando["expira_em"],
        "chave_idempotencia": comando["chave_idempotencia"],
    }, sort_keys=True, ensure_ascii=False,
        separators=(",", ":")).encode()


def assinar(comando: dict, segredo: str = "") -> str:
    chave = (segredo or _segredo()).encode()
    if not chave:
        raise ValueError(
            "Conector não configurado no servidor (segredo ausente no "
            "env). Nada foi enfileirado.")
    return hmac.new(chave, _canonico(comando), hashlib.sha256).hexdigest()


def assinatura_ok(comando: dict, segredo: str = "") -> bool:
    try:
        esperado = assinar(comando, segredo)
    except ValueError:
        return False
    return hmac.compare_digest(str(comando.get("assinatura") or ""),
                               esperado)


def _parse(quando: str):
    try:
        instante = datetime.fromisoformat(
            (quando or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    if instante.tzinfo is None:
        instante = instante.replace(tzinfo=timezone.utc)
    return instante


def _iso(instante: datetime) -> str:
    return instante.astimezone(timezone.utc).isoformat()


class FilaComandos:
    """Fila persistente de comandos administrativos no mesmo SQLite."""

    def __init__(self, caminho_db: str):
        self.caminho_db = caminho_db
        with self._conn() as c:
            c.execute("""
            CREATE TABLE IF NOT EXISTS comandos_admin (
                id TEXT PRIMARY KEY, chave_idempotencia TEXT UNIQUE NOT NULL,
                tipo TEXT NOT NULL, params_json TEXT NOT NULL DEFAULT '{}',
                quem TEXT NOT NULL, criado_em TEXT NOT NULL,
                expira_em TEXT NOT NULL, assinatura TEXT NOT NULL,
                estado TEXT NOT NULL DEFAULT 'pendente',
                tentativas INTEGER NOT NULL DEFAULT 0,
                proxima_tentativa_em TEXT DEFAULT '',
                claim_em TEXT DEFAULT '', claim_por TEXT DEFAULT '',
                resultado_json TEXT DEFAULT '', erro TEXT DEFAULT '',
                atualizado_em TEXT NOT NULL)""")
            c.execute("""
            CREATE TABLE IF NOT EXISTS caminho_sinal (
                caminho TEXT PRIMARY KEY, ultima_comunicacao_em TEXT NOT NULL,
                estado TEXT DEFAULT 'ok', detalhe TEXT DEFAULT '')""")
            c.execute("""
            CREATE TABLE IF NOT EXISTS conector_sinal (
                identidade TEXT PRIMARY KEY, ultimo_heartbeat_em TEXT NOT NULL,
                estado_circuito TEXT DEFAULT 'fechado',
                ultimo_erro TEXT DEFAULT '', pendentes_locais INTEGER DEFAULT 0,
                versao TEXT DEFAULT '')""")
            c.commit()

    def _conn(self):
        conn = sqlite3.connect(self.caminho_db, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def _publico(self, linha) -> dict:
        d = dict(linha)
        d["params"] = json.loads(d.pop("params_json") or "{}")
        bruto = d.pop("resultado_json") or ""
        try:
            d["resultado"] = json.loads(bruto) if bruto else None
        except ValueError:
            d["resultado"] = None
        d["rotulo"] = TIPOS.get(d["tipo"], {}).get("rotulo", d["tipo"])
        d["explicacao"] = self._explicacao(d)
        return d

    @staticmethod
    def _explicacao(d: dict) -> str:
        """Erro/estado legível: o que aconteceu e o que faz sozinho."""
        estado = d["estado"]
        if estado == "pendente":
            if d["tentativas"]:
                return ("A entrega falhou antes e o comando voltou para a "
                        f"fila (tentativa {d['tentativas']} de "
                        f"{MAX_TENTATIVAS}). Ele tenta de novo sozinho "
                        "quando o conector voltar a responder, sem "
                        "duplicar a execução.")
            return ("Na fila, esperando o conector buscar. Se a conexão "
                    "cair, ele fica guardado e é entregue quando voltar.")
        if estado == "executando":
            return ("O conector pegou e está executando. Se travar sem "
                    f"resultado por {LEASE_MIN} min, volta para a fila "
                    "sozinho e não bloqueia os próximos.")
        if estado == "concluido":
            return "Concluído e confirmado pelo conector."
        if estado == "falhou":
            return ("Falhou de vez depois das tentativas automáticas. "
                    "Nada foi executado pela metade sem registro: o erro "
                    "abaixo diz o motivo e um novo pedido pode ser feito.")
        return estado

    def criar(self, tipo, params, quem, chave_idempotencia="") -> dict:
        quem = (quem or "").strip()
        if quem not in QUEM_PODE_PEDIR:
            raise ValueError("Quem pediu não está na lista permitida.")
        params = validar_params(tipo, params)
        chave = (chave_idempotencia or "").strip() or uuid.uuid4().hex
        if not re.fullmatch(r"[\w.-]{8,120}", chave):
            raise ValueError("Chave de idempotência inválida.")
        agora_dt = datetime.now(timezone.utc)
        comando = {
            "id": uuid.uuid4().hex[:16], "tipo": tipo, "params": params,
            "quem": quem, "criado_em": _iso(agora_dt),
            "expira_em": _iso(agora_dt + timedelta(hours=VALIDADE_HORAS)),
            "chave_idempotencia": chave,
        }
        comando["assinatura"] = assinar(comando)
        with _lock, self._conn() as c:
            existente = c.execute(
                "SELECT * FROM comandos_admin WHERE chave_idempotencia=?",
                (chave,)).fetchone()
            if existente:
                atual = self._publico(existente)
                if atual["tipo"] != tipo or atual["params"] != params \
                        or atual["quem"] != quem:
                    raise ValueError(
                        "Chave de idempotência já usada para outro "
                        "comando. Use uma chave nova.")
                atual["duplicado_evitado"] = True
                return atual
            c.execute(
                "INSERT INTO comandos_admin (id,chave_idempotencia,tipo,"
                "params_json,quem,criado_em,expira_em,assinatura,estado,"
                "atualizado_em) VALUES (?,?,?,?,?,?,?,?,'pendente',?)",
                (comando["id"], chave, tipo,
                 json.dumps(params, ensure_ascii=False), quem,
                 comando["criado_em"], comando["expira_em"],
                 comando["assinatura"], comando["criado_em"]))
            c.commit()
            linha = c.execute("SELECT * FROM comandos_admin WHERE id=?",
                              (comando["id"],)).fetchone()
        return self._publico(linha)

    def listar(self, limite=50) -> list:
        with self._conn() as c:
            linhas = c.execute(
                "SELECT * FROM comandos_admin ORDER BY criado_em DESC "
                "LIMIT ?", (max(1, min(200, int(limite))),)).fetchall()
        return [self._publico(l) for l in linhas]

    def obter(self, comando_id):
        with self._conn() as c:
            linha = c.execute("SELECT * FROM comandos_admin WHERE id=?",
                              (comando_id,)).fetchone()
        return self._publico(linha) if linha else None

    def _recuperar_travados(self, c, agora_dt):
        """Lease vencido: volta para a fila com espera crescente."""
        limite = _iso(agora_dt - timedelta(minutes=LEASE_MIN))
        for linha in c.execute(
                "SELECT * FROM comandos_admin WHERE estado='executando' "
                "AND claim_em<?", (limite,)).fetchall():
            d = dict(linha)
            if d["tentativas"] >= MAX_TENTATIVAS:
                c.execute(
                    "UPDATE comandos_admin SET estado='falhou', erro=?, "
                    "atualizado_em=? WHERE id=?",
                    ("O conector pegou o comando e não confirmou o "
                     "resultado dentro do prazo, mesmo depois das "
                     "tentativas automáticas.", _iso(agora_dt), d["id"]))
            else:
                # Lease vencido já esperou: volta devido, sem espera extra.
                c.execute(
                    "UPDATE comandos_admin SET estado='pendente', "
                    "proxima_tentativa_em='', claim_em='', claim_por='', "
                    "erro=?, atualizado_em=? WHERE id=?",
                    ("Sem confirmação do conector dentro do prazo; "
                     "voltou para a fila e tenta de novo sozinho.",
                     _iso(agora_dt), d["id"]))

    def claim(self, identidade: str):
        """Próximo comando devido. Leitura nunca espera escrita travada."""
        identidade = (identidade or "conector-vps").strip()[:80]
        agora_dt = datetime.now(timezone.utc)
        with _lock, self._conn() as c:
            self._recuperar_travados(c, agora_dt)
            # Expirado não executa: falha legível em vez de rodar velho.
            c.execute(
                "UPDATE comandos_admin SET estado='falhou', erro=?, "
                "atualizado_em=? WHERE estado='pendente' AND expira_em<?",
                ("Comando venceu na fila sem o conector buscar. "
                 "Peça de novo se ainda precisar.",
                 _iso(agora_dt), _iso(agora_dt)))
            escrita_ocupada = c.execute(
                "SELECT COUNT(*) FROM comandos_admin WHERE "
                "estado='executando'").fetchone()[0] > 0
            linhas = c.execute(
                "SELECT * FROM comandos_admin WHERE estado='pendente' "
                "AND (proxima_tentativa_em='' OR proxima_tentativa_em<=?) "
                "ORDER BY criado_em", (_iso(agora_dt),)).fetchall()
            escolhida = None
            for linha in linhas:
                d = dict(linha)
                if TIPOS[d["tipo"]]["escrita"] and escrita_ocupada:
                    continue  # escrita serializa; leitura passa na frente
                escolhida = d
                break
            if not escolhida:
                c.commit()
                return None
            cur = c.execute(
                "UPDATE comandos_admin SET estado='executando', "
                "tentativas=tentativas+1, claim_em=?, claim_por=?, "
                "atualizado_em=? WHERE id=? AND estado='pendente'",
                (_iso(agora_dt), identidade, _iso(agora_dt),
                 escolhida["id"]))
            c.commit()
            if cur.rowcount != 1:
                return None
            linha = c.execute("SELECT * FROM comandos_admin WHERE id=?",
                              (escolhida["id"],)).fetchone()
        return self._publico(linha)

    def registrar_resultado(self, comando_id, ok, resultado=None,
                            erro="") -> dict:
        """Confirmação de entrega idempotente: repetir não duplica."""
        resultado = resultado if isinstance(resultado, dict) else {}
        texto = json.dumps(resultado, ensure_ascii=False)[:20000]
        erro = (erro or "").strip()[:2000]
        with _lock, self._conn() as c:
            linha = c.execute("SELECT * FROM comandos_admin WHERE id=?",
                              (comando_id,)).fetchone()
            if not linha:
                raise ValueError("Comando não encontrado.")
            atual = self._publico(linha)
            if atual["estado"] in ("concluido", "falhou"):
                atual["duplicado_evitado"] = True
                return atual
            if ok:
                c.execute(
                    "UPDATE comandos_admin SET estado='concluido', "
                    "resultado_json=?, erro='', atualizado_em=? WHERE id=?",
                    (texto, agora(), comando_id))
            elif atual["tentativas"] < MAX_TENTATIVAS:
                espera = min(300, 30 * (2 ** atual["tentativas"]))
                proxima = _iso(datetime.now(timezone.utc)
                               + timedelta(seconds=espera))
                c.execute(
                    "UPDATE comandos_admin SET estado='pendente', "
                    "proxima_tentativa_em=?, claim_em='', claim_por='', "
                    "erro=?, atualizado_em=? WHERE id=?",
                    (proxima, erro or "Falha temporária no conector.",
                     agora(), comando_id))
            else:
                c.execute(
                    "UPDATE comandos_admin SET estado='falhou', "
                    "resultado_json=?, erro=?, atualizado_em=? WHERE id=?",
                    (texto, erro or "Falhou no conector.",
                     agora(), comando_id))
            c.commit()
            linha = c.execute("SELECT * FROM comandos_admin WHERE id=?",
                              (comando_id,)).fetchone()
        return self._publico(linha)

    def heartbeat(self, identidade, estado_circuito="fechado",
                  ultimo_erro="", pendentes_locais=0, versao=""):
        identidade = (identidade or "conector-vps").strip()[:80]
        if estado_circuito not in ("fechado", "aberto", "meio-aberto"):
            estado_circuito = "fechado"
        with _lock, self._conn() as c:
            c.execute(
                "INSERT INTO conector_sinal (identidade,"
                "ultimo_heartbeat_em,estado_circuito,ultimo_erro,"
                "pendentes_locais,versao) VALUES (?,?,?,?,?,?) "
                "ON CONFLICT(identidade) DO UPDATE SET "
                "ultimo_heartbeat_em=excluded.ultimo_heartbeat_em,"
                "estado_circuito=excluded.estado_circuito,"
                "ultimo_erro=excluded.ultimo_erro,"
                "pendentes_locais=excluded.pendentes_locais,"
                "versao=excluded.versao",
                (identidade, agora(), estado_circuito,
                 (ultimo_erro or "")[:500],
                 max(0, int(pendentes_locais or 0)),
                 (versao or "")[:60]))
            c.commit()
        return self.estado()

    def registrar_caminho(self, caminho, estado="ok", detalhe=""):
        """Heartbeat por caminho: direto, relay ou emergencia."""
        if caminho not in ("direto", "relay", "emergencia"):
            return None
        with _lock, self._conn() as c:
            c.execute(
                "INSERT INTO caminho_sinal (caminho,"
                "ultima_comunicacao_em,estado,detalhe) VALUES (?,?,?,?) "
                "ON CONFLICT(caminho) DO UPDATE SET "
                "ultima_comunicacao_em=excluded.ultima_comunicacao_em,"
                "estado=excluded.estado,detalhe=excluded.detalhe",
                (caminho, agora(), (estado or "ok")[:40],
                 (detalhe or "")[:300]))
            c.commit()
        return caminho

    def estado(self) -> dict:
        with self._conn() as c:
            sinais = [dict(l) for l in c.execute(
                "SELECT * FROM conector_sinal ORDER BY identidade")]
            contagem = {l[0]: l[1] for l in c.execute(
                "SELECT estado, COUNT(*) FROM comandos_admin "
                "GROUP BY estado")}
        agora_dt = datetime.now(timezone.utc)
        for s in sinais:
            instante = _parse(s["ultimo_heartbeat_em"])
            s["segundos_desde"] = (
                max(0, int((agora_dt - instante).total_seconds()))
                if instante else None)
            s["online"] = bool(
                s["segundos_desde"] is not None
                and s["segundos_desde"] <= 90)
        with self._conn() as c:
            caminhos = {l["caminho"]: dict(l) for l in c.execute(
                "SELECT * FROM caminho_sinal")}
        lista_caminhos = []
        for nome in ("direto", "relay", "emergencia"):
            item = caminhos.get(nome) or {
                "caminho": nome, "ultima_comunicacao_em": "",
                "estado": "nunca", "detalhe": ""}
            instante = _parse(item["ultima_comunicacao_em"])
            item["segundos_desde"] = (
                max(0, int((agora_dt - instante).total_seconds()))
                if instante else None)
            item["online"] = bool(
                item["segundos_desde"] is not None
                and item["segundos_desde"] <= 300)
            lista_caminhos.append(item)
        ativo = next((c["caminho"] for c in lista_caminhos
                      if c["online"]), "")
        return {"configurado": configurado(), "sinais": sinais,
                "caminhos": lista_caminhos, "caminho_ativo": ativo,
                "comandos": {e: contagem.get(e, 0) for e in
                             ("pendente", "executando", "concluido",
                              "falhou")},
                "tipos": {k: v["rotulo"] for k, v in TIPOS.items()}}

    def aguardar_comando(self, identidade, espera_s=25):
        """Long polling: espera até haver comando devido ou o prazo."""
        prazo = time.monotonic() + max(0, min(30, float(espera_s or 0)))
        while True:
            comando = self.claim(identidade)
            if comando or time.monotonic() >= prazo:
                return comando
            time.sleep(0.5)
