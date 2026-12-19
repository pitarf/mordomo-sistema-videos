#!/usr/bin/env python3
"""Executor do conector Mordomo na VPS: polling HTTPS de saída, sem SSH.

Roda como serviço systemd na VPS e fala só com https://mordomo.digital
(porta 443 que já existe, nenhuma porta de entrada nova). Busca comandos
administrativos da allowlist fechada, confere a assinatura HMAC com o
segredo do env, executa sem shell livre (argv fixo, nunca comando vindo
da rede) e confirma o resultado. SSH fica só para emergência/bootstrap.

Resiliência:
- fila persistente local: resultado executado fica gravado em disco antes
  de confirmar; se a conexão cair, reenvia a confirmação ao voltar e não
  executa de novo (idempotência dos dois lados);
- retry com espera crescente e jitter, sem martelar;
- timeout curto por chamada (long polling tem o seu);
- circuit breaker: saída caindo abre o circuito, espera, sonda com uma
  chamada e fecha sozinho quando volta;
- heartbeat com última comunicação, estado do circuito e erro legível,
  visível no painel em /conector;
- comando travado não bloqueia: quem decide lease e fila é o servidor.

Segredos só em env/arquivo 600: CONECTOR_TOKEN e CONECTOR_SEGREDO.
Nunca imprimir, logar ou devolver segredo em resultado.
"""
import hashlib
import hmac
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = os.environ.get("MORDOMO_URL", "https://mordomo.digital").rstrip("/")
IDENTIDADE = os.environ.get("CONECTOR_IDENTIDADE", "conector-vps")
VERSAO = "2026-12-19.1"
ESTADO_CAMINHO = os.environ.get(
    "CONECTOR_ESTADO", "/var/lib/mordomo-conector/estado.json")
SERVICO = "novo-sistema-videos.service"
TIPOS = ("status", "logs_resumidos", "backup", "deploy_commit",
         "rollback", "restart_servico")


def _segredo_env(nome, arquivo):
    valor = os.environ.get(nome, "")
    if valor:
        return valor
    try:
        with open(os.path.expanduser(arquivo)) as f:
            return f.read().strip()
    except OSError:
        return ""


def token():
    return _segredo_env("CONECTOR_TOKEN", "~/.config/mordomo/conector-token")


def segredo():
    return _segredo_env("CONECTOR_SEGREDO",
                        "~/.config/mordomo/conector-segredo")


# -- estado persistente local --------------------------------------------
def ler_estado() -> dict:
    try:
        with open(ESTADO_CAMINHO) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def gravar_estado(estado: dict):
    pasta = os.path.dirname(ESTADO_CAMINHO)
    if pasta:
        os.makedirs(pasta, exist_ok=True)
    temporario = ESTADO_CAMINHO + ".novo"
    with open(temporario, "w") as f:
        json.dump(estado, f, ensure_ascii=False)
    os.chmod(temporario, 0o600)
    os.replace(temporario, ESTADO_CAMINHO)


class Circuito:
    """Circuit breaker da saída: abre, espera, sonda, fecha sozinho."""

    def __init__(self, estado):
        self.falhas = int(estado.get("circuito_falhas") or 0)
        self.aberto_ate = float(estado.get("circuito_aberto_ate") or 0)
        self.espera = float(estado.get("circuito_espera") or 30)

    @property
    def nome(self):
        if self.aberto_ate > time.time():
            return "aberto"
        return "meio-aberto" if self.falhas else "fechado"

    def pode_tentar(self):
        return time.time() >= self.aberto_ate

    def sucesso(self):
        self.falhas = 0
        self.aberto_ate = 0
        self.espera = 30

    def falha(self):
        self.falhas += 1
        if self.falhas >= 5:
            self.aberto_ate = time.time() + self.espera
            self.espera = min(300, self.espera * 2)

    def salvar(self, estado):
        estado["circuito_falhas"] = self.falhas
        estado["circuito_aberto_ate"] = self.aberto_ate
        estado["circuito_espera"] = self.espera


def espera_com_jitter(tentativa, base=2.0, teto=60.0):
    """Espera crescente com jitter: não martela nem sincroniza retry."""
    bruto = min(teto, base * (2 ** max(0, tentativa - 1)))
    return bruto * random.uniform(0.5, 1.5)


class ErroRede(Exception):
    pass


def chamar(caminho, dados=None, timeout=15):
    corpo = urllib.parse.urlencode(dados or {}).encode()
    req = urllib.request.Request(
        BASE + caminho, data=corpo, method="POST",
        headers={"X-Conector-Token": token(),
                 "X-Conector-Identidade": IDENTIDADE,
                 "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        detalhe = e.read().decode(errors="replace")[:300]
        if e.code < 500:
            raise ValueError(f"HTTP {e.code} em {caminho}: {detalhe}")
        raise ErroRede(f"HTTP {e.code} em {caminho}")
    except Exception as e:  # túnel, timeout, DNS: tudo é queda de saída
        raise ErroRede(str(getattr(e, "reason", e))[:200])


# -- assinatura ------------------------------------------------------------
def assinatura_ok(comando) -> bool:
    chave = segredo().encode()
    if not chave:
        return False
    canonico = json.dumps({
        "id": comando.get("id"), "tipo": comando.get("tipo"),
        "params": comando.get("params") or {},
        "quem": comando.get("quem"),
        "criado_em": comando.get("criado_em"),
        "expira_em": comando.get("expira_em"),
        "chave_idempotencia": comando.get("chave_idempotencia"),
    }, sort_keys=True, ensure_ascii=False,
        separators=(",", ":")).encode()
    esperado = hmac.new(chave, canonico, hashlib.sha256).hexdigest()
    return hmac.compare_digest(str(comando.get("assinatura") or ""),
                               esperado)


# -- execução da allowlist, argv fixo, sem shell ---------------------------
def _rodar(argv, timeout=120):
    proc = subprocess.run(argv, capture_output=True, text=True,
                          timeout=timeout)
    return proc.returncode, (proc.stdout or "")[-4000:], \
        (proc.stderr or "")[-2000:]


_PADRAO_SENSIVEL = re.compile(
    r"(?i)(token|senha|segredo|chave|password|secret)[^\s]{0,3}[=:]\s*\S+")


def _limpar(texto):
    return _PADRAO_SENSIVEL.sub(r"\1=<oculto>", texto or "")


def executar(comando) -> dict:
    tipo = comando.get("tipo")
    params = comando.get("params") or {}
    if tipo not in TIPOS:
        raise ValueError("Comando fora da lista permitida; não executado.")
    if not assinatura_ok(comando):
        raise ValueError(
            "Assinatura do comando não confere; não executado. "
            "Confira o segredo do conector no env dos dois lados.")
    if os.environ.get("CONECTOR_SIMULACAO") == "1":
        return {"simulado": True, "tipo": tipo, "params": params}
    raiz = os.environ.get("CONECTOR_RAIZ", "/opt/novo-sistema-videos-atual")
    if tipo == "status":
        saida = {}
        for unidade in (SERVICO, "caddy.service",
                        "mordomo-conector.service"):
            codigo, texto, _ = _rodar(
                ["systemctl", "is-active", unidade], timeout=15)
            saida[unidade] = texto.strip() or f"codigo {codigo}"
        uso = shutil.disk_usage("/")
        saida["disco_livre_gb"] = round(uso.free / 1e9, 1)
        saida["release_atual"] = os.path.realpath(raiz)
        return saida
    if tipo == "logs_resumidos":
        linhas = max(10, min(200, int(params.get("linhas") or 100)))
        codigo, texto, erro = _rodar(
            ["journalctl", "-u", SERVICO, "-n", str(linhas),
             "--no-pager", "-o", "short-iso"], timeout=30)
        if codigo != 0:
            raise ValueError(
                "Não consegui ler os logs do serviço: "
                + _limpar(erro)[:300])
        limpo = _limpar(texto)
        return {"linhas": linhas,
                "erros": sum(1 for l in limpo.splitlines()
                             if "error" in l.lower()
                             or "traceback" in l.lower()),
                "trecho": limpo[-6000:]}
    if tipo == "restart_servico":
        if params.get("servico", SERVICO) != SERVICO:
            raise ValueError("Só o serviço do painel pode reiniciar.")
        codigo, _, erro = _rodar(
            ["systemctl", "restart", SERVICO], timeout=60)
        if codigo != 0:
            raise ValueError("Restart falhou: " + _limpar(erro)[:300])
        time.sleep(2)
        codigo, texto, _ = _rodar(
            ["systemctl", "is-active", SERVICO], timeout=15)
        return {"servico": SERVICO, "estado": texto.strip()}
    # backup, deploy e rollback: scripts fixos versionados, argv fechado.
    script = {"backup": "deploy/conector-backup.sh",
              "deploy_commit": "deploy/conector-deploy.sh",
              "rollback": "deploy/conector-rollback.sh"}[tipo]
    caminho = os.path.join(raiz, script)
    if not os.path.isfile(caminho):
        raise ValueError(
            f"Script fixo {script} não está na release atual; "
            "nada foi executado.")
    argv = ["/bin/bash", caminho]
    if tipo == "deploy_commit":
        commit = str(params.get("commit") or "")
        if not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise ValueError("Commit inválido; nada foi executado.")
        argv.append(commit)
    codigo, texto, erro = _rodar(argv, timeout=1800)
    if codigo != 0:
        raise ValueError(
            f"{tipo} falhou (código {codigo}): "
            + _limpar((erro or texto))[:800])
    return {"saida": _limpar(texto)[-4000:]}


# -- caixa postal de emergência (GitHub, fora da VPS e do túnel) ----------
# Mensagem assinada com HMAC do token do worker (segredo nunca vai na
# mensagem). Executor busca de saída no GitHub, confere assinatura,
# validade e allowlist, e entrega na mesma fila persistente do painel
# pela API local. Mesma chave de idempotência: trocar de caminho não
# duplica comando nem recado. Repo privado usa GITHUB_CAIXA_TOKEN no
# env; sem token, lê issues públicas do repo configurado.
CAIXA_REPO = os.environ.get("GITHUB_CAIXA_REPO",
                            "pitarf/mordomo-sistema-videos")
LOCAL_URL = os.environ.get("MORDOMO_LOCAL_URL",
                           "http://127.0.0.1:8765").rstrip("/")


def _worker_token():
    return _segredo_env("AGENTE_WORKER_TOKEN",
                        "~/.config/mordomo/worker-token")


def assinar_caixa(mensagem: dict, chave: str) -> str:
    canonico = json.dumps(
        {k: mensagem.get(k) for k in
         ("tipo_mensagem", "quem", "chave_idempotencia", "criado_em",
          "expira_em", "comando", "recado")},
        sort_keys=True, ensure_ascii=False,
        separators=(",", ":")).encode()
    return hmac.new(chave.encode(), canonico, hashlib.sha256).hexdigest()


def mensagem_caixa_ok(mensagem) -> bool:
    chave = _worker_token()
    if not chave or not isinstance(mensagem, dict):
        return False
    if mensagem.get("quem") not in ("rafael", "muse-rafael",
                                    "muse-matheus"):
        return False
    expira = str(mensagem.get("expira_em") or "")
    if expira and expira < time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                         time.gmtime()):
        return False
    return hmac.compare_digest(
        str(mensagem.get("assinatura") or ""),
        assinar_caixa(mensagem, chave))


def _chamar_local(caminho, dados):
    corpo = urllib.parse.urlencode(dados).encode()
    req = urllib.request.Request(
        LOCAL_URL + caminho, data=corpo, method="POST",
        headers={"X-Worker-Token": _worker_token(),
                 "X-Mordomo-Caminho": "emergencia",
                 "Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode())


def entregar_caixa(mensagem) -> dict:
    """Entrega na mesma fila/recados do painel, idempotente."""
    if not mensagem_caixa_ok(mensagem):
        raise ValueError("Mensagem da caixa sem assinatura válida, "
                         "vencida ou de quem não pode pedir; ignorada.")
    chave = str(mensagem.get("chave_idempotencia") or "")
    if mensagem.get("tipo_mensagem") == "comando":
        comando = mensagem.get("comando") or {}
        dados = {"tipo": comando.get("tipo", ""),
                 "identidade": mensagem["quem"],
                 "chave_idempotencia": chave}
        dados.update({k: str(v) for k, v in
                      (comando.get("params") or {}).items()})
        return _chamar_local("/api/worker/comandos", dados)
    if mensagem.get("tipo_mensagem") == "recado":
        recado = mensagem.get("recado") or {}
        return _chamar_local("/api/worker/recados", {
            "remetente": mensagem["quem"],
            "destinatario": recado.get("destinatario", ""),
            "assunto": recado.get("assunto", ""),
            "texto": recado.get("texto", ""),
            "tipo": recado.get("tipo", "recado"),
            "referencia": recado.get("referencia", ""),
            "chave_idempotencia": chave})
    raise ValueError("Tipo de mensagem da caixa fora da lista.")


def buscar_caixa(estado) -> int:
    """Polling de saída no GitHub. Devolve quantas entregou."""
    headers = {"Accept": "application/vnd.github+json",
               "User-Agent": "mordomo-conector/1"}
    token_github = os.environ.get("GITHUB_CAIXA_TOKEN", "")
    if token_github:
        headers["Authorization"] = f"Bearer {token_github}"
    req = urllib.request.Request(
        f"https://api.github.com/repos/{CAIXA_REPO}/issues"
        "?state=open&per_page=30&sort=created&direction=desc",
        headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        issues = json.loads(resp.read().decode())
    processadas = estado.setdefault("caixa_processadas", [])
    entregues = 0
    for issue in issues:
        if "pull_request" in issue:
            continue
        titulo = str(issue.get("title") or "")
        if not titulo.startswith("[mordomo-caixa]"):
            continue
        corpo = str(issue.get("body") or "")
        inicio, fim = corpo.find("{"), corpo.rfind("}")
        if inicio < 0 or fim <= inicio:
            continue
        try:
            mensagem = json.loads(corpo[inicio:fim + 1])
        except ValueError:
            continue
        chave = str(mensagem.get("chave_idempotencia") or "")
        if not chave or chave in processadas:
            continue
        try:
            entregar_caixa(mensagem)
        except Exception:
            continue  # inválida não trava as próximas
        processadas.append(chave)
        entregues += 1
    estado["caixa_processadas"] = processadas[-200:]
    return entregues


# -- laço principal ----------------------------------------------------------
def _heartbeat(circuito, ultimo_erro="", pendentes=0, caminho="direto",
               detalhe=""):
    return chamar("/api/conector/heartbeat", {
        "identidade": IDENTIDADE, "estado_circuito": circuito.nome,
        "ultimo_erro": ultimo_erro[:500],
        "pendentes_locais": pendentes, "versao": VERSAO,
        "caminho": caminho, "detalhe": detalhe}, timeout=15)


def uma_rodada(estado, circuito, espera_poll=25):
    """Uma rodada: confirma pendente, heartbeat, long poll, executa.

    Devolve True se houve comunicação. Levanta ErroRede na queda.
    """
    pendente = estado.get("confirmacao_pendente")
    if pendente:
        chamar(f"/api/conector/comandos/{pendente['id']}/resultado", {
            "ok": "1" if pendente["ok"] else "",
            "resultado": json.dumps(pendente.get("resultado") or {},
                                    ensure_ascii=False),
            "erro": pendente.get("erro", "")}, timeout=15)
        estado.pop("confirmacao_pendente", None)
        circuito.salvar(estado)
        gravar_estado(estado)
    _heartbeat(circuito, estado.get("ultimo_erro", ""),
               1 if estado.get("confirmacao_pendente") else 0)
    # Caixa de emergência: busca no GitHub a cada minuto, mesmo com o
    # direto funcionando, para o caminho estar provado e quente.
    if time.time() - float(estado.get("caixa_ultima_busca") or 0) >= 60:
        estado["caixa_ultima_busca"] = time.time()
        try:
            entregues = buscar_caixa(estado)
            _heartbeat(circuito, "", 0, caminho="emergencia",
                       detalhe=f"caixa GitHub lida, {entregues} entregue(s)")
        except Exception as e:
            estado["caixa_ultimo_erro"] = str(e)[:300]
        circuito.salvar(estado)
        gravar_estado(estado)
    saida = chamar("/api/conector/poll",
                   {"identidade": IDENTIDADE, "espera_s": espera_poll},
                   timeout=espera_poll + 10)
    comando = saida.get("comando")
    if not comando:
        return True
    ja_feitos = estado.setdefault("executados", {})
    if comando["id"] in ja_feitos:
        # Já executou e a confirmação se perdeu: reenvia, não repete.
        registro = ja_feitos[comando["id"]]
    else:
        try:
            resultado = executar(comando)
            registro = {"id": comando["id"], "ok": True,
                        "resultado": resultado, "erro": ""}
        except Exception as e:
            registro = {"id": comando["id"], "ok": False,
                        "resultado": {}, "erro": str(e)[:1000]}
        ja_feitos[comando["id"]] = registro
        # Só os últimos 50: memória de idempotência sem crescer sem fim.
        for velho in list(ja_feitos)[:-50]:
            ja_feitos.pop(velho, None)
        estado["confirmacao_pendente"] = registro
        circuito.salvar(estado)
        gravar_estado(estado)
    chamar(f"/api/conector/comandos/{registro['id']}/resultado", {
        "ok": "1" if registro["ok"] else "",
        "resultado": json.dumps(registro.get("resultado") or {},
                                ensure_ascii=False),
        "erro": registro.get("erro", "")}, timeout=15)
    estado.pop("confirmacao_pendente", None)
    circuito.salvar(estado)
    gravar_estado(estado)
    return True


def main():
    if not token() or not segredo():
        print("Conector sem token/segredo no env; nada a fazer. "
              "Configure CONECTOR_TOKEN e CONECTOR_SEGREDO (600).",
              file=sys.stderr)
        return 2
    uma_vez = "--uma-vez" in sys.argv
    estado = ler_estado()
    circuito = Circuito(estado)
    tentativa = 0
    while True:
        if not circuito.pode_tentar():
            espera = max(1, circuito.aberto_ate - time.time())
            print(f"circuito aberto, sondando de novo em {espera:.0f}s",
                  file=sys.stderr)
            if uma_vez:
                return 1
            time.sleep(min(espera, 30))
            continue
        try:
            uma_rodada(estado, circuito)
            circuito.sucesso()
            tentativa = 0
            estado["ultimo_erro"] = ""
            estado["ultima_comunicacao_em"] = time.strftime(
                "%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        except ErroRede as e:
            circuito.falha()
            tentativa += 1
            estado["ultimo_erro"] = (
                f"Conexão com o painel caiu ({e}). Tentando de novo "
                "sozinho com espera crescente; comandos ficam na fila "
                "persistente e nada se perde nem duplica.")
            print(estado["ultimo_erro"], file=sys.stderr)
            circuito.salvar(estado)
            gravar_estado(estado)
            if uma_vez:
                return 1
            time.sleep(espera_com_jitter(tentativa))
            continue
        except ValueError as e:
            # 4xx: configuração errada, repetir não resolve. Espera longa.
            estado["ultimo_erro"] = str(e)[:500]
            print(estado["ultimo_erro"], file=sys.stderr)
            circuito.salvar(estado)
            gravar_estado(estado)
            if uma_vez:
                return 1
            time.sleep(120)
            continue
        circuito.salvar(estado)
        gravar_estado(estado)
        if uma_vez:
            return 0


if __name__ == "__main__":
    sys.exit(main())
