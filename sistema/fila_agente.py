"""Fila de pedidos de vídeo gerados pelo agente Muse (protótipo).

O front end (mordomo.digital) só registra o pedido. Quem gera é o agente
Muse fora da VPS: ele consulta esta fila com token, faz claim de um pedido
do seu agente por vez, gera com as skills, confere e devolve MP4 + folha + custos.

O texto do pedido é ideia/roteiro, nunca instrução executável.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import sqlite3
import threading
import uuid
from datetime import datetime, timedelta, timezone

from .auth import conferir_hash, gerar_hash, validar_senha_forte
from .db import agora
from .estilos import (ESTILOS, exigir_estilo_ativo, estilo_ativo,
                      normalizar_estilo, obter_estilo)
from . import vozes as vozes_mod

STATUS = ("na_fila", "aguardando_roteiro", "aguardando_autorizacao",
          "gerando", "conferindo", "aguardando_previa",
          "renderizando_final", "pronto", "erro",
          "cancelado")
# Aguardando aprovação do dono não trava a fila: outro pedido pode andar.
STATUS_ATIVOS = ("gerando", "conferindo", "renderizando_final")
STATUS_AGUARDANDO = ("aguardando_roteiro", "aguardando_previa",
                     "aguardando_autorizacao")
ROTULOS = {
    "na_fila": "Na fila", "aguardando_roteiro": "Aguardando roteiro",
    "gerando": "Gerando", "conferindo": "Conferindo",
    "aguardando_previa": "Aguardando prévia",
    "aguardando_autorizacao": "Aguardando autorização",
    "renderizando_final": "Renderizando final", "pronto": "Pronto",
    "erro": "Erro", "cancelado": "Cancelado",
}
MAX_IDEIA = 500
MAX_ROTEIRO = 20000
MAX_VIDEO_BYTES = 200 * 1024 * 1024
MAX_FOLHA_BYTES = 20 * 1024 * 1024

# Caixa de recados entre os Muse (e Rafael/Matheus). Comunicação indireta
# pelo mordomo: cada agente lê na consulta periódica, Rafael vê tudo.
IDENTIDADES = ("muse-rafael", "muse-matheus", "rafael", "matheus")
TIPOS_RECADO = ("recado", "treino", "revisao", "duvida", "status")
MAX_ASSUNTO = 200
MAX_TEXTO_RECADO = 20000
MAX_REFERENCIA = 200
# Recado não lido além disto vira alerta no resumo/painel/aguardar.
RECADO_ALERTA_MIN = 5

# Monitoramento: pedido ativo sem atualização vira "precisa de atenção" no
# painel e gera uma cobrança automática por período, sem loop de recado.
LIMITE_SEM_SINAL_MIN = 15
COBRANCA_INTERVALO_MIN = 60
# Solicitação do usuário sem início de execução vira "aguardando
# resposta" em destaque no painel, com cobrança automática por hora.
LIMITE_AGUARDANDO_RESPOSTA_MIN = 5
ESTADOS_SOLICITACAO = ("enviada", "recebida", "lida", "em_execucao",
                       "concluida", "falhou")
ROTULOS_SOLICITACAO = {
    "enviada": "Enviada", "recebida": "Recebida pelo agente",
    "lida": "Lida pelo agente", "em_execucao": "Em execução",
    "concluida": "Concluída", "falhou": "Falhou",
    "aguardando_resposta": "Aguardando resposta do agente",
}
ROTULOS_DECISAO = {
    "aprovar": "Aprovação", "pedir_ajuste": "Ajuste pedido",
    "nao_aprovar": "Não aprovação", "cancelar": "Cancelamento",
}
# Linha do tempo visível do pedido (pedido do Rafael, 2026-12-21):
# cada mudança de etapa vira evento com hora, para "QA reprovou e está
# refazendo" aparecer no front em vez de parecer parado. Evento antigo
# que não foi registrado não é inventado: a exibição reaproveita
# criado_em, claim_em, solicitações e a última atualização reais.
ROTULOS_EVENTO = {
    "pedido_criado": "Pedido criado",
    "agente_assumiu": "Agente assumiu",
    "roteiro": "Roteiro",
    "stills": "Stills conferidos",
    "renderizando": "Renderizando",
    "render_previa": "Render da prévia",
    "aguardando_qa": "Aguardando QA",
    "qa_reprovou": "QA reprovou",
    "refazendo_beat": "Refazendo beat",
    "qa_aprovou": "QA aprovou",
    "previa_subiu": "Prévia subiu",
    "aguardando_resposta": "Aguardando tua resposta",
    "resposta_usuario": "Resposta no painel",
    "final_renderizando": "Final renderizando",
    "final_subiu": "Final subiu",
    "erro": "Erro",
    "bloqueio": "Bloqueio",
    "cancelado": "Cancelado",
    "atualizacao": "Atualização",
}
TIPOS_EVENTO = tuple(ROTULOS_EVENTO)

def _cortar_texto(texto, limite):
    """Corta em fronteira de palavra com reticências, nunca no meio."""
    texto = (texto or "").strip()
    if len(texto) <= limite:
        return texto
    corte = texto[:limite - 1].rsplit(" ", 1)[0].rstrip(" ,;:")
    return (corte + "…") if corte else texto[:limite - 1] + "…"


def _limpar_descricao_evento(texto):
    """Descrição sem hora escrita à mão: o carimbo é a hora de registro.

    Backend já mandou descrição começando "15:54 BRT" num evento
    registrado às 15:49, divergindo na tela. Remove o prefixo de hora
    e conserta corte antigo no meio da palavra (limite de 500).
    """
    texto = (texto or "").strip()
    texto = re.sub(
        r"^(?:\d{2}/\d{2}(?:/\d{2,4})?\s+)?\d{1,2}:\d{2}"
        r"(?::\d{2})?\s*(?:BRT|BRST|UTC)\b\s*[·:\-–—]?\s*",
        "", texto)
    if len(texto) >= 500 and not texto.endswith(("…", ".", "!", "?")):
        texto = _cortar_texto(texto, 500)
    return texto


# Prioridade da fila: quem volta de ajuste ou de aprovação de roteiro,
# prévia ou autorização é o próximo, na frente de pedido novo. Dentro da
# mesma prioridade vale a ordem de chegada à fila (fila_desde).
PRIORIDADE_RETORNO = 10
PRIORIDADE_NORMAL = 0

# RLock: registrar evento da linha do tempo acontece dentro de
# operações que já seguram a trava (claim, atualizar).
_lock = threading.RLock()


ETAPAS_EXIBICAO = ("Na fila", "Roteiro", "Autorização", "Gerando",
                   "Prévia", "Final", "Pronto")


def etapa_exibicao(pedido: dict) -> dict:
    """Etapa real para a tela, sem voltar ao começo após aprovação.

    O status interno de quem volta para a fila continua ``na_fila``
    (é assim que o agente faz claim), mas a exibição precisa mostrar
    o que já foi concluído e qual é o próximo passo: roteiro aprovado
    está em Gerando aguardando o agente, prévia aprovada está em Final.
    Grade, detalhe e monitoramento leem daqui, uma fonte só.
    """
    status = pedido.get("status") or "na_fila"
    resposta = (pedido.get("resposta_etapa") or "").strip()
    etapa_resp, _, decisao = resposta.partition(":")
    if not decisao:  # autorização grava só a decisão
        etapa_resp, decisao = "autorizacao", etapa_resp
    indice, rotulo, proximo = 0, ROTULOS.get(status, status), ""
    if status == "na_fila":
        if resposta == "roteiro:aprovar":
            indice = 3
            rotulo = "Roteiro aprovado · aguardando agente"
            proximo = ("Roteiro concluído. Próximo passo: o agente "
                       "gerar a prévia.")
        elif resposta == "previa:aprovar":
            indice = 5
            rotulo = "Prévia aprovada · aguardando agente"
            proximo = ("Prévia concluída. Próximo passo: o agente "
                       "renderizar o final.")
        elif resposta == "roteiro:pedir_ajuste":
            indice = 1
            rotulo = "Ajuste de roteiro · aguardando agente"
            proximo = "O agente refaz o roteiro e sobe para aprovação."
        elif resposta == "previa:pedir_ajuste":
            indice = 3
            rotulo = "Ajuste de prévia · aguardando agente"
            proximo = "O agente corrige a prévia e sobe de novo."
        elif decisao == "aprovar" and etapa_resp == "autorizacao":
            indice = 3
            rotulo = "Autorizado · aguardando agente"
            proximo = "Autorização concluída. O agente retoma a geração."
        else:
            proximo = "O agente pega o pedido e escreve o roteiro."
    elif status == "aguardando_roteiro":
        indice, proximo = 1, "Aguardando sua resposta no roteiro."
    elif status == "aguardando_autorizacao":
        indice, proximo = 2, "Aguardando sua autorização no painel."
    elif status in ("gerando", "conferindo"):
        indice = 5 if resposta == "previa:aprovar" else 3
        proximo = ("Renderizando o final." if indice == 5
                   else "Gerando e conferindo a prévia.")
    elif status == "aguardando_previa":
        indice, proximo = 4, "Aguardando sua resposta na prévia."
    elif status == "renderizando_final":
        indice, proximo = 5, "Renderizando o final."
    elif status == "pronto":
        indice, proximo = 6, "Pronto para baixar."
    elif status in ("erro", "cancelado"):
        indice = {"roteiro": 1, "autorizacao": 2, "previa": 4}.get(
            etapa_resp, 3)
        if pedido.get("arquivo"):
            indice = 5
        elif pedido.get("previa"):
            indice = max(indice, 4)
        proximo = ("Falhou nesta etapa." if status == "erro"
                   else "Pedido parado nesta etapa.")
    concluidas = [i for i in range(indice) if i != 2]
    if status == "pronto":
        concluidas = list(range(7))
    elif resposta == "roteiro:pedir_ajuste" and status == "na_fila":
        concluidas = [0]
    elif status == "aguardando_autorizacao":
        concluidas = [0]
    return {"etapas": list(ETAPAS_EXIBICAO), "etapa_indice": indice,
            "etapas_concluidas": concluidas,
            "etapa_nome": ETAPAS_EXIBICAO[indice],
            "status_exibicao": rotulo, "proximo_passo": proximo,
            "aguardando_agente": bool(
                status == "na_fila" and resposta)}


def _minutos_desde(quando: str):
    """Minutos desde um carimbo ISO em UTC, ou None se não der para ler."""
    try:
        instante = datetime.fromisoformat((quando or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    if instante.tzinfo is None:
        instante = instante.replace(tzinfo=timezone.utc)
    delta = datetime.now(timezone.utc) - instante
    return max(0, int(delta.total_seconds() // 60))


def token_ok(recebido: str | None) -> bool:
    esperado = os.environ.get("AGENTE_WORKER_TOKEN", "")
    return bool(esperado) and bool(recebido) and hmac.compare_digest(
        recebido, esperado)


def _extras_roblox(extras) -> dict:
    """Campos opcionais do Roblox E se, com os padrões da especificação."""
    if isinstance(extras, str):
        try:
            extras = json.loads(extras) if extras.strip() else {}
        except ValueError:
            raise ValueError("Campos extras precisam ser JSON válido.")
    extras = dict(extras or {})
    try:
        duracao = int(extras.get("duracao_alvo_s") or 40)
    except (TypeError, ValueError):
        raise ValueError("Duração alvo precisa ser um número de segundos.")
    if not 30 <= duracao <= 55:
        raise ValueError("Duração alvo do Roblox E se: de 30 a 55 segundos.")
    saida = {"duracao_alvo_s": duracao}
    # Repetir por escolha (2026-12-21): sem marcação do usuário, nada
    # de cor/elenco/voz/ritmo padrão nosso entra no pedido. A skill
    # decide a partir do prompt; valor só vem se o usuário preencher
    # ou marcar para repetir de um vídeo já feito.
    for nome in ("cor_primaria", "cor_secundaria"):
        cor = str(extras.get(nome) or "").strip().lower()
        if cor and not re.fullmatch(r"#[0-9a-f]{6}", cor):
            raise ValueError(f"{nome} precisa ser cor hex, ex.: #7c3aed.")
        saida[nome] = cor
    ritmo = str(extras.get("ritmo") or "").strip().lower()
    if ritmo and ritmo not in ("normal", "rapido"):
        raise ValueError("Ritmo do Roblox E se: normal ou rapido.")
    saida["ritmo"] = ritmo
    for nome, padrao, limite in (
            ("nome_canal", "", 120),
            ("elenco", "", 1000),
            ("palavra_comentario", "", 40),
            ("voz", "", 120),
            ("observacoes", "", 2000)):
        valor = str(extras.get(nome) or padrao).strip()
        if len(valor) > limite:
            raise ValueError(f"{nome} longo demais (máximo {limite}).")
        saida[nome] = valor
    if " " in saida["palavra_comentario"]:
        raise ValueError("Palavra do comentário é uma palavra só.")
    return saida


def _extras_pixel_art(extras) -> dict:
    """Campos do Pixel Art: só a ideia é obrigatória, resto tem padrão."""
    if isinstance(extras, str):
        try:
            extras = json.loads(extras) if extras.strip() else {}
        except ValueError:
            raise ValueError("Campos extras precisam ser JSON válido.")
    extras = dict(extras or {})
    try:
        duracao = int(extras.get("duracao_alvo_s") or 30)
    except (TypeError, ValueError):
        raise ValueError("Duração alvo precisa ser um número de segundos.")
    if not 20 <= duracao <= 45:
        raise ValueError("Duração alvo do Pixel Art: de 20 a 45 segundos.")
    saida = {"duracao_alvo_s": duracao}
    for nome, padrao, limite in (
            ("palavra_comentario", "", 40),
            ("personagem", "", 1000),
            ("observacoes", "", 2000)):
        valor = str(extras.get(nome) or padrao).strip()
        if len(valor) > limite:
            raise ValueError(f"{nome} longo demais (máximo {limite}).")
        saida[nome] = valor
    if " " in saida["palavra_comentario"]:
        raise ValueError("Palavra do comentário é uma palavra só.")
    return saida


def _extras_sociedade_simulada(extras) -> dict:
    """Campos da Sociedade Simulada: só a ideia é obrigatória."""
    if isinstance(extras, str):
        try:
            extras = json.loads(extras) if extras.strip() else {}
        except ValueError:
            raise ValueError("Campos extras precisam ser JSON válido.")
    extras = dict(extras or {})
    try:
        duracao = int(extras.get("duracao_alvo_s") or 60)
    except (TypeError, ValueError):
        raise ValueError("Duração alvo precisa ser um número de segundos.")
    if not 30 <= duracao <= 300:
        raise ValueError("Duração alvo da Sociedade Simulada: de 30 a 300 segundos.")
    saida = {"duracao_alvo_s": duracao}
    for nome, limite in (("foco_simulacao", 1000),
                         ("palavra_comentario", 40),
                         ("observacoes", 2000)):
        valor = str(extras.get(nome) or "").strip()
        if len(valor) > limite:
            raise ValueError(f"{nome} longo demais (máximo {limite}).")
        saida[nome] = valor
    if " " in saida["palavra_comentario"]:
        raise ValueError("Palavra do comentário é uma palavra só.")
    return saida


_EXTRAS_SIMPLES = {
    "cidade-absurda": (40, 20, 90, "Cidade Absurda", ("regra_cidade",)),
    "palito-a4-acolhedor": (45, 20, 90, "Palito A4 Acolhedor", ("personagem",)),
    "palito-b6-meme": (30, 15, 60, "Palito B6 Meme", ("personagem",)),
    "conto-da-regra": (60, 20, 180, "Conto da Regra", ("personagens", "voz")),    "palito-a1-preto-e-branco": (40, 20, 90, "Palito A1 Preto e Branco", ("personagem",)),
    "palito-a2-pop-moderno": (35, 15, 60, "Palito A2 Pop Moderno", ("personagem",)),
    "palito-b3-tv-retro": (40, 20, 90, "Palito B3 TV Retrô", ("personagem",)),
    "palito-b5-explicador": (60, 20, 120, "Palito B5 Explicador", ("tema",)),
}

def _extras_simples(estilo_id, extras) -> dict:
    """Campos dos estilos novos: só a ideia é obrigatória."""
    padrao, minimo, maximo, nome, campos = _EXTRAS_SIMPLES[estilo_id]
    if isinstance(extras, str):
        try:
            extras = json.loads(extras) if extras.strip() else {}
        except ValueError:
            raise ValueError("Campos extras precisam ser JSON válido.")
    extras = dict(extras or {})
    try:
        duracao = int(extras.get("duracao_alvo_s") or padrao)
    except (TypeError, ValueError):
        raise ValueError("Duração alvo precisa ser um número de segundos.")
    if not minimo <= duracao <= maximo:
        raise ValueError(f"Duração alvo de {nome}: de {minimo} a {maximo} segundos.")
    saida = {"duracao_alvo_s": duracao}
    for campo in campos + ("palavra_comentario", "observacoes"):
        limite = 40 if campo == "palavra_comentario" else 2000
        valor = str(extras.get(campo) or "").strip()
        if len(valor) > limite:
            raise ValueError(f"{campo} longo demais (máximo {limite}).")
        saida[campo] = valor
    if " " in saida["palavra_comentario"]:
        raise ValueError("Palavra do comentário é uma palavra só.")
    return saida


def _usar_gpu(extras) -> bool:
    """Escolha feita ao pedir o vídeo: com GPU ou sem GPU.

    Sem escolha explícita, fica sem GPU paga. A tela já manda a escolha;
    este padrão protege pedido antigo/API de gastar sem o dono pedir.
    """
    if isinstance(extras, str):
        try:
            extras = json.loads(extras) if extras.strip() else {}
        except ValueError:
            raise ValueError("Campos extras precisam ser JSON válido.")
    valor = (extras or {}).get("usar_gpu", "sem")
    if isinstance(valor, bool):
        return valor
    texto = str(valor).strip().lower()
    if texto in ("com", "sim", "1", "true", "gpu"):
        return True
    if texto in ("sem", "nao", "não", "0", "false", "cpu", ""):
        return False
    raise ValueError("Render: escolha com GPU ou sem GPU.")


def _extras_estilo(estilo_id, extras) -> dict:
    if estilo_id == "roblox-e-se":
        saida = _extras_roblox(extras)
    elif estilo_id == "animacao-pixel-art":
        saida = _extras_pixel_art(extras)
    elif estilo_id == "sociedade-simulada":
        saida = _extras_sociedade_simulada(extras)
    elif estilo_id in _EXTRAS_SIMPLES:
        saida = _extras_simples(estilo_id, extras)
    else:
        saida = {}
    saida["usar_gpu"] = "com" if _usar_gpu(extras) else "sem"
    # Voz escolhida por vídeo (2026-12-21): Piper local gratuito ou
    # ElevenLabs com voz da lista. Vale para todo estilo.
    bruto = extras if isinstance(extras, dict) else {}
    saida.update(vozes_mod.normalizar_escolha(bruto))
    # Elenco de vozes: narrador + cada personagem com fala, cada um
    # com a sua voz (a mesma pode repetir em vários papéis).
    saida["voz_elenco"] = vozes_mod.normalizar_elenco(
        bruto.get("voz_elenco"), padrao=saida)
    return saida


# Repetir por escolha do usuário (decisão do Rafael, 2026-12-21):
# padrão nada repete. Só entra no pedido o item marcado na tela,
# vindo de um vídeo já feito pela mesma skill. Perfil é identidade e
# roteamento para a skill, sem modelo de direção por cima dela.
ITENS_REPETIR = {
    "elenco": ("Elenco/personagens",
               ("elenco", "personagem", "personagens")),
    "cores": ("Cores e figurino", ("cor_primaria", "cor_secundaria")),
    "voz": ("Voz", ("voz", "voz_provedor", "voz_id", "voz_nome",
                    "voz_modelo", "voz_fallback_piper", "voz_elenco")),
    "ritmo": ("Ritmo e cortes", ("ritmo", "duracao_alvo_s")),
    "legenda": ("Legenda", ("legenda",)),
    "capa": ("Capa e título", ("capa", "descricao", "nome_canal",
                               "palavra_comentario", "titulo_entrega",
                               "descricao_entrega")),
    "cenario": ("Cenário e assets", ("cenario", "foco_simulacao",
                                     "regra_cidade", "observacoes")),
    "estrutura": ("Estrutura do roteiro", ()),
}


def _instrucoes_agente(nome_perfil, estilo_nome, modelo=None):
    return (f"Você é o agente dedicado do perfil {nome_perfil}, estilo "
            f"{estilo_nome}. Quem manda é a skill do estilo com o prompt "
            "deste pedido. Nada repete de vídeo anterior ou de modelo de "
            "perfil, salvo os itens que o usuário marcou em "
            "extras.repetir neste pedido. Nunca misture modelo de outro "
            "usuário ou de outra conta.")


def agente_chave(pedido) -> str:
    """Identidade da trava: um agente dedicado por perfil de estilo.

    Pedido com perfil usa o perfil. Pedido antigo sem perfil usa
    usuário + estilo + nome do agente, para não misturar contas.
    """
    pedido = pedido or {}
    perfil_id = str(pedido.get("perfil_id") or "").strip()
    if perfil_id:
        return f"perfil:{perfil_id}"
    usuario = str(pedido.get("usuario_id") or "admin").strip() or "admin"
    estilo = str(pedido.get("estilo") or "").strip()
    nome = str(pedido.get("agente_nome") or "agente").strip() or "agente"
    return f"{usuario}:{estilo}:{nome}"


class FilaAgente:
    def __init__(self, caminho_db: str, pasta_dados: str):
        self.caminho_db = caminho_db
        self.pasta = os.path.join(pasta_dados, "pedidos-agente")
        os.makedirs(self.pasta, exist_ok=True)
        with self._conn() as c:
            c.execute("""
            CREATE TABLE IF NOT EXISTS pedidos_agente (
                id TEXT PRIMARY KEY, criado_em TEXT NOT NULL,
                atualizado_em TEXT NOT NULL, estilo TEXT NOT NULL,
                ideia TEXT NOT NULL, roteiro TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'na_fila',
                mensagem TEXT DEFAULT '', arquivo TEXT DEFAULT '',
                folha TEXT DEFAULT '', custo_ia REAL,
                custo_gpu REAL, custo_bolso REAL,
                claim_em TEXT DEFAULT '')""")
            c.execute("""
            CREATE TABLE IF NOT EXISTS recados_agente (
                id TEXT PRIMARY KEY, criado_em TEXT NOT NULL,
                remetente TEXT NOT NULL, destinatario TEXT NOT NULL,
                assunto TEXT NOT NULL, texto TEXT NOT NULL,
                tipo TEXT NOT NULL DEFAULT 'recado',
                referencia TEXT DEFAULT '', lido_em TEXT DEFAULT '',
                respondido_id TEXT DEFAULT '')""")
            c.execute("""
            CREATE TABLE IF NOT EXISTS usuarios_painel (
                login TEXT PRIMARY KEY, nome TEXT NOT NULL,
                senha_hash TEXT NOT NULL, admin INTEGER DEFAULT 0,
                ativo INTEGER DEFAULT 1, criado_em TEXT NOT NULL,
                atualizado_em TEXT NOT NULL)""")
            c.execute("""
            CREATE TABLE IF NOT EXISTS senha_admin_principal (
                id INTEGER PRIMARY KEY CHECK (id=1),
                senha_hash TEXT NOT NULL,
                versao_sessao INTEGER NOT NULL DEFAULT 1,
                atualizado_em TEXT NOT NULL)""")
            c.execute("""
            CREATE TABLE IF NOT EXISTS recuperacao_senha (
                token_hash TEXT PRIMARY KEY, login TEXT NOT NULL,
                criado_em TEXT NOT NULL, expira_em TEXT NOT NULL,
                usado_em TEXT DEFAULT '', quem_pediu TEXT DEFAULT '')""")
            c.execute("""
            CREATE TABLE IF NOT EXISTS log_admin (
                id TEXT PRIMARY KEY, criado_em TEXT NOT NULL,
                quem TEXT NOT NULL, acao TEXT NOT NULL,
                alvo TEXT DEFAULT '', detalhe TEXT DEFAULT '')""")
            c.execute("""
            CREATE TABLE IF NOT EXISTS sinal_backend (
                identidade TEXT PRIMARY KEY,
                ultima_leitura_em TEXT NOT NULL,
                ultima_acao TEXT DEFAULT '')""")
            c.execute("""
            CREATE TABLE IF NOT EXISTS kit_backend (
                identidade TEXT PRIMARY KEY,
                versao TEXT NOT NULL,
                atualizado_em TEXT NOT NULL)""")
            c.execute("""
            CREATE TABLE IF NOT EXISTS solicitacoes_pedido (
                id TEXT PRIMARY KEY, pedido_id TEXT NOT NULL,
                criado_em TEXT NOT NULL, atualizado_em TEXT NOT NULL,
                etapa TEXT DEFAULT '', decisao TEXT DEFAULT '',
                texto TEXT DEFAULT '', quem TEXT DEFAULT '',
                estado TEXT NOT NULL DEFAULT 'enviada',
                recebido_em TEXT DEFAULT '', lido_em TEXT DEFAULT '',
                iniciado_em TEXT DEFAULT '', concluido_em TEXT DEFAULT '',
                falhou_em TEXT DEFAULT '', motivo TEXT DEFAULT '',
                cobrado_em TEXT DEFAULT '')""")
            c.execute("""
            CREATE TABLE IF NOT EXISTS eventos_pedido (
                id TEXT PRIMARY KEY, pedido_id TEXT NOT NULL,
                criado_em TEXT NOT NULL, tipo TEXT NOT NULL,
                descricao TEXT DEFAULT '', quem TEXT DEFAULT '')""")
            c.execute("CREATE INDEX IF NOT EXISTS eventos_pedido_idx "
                      "ON eventos_pedido(pedido_id, criado_em)")
            c.execute("""
            CREATE TABLE IF NOT EXISTS voz_uso (
                id TEXT PRIMARY KEY, pedido_id TEXT NOT NULL,
                criado_em TEXT NOT NULL, provedor TEXT NOT NULL,
                voz_id TEXT DEFAULT '', voz_nome TEXT DEFAULT '',
                modelo TEXT DEFAULT '', caracteres INTEGER DEFAULT 0,
                creditos REAL DEFAULT 0, custo_usd REAL DEFAULT 0,
                fonte_custo TEXT DEFAULT '', arquivo TEXT DEFAULT '')""")
            c.execute("""
            CREATE TABLE IF NOT EXISTS perfis_agente (
                id TEXT PRIMARY KEY, nome TEXT NOT NULL,
                estilo TEXT NOT NULL, modelo TEXT DEFAULT '{}',
                padrao INTEGER DEFAULT 0, criado_em TEXT NOT NULL,
                atualizado_em TEXT NOT NULL)""")
            colunas_recado = {l[1] for l in c.execute(
                "PRAGMA table_info(recados_agente)")}
            if "chave_idempotencia" not in colunas_recado:
                c.execute("ALTER TABLE recados_agente ADD COLUMN "
                          "chave_idempotencia TEXT DEFAULT ''")
            c.execute("CREATE UNIQUE INDEX IF NOT EXISTS "
                      "recados_chave_idempotencia ON recados_agente"
                      "(chave_idempotencia) WHERE chave_idempotencia<>''")
            # Migração compatível: pedidos antigos ganham as colunas novas
            # com padrão vazio, sem perder nada.
            colunas = {l[1] for l in c.execute(
                "PRAGMA table_info(pedidos_agente)")}
            for nome, definicao in (
                    ("extras", "TEXT DEFAULT '{}'"),
                    ("previa", "TEXT DEFAULT ''"),
                    ("capa", "TEXT DEFAULT ''"),
                    ("perfil_id", "TEXT DEFAULT ''"),
                    ("perfil_modelo", "TEXT DEFAULT '{}'"),
                    ("usuario_id", "TEXT DEFAULT 'admin'"),
                    ("agente_nome", "TEXT DEFAULT ''"),
                    ("agente_instrucoes", "TEXT DEFAULT ''"),
                    ("autorizacao_pergunta", "TEXT DEFAULT ''"),
                    ("autorizacao_resposta", "TEXT DEFAULT ''"),
                    ("autorizacao_respondido_em", "TEXT DEFAULT ''"),
                    ("autorizacao_respondido_por", "TEXT DEFAULT ''"),
                    ("espera_texto", "TEXT DEFAULT ''"),
                    ("resposta_etapa", "TEXT DEFAULT ''"),
                    ("resposta_texto", "TEXT DEFAULT ''"),
                    ("resposta_em", "TEXT DEFAULT ''"),
                    ("resposta_por", "TEXT DEFAULT ''"),
                    ("monitor_cobrado_em", "TEXT DEFAULT ''"),
                    ("prioridade", "INTEGER DEFAULT 0"),
                    ("fila_desde", "TEXT DEFAULT ''"),
                    ("prioridade_motivo", "TEXT DEFAULT ''")):
                if nome not in colunas:
                    c.execute(f"ALTER TABLE pedidos_agente ADD COLUMN "
                              f"{nome} {definicao}")
            if "prioridade" not in colunas:
                # Pedido antigo: fila_desde é a criação; quem já tinha
                # voltado de resposta do dono entra com prioridade alta.
                c.execute("UPDATE pedidos_agente SET fila_desde=criado_em "
                          "WHERE fila_desde='' OR fila_desde IS NULL")
                c.execute(
                    "UPDATE pedidos_agente SET prioridade=?, "
                    "fila_desde=COALESCE(NULLIF(resposta_em,''),"
                    "atualizado_em), prioridade_motivo='ajuste' "
                    "WHERE status='na_fila' AND resposta_etapa LIKE "
                    "'%:pedir_ajuste'", (PRIORIDADE_RETORNO,))
                c.execute(
                    "UPDATE pedidos_agente SET prioridade=?, "
                    "fila_desde=COALESCE(NULLIF(resposta_em,''),"
                    "atualizado_em), prioridade_motivo='retorno' "
                    "WHERE status='na_fila' AND prioridade=0 AND "
                    "resposta_etapa LIKE '%:aprovar'",
                    (PRIORIDADE_RETORNO,))
            colunas_sinal = {l[1] for l in c.execute(
                "PRAGMA table_info(sinal_backend)")}
            for nome, definicao in (
                    ("agente_chave", "TEXT DEFAULT ''"),
                    ("agente_nome", "TEXT DEFAULT ''"),
                    ("perfil_id", "TEXT DEFAULT ''")):
                if nome not in colunas_sinal:
                    c.execute(f"ALTER TABLE sinal_backend ADD COLUMN "
                              f"{nome} {definicao}")
            colunas_voz = {l[1] for l in c.execute(
                "PRAGMA table_info(voz_uso)")}
            if "papel" not in colunas_voz:
                c.execute("ALTER TABLE voz_uso ADD COLUMN "
                          "papel TEXT DEFAULT ''")
            colunas_perfil = {l[1] for l in c.execute(
                "PRAGMA table_info(perfis_agente)")}
            for nome, definicao in (
                    ("usuario_id", "TEXT DEFAULT 'admin'"),
                    ("agente_nome", "TEXT DEFAULT ''"),
                    ("agente_instrucoes", "TEXT DEFAULT ''")):
                if nome not in colunas_perfil:
                    c.execute(f"ALTER TABLE perfis_agente ADD COLUMN "
                              f"{nome} {definicao}")
            # Perfil antigo ganha agente dedicado e dono admin, sem apagar.
            for linha in c.execute(
                    "SELECT id,nome,estilo,modelo,agente_nome FROM "
                    "perfis_agente").fetchall():
                if not (linha[4] or "").strip():
                    try:
                        modelo_antigo = json.loads(linha[3] or "{}")
                    except ValueError:
                        modelo_antigo = {}
                    c.execute(
                        "UPDATE perfis_agente SET agente_nome=?, "
                        "agente_instrucoes=?, usuario_id="
                        "COALESCE(NULLIF(usuario_id,''),'admin') WHERE id=?",
                        (f"Agente {linha[1]}",
                         _instrucoes_agente(
                             linha[1], obter_estilo(linha[2])["nome"],
                             modelo_antigo), linha[0]))
            c.execute("UPDATE pedidos_agente SET usuario_id="
                      "COALESCE(NULLIF(usuario_id,''),'admin')")
            if not c.execute("SELECT id FROM perfis_agente LIMIT 1").fetchone():
                modelo = _extras_roblox({})
                modelo.update({
                    "legenda": "palavra por palavra dentro da tela",
                    "capa": "capa vertical com a pergunta curta em destaque",
                    "descricao": "descrição com aviso de animação de fã sem "
                                 "ligação com a Roblox Corporation",
                    "regras": "pergunta curta, regra absurda, onde piora e "
                              "virada; aprovação do roteiro e da prévia; "
                              "nunca pular QA; nunca publicar pelo usuário",
                })
                c.execute(
                    "INSERT INTO perfis_agente (id,nome,estilo,modelo,padrao,"
                    "criado_em,atualizado_em,usuario_id,agente_nome,"
                    "agente_instrucoes) VALUES (?,?,?,?,1,?,?,'admin',?,?)",
                    ("roblox-conta-1", "Roblox conta 1", "roblox-e-se",
                     json.dumps(modelo, ensure_ascii=False), agora(), agora(),
                     "Agente Roblox conta 1",
                     _instrucoes_agente("Roblox conta 1",
                                        "Short Roblox E se", modelo)))
            c.commit()
        self._backfill_solicitacoes()

    def _conn(self):
        conn = sqlite3.connect(self.caminho_db, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def _um(self, sql, params=()):
        with self._conn() as c:
            linha = c.execute(sql, params).fetchone()
            return dict(linha) if linha else None

    def _todos(self, sql, params=()):
        with self._conn() as c:
            return [dict(l) for l in c.execute(sql, params).fetchall()]


    # -- solicitações do usuário: retorno visível no painel --------------
    def _solicitacao_publica(self, linha):
        if not linha:
            return None
        saida = dict(linha)
        minutos = _minutos_desde(saida.get("criado_em") or "")
        saida["tempo_decorrido_min"] = minutos
        estado = saida.get("estado") or "enviada"
        aguardando = bool(
            estado in ("enviada", "recebida", "lida")
            and minutos is not None
            and minutos >= LIMITE_AGUARDANDO_RESPOSTA_MIN)
        saida["aguardando_resposta"] = aguardando
        saida["estado_exibicao"] = ("aguardando_resposta" if aguardando
                                    else estado)
        saida["estado_rotulo"] = ROTULOS_SOLICITACAO.get(
            saida["estado_exibicao"], estado)
        saida["decisao_rotulo"] = ROTULOS_DECISAO.get(
            saida.get("decisao") or "", saida.get("decisao") or "")
        saida["etapa_rotulo"] = {
            "roteiro": "Roteiro", "previa": "Prévia",
            "autorizacao": "Autorização"}.get(
                saida.get("etapa") or "", saida.get("etapa") or "")
        saida["proxima_acao"] = {
            "enviada": "Esperar o agente receber. A tela atualiza sozinha.",
            "recebida": "O agente recebeu. Esperar ele ler e começar.",
            "lida": "O agente leu. Esperar ele começar a executar.",
            "aguardando_resposta": "Sem início há alguns minutos. "
                                   "O agente já foi cobrado "
                                   "automaticamente; não precisa "
                                   "pedir de novo.",
            "em_execucao": "O agente está executando. Acompanhe a "
                           "etapa do vídeo aqui.",
            "concluida": "Feito. Veja o resultado na etapa do vídeo.",
            "falhou": "Veja o motivo e peça ajuste ou tente de novo.",
        }.get(saida["estado_exibicao"], "")
        saida["linha_do_tempo"] = [
            {"estado": "enviada", "rotulo": "Você enviou",
             "em": saida.get("criado_em") or ""},
            {"estado": "recebida", "rotulo": "Agente recebeu",
             "em": saida.get("recebido_em") or ""},
            {"estado": "lida", "rotulo": "Agente leu",
             "em": saida.get("lido_em") or ""},
            {"estado": "em_execucao", "rotulo": "Em execução",
             "em": saida.get("iniciado_em") or ""},
            {"estado": "concluida" if estado != "falhou" else "falhou",
             "rotulo": "Falhou" if estado == "falhou" else "Concluída",
             "em": (saida.get("falhou_em") or saida.get("concluido_em")
                    or "")},
        ]
        return saida

    def listar_solicitacoes(self, pedido_id, limite=10):
        return [self._solicitacao_publica(l) for l in self._todos(
            "SELECT * FROM solicitacoes_pedido WHERE pedido_id=? "
            "ORDER BY criado_em DESC LIMIT ?",
            (pedido_id, max(1, min(int(limite), 50))))]

    def solicitacao_aberta(self, pedido_id):
        linha = self._um(
            "SELECT * FROM solicitacoes_pedido WHERE pedido_id=? AND "
            "estado IN ('enviada','recebida','lida','em_execucao') "
            "ORDER BY criado_em DESC LIMIT 1", (pedido_id,))
        return self._solicitacao_publica(linha)

    # -- linha do tempo do pedido ---------------------------------------
    def registrar_evento(self, pedido_id, tipo, descricao="",
                         quem="", atualizar_sinal=True):
        """Grava um evento da linha do tempo e renova o último sinal.

        Tipo precisa estar na lista fechada. A descrição é curta e vai
        para a tela: defeito do QA resumido pode, segredo e instrução
        de skill licenciada nunca. Com atualizar_sinal, a mensagem do
        pedido passa a ser a descrição, para o card dizer o que está
        acontecendo agora (ex.: QA reprovou, refazendo o beat).
        """
        tipo = (tipo or "").strip().lower()
        if tipo not in ROTULOS_EVENTO:
            raise ValueError(
                "tipo de evento inválido: use um de "
                + ", ".join(TIPOS_EVENTO))
        if not self.obter(pedido_id):
            return None
        descricao = _cortar_texto(
            _limpar_descricao_evento(descricao), 500) \
            or ROTULOS_EVENTO[tipo]
        evento = {
            "id": uuid.uuid4().hex[:12], "pedido_id": pedido_id,
            "criado_em": agora(), "tipo": tipo,
            "descricao": descricao, "quem": (quem or "").strip()[:80],
        }
        with _lock, self._conn() as c:
            c.execute(
                "INSERT INTO eventos_pedido (id,pedido_id,criado_em,"
                "tipo,descricao,quem) VALUES (:id,:pedido_id,"
                ":criado_em,:tipo,:descricao,:quem)", evento)
            if atualizar_sinal:
                c.execute(
                    "UPDATE pedidos_agente SET atualizado_em=?, "
                    "mensagem=? WHERE id=?",
                    (evento["criado_em"], descricao, pedido_id))
            c.commit()
        return {**evento, "rotulo": ROTULOS_EVENTO[tipo]}

    def listar_eventos(self, pedido_id, limite=60):
        linhas = self._todos(
            "SELECT * FROM eventos_pedido WHERE pedido_id=? "
            "ORDER BY criado_em DESC, rowid DESC LIMIT ?",
            (pedido_id, max(1, min(int(limite), 200))))
        return [{**l,
                 "descricao": _limpar_descricao_evento(
                     l.get("descricao")),
                 "rotulo": ROTULOS_EVENTO.get(l["tipo"], l["tipo"])}
                for l in reversed(linhas)]

    def linha_do_tempo(self, pedido):
        """Eventos reais + marcos antigos já gravados, sem inventar.

        Pedido de antes desta tabela não tem evento de QA/render
        registrado: mostra criado, claim, respostas e o estado atual
        com os horários reais que já existem no banco.
        """
        eventos = self.listar_eventos(pedido["id"])
        tipos = {e["tipo"] for e in eventos}

        def marco(tipo, em, descricao):
            if em:
                eventos.append({
                    "id": f"marco-{tipo}-{em}", "pedido_id": pedido["id"],
                    "criado_em": em, "tipo": tipo,
                    "descricao": _limpar_descricao_evento(descricao),
                    "quem": "",
                    "rotulo": ROTULOS_EVENTO[tipo]})

        if "pedido_criado" not in tipos:
            marco("pedido_criado", pedido.get("criado_em"),
                  "Pedido criado e entrou na fila.")
        if "agente_assumiu" not in tipos:
            marco("agente_assumiu", pedido.get("claim_em"),
                  "O agente deste perfil pegou o pedido.")
        for sol in self.listar_solicitacoes(pedido["id"], limite=20):
            if sol.get("decisao"):
                marco("resposta_usuario", sol.get("criado_em"),
                      f"{sol.get('decisao_rotulo') or 'Resposta'}"
                      + (f" · {sol['etapa_rotulo']}"
                         if sol.get("etapa_rotulo") else "")
                      + (f": {_cortar_texto(sol['texto'], 200)}"
                         if sol.get("texto") else ""))
        ultimo_real = eventos[-1]["criado_em"] if eventos else ""
        atualizado = pedido.get("atualizado_em") or ""
        if atualizado and atualizado > ultimo_real:
            marco("atualizacao", atualizado,
                  (pedido.get("mensagem") or "").strip()
                  or ROTULOS.get(pedido.get("status"),
                                 pedido.get("status") or "Atualização"))
        eventos.sort(key=lambda e: e["criado_em"])
        # Marco repetido no mesmo instante e tipo (ex.: resposta que
        # também virou evento) aparece uma vez só.
        vistos, sem_marco_repetido = set(), []
        for e in eventos:
            chave = (e["tipo"], e["criado_em"][:19])
            if chave in vistos and e["id"].startswith("marco-"):
                continue
            vistos.add(chave)
            sem_marco_repetido.append(e)
        # Mesmo texto longo em sequência (ex.: "Atualização" e logo
        # depois "Renderizando" com a descrição idêntica, como no
        # A4) é um fato só na tela: fica o tipo mais específico,
        # com a hora mais recente do grupo. Descrição distinta, ou
        # repetida fora de sequência, é histórico real e fica.
        especificidade = {
            "atualizacao": 0, "pedido_criado": 1, "agente_assumiu": 1,
            "resposta_usuario": 2, "aguardando_resposta": 3,
            "roteiro": 4, "stills": 4, "renderizando": 4,
            "render_previa": 4, "aguardando_qa": 4,
            "final_renderizando": 4, "qa_reprovou": 5,
            "refazendo_beat": 5, "qa_aprovou": 5, "previa_subiu": 5,
            "final_subiu": 5, "erro": 5, "bloqueio": 5,
            "cancelado": 5,
        }

        def normalizada(e):
            return " ".join(
                (e.get("descricao") or "").strip().lower()
                .rstrip("…").split())

        def mesma_descricao(a, b):
            na, nb = normalizada(a), normalizada(b)
            if not na or not nb:
                return False
            if na == nb:
                return True
            curta, longa = sorted((na, nb), key=len)
            return len(curta) >= 60 and longa.startswith(curta)

        saida = []
        for e in sem_marco_repetido:
            if saida and mesma_descricao(saida[-1], e):
                anterior = saida[-1]
                vencedor = max(
                    (anterior, e),
                    key=lambda x: especificidade.get(x["tipo"], 3))
                fundido = dict(vencedor)
                fundido["criado_em"] = max(anterior["criado_em"],
                                            e["criado_em"])
                if len(normalizada(e)) > len(normalizada(anterior)):
                    fundido["descricao"] = e["descricao"]
                saida[-1] = fundido
            else:
                saida.append(e)
        return saida[-60:]

    def registrar_solicitacao(self, pedido_id, etapa, decisao, texto="",
                              quem="", criado_em=""):
        """Registra na hora a ação do usuário, antes de qualquer recado."""
        agora_txt = criado_em or agora()
        solicitacao = {
            "id": uuid.uuid4().hex[:12], "pedido_id": pedido_id,
            "criado_em": agora_txt, "atualizado_em": agora_txt,
            "etapa": (etapa or "")[:40], "decisao": (decisao or "")[:40],
            "texto": (texto or "").strip()[:2000],
            "quem": (quem or "")[:80], "estado": "enviada",
        }
        with _lock, self._conn() as c:
            c.execute(
                "INSERT INTO solicitacoes_pedido (id,pedido_id,criado_em,"
                "atualizado_em,etapa,decisao,texto,quem,estado) VALUES "
                "(:id,:pedido_id,:criado_em,:atualizado_em,:etapa,"
                ":decisao,:texto,:quem,:estado)", solicitacao)
            c.commit()
        return self._solicitacao_publica(self._um(
            "SELECT * FROM solicitacoes_pedido WHERE id=?",
            (solicitacao["id"],)))

    def atualizar_solicitacao(self, pedido_id, estado, motivo=""):
        """Back end registra recebimento, leitura, início, fim ou falha.

        Só anda para frente, nunca volta de concluída ou falhou.
        """
        estado = (estado or "").strip().lower()
        aliases = {"recebido": "recebida", "lido": "lida",
                   "iniciar": "em_execucao", "iniciada": "em_execucao",
                   "concluir": "concluida", "concluido": "concluida",
                   "falhar": "falhou", "erro": "falhou"}
        estado = aliases.get(estado, estado)
        if estado not in ESTADOS_SOLICITACAO:
            raise ValueError(
                "estado da solicitação: recebida, lida, em_execucao, "
                "concluida ou falhou")
        aberta = self._um(
            "SELECT * FROM solicitacoes_pedido WHERE pedido_id=? AND "
            "estado IN ('enviada','recebida','lida','em_execucao') "
            "ORDER BY criado_em DESC LIMIT 1", (pedido_id,))
        if not aberta:
            return None
        ordem = {e: i for i, e in enumerate(ESTADOS_SOLICITACAO)}
        if estado != "falhou" and \
                ordem[estado] < ordem.get(aberta["estado"], 0):
            return self._solicitacao_publica(aberta)
        agora_txt = agora()
        campos = {"estado": estado, "atualizado_em": agora_txt}
        carimbo = {"recebida": "recebido_em", "lida": "lido_em",
                   "em_execucao": "iniciado_em",
                   "concluida": "concluido_em",
                   "falhou": "falhou_em"}.get(estado)
        if carimbo and not aberta.get(carimbo):
            campos[carimbo] = agora_txt
        # Quem começa ou conclui, por definição já recebeu e leu.
        if estado in ("lida", "em_execucao", "concluida", "falhou"):
            if not aberta.get("recebido_em"):
                campos["recebido_em"] = agora_txt
        if estado in ("em_execucao", "concluida", "falhou"):
            if not aberta.get("lido_em"):
                campos["lido_em"] = agora_txt
        if estado in ("concluida", "falhou") and \
                not aberta.get("iniciado_em"):
            campos["iniciado_em"] = agora_txt
        if motivo:
            campos["motivo"] = str(motivo).strip()[:500]
        sets = ", ".join(f"{k}=?" for k in campos)
        with _lock, self._conn() as c:
            c.execute(f"UPDATE solicitacoes_pedido SET {sets} WHERE id=?",
                      (*campos.values(), aberta["id"]))
            c.commit()
        return self._solicitacao_publica(self._um(
            "SELECT * FROM solicitacoes_pedido WHERE id=?",
            (aberta["id"],)))

    def verificar_solicitacoes_sem_resposta(self):
        """Cobra o back end uma vez por hora por solicitação parada."""
        cobradas = []
        for linha in self._todos(
                "SELECT s.*, p.ideia FROM solicitacoes_pedido s JOIN "
                "pedidos_agente p ON p.id=s.pedido_id WHERE s.estado IN "
                "('enviada','recebida','lida')"):
            minutos = _minutos_desde(linha.get("criado_em") or "")
            if minutos is None or \
                    minutos < LIMITE_AGUARDANDO_RESPOSTA_MIN:
                continue
            desde = _minutos_desde(linha.get("cobrado_em") or "")
            if desde is not None and desde < COBRANCA_INTERVALO_MIN:
                continue
            with _lock, self._conn() as c:
                c.execute("UPDATE solicitacoes_pedido SET cobrado_em=? "
                          "WHERE id=?", (agora(), linha["id"]))
                c.commit()
            self.enviar_recado(
                "muse-rafael", "muse-matheus",
                f"Solicitação sem resposta há {minutos} min: "
                f"{linha['pedido_id']}",
                f"O usuário pediu {linha.get('decisao','')} no pedido "
                f"{linha['pedido_id']} ({linha.get('ideia','')}) há "
                f"{minutos} min e o painel mostra aguardando resposta. "
                "Registre recebimento e início pelo worker "
                "(solicitacao <id> recebida, lida, iniciar) e atualize "
                "o pedido no painel. Cobrança automática uma vez por "
                "hora, sem gasto novo.",
                tipo="status", referencia=linha["pedido_id"])
            cobradas.append(linha["id"])
        return cobradas

    def _backfill_solicitacoes(self):
        """Pedido antigo com resposta do dono ganha linha do tempo."""
        for pedido in self._todos(
                "SELECT * FROM pedidos_agente WHERE resposta_em!=''"):
            if self._um("SELECT id FROM solicitacoes_pedido WHERE "
                        "pedido_id=? LIMIT 1", (pedido["id"],)):
                continue
            etapa, _, decisao = (pedido.get("resposta_etapa")
                                 or "").partition(":")
            if not decisao:
                etapa, decisao = "autorizacao", etapa
            sol = self.registrar_solicitacao(
                pedido["id"], etapa, decisao,
                pedido.get("resposta_texto") or "",
                pedido.get("resposta_por") or "",
                criado_em=pedido.get("resposta_em") or "")
            status = pedido.get("status")
            if status in STATUS_ATIVOS:
                self.atualizar_solicitacao(pedido["id"], "em_execucao")
            elif status in STATUS_AGUARDANDO or status == "pronto":
                self.atualizar_solicitacao(pedido["id"], "concluida")
            elif status == "erro":
                self.atualizar_solicitacao(
                    pedido["id"], "falhou",
                    pedido.get("mensagem") or "Falhou ao gerar.")

    # -- usuários do painel: cada um vê só o que é dele ------------------
    def criar_usuario(self, nome, login, senha, admin=False) -> dict:
        nome = (nome or "").strip()
        login = (login or "").strip().lower()
        if len(nome) < 2 or len(nome) > 120:
            raise ValueError("Nome do usuário obrigatório, até 120 caracteres.")
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{1,39}", login):
            raise ValueError("Login: letras minúsculas, números, ponto, "
                             "hífen ou underline, de 2 a 40 caracteres.")
        if login == os.environ.get("PAINEL_USUARIO", "admin"):
            raise ValueError("Esse login já é o do admin.")
        if len(senha or "") < 6:
            raise ValueError("Senha inicial com pelo menos 6 caracteres.")
        if self.obter_usuario(login):
            raise ValueError("Já existe usuário com esse login.")
        agora_txt = agora()
        with _lock, self._conn() as c:
            c.execute(
                "INSERT INTO usuarios_painel (login,nome,senha_hash,admin,"
                "ativo,criado_em,atualizado_em) VALUES (?,?,?,?,1,?,?)",
                (login, nome, gerar_hash(senha), 1 if admin else 0,
                 agora_txt, agora_txt))
            c.commit()
        return self.obter_usuario(login)

    def obter_usuario(self, login):
        linha = self._um("SELECT login,nome,admin,ativo,criado_em "
                         "FROM usuarios_painel WHERE login=?",
                         ((login or "").strip().lower(),))
        if linha:
            linha["admin"] = bool(linha["admin"])
            linha["ativo"] = bool(linha["ativo"])
        return linha

    def listar_usuarios(self) -> list:
        usuarios = []
        for l in self._todos(
                "SELECT login FROM usuarios_painel ORDER BY nome"):
            u = self.obter_usuario(l["login"])
            u["perfis"] = self._um(
                "SELECT COUNT(*) AS n FROM perfis_agente "
                "WHERE usuario_id=?", (u["login"],))["n"]
            u["pedidos"] = self._um(
                "SELECT COUNT(*) AS n FROM pedidos_agente "
                "WHERE usuario_id=?", (u["login"],))["n"]
            usuarios.append(u)
        return usuarios

    def contagens_dono(self, login) -> dict:
        return {
            "perfis": self._um(
                "SELECT COUNT(*) AS n FROM perfis_agente "
                "WHERE usuario_id=?", (login,))["n"],
            "pedidos": self._um(
                "SELECT COUNT(*) AS n FROM pedidos_agente "
                "WHERE usuario_id=?", (login,))["n"]}

    def registrar_admin(self, quem, acao, alvo="", detalhe=""):
        """Log de administração: quem fez, o quê, quando. Nunca segredo."""
        with _lock, self._conn() as c:
            c.execute(
                "INSERT INTO log_admin (id,criado_em,quem,acao,alvo,detalhe) "
                "VALUES (?,?,?,?,?,?)",
                (uuid.uuid4().hex[:12], agora(), (quem or "")[:80],
                 (acao or "")[:80], (alvo or "")[:120],
                 (detalhe or "")[:500]))
            c.commit()

    def listar_log_admin(self, limite=50) -> list:
        return self._todos(
            "SELECT * FROM log_admin ORDER BY criado_em DESC LIMIT ?",
            (max(1, min(int(limite), 200)),))

    def _login_principal(self):
        return os.environ.get("PAINEL_USUARIO", "rafael").strip().lower()

    def usuario_ativo(self, login) -> bool:
        """Admin principal sempre ativo; usuário da tabela, só se ativo."""
        login = (login or "").strip().lower() or "admin"
        if login in ("admin", self._login_principal()):
            return True
        u = self.obter_usuario(login)
        return bool(u and u["ativo"])

    def _exigir_usuario_gerenciavel(self, login, quem):
        login = (login or "").strip().lower()
        quem = (quem or "").strip().lower()
        if login in ("admin", self._login_principal()):
            raise ValueError("O admin principal não é gerenciado por aqui.")
        alvo = self.obter_usuario(login)
        if not alvo:
            raise ValueError("Usuário não encontrado.")
        if login == quem:
            raise ValueError("Você não pode remover nem desativar a si mesmo.")
        return alvo

    def _total_admins_ativos(self):
        # Admin principal do ambiente + admins ativos da tabela.
        return 1 + self._um(
            "SELECT COUNT(*) AS n FROM usuarios_painel "
            "WHERE admin=1 AND ativo=1")["n"]

    def editar_usuario(self, login, nome=None, admin=None, quem=""):
        alvo = self._exigir_usuario_gerenciavel(login, quem) \
            if (login or "").strip().lower() != (quem or "").strip().lower() \
            else self.obter_usuario(login)
        if not alvo:
            raise ValueError("Usuário não encontrado.")
        campos = {}
        if nome is not None:
            nome = (nome or "").strip()
            if len(nome) < 2 or len(nome) > 120:
                raise ValueError("Nome obrigatório, até 120 caracteres.")
            campos["nome"] = nome
        if admin is not None:
            if alvo["admin"] and not admin and \
                    self._total_admins_ativos() <= 1:
                raise ValueError("Não dá para tirar o último admin.")
            campos["admin"] = 1 if admin else 0
        if not campos:
            return self.obter_usuario(login)
        campos["atualizado_em"] = agora()
        sets = ", ".join(f"{k}=?" for k in campos)
        with _lock, self._conn() as c:
            c.execute(f"UPDATE usuarios_painel SET {sets} WHERE login=?",
                      (*campos.values(), alvo["login"]))
            c.commit()
        self.registrar_admin(quem, "editar_usuario", alvo["login"],
                             ", ".join(sorted(campos)))
        return self.obter_usuario(alvo["login"])

    def definir_ativo_usuario(self, login, ativo, quem=""):
        alvo = self._exigir_usuario_gerenciavel(login, quem)
        if not ativo and alvo["admin"] and \
                self._total_admins_ativos() <= 1:
            raise ValueError("Não dá para desativar o último admin.")
        with _lock, self._conn() as c:
            c.execute("UPDATE usuarios_painel SET ativo=?, atualizado_em=? "
                      "WHERE login=?",
                      (1 if ativo else 0, agora(), alvo["login"]))
            c.commit()
        self.registrar_admin(
            quem, "ativar_usuario" if ativo else "desativar_usuario",
            alvo["login"],
            "pedidos param de ir para a fila, sem apagar nada"
            if not ativo else "volta a entrar e a fila volta a pegar")
        return self.obter_usuario(alvo["login"])

    def redefinir_senha_usuario(self, login, senha, quem=""):
        alvo = self._exigir_usuario_gerenciavel(login, quem) \
            if (login or "").strip().lower() != (quem or "").strip().lower() \
            else self.obter_usuario(login)
        if not alvo:
            raise ValueError("Usuário não encontrado.")
        if len(senha or "") < 6:
            raise ValueError("Senha com pelo menos 6 caracteres.")
        with _lock, self._conn() as c:
            c.execute("UPDATE usuarios_painel SET senha_hash=?, "
                      "atualizado_em=? WHERE login=?",
                      (gerar_hash(senha), agora(), alvo["login"]))
            c.commit()
        # Log sem a senha, nunca.
        self.registrar_admin(quem, "redefinir_senha", alvo["login"],
                             "senha redefinida na tela de administração")
        return self.obter_usuario(alvo["login"])

    def remover_usuario(self, login, quem="", confirmacao="",
                        destino="transferir"):
        """Remove com confirmação digitada e destino claro dos dados.

        destino transferir: perfis e pedidos passam para quem removeu.
        destino apagar: perfis, pedidos e arquivos dele são apagados.
        """
        alvo = self._exigir_usuario_gerenciavel(login, quem)
        if (confirmacao or "").strip().lower() != alvo["login"]:
            raise ValueError(
                "Para remover, digite o login do usuário como confirmação.")
        if destino not in ("transferir", "apagar"):
            raise ValueError("Destino: transferir ou apagar.")
        if alvo["admin"] and self._total_admins_ativos() <= 1:
            raise ValueError("Não dá para remover o último admin.")
        pedidos = self._todos(
            "SELECT id FROM pedidos_agente WHERE usuario_id=?",
            (alvo["login"],))
        with _lock, self._conn() as c:
            if destino == "transferir":
                c.execute("UPDATE perfis_agente SET usuario_id=? "
                          "WHERE usuario_id=?", (quem, alvo["login"]))
                c.execute("UPDATE pedidos_agente SET usuario_id=? "
                          "WHERE usuario_id=?", (quem, alvo["login"]))
            else:
                c.execute("DELETE FROM perfis_agente WHERE usuario_id=?",
                          (alvo["login"],))
                c.execute("DELETE FROM pedidos_agente WHERE usuario_id=?",
                          (alvo["login"],))
            c.execute("DELETE FROM usuarios_painel WHERE login=?",
                      (alvo["login"],))
            c.commit()
        if destino == "apagar":
            for ped in pedidos:
                shutil.rmtree(os.path.join(self.pasta, ped["id"]),
                              ignore_errors=True)
        self.registrar_admin(
            quem, "remover_usuario", alvo["login"],
            f"destino={destino}, pedidos={len(pedidos)}")
        return {"login": alvo["login"], "destino": destino,
                "pedidos": len(pedidos)}

    # -- recuperação do admin principal: token único, curto, hasheado ---
    def hash_senha_principal(self) -> str:
        linha = self._um("SELECT senha_hash FROM senha_admin_principal "
                         "WHERE id=1")
        return linha["senha_hash"] if linha else ""

    def versao_sessao_principal(self) -> int:
        linha = self._um("SELECT versao_sessao FROM "
                         "senha_admin_principal WHERE id=1")
        return int(linha["versao_sessao"]) if linha else 0

    def gerar_recuperacao_principal(self, quem_pediu="",
                                    minutos=30) -> dict:
        """Token de uso único para o dono definir senha nova no painel.

        Só o hash fica no banco; gerar um novo invalida o anterior não
        usado. Quem chama é o canal autenticado do worker, nunca a tela
        pública, e o token nunca vai para log.
        """
        minutos = max(5, min(int(minutos), 60))
        login = self._login_principal()
        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        expira = datetime.now(timezone.utc) + timedelta(minutes=minutos)
        with _lock, self._conn() as c:
            c.execute("UPDATE recuperacao_senha SET usado_em=? "
                      "WHERE login=? AND usado_em=''",
                      (agora(), login))
            c.execute(
                "INSERT INTO recuperacao_senha (token_hash,login,"
                "criado_em,expira_em,quem_pediu) VALUES (?,?,?,?,?)",
                (token_hash, login, agora(),
                 expira.isoformat(timespec="seconds"),
                 (quem_pediu or "")[:80]))
            c.commit()
        self.registrar_admin(quem_pediu or "worker",
                             "gerar_recuperacao_senha", login,
                             f"link de uso único, expira em {minutos} min")
        return {"token": token, "login": login, "expira_min": minutos,
                "caminho": f"/recuperar-senha?token={token}"}

    def redefinir_senha_principal(self, token, senha) -> dict:
        token_hash = hashlib.sha256(
            (token or "").encode()).hexdigest()
        linha = self._um("SELECT * FROM recuperacao_senha "
                         "WHERE token_hash=?", (token_hash,))
        generico = ("Link inválido, expirado ou já usado. "
                    "Peça um link novo.")
        if not linha or linha["usado_em"]:
            raise ValueError(generico)
        try:
            expira = datetime.fromisoformat(linha["expira_em"])
        except ValueError:
            raise ValueError(generico)
        if datetime.now(timezone.utc) > expira:
            raise ValueError(generico)
        validar_senha_forte(senha, linha["login"])
        with _lock, self._conn() as c:
            # Uso único de verdade: só um POST consome o token.
            cur = c.execute(
                "UPDATE recuperacao_senha SET usado_em=? "
                "WHERE token_hash=? AND usado_em=''",
                (agora(), token_hash))
            if cur.rowcount != 1:
                c.rollback()
                raise ValueError(generico)
            c.execute(
                "INSERT INTO senha_admin_principal (id,senha_hash,"
                "versao_sessao,atualizado_em) VALUES (1,?,1,?) "
                "ON CONFLICT(id) DO UPDATE SET "
                "senha_hash=excluded.senha_hash, "
                "versao_sessao=versao_sessao+1, "
                "atualizado_em=excluded.atualizado_em",
                (gerar_hash(senha), agora()))
            c.commit()
        self.registrar_admin(linha["login"], "redefinir_senha_principal",
                             linha["login"],
                             "senha trocada pelo link de uso único; "
                             "sessões antigas invalidadas")
        return {"login": linha["login"], "ok": True}

    def conferir_usuario(self, login, senha):
        linha = self._um("SELECT * FROM usuarios_painel WHERE login=? "
                         "AND ativo=1", ((login or "").strip().lower(),))
        if not linha or not conferir_hash(senha or "", linha["senha_hash"]):
            return None
        return self.obter_usuario(linha["login"])

    # -- perfis: um usuário, um estilo próprio, um agente dedicado -------
    def listar_perfis(self, usuario_id=None, admin=False) -> list:
        perfis = []
        for linha in self._todos(
                "SELECT * FROM perfis_agente ORDER BY padrao DESC, nome"):
            if usuario_id and not admin and \
                    (linha.get("usuario_id") or "admin") != usuario_id:
                continue
            try:
                linha["modelo"] = json.loads(linha.get("modelo") or "{}")
            except (TypeError, ValueError):
                linha["modelo"] = {}
            linha["estilo_nome"] = obter_estilo(linha.get("estilo"))["nome"]
            linha["estilo_ativo"] = estilo_ativo(linha.get("estilo"))
            linha["padrao"] = bool(linha.get("padrao"))
            linha["usuario_id"] = linha.get("usuario_id") or "admin"
            linha["agente_nome"] = linha.get("agente_nome") or \
                f"Agente {linha['nome']}"
            # Instrução antiga gravada mandava repetir o modelo do
            # perfil; vale sempre a neutra (skill + prompt mandam).
            linha["agente_instrucoes"] = _instrucoes_agente(
                linha["nome"], linha["estilo_nome"])
            perfis.append(linha)
        return perfis

    def obter_perfil(self, perfil_id: str, usuario_id=None, admin=False):
        return next((p for p in self.listar_perfis(usuario_id, admin)
                     if p["id"] == (perfil_id or "").strip()), None)

    def criar_perfil(self, nome: str, estilo: str = "",
                     modelo=None, usuario_id: str = "admin",
                     agente_nome: str = "",
                     agente_instrucoes: str = "") -> dict:
        nome = (nome or "").strip()
        if len(nome) < 2 or len(nome) > 120:
            raise ValueError("Nome do perfil obrigatório, até 120 caracteres.")
        if not self.usuario_ativo(usuario_id):
            raise ValueError("Usuário desativado: reative para criar perfil.")
        estilo_id = exigir_estilo_ativo(estilo)
        if isinstance(modelo, str):
            try:
                modelo = json.loads(modelo) if modelo.strip() else {}
            except ValueError:
                raise ValueError("Modelo do perfil precisa ser JSON válido.")
        modelo = dict(modelo or {})
        if estilo_id in ("roblox-e-se", "animacao-pixel-art", "sociedade-simulada", "cidade-absurda", "palito-a4-acolhedor", "palito-b6-meme", "conto-da-regra", "palito-a1-preto-e-branco", "palito-a2-pop-moderno", "palito-b3-tv-retro", "palito-b5-explicador", "sen-yapardin-25d"):
            base = _extras_estilo(estilo_id, modelo)
            for chave in ("legenda", "capa", "descricao", "regras"):
                base[chave] = str(modelo.get(chave) or "")[:2000]
            modelo = base
        else:
            modelo = {str(k)[:60]: str(v)[:2000]
                      for k, v in modelo.items() if v not in ("", None)}
            modelo.update(vozes_mod.normalizar_escolha(modelo))
        perfil_id = re.sub(r"[^a-z0-9]+", "-", nome.lower()).strip("-")[:60] \
            or uuid.uuid4().hex[:12]
        if self.obter_perfil(perfil_id):
            perfil_id = f"{perfil_id}-{uuid.uuid4().hex[:6]}"
        agente_nome = (agente_nome or "").strip()[:120] or f"Agente {nome}"
        agente_instrucoes = _instrucoes_agente(
            nome, obter_estilo(estilo_id)["nome"])
        agora_txt = agora()
        with _lock, self._conn() as c:
            c.execute(
                "INSERT INTO perfis_agente (id,nome,estilo,modelo,padrao,"
                "criado_em,atualizado_em,usuario_id,agente_nome,"
                "agente_instrucoes) VALUES (?,?,?,?,0,?,?,?,?,?)",
                (perfil_id, nome, estilo_id,
                 json.dumps(modelo, ensure_ascii=False),
                 agora_txt, agora_txt, usuario_id or "admin", agente_nome,
                 agente_instrucoes))
            c.commit()
        return self.obter_perfil(perfil_id)

    def listar_fontes_repetir(self, usuario_id=None, admin=False,
                              estilo=None) -> list:
        """Biblioteca cumulativa: vídeos prontos que podem ser fonte.

        Usuário comum só vê os próprios; admin vê todos. Só vídeo
        finalizado (pronto) entra, agrupável pela skill/estilo.
        """
        fontes = []
        for linha in self._todos(
                "SELECT id,criado_em,estilo,ideia,usuario_id,perfil_id "
                "FROM pedidos_agente WHERE status='pronto' "
                "ORDER BY criado_em DESC"):
            if estilo and linha.get("estilo") != estilo:
                continue
            if usuario_id and not admin and \
                    (linha.get("usuario_id") or "admin") != usuario_id:
                continue
            linha["estilo_nome"] = obter_estilo(
                linha.get("estilo"))["nome"]
            fontes.append(linha)
        return fontes

    def _resolver_repetir(self, extras, estilo_id, usuario_id, admin):
        """Valida a escolha de repetir e extrai só os itens marcados."""
        extras = dict(extras or {})
        fonte_tipo = str(extras.pop("repetir_fonte", "") or
                         "nenhum").strip().lower()
        fonte_id = str(extras.pop("repetir_fonte_id", "") or "").strip()
        bruto = extras.pop("repetir_itens", "")
        if isinstance(bruto, (list, tuple)):
            itens = [str(i).strip() for i in bruto if str(i).strip()]
        else:
            itens = [i.strip() for i in str(bruto or "").split(",")
                     if i.strip()]
        for item in list(ITENS_REPETIR):
            if str(extras.pop(f"repetir_{item}", "") or "").strip() \
                    in ("1", "sim", "on", "true") and item not in itens:
                itens.append(item)
        itens = [i for i in itens if i in ITENS_REPETIR]
        if fonte_tipo in ("", "nenhum", "nenhuma") or not itens:
            return extras, {"fonte_tipo": "nenhum", "fonte_id": "",
                            "fonte_ideia": "", "itens": [],
                            "elementos": {}}
        if fonte_tipo not in ("ultimo", "especifico"):
            raise ValueError("Repetir: fonte precisa ser nenhum, "
                             "último vídeo desta skill ou um vídeo "
                             "específico já feito.")
        fontes = self.listar_fontes_repetir(usuario_id, admin, estilo_id)
        if fonte_tipo == "ultimo":
            fonte = fontes[0] if fontes else None
        else:
            fonte = next((f for f in fontes if f["id"] == fonte_id),
                         None)
        if not fonte:
            raise ValueError("Repetir: nenhum vídeo pronto desta skill "
                             "disponível como fonte para você.")
        pedido_fonte = self.obter(fonte["id"]) or {}
        try:
            extras_fonte = json.loads(
                pedido_fonte.get("extras") or "{}")
        except (TypeError, ValueError):
            extras_fonte = {}
        try:
            modelo_fonte = (json.loads(
                pedido_fonte.get("perfil_modelo") or "{}")
                .get("modelo") or {})
        except (TypeError, ValueError):
            modelo_fonte = {}
        elementos = {}
        for item in itens:
            valores = {}
            for campo in ITENS_REPETIR[item][1]:
                valor = extras_fonte.get(campo)
                if valor in ("", None):
                    valor = modelo_fonte.get(campo)
                if valor not in ("", None):
                    valores[campo] = valor
                    extras.setdefault(campo, valor)
            if item == "estrutura" and pedido_fonte.get("roteiro"):
                valores["roteiro_fonte"] = \
                    pedido_fonte["roteiro"][:5000]
            if item == "capa" and "titulo_entrega" not in valores \
                    and pedido_fonte.get("ideia"):
                valores["titulo_fonte"] = pedido_fonte["ideia"][:200]
            elementos[item] = valores
        return extras, {"fonte_tipo": fonte_tipo,
                        "fonte_id": fonte["id"],
                        "fonte_ideia": fonte.get("ideia", ""),
                        "itens": itens, "elementos": elementos}

    def criar(self, ideia: str, roteiro: str = "", estilo: str = "",
              extras=None, perfil_id: str = "",
              usuario_id: str = "admin", admin: bool = False) -> dict:
        ideia = (ideia or "").strip()
        roteiro = (roteiro or "").strip()
        if len(ideia) < 3:
            raise ValueError("A ideia é obrigatória.")
        if len(ideia) > MAX_IDEIA:
            raise ValueError(f"Ideia longa demais (máximo {MAX_IDEIA} caracteres).")
        if len(roteiro) > MAX_ROTEIRO:
            raise ValueError(f"Roteiro longo demais (máximo {MAX_ROTEIRO} caracteres).")
        if not self.usuario_ativo(usuario_id):
            raise ValueError("Usuário desativado: pedidos dele estão pausados.")
        perfil = self.obter_perfil(perfil_id, usuario_id, admin) \
            if (perfil_id or "").strip() else None
        if (perfil_id or "").strip() and not perfil:
            raise ValueError("Perfil não encontrado.")
        estilo_id = exigir_estilo_ativo(
            estilo or (perfil or {}).get("estilo", ""))
        # Padrão nada repete: modelo do perfil NÃO entra. Só vale o
        # que o usuário preencheu neste pedido e o que ele marcou
        # para repetir de um vídeo já feito pela skill.
        extras_explicitos = {}
        if isinstance(extras, dict):
            extras_explicitos = {k: v for k, v in extras.items()
                                 if v not in ("", None)}
        elif isinstance(extras, str) and extras.strip():
            try:
                extras_explicitos = json.loads(extras)
            except ValueError:
                raise ValueError("Campos extras precisam ser JSON válido.")
        # Voz do perfil é a padrão da conta; o pedido pode trocar.
        # É a única herança do perfil: direção continua sem modelo.
        if perfil and not extras_explicitos.get("voz_provedor"):
            modelo_perfil = perfil.get("modelo") or {}
            if isinstance(modelo_perfil, str):
                try:
                    modelo_perfil = json.loads(modelo_perfil)
                except ValueError:
                    modelo_perfil = {}
            for campo in ("voz_provedor", "voz_id", "voz_nome",
                          "voz_modelo", "voz_fallback_piper"):
                if modelo_perfil.get(campo):
                    extras_explicitos[campo] = modelo_perfil[campo]
        extras_explicitos, repetir = self._resolver_repetir(
            extras_explicitos, estilo_id, usuario_id, admin)
        extras_dict = _extras_estilo(estilo_id, extras_explicitos)
        if not extras_dict.get("voz_elenco"):
            analise = vozes_mod.analisar_roteiro(
                roteiro, ideia, extras_dict.get("duracao_alvo_s"))
            extras_dict["voz_elenco"] = vozes_mod.normalizar_elenco(
                analise["papeis"], padrao=extras_dict)
        extras_dict["repetir"] = repetir
        agora_txt = agora()
        pedido = {
            "id": uuid.uuid4().hex[:12], "criado_em": agora_txt,
            "atualizado_em": agora_txt,
            "estilo": estilo_id, "ideia": ideia,
            "roteiro": roteiro, "status": "na_fila",
            "mensagem": "Na fila. O agente pega em poucos minutos e leva "
                        "mais alguns para gerar e conferir.",
            "arquivo": "", "folha": "", "custo_ia": None,
            "custo_gpu": None, "custo_bolso": None, "claim_em": "",
            "extras": json.dumps(extras_dict, ensure_ascii=False),
            "previa": "", "capa": "",
            "perfil_id": (perfil or {}).get("id", ""),
            "perfil_modelo": json.dumps(
                {"nome": (perfil or {}).get("nome", ""),
                 "estilo": estilo_id,
                 "usuario_id": (perfil or {}).get("usuario_id",
                                                  usuario_id or "admin"),
                 "agente_nome": (perfil or {}).get("agente_nome", ""),
                 "agente_instrucoes": _instrucoes_agente(
                     (perfil or {}).get("nome", ""),
                     obter_estilo(estilo_id)["nome"]),
                 "modelo": {}},
                ensure_ascii=False),
            "usuario_id": (perfil or {}).get("usuario_id",
                                             usuario_id or "admin"),
            "agente_nome": (perfil or {}).get("agente_nome", ""),
            "agente_instrucoes": _instrucoes_agente(
                (perfil or {}).get("nome", ""),
                obter_estilo(estilo_id)["nome"]),
            "prioridade": PRIORIDADE_NORMAL, "fila_desde": agora_txt,
            "prioridade_motivo": "",
        }
        with _lock, self._conn() as c:
            c.execute(
                "INSERT INTO pedidos_agente (id,criado_em,atualizado_em,"
                "estilo,ideia,roteiro,status,mensagem,arquivo,folha,"
                "custo_ia,custo_gpu,custo_bolso,claim_em,extras,previa,"
                "capa,perfil_id,perfil_modelo,usuario_id,agente_nome,"
                "agente_instrucoes,prioridade,fila_desde,"
                "prioridade_motivo) VALUES "
                "(:id,:criado_em,:atualizado_em,:estilo,:ideia,:roteiro,"
                ":status,:mensagem,:arquivo,:folha,:custo_ia,:custo_gpu,"
                ":custo_bolso,:claim_em,:extras,:previa,:capa,:perfil_id,"
                ":perfil_modelo,:usuario_id,:agente_nome,"
                ":agente_instrucoes,:prioridade,:fila_desde,"
                ":prioridade_motivo)", pedido)
            c.commit()
        self.registrar_evento(
            pedido["id"], "pedido_criado",
            "Pedido criado e entrou na fila.",
            quem=pedido["usuario_id"], atualizar_sinal=False)
        return self.publico(self.obter(pedido["id"]))

    def publico(self, pedido: dict) -> dict:
        if not pedido:
            return None
        saida = {k: pedido.get(k) for k in (
            "id", "criado_em", "atualizado_em", "estilo", "ideia",
            "roteiro", "status", "mensagem", "custo_ia", "custo_gpu",
            "custo_bolso", "autorizacao_pergunta",
            "autorizacao_resposta", "autorizacao_respondido_em",
            "autorizacao_respondido_por", "espera_texto",
            "resposta_etapa", "resposta_texto", "resposta_em",
            "resposta_por", "prioridade", "fila_desde",
            "prioridade_motivo")}
        # Decisão do dono agrupada: front, API e claim leem o mesmo campo.
        # Registra a decisão; não destrava conferência técnica de skill.
        saida["autorizacao_dono"] = {
            "pergunta": pedido.get("autorizacao_pergunta") or "",
            "resposta": pedido.get("autorizacao_resposta") or "",
            "respondido_em": pedido.get("autorizacao_respondido_em") or "",
            "respondido_por": pedido.get("autorizacao_respondido_por") or "",
            "aguardando": pedido.get("status") == "aguardando_autorizacao",
        }
        saida["estilo_nome"] = obter_estilo(pedido.get("estilo"))["nome"]
        saida["status_rotulo"] = ROTULOS.get(pedido["status"], pedido["status"])
        saida.update(etapa_exibicao(pedido))
        saida["arquivo_url"] = (f"/pedido-arquivo/{pedido['id']}/video"
                                if pedido.get("arquivo") else None)
        saida["folha_url"] = (f"/pedido-arquivo/{pedido['id']}/folha"
                              if pedido.get("folha") else None)
        try:
            saida["extras"] = json.loads(pedido.get("extras") or "{}")
        except (TypeError, ValueError):
            saida["extras"] = {}
        # Escolha do dono ao pedir, legível no painel e no claim do agente.
        # Pedido antigo sem o campo continua sem GPU paga.
        try:
            saida["usar_gpu"] = _usar_gpu(saida["extras"])
        except ValueError:
            saida["usar_gpu"] = False
        saida["usar_gpu_rotulo"] = ("Com GPU" if saida["usar_gpu"]
                                    else "Sem GPU")
        saida["instrucao_render"] = (
            "Render pesado/final com GPU de verdade, com teste curto "
            "medido antes e custo separado por vídeo. Não usar CPU "
            "disfarçada de GPU; se a GPU não estiver disponível, avisar "
            "no status em vez de fingir."
            if saida["usar_gpu"] else
            "Render sem GPU paga, no caminho local/custo zero. Não "
            "acionar GPU nem serviço pago para este pedido.")
        # Voz congelada neste pedido: provedor, voz por papel e custo
        # estimado somando todas as falas, antes de gerar.
        elenco = (saida["extras"] or {}).get("voz_elenco") or []
        if not elenco:
            elenco = vozes_mod.normalizar_elenco(
                [{"papel": "Narrador",
                  "caracteres": vozes_mod.caracteres_estimados(
                      pedido.get("roteiro") or "",
                      (saida["extras"] or {}).get("duracao_alvo_s"))}],
                padrao=saida["extras"] or {})
        estimativa_voz = vozes_mod.estimativa_elenco(elenco)
        usa_eleven = any(i.get("voz_provedor") == "elevenlabs"
                         for i in elenco)
        saida["voz"] = {
            "elenco": elenco,
            "estimativa": estimativa_voz,
            "elevenlabs_configurado": vozes_mod.chave_configurada(),
            "uso_real": self.uso_voz(pedido["id"]),
        }
        linhas = []
        for item in elenco:
            if item.get("voz_provedor") == "elevenlabs":
                linhas.append(
                    f"{item['papel']}: ElevenLabs voz "
                    f"{item.get('voz_nome') or item.get('voz_id')} "
                    f"({item.get('voz_id')}), modelo "
                    f"{item.get('voz_modelo')}")
            else:
                linhas.append(f"{item['papel']}: Piper local gratuito")
        saida["instrucao_voz"] = (
            "Vozes deste pedido, congeladas: " + "; ".join(linhas) + ". "
            + (f"Custo estimado da narração: US$ "
               f"{estimativa_voz['custo_usd']:.4f} "
               f"({estimativa_voz['caracteres']} caracteres somando "
               "todas as falas). Gere cada fala pelo endpoint do "
               "worker POST /api/worker/pedidos/<id>/voz com papel e "
               "texto; o servidor chama a ElevenLabs com a chave do "
               "env e registra o custo real. Não inclua esse custo de "
               "novo em custo_ia: o servidor soma. "
               if usa_eleven else
               "Narração Piper local, custo zero. ")
            + "Se a ElevenLabs não estiver configurada ou falhar, "
              "não troque a voz em silêncio: "
            + ("o usuário autorizou fallback para Piper neste pedido; "
               "se usar, declare no status e no custo."
               if any(i.get("voz_fallback_piper") == "sim"
                      for i in elenco)
               else "pare, avise no painel pelo status e espere a "
                    "decisão do dono."))
        saida["previa_url"] = (f"/pedido-arquivo/{pedido['id']}/previa"
                               if pedido.get("previa") else None)
        saida["capa_url"] = (f"/pedido-arquivo/{pedido['id']}/capa"
                             if pedido.get("capa") else None)
        saida["perfil_id"] = pedido.get("perfil_id") or ""
        try:
            perfil = json.loads(pedido.get("perfil_modelo") or "{}")
        except (TypeError, ValueError):
            perfil = {}
        # Claim nunca carrega modelo de perfil: só identidade. O que
        # repete está nomeado em extras.repetir, item a item.
        perfil["modelo"] = {}
        perfil["agente_instrucoes"] = _instrucoes_agente(
            perfil.get("nome", ""), saida["estilo_nome"])
        saida["perfil"] = perfil
        saida["perfil_nome"] = perfil.get("nome", "")
        repetir = (saida["extras"] or {}).get("repetir") or {}
        itens = repetir.get("itens") or []
        saida["instrucao_geracao"] = (
            "Quem manda é a skill do estilo com o prompt deste pedido. "
            + (f"Repetir só estes itens marcados pelo usuário, vindos "
               f"do vídeo {repetir.get('fonte_id','')} "
               f"({repetir.get('fonte_ideia','')}): "
               + ", ".join(ITENS_REPETIR[i][0] for i in itens
                           if i in ITENS_REPETIR)
               + ". Todo o resto a skill decide de novo a partir do "
                 "prompt."
               if itens else
               "Nada repete de vídeo anterior nem de modelo de "
               "perfil: elenco, cores, voz, ritmo, legenda, capa, "
               "cenário e estrutura a skill decide a partir do "
               "prompt."))
        saida["usuario_id"] = pedido.get("usuario_id") or \
            perfil.get("usuario_id") or "admin"
        saida["agente_nome"] = pedido.get("agente_nome") or \
            perfil.get("agente_nome", "")
        saida["agente_instrucoes"] = perfil["agente_instrucoes"]
        parado = _minutos_desde(pedido.get("atualizado_em") or "")
        saida["tempo_parado_min"] = parado
        saida["precisa_atencao"] = bool(
            (pedido.get("status") in STATUS_ATIVOS
             or saida["aguardando_agente"])
            and parado is not None and parado >= LIMITE_SEM_SINAL_MIN)
        saida["atencao_motivo"] = (
            f"Sem atualização há {parado} min nesta etapa. "
            "O back end pode ter parado de olhar a fila."
            if saida["precisa_atencao"] else "")
        prioridade = pedido.get("prioridade") or 0
        saida["prioridade"] = prioridade
        saida["prioridade_alta"] = prioridade > PRIORIDADE_NORMAL
        saida["prioridade_rotulo"] = (
            "Ajuste com prioridade" if pedido.get("prioridade_motivo")
            == "ajuste" and saida["prioridade_alta"]
            else "Prioridade alta" if saida["prioridade_alta"] else "")
        saida["posicao_fila"] = self._posicao_fila(pedido)
        saida["posicao_rotulo"] = (
            f"{saida['posicao_fila']}º na fila"
            if saida["posicao_fila"] else "")
        saida["agente_chave"] = agente_chave({**pedido, **saida})
        saida["posicao_agente"] = self._posicao_fila(
            pedido, so_agente=True)
        saida["posicao_agente_rotulo"] = (
            f"{saida['posicao_agente']}º na fila deste agente"
            if saida["posicao_agente"] else "")
        saida["gerando_agora"] = pedido.get("status") in STATUS_ATIVOS
        saida["mensagem"] = _limpar_descricao_evento(
            saida.get("mensagem"))
        saida["linha_do_tempo"] = self.linha_do_tempo(pedido)
        saida["ultimo_evento"] = (saida["linha_do_tempo"][-1]
                                  if saida["linha_do_tempo"] else None)
        saida["ultimo_sinal_em"] = max(
            pedido.get("atualizado_em") or "",
            (saida["ultimo_evento"] or {}).get("criado_em") or "")
        saida["solicitacoes"] = self.listar_solicitacoes(pedido["id"])
        saida["solicitacao_atual"] = (saida["solicitacoes"][0]
                                      if saida["solicitacoes"] else None)
        sol = saida["solicitacao_atual"]
        if sol and pedido.get("status") == "na_fila" and sol.get("etapa"):
            # Resposta antiga gravou só a decisão; a solicitação sabe a
            # etapa certa (roteiro, prévia ou autorização).
            saida.update(etapa_exibicao({
                **pedido,
                "resposta_etapa": f"{sol['etapa']}:{sol['decisao']}"}))
            saida["precisa_atencao"] = bool(
                saida["aguardando_agente"] and parado is not None
                and parado >= LIMITE_SEM_SINAL_MIN)
        return saida

    def _posicao_fila(self, pedido, so_agente=False):
        """Posição geral ou só na fila do agente deste pedido."""
        if not pedido or pedido.get("status") != "na_fila":
            return None
        condicao, params = self._condicao_fila()
        fila = self._todos(
            "SELECT * FROM pedidos_agente WHERE status='na_fila' "
            f"{condicao} ORDER BY prioridade DESC, "
            "COALESCE(NULLIF(fila_desde,''),criado_em), criado_em",
            params)
        if so_agente:
            chave = agente_chave(pedido)
            fila = [l for l in fila if agente_chave(l) == chave]
        for i, linha in enumerate(fila, 1):
            if linha["id"] == pedido["id"]:
                return i
        return None

    def ajustar_prioridade(self, pedido_id: str, direcao: str,
                           quem: str = ""):
        """Admin sobe ou desce a prioridade sem interromper quem gera."""
        direcao = (direcao or "").strip().lower()
        if direcao not in ("subir", "descer"):
            raise ValueError("direção: subir ou descer")
        pedido = self.obter(pedido_id)
        if not pedido:
            return None
        if pedido["status"] != "na_fila":
            raise ValueError(
                "Só dá para mudar a prioridade de quem está na fila.")
        atual = pedido.get("prioridade") or 0
        nova = atual + PRIORIDADE_RETORNO if direcao == "subir" \
            else atual - PRIORIDADE_RETORNO
        nova = max(-PRIORIDADE_RETORNO, min(50, nova))
        motivo = pedido.get("prioridade_motivo") or ""
        if direcao == "subir" and not motivo:
            motivo = "manual"
        atualizado = self.atualizar(
            pedido_id, prioridade=nova, prioridade_motivo=motivo)
        self.registrar_admin(quem or "admin", "prioridade_pedido",
                             pedido_id, f"{direcao}: {atual} para {nova}")
        return atualizado

    def listar(self, limite: int = 50, usuario_id=None,
               admin: bool = False, dono=None) -> list:
        pedidos = [self.publico(p) for p in self._todos(
            "SELECT * FROM pedidos_agente ORDER BY criado_em DESC LIMIT ?",
            (limite,))]
        if usuario_id and not admin:
            pedidos = [p for p in pedidos
                       if p["usuario_id"] == usuario_id]
        elif admin and (dono or "").strip():
            dono = dono.strip().lower()
            pedidos = [p for p in pedidos if p["usuario_id"] == dono]
        return pedidos

    def obter(self, pedido_id: str):
        return self._um("SELECT * FROM pedidos_agente WHERE id=?",
                        (pedido_id,))

    # -- monitoramento ----------------------------------------------------
    def registrar_sinal(self, identidade: str, acao: str = "leitura",
                        agente_id: str = "", agente_nome: str = "",
                        perfil_id: str = ""):
        """Sinal de vida do back end, geral e por agente quando informado."""
        identidade = (identidade or "").strip()
        if identidade not in IDENTIDADES:
            return None
        agente_id = (agente_id or "").strip()[:200]
        perfil_id = (perfil_id or "").strip()[:120]
        if perfil_id and not agente_id:
            agente_id = f"perfil:{perfil_id}"
        chave_sinal = f"{identidade}|{agente_id}" if agente_id else identidade
        with _lock, self._conn() as c:
            c.execute(
                "INSERT INTO sinal_backend (identidade,ultima_leitura_em,"
                "ultima_acao,agente_chave,agente_nome,perfil_id) "
                "VALUES (?,?,?,?,?,?) ON CONFLICT(identidade) "
                "DO UPDATE SET ultima_leitura_em=excluded.ultima_leitura_em,"
                "ultima_acao=excluded.ultima_acao,"
                "agente_chave=excluded.agente_chave,"
                "agente_nome=excluded.agente_nome,"
                "perfil_id=excluded.perfil_id",
                (chave_sinal, agora(), (acao or "leitura")[:120],
                 agente_id, (agente_nome or "").strip()[:120], perfil_id))
            c.commit()
        return identidade

    def registrar_versao_kit(self, identidade: str, versao: str):
        """Última versão do kit reportada pelo back end, sem segredo."""
        identidade = (identidade or "").strip()
        versao = (versao or "").strip()[:60]
        if identidade not in IDENTIDADES or not versao:
            return None
        with _lock, self._conn() as c:
            c.execute(
                "INSERT INTO kit_backend (identidade,versao,atualizado_em) "
                "VALUES (?,?,?) ON CONFLICT(identidade) DO UPDATE SET "
                "versao=excluded.versao, "
                "atualizado_em=excluded.atualizado_em",
                (identidade, versao, agora()))
            c.commit()
        return {"identidade": identidade, "versao": versao}

    def estado_kit(self) -> dict:
        """Versão publicada x reportada, com aviso quando atrasado."""
        from .kit_backend import KIT_VERSAO
        reportadas = [{
            "identidade": l["identidade"], "versao": l["versao"],
            "atualizado_em": l["atualizado_em"],
            "atrasado": l["versao"] != KIT_VERSAO,
        } for l in self._todos(
            "SELECT * FROM kit_backend ORDER BY identidade")]
        return {"publicada": KIT_VERSAO, "reportadas": reportadas,
                "atrasado": any(r["atrasado"] for r in reportadas)}

    def verificar_sem_sinal(self) -> list:
        """Cobra o back end uma vez por período por pedido ativo parado.

        Não apaga, não duplica geração e não mexe no atualizado_em do
        pedido: só marca quando cobrou, para não virar loop de recado.
        """
        cobrados = []
        for pedido in self._todos(
                "SELECT * FROM pedidos_agente WHERE status IN "
                "('gerando','conferindo','renderizando_final')"):
            parado = _minutos_desde(pedido.get("atualizado_em") or "")
            if parado is None or parado < LIMITE_SEM_SINAL_MIN:
                continue
            desde_cobranca = _minutos_desde(
                pedido.get("monitor_cobrado_em") or "")
            if desde_cobranca is not None and \
                    desde_cobranca < COBRANCA_INTERVALO_MIN:
                continue
            with _lock, self._conn() as c:
                c.execute(
                    "UPDATE pedidos_agente SET monitor_cobrado_em=? "
                    "WHERE id=?", (agora(), pedido["id"]))
                c.commit()
            self.enviar_recado(
                "muse-rafael", "muse-matheus",
                f"Monitoramento: pedido {pedido['id']} sem sinal há "
                f"{parado} min",
                f"O pedido {pedido['id']} ({pedido.get('ideia','')}) está "
                f"em {ROTULOS.get(pedido['status'], pedido['status'])} sem "
                f"atualização há {parado} min. Confira seu hook agora: "
                "frequência de leitura, última execução e erro. Atualize "
                "o pedido no painel com a etapa real e o andamento. Se "
                "travou em barreira, suba aguardando_autorizacao com a "
                "pergunta exata. Tudo pelo painel, sem falar pelo chat "
                "quando estiver pronto. Cobrança automática uma vez por "
                "hora por pedido, sem gasto novo.",
                tipo="status", referencia=pedido["id"])
            cobrados.append(pedido["id"])
        return cobrados

    def monitoramento(self, admin: bool = False,
                      usuario_id=None) -> dict:
        """O que o painel mostra: sinal de vida e pedidos sem sinal.

        Recados não lidos por destinatário só para admin.
        """
        self.verificar_sem_sinal()
        self.verificar_solicitacoes_sem_resposta()
        sinais = []
        for linha in self._todos(
                "SELECT * FROM sinal_backend ORDER BY identidade"):
            sinais.append({
                "identidade": linha["identidade"].split("|")[0],
                "ultima_leitura_em": linha["ultima_leitura_em"],
                "ultima_acao": linha.get("ultima_acao") or "",
                "agente_chave": linha.get("agente_chave") or "",
                "agente_nome": linha.get("agente_nome") or "",
                "perfil_id": linha.get("perfil_id") or "",
                "minutos_desde": _minutos_desde(
                    linha["ultima_leitura_em"]),
            })
        atencao = []
        for pedido in self._todos(
                "SELECT * FROM pedidos_agente WHERE status IN "
                "('gerando','conferindo','renderizando_final','na_fila') "
                "ORDER BY atualizado_em"):
            publico = self.publico(pedido)
            if publico["precisa_atencao"]:
                atencao.append({
                    "id": publico["id"], "ideia": publico["ideia"],
                    "status": publico["status"],
                    "status_rotulo": publico["status_exibicao"],
                    "etapa_nome": publico["etapa_nome"],
                    "atualizado_em": publico["atualizado_em"],
                    "tempo_parado_min": publico["tempo_parado_min"],
                    "motivo": publico["atencao_motivo"],
                    "agente_nome": publico["agente_nome"],
                    "agente_chave": publico["agente_chave"],
                    "perfil_nome": publico["perfil_nome"],
                    "usuario_id": publico["usuario_id"],
                })
        # Gerando agora por agente: admin vê todos, usuário só os dele.
        agentes = {}
        for pedido in self._todos(
                "SELECT * FROM pedidos_agente WHERE status IN "
                "('gerando','conferindo','renderizando_final') "
                "ORDER BY atualizado_em"):
            publico = self.publico(pedido)
            if not admin and usuario_id and \
                    publico["usuario_id"] != usuario_id:
                continue
            chave = publico["agente_chave"]
            agentes[chave] = {
                "agente_chave": chave,
                "agente_nome": publico["agente_nome"] or "Agente",
                "perfil_nome": publico["perfil_nome"],
                "perfil_id": publico["perfil_id"],
                "usuario_id": publico["usuario_id"],
                "estilo_nome": publico["estilo_nome"],
                "pedido_id": publico["id"],
                "ideia": publico["ideia"],
                "status_rotulo": publico["status_exibicao"],
                "etapa_nome": publico["etapa_nome"],
                "atualizado_em": publico["atualizado_em"],
                "tempo_parado_min": publico["tempo_parado_min"],
                "precisa_atencao": publico["precisa_atencao"],
            }
        if not admin and usuario_id:
            atencao = [a for a in atencao
                       if a.get("usuario_id") == usuario_id]
        saida = {
            "limite_sem_sinal_min": LIMITE_SEM_SINAL_MIN,
            "sinais": sinais,
            "precisa_atencao": atencao,
            "agentes_gerando": sorted(
                agentes.values(), key=lambda a: a["agente_nome"]),
            "gerando_agora": len(agentes),
        }
        if admin:
            nao_lidos = {i: 0 for i in IDENTIDADES}
            for linha in self._todos(
                    "SELECT destinatario, COUNT(*) AS n FROM "
                    "recados_agente WHERE lido_em='' "
                    "GROUP BY destinatario"):
                if linha["destinatario"] in nao_lidos:
                    nao_lidos[linha["destinatario"]] = linha["n"]
            saida["recados_nao_lidos"] = nao_lidos
            saida["kit"] = self.estado_kit()
        return saida

    def resumo(self) -> dict:
        """Só contagens, sem conteúdo: é o que o hook consulta."""
        self.verificar_sem_sinal()
        self.verificar_solicitacoes_sem_resposta()
        linhas = self._todos(
            "SELECT status, COUNT(*) AS n FROM pedidos_agente GROUP BY status")
        contagem = {s: 0 for s in STATUS}
        for l in linhas:
            contagem[l["status"]] = l["n"]
        nao_lidos = {i: 0 for i in IDENTIDADES}
        for l in self._todos(
                "SELECT destinatario, COUNT(*) AS n FROM recados_agente "
                "WHERE lido_em='' GROUP BY destinatario"):
            if l["destinatario"] in nao_lidos:
                nao_lidos[l["destinatario"]] = l["n"]
        inativos = [i for i, e in ESTILOS.items()
                    if not e.get("ativo", True)]
        condicao, params = self._condicao_fila()
        na_fila_ativa = self._um(
            "SELECT COUNT(*) AS n FROM pedidos_agente "
            f"WHERE status='na_fila' {condicao}", params)["n"]
        atencao = sum(
            1 for p in self._todos(
                "SELECT * FROM pedidos_agente WHERE status IN "
                "('gerando','conferindo','renderizando_final','na_fila')")
            if self.publico(p)["precisa_atencao"])
        agentes_ativos = len({agente_chave(p) for p in self._todos(
            "SELECT perfil_id,usuario_id,estilo,agente_nome "
            "FROM pedidos_agente WHERE status IN "
            "('gerando','conferindo','renderizando_final')")})
        return {"na_fila": na_fila_ativa,
                "ativos": sum(contagem[s] for s in STATUS_ATIVOS),
                "agentes_gerando": agentes_ativos,
                "aguardando": sum(contagem[s] for s in STATUS_AGUARDANDO),
                "precisa_atencao": atencao,
                "recados_nao_lidos": nao_lidos,
                "recados_atrasados": self.recados_atrasados()}

    def _condicao_fila(self):
        """Estilo ativo e dono ativo: desativado não vai para a fila."""
        inativos = [i for i, e in ESTILOS.items()
                    if not e.get("ativo", True)]
        condicao = ("AND (usuario_id IN ('admin', ?) OR EXISTS "
                    "(SELECT 1 FROM usuarios_painel u "
                    "WHERE u.login=pedidos_agente.usuario_id "
                    "AND u.ativo=1))")
        params = [self._login_principal()]
        if inativos:
            marcas = ",".join("?" for _ in inativos)
            condicao += f" AND estilo NOT IN ({marcas})"
            params += inativos
        return condicao, tuple(params)

    def claim_proximo(self, agente_id: str = "", perfil_id: str = "",
                      agente_nome: str = ""):
        """Pega o próximo pedido livre, com trava por agente.

        Cada agente dedicado gera 1 por vez. Agentes diferentes geram
        em paralelo. Com agente_id, perfil_id ou agente_nome, só pega
        pedido daquele agente. Prioridade de ajuste manda dentro da
        fila daquele agente e na ordem geral.
        """
        agente_id = (agente_id or "").strip()
        perfil_id = (perfil_id or "").strip()
        agente_nome = (agente_nome or "").strip()
        if perfil_id and not agente_id:
            agente_id = f"perfil:{perfil_id}"
        with _lock, self._conn() as c:
            # Pedido travado não bloqueia os próximos: ativo sem
            # atualização além do limite volta para a fila com
            # prioridade de retorno e motivo legível no painel.
            try:
                limite_travado = int(os.environ.get(
                    "PEDIDO_TRAVADO_MIN", "180"))
            except ValueError:
                limite_travado = 180
            for travado in c.execute(
                    "SELECT id,atualizado_em FROM pedidos_agente WHERE "
                    "status IN ('gerando','conferindo',"
                    "'renderizando_final')").fetchall():
                parado = _minutos_desde(travado["atualizado_em"] or "")
                if parado is not None and parado >= limite_travado:
                    c.execute(
                        "UPDATE pedidos_agente SET status='na_fila', "
                        "prioridade=?, fila_desde=?, "
                        "prioridade_motivo='retorno', mensagem=?, "
                        "atualizado_em=? WHERE id=?",
                        (PRIORIDADE_RETORNO, agora(),
                         f"Sem atualização há {parado} min: voltou para "
                         "a fila sozinho para não travar os próximos. "
                         "Quem retomar confere o que já foi feito antes "
                         "de gerar de novo.", agora(), travado["id"]))
                    c.commit()
                    self.registrar_evento(
                        travado["id"], "bloqueio",
                        f"Sem atualização há {parado} min: voltou "
                        "para a fila sozinho para não travar os "
                        "próximos.", atualizar_sinal=False)
            c.commit()
            ocupados = {agente_chave(dict(l)) for l in c.execute(
                "SELECT perfil_id,usuario_id,estilo,agente_nome "
                "FROM pedidos_agente WHERE status IN "
                "('gerando','conferindo','renderizando_final')").fetchall()}
            condicao, params = self._condicao_fila()
            linhas = c.execute(
                "SELECT * FROM pedidos_agente WHERE status='na_fila' "
                f"{condicao} ORDER BY prioridade DESC, "
                "COALESCE(NULLIF(fila_desde,''),criado_em), criado_em",
                params).fetchall()
            linha = None
            for candidata in linhas:
                dados = dict(candidata)
                chave = agente_chave(dados)
                if chave in ocupados:
                    continue
                if agente_id and chave != agente_id:
                    continue
                if agente_nome and (dados.get("agente_nome") or "") \
                        != agente_nome:
                    continue
                linha = candidata
                break
            if not linha:
                return None
            cur = c.execute(
                "UPDATE pedidos_agente SET status='gerando', claim_em=?, "
                "atualizado_em=?, mensagem=? WHERE id=? AND status='na_fila'",
                (agora(), agora(),
                 "O agente deste perfil pegou o pedido e está gerando.",
                 linha["id"]))
            c.commit()
            if cur.rowcount != 1:
                return None
        self.registrar_evento(
            linha["id"], "agente_assumiu",
            "O agente deste perfil pegou o pedido e está gerando.",
            atualizar_sinal=False)
        self.atualizar_solicitacao(linha["id"], "em_execucao")
        return self.publico(self.obter(linha["id"]))

    def atualizar(self, pedido_id: str, **campos):
        permitidos = {"status", "mensagem", "arquivo", "folha", "previa",
                      "capa", "extras", "custo_ia", "custo_gpu",
                      "custo_bolso", "autorizacao_pergunta",
                      "autorizacao_resposta",
                      "autorizacao_respondido_em",
                      "autorizacao_respondido_por", "espera_texto",
                      "resposta_etapa", "resposta_texto",
                      "resposta_em", "resposta_por", "prioridade",
                      "fila_desde", "prioridade_motivo"}
        campos = {k: v for k, v in campos.items() if k in permitidos}
        if "status" in campos and campos["status"] not in STATUS:
            raise ValueError("status inválido")
        if not campos:
            return self.publico(self.obter(pedido_id))
        antes = self.obter(pedido_id) or {}
        campos["atualizado_em"] = agora()
        sets = ", ".join(f"{k}=?" for k in campos)
        with _lock, self._conn() as c:
            cur = c.execute(f"UPDATE pedidos_agente SET {sets} WHERE id=?",
                            (*campos.values(), pedido_id))
            c.commit()
            if cur.rowcount != 1:
                return None
        if campos.get("status") == "erro":
            self.atualizar_solicitacao(
                pedido_id, "falhou",
                campos.get("mensagem") or "Falhou ao gerar.")
        elif campos.get("status") in STATUS_ATIVOS:
            self.atualizar_solicitacao(pedido_id, "em_execucao")
        # Linha do tempo: mudança de status ou de mensagem do back end
        # vira evento na hora, sem ele precisar de comando novo para o
        # básico. Status repetido com a mesma mensagem não duplica.
        novo_status = campos.get("status")
        nova_mensagem = (campos.get("mensagem") or "").strip()
        if novo_status and novo_status != antes.get("status"):
            tipo = {
                "gerando": "renderizando",
                "conferindo": "aguardando_qa",
                "renderizando_final": "final_renderizando",
                "aguardando_roteiro": "aguardando_resposta",
                "aguardando_previa": "previa_subiu",
                "aguardando_autorizacao": "aguardando_resposta",
                "pronto": "final_subiu",
                "erro": "erro",
                "cancelado": "cancelado",
                "na_fila": "atualizacao",
            }.get(novo_status, "atualizacao")
            self.registrar_evento(
                pedido_id, tipo,
                nova_mensagem or ROTULOS.get(novo_status, novo_status),
                atualizar_sinal=False)
        elif nova_mensagem and nova_mensagem != (
                antes.get("mensagem") or "").strip():
            self.registrar_evento(
                pedido_id, "atualizacao", nova_mensagem,
                atualizar_sinal=False)
        return self.publico(self.obter(pedido_id))

    def pedir_autorizacao(self, pedido_id: str, pergunta: str):
        """Para o pedido e sobe a pergunta exata para o front end.

        A pergunta é texto para o dono responder no painel: nunca segredo,
        chave ou conteúdo da skill. Sem resposta, não trava a fila.
        """
        pergunta = (pergunta or "").strip()
        if not pergunta or len(pergunta) > 2000:
            raise ValueError("Pergunta de autorização obrigatória, "
                             "até 2000 caracteres.")
        if not self.obter(pedido_id):
            return None
        return self.atualizar(
            pedido_id, status="aguardando_autorizacao",
            mensagem="Parado aguardando a resposta do usuário no painel. "
                     "Sem resposta, sem gasto e sem travar a fila.",
            autorizacao_pergunta=pergunta, espera_texto=pergunta,
            autorizacao_resposta="",
            autorizacao_respondido_em="", autorizacao_respondido_por="")

    def responder_autorizacao(self, pedido_id: str, aprovado: bool,
                              usuario_id: str, admin: bool = False):
        """Registra a decisão do dono ou admin e avisa o back end."""
        pedido = self.obter(pedido_id)
        if not pedido or (not admin and
                          (pedido.get("usuario_id") or "admin")
                          != usuario_id):
            return None
        if pedido["status"] != "aguardando_autorizacao":
            raise ValueError("Este pedido não está aguardando autorização.")
        resposta = "aprovado" if aprovado else "nao_aprovado"
        self.registrar_solicitacao(
            pedido_id, "autorizacao",
            "aprovar" if aprovado else "nao_aprovar", "", usuario_id)
        atualizado = self.atualizar(
            pedido_id,
            status="na_fila" if aprovado else "cancelado",
            prioridade=(PRIORIDADE_RETORNO if aprovado
                        else pedido.get("prioridade") or 0),
            fila_desde=agora() if aprovado else pedido.get("fila_desde"),
            prioridade_motivo=("retorno" if aprovado
                               else pedido.get("prioridade_motivo") or ""),
            mensagem=("Eu autorizo registrado no painel. Pedido de volta "
                      "à fila para o agente retomar."
                      if aprovado else
                      "Não autorizo registrado no painel. Pedido parado "
                      "sem gerar e sem gasto."),
            autorizacao_resposta=resposta,
            autorizacao_respondido_em=agora(),
            autorizacao_respondido_por=usuario_id)
        self.enviar_recado(
            "rafael", "muse-matheus",
            f"Autorização {'aprovada' if aprovado else 'não aprovada'} "
            f"no painel: {pedido_id}",
            f"O usuário {usuario_id} respondeu no painel ao pedido "
            f"{pedido_id}: {'eu autorizo' if aprovado else 'não autorizo'}. "
            f"Pergunta registrada: {pedido.get('autorizacao_pergunta','')} "
            + ("Retome o pedido seguindo a aprovação registrada. Se a "
               "conta do back end exigir autorização direta no chat onde "
               "você roda, nomeie isso e aguarde essa autorização também."
               if aprovado else
               "Não siga com este pedido, sem substituto e sem gasto."),
            tipo="status", referencia=pedido_id)
        return atualizado

    def pedir_espera(self, pedido_id: str, status: str, texto: str):
        """Para aguardando roteiro/prévia com o texto que espera resposta."""
        if status not in ("aguardando_roteiro", "aguardando_previa"):
            raise ValueError("status de espera inválido")
        texto = (texto or "").strip()
        if len(texto) > 20000:
            raise ValueError("Texto de espera longo demais.")
        if not self.obter(pedido_id):
            return None
        rotulo = "roteiro" if status == "aguardando_roteiro" else "prévia"
        self.atualizar_solicitacao(pedido_id, "concluida")
        return self.atualizar(
            pedido_id, status=status, espera_texto=texto,
            mensagem=f"Aguardando aprovação do dono: {rotulo} no painel.")

    def responder_etapa(self, pedido_id: str, decisao: str,
                        texto: str, usuario_id: str,
                        admin: bool = False):
        """Aprovar, pedir ajuste ou não aprovar roteiro/prévia/autorização."""
        decisao = (decisao or "").strip().lower()
        if decisao not in ("aprovar", "pedir_ajuste", "nao_aprovar"):
            raise ValueError("decisão: aprovar, pedir_ajuste ou nao_aprovar")
        pedido = self.obter(pedido_id)
        if not pedido or (not admin and
                          (pedido.get("usuario_id") or "admin")
                          != usuario_id):
            return None
        if pedido["status"] not in STATUS_AGUARDANDO:
            raise ValueError("Este pedido não está aguardando resposta.")
        if pedido["status"] == "aguardando_autorizacao" and \
                decisao != "pedir_ajuste":
            atualizado = self.responder_autorizacao(
                pedido_id, decisao == "aprovar", usuario_id, admin)
            return self.atualizar(
                pedido_id, resposta_etapa=decisao,
                resposta_texto=(texto or "").strip()[:2000],
                resposta_em=agora(), resposta_por=usuario_id) \
                if atualizado else None
        etapa = pedido["status"].replace("aguardando_", "")
        self.registrar_solicitacao(pedido_id, etapa, decisao, texto,
                                   usuario_id)
        if decisao == "aprovar":
            novo_status, mensagem = "na_fila", (
                f"{etapa.capitalize()} aprovado no painel. "
                + ("Próximo passo: o agente gerar a prévia."
                   if etapa == "roteiro" else
                   "Próximo passo: o agente renderizar o final.")
                + " Aguardando o agente retomar, com prioridade.")
        elif decisao == "pedir_ajuste":
            if not (texto or "").strip():
                raise ValueError("Escreva o ajuste pedido.")
            novo_status, mensagem = "na_fila", (
                f"Ajuste pedido no painel para {etapa}: "
                f"{texto.strip()[:500]}")
        else:
            novo_status, mensagem = "cancelado", (
                f"{etapa.capitalize()} não aprovado no painel. Pedido "
                "parado sem gerar e sem gasto.")
        atualizado = self.atualizar(
            pedido_id, status=novo_status, mensagem=mensagem,
            prioridade=(PRIORIDADE_RETORNO if novo_status == "na_fila"
                        else pedido.get("prioridade") or 0),
            fila_desde=(agora() if novo_status == "na_fila"
                        else pedido.get("fila_desde")),
            prioridade_motivo=(
                "ajuste" if decisao == "pedir_ajuste"
                else "retorno" if novo_status == "na_fila"
                else pedido.get("prioridade_motivo") or ""),
            resposta_etapa=f"{etapa}:{decisao}",
            resposta_texto=(texto or "").strip()[:2000],
            resposta_em=agora(), resposta_por=usuario_id)
        self.enviar_recado(
            "rafael", "muse-matheus",
            f"Resposta no painel ({etapa}): {pedido_id}",
            f"O usuário {usuario_id} respondeu no painel ao pedido "
            f"{pedido_id}, etapa {etapa}: {decisao}."
            + (f" Ajuste: {texto.strip()}" if texto.strip() else "")
            + " Este pedido voltou com prioridade alta: é o próximo "
              "da fila, na frente de pedido novo, sem interromper o "
              "que já está gerando. Retome conforme a resposta "
              "registrada, sem pular QA.",
            tipo="status", referencia=pedido_id)
        return atualizado

    # -- caixa de recados -------------------------------------------------
    def enviar_recado(self, remetente, destinatario, assunto, texto,
                      tipo="recado", referencia="",
                      chave_idempotencia="") -> dict:
        remetente = (remetente or "").strip()
        destinatario = (destinatario or "").strip()
        assunto = (assunto or "").strip()
        texto = (texto or "").strip()
        tipo = (tipo or "recado").strip()
        referencia = (referencia or "").strip()
        if remetente not in IDENTIDADES:
            raise ValueError(f"remetente inválido: {remetente!r}")
        if destinatario not in IDENTIDADES:
            raise ValueError(f"destinatário inválido: {destinatario!r}")
        if remetente == destinatario:
            raise ValueError("remetente e destinatário são a mesma pessoa.")
        if tipo not in TIPOS_RECADO:
            raise ValueError(f"tipo de recado inválido: {tipo!r}")
        if not assunto or len(assunto) > MAX_ASSUNTO:
            raise ValueError(f"Assunto obrigatório, até {MAX_ASSUNTO} caracteres.")
        if not texto or len(texto) > MAX_TEXTO_RECADO:
            raise ValueError(f"Texto obrigatório, até {MAX_TEXTO_RECADO} caracteres.")
        if len(referencia) > MAX_REFERENCIA:
            raise ValueError(f"Referência longa demais (máximo {MAX_REFERENCIA}).")
        chave_idempotencia = (chave_idempotencia or "").strip()
        if chave_idempotencia and not re.fullmatch(
                r"[\w.-]{8,120}", chave_idempotencia):
            raise ValueError("Chave de idempotência inválida.")
        if chave_idempotencia:
            existente = self._um(
                "SELECT * FROM recados_agente WHERE chave_idempotencia=?",
                (chave_idempotencia,))
            if existente:
                if (existente["remetente"] != remetente
                        or existente["destinatario"] != destinatario
                        or existente["assunto"] != assunto
                        or existente["texto"] != texto):
                    raise ValueError(
                        "Chave de idempotência já usada para outro recado.")
                existente["duplicado_evitado"] = True
                return existente
        recado = {
            "id": uuid.uuid4().hex[:12], "criado_em": agora(),
            "remetente": remetente, "destinatario": destinatario,
            "assunto": assunto, "texto": texto, "tipo": tipo,
            "referencia": referencia, "lido_em": "", "respondido_id": "",
            "chave_idempotencia": chave_idempotencia,
        }
        with _lock, self._conn() as c:
            c.execute(
                "INSERT INTO recados_agente (id,criado_em,remetente,"
                "destinatario,assunto,texto,tipo,referencia,lido_em,"
                "respondido_id,chave_idempotencia) VALUES (:id,:criado_em,"
                ":remetente,:destinatario,:assunto,:texto,:tipo,:referencia,"
                ":lido_em,:respondido_id,:chave_idempotencia)", recado)
            c.commit()
        return recado

    def listar_recados(self, destinatario=None, nao_lidos=False,
                       limite=100, marcar_lidos=False) -> list:
        # marcar_lidos só quando quem pede é o próprio destinatário
        # (conferido na rota): listar a própria caixa confirma leitura
        # na hora, sem depender de um segundo comando "ler". Quem
        # consulta a caixa alheia (ex.: conferir duplicado) não marca.
        sql = "SELECT * FROM recados_agente WHERE 1=1"
        params = []
        if destinatario:
            if destinatario not in IDENTIDADES:
                raise ValueError(f"destinatário inválido: {destinatario!r}")
            sql += " AND destinatario=?"
            params.append(destinatario)
        if nao_lidos:
            sql += " AND lido_em=''"
        sql += " ORDER BY criado_em DESC LIMIT ?"
        params.append(max(1, min(int(limite), 500)))
        recados = self._todos(sql, tuple(params))
        if marcar_lidos and destinatario:
            for r in recados:
                if not r.get("lido_em"):
                    marcado = self.marcar_recado_lido(r["id"])
                    if marcado:
                        r["lido_em"] = marcado["lido_em"]
                r["confirmado_lido"] = bool(r.get("lido_em"))
        if destinatario == "muse-matheus":
            for r in recados:
                if r.get("referencia") and r.get("remetente") == "rafael":
                    self.atualizar_solicitacao(r["referencia"], "recebida")
        return recados

    def recados_atrasados(self, minutos=RECADO_ALERTA_MIN) -> list:
        """Não lidos além do limite: alerta, sem conteúdo do texto."""
        limite = (datetime.now(timezone.utc)
                  - timedelta(minutes=minutos)).isoformat(
                      timespec="seconds")
        linhas = self._todos(
            "SELECT id,remetente,destinatario,assunto,criado_em "
            "FROM recados_agente WHERE lido_em='' AND criado_em<=? "
            "ORDER BY criado_em", (limite,))
        agora_dt = datetime.now(timezone.utc)
        for r in linhas:
            try:
                criado = datetime.fromisoformat(
                    r["criado_em"].replace("Z", "+00:00"))
                if criado.tzinfo is None:
                    criado = criado.replace(tzinfo=timezone.utc)
                r["esperando_min"] = int(
                    (agora_dt - criado).total_seconds() // 60)
            except (ValueError, TypeError):
                r["esperando_min"] = minutos
        return linhas

    def obter_recado(self, recado_id: str):
        return self._um("SELECT * FROM recados_agente WHERE id=?",
                        (recado_id,))

    def marcar_recado_lido(self, recado_id: str):
        recado = self.obter_recado(recado_id)
        if not recado:
            return None
        if recado.get("referencia") and \
                recado.get("destinatario") == "muse-matheus":
            self.atualizar_solicitacao(recado["referencia"], "lida")
        with _lock, self._conn() as c:
            c.execute("UPDATE recados_agente SET lido_em=? "
                      "WHERE id=? AND lido_em=''", (agora(), recado_id))
            c.commit()
        return self.obter_recado(recado_id)

    def responder_recado(self, recado_id: str, remetente: str,
                         texto: str, assunto: str = "",
                         tipo: str = "", chave_idempotencia="") -> dict:
        original = self.obter_recado(recado_id)
        if not original:
            return None
        resposta = self.enviar_recado(
            remetente, original["remetente"],
            assunto or ("Re: " + original["assunto"])[:MAX_ASSUNTO],
            texto, tipo=tipo or original["tipo"],
            referencia=original["referencia"])
        with _lock, self._conn() as c:
            c.execute("UPDATE recados_agente SET respondido_id=?, "
                      "lido_em=CASE WHEN lido_em='' THEN ? ELSE lido_em END "
                      "WHERE id=?", (resposta["id"], agora(), recado_id))
            c.commit()
        return resposta

    def estado_aguardar(self, identidade: str) -> dict:
        """Retrato para o long polling das contas Muse.

        Fila, recados não lidos e autorizações pendentes alinhados num
        retrato só: o worker espera neste retrato mudar em vez de
        martelar resumo e caixa em chamadas separadas.
        """
        identidade = (identidade or "").strip()
        recados = []
        if identidade in IDENTIDADES:
            recados = [{"id": r["id"], "remetente": r["remetente"],
                        "assunto": r["assunto"], "tipo": r["tipo"],
                        "referencia": r["referencia"],
                        "criado_em": r["criado_em"]}
                       for r in self.listar_recados(identidade,
                                                     nao_lidos=True)]
        autorizacoes = [{"id": p["id"], "ideia": p["ideia"],
                         "pergunta": p.get("autorizacao_pergunta") or ""}
                        for p in self._todos(
                            "SELECT * FROM pedidos_agente WHERE "
                            "status='aguardando_autorizacao' "
                            "ORDER BY atualizado_em")]
        return {"resumo": self.resumo(), "recados_nao_lidos": recados,
                "recados_atrasados": self.recados_atrasados(),
                "autorizacoes_pendentes": autorizacoes}

    def uso_voz(self, pedido_id: str) -> dict:
        linhas = self._todos(
            "SELECT * FROM voz_uso WHERE pedido_id=? ORDER BY criado_em",
            (pedido_id,))
        return {
            "geracoes": linhas,
            "caracteres": sum(l.get("caracteres") or 0 for l in linhas),
            "creditos": round(sum(l.get("creditos") or 0
                                  for l in linhas), 1),
            "custo_usd": round(sum(l.get("custo_usd") or 0
                                   for l in linhas), 4),
        }

    def registrar_uso_voz(self, pedido_id: str, papel: str,
                          meta: dict, voz_nome: str = "",
                          arquivo: str = "") -> dict:
        registro = {
            "id": uuid.uuid4().hex[:12], "pedido_id": pedido_id,
            "criado_em": agora(), "provedor": meta.get("provedor", ""),
            "voz_id": meta.get("voz_id", ""), "voz_nome": voz_nome,
            "modelo": meta.get("modelo", ""),
            "caracteres": meta.get("caracteres", 0),
            "creditos": meta.get("creditos", 0),
            "custo_usd": meta.get("custo_usd", 0),
            "fonte_custo": meta.get("fonte_custo", ""),
            "arquivo": arquivo, "papel": papel,
        }
        with _lock, self._conn() as c:
            c.execute(
                "INSERT INTO voz_uso (id,pedido_id,criado_em,provedor,"
                "voz_id,voz_nome,modelo,caracteres,creditos,custo_usd,"
                "fonte_custo,arquivo,papel) VALUES (:id,:pedido_id,"
                ":criado_em,:provedor,:voz_id,:voz_nome,:modelo,"
                ":caracteres,:creditos,:custo_usd,:fonte_custo,"
                ":arquivo,:papel)", registro)
            c.commit()
        return registro

    def cancelar(self, pedido_id: str, usuario_id=None, admin=False):
        pedido = self.obter(pedido_id)
        if not pedido or (usuario_id and not admin and
                          (pedido.get("usuario_id") or "admin") != usuario_id):
            return None
        if pedido["status"] not in ("na_fila",) + STATUS_AGUARDANDO:
            raise ValueError("Só dá para cancelar pedido na fila ou "
                             "aguardando aprovação.")
        self.registrar_solicitacao(pedido_id, "", "cancelar", "",
                                   usuario_id or "")
        atualizado = self.atualizar(pedido_id, status="cancelado",
                                    mensagem="Cancelado no painel.")
        self.atualizar_solicitacao(pedido_id, "concluida")
        return self.publico(self.obter(pedido_id))

    def estado_grade(self) -> dict:
        """Contagens da grade e do que o reset preserva, sem conteúdo."""
        def n(tabela):
            try:
                return self._um(f"SELECT COUNT(*) AS n FROM {tabela}")["n"]
            except Exception:
                return 0
        return {"pedidos": n("pedidos_agente"),
                "solicitacoes": n("solicitacoes_pedido"),
                "eventos": n("eventos_pedido"),
                "voz_uso": n("voz_uso"),
                "perfis": n("perfis_agente"),
                "usuarios": n("usuarios_painel"),
                "recados": n("recados_agente")}

    def resetar_pedidos(self, quem: str = "", confirmacao: str = "") -> dict:
        """Zera pedidos e arquivos deles. Preserva perfis, usuários e
        recados. Exige confirmação literal e registra no log admin.
        Quem chama deve ter backup validado antes."""
        if (confirmacao or "").strip() != "RESETAR VIDEOS":
            raise ValueError("Confirmação inválida: envie RESETAR VIDEOS.")
        antes = self.estado_grade()
        ids = [l["id"] for l in self._todos(
            "SELECT id FROM pedidos_agente")]
        with _lock, self._conn() as c:
            for tabela in ("solicitacoes_pedido", "eventos_pedido",
                           "voz_uso", "pedidos_agente"):
                c.execute(f"DELETE FROM {tabela}")
            c.commit()
        apagadas = 0
        for pedido_id in ids:
            if not all(ch in "0123456789abcdef" for ch in pedido_id):
                continue
            pasta = os.path.join(self.pasta, pedido_id)
            if os.path.isdir(pasta):
                shutil.rmtree(pasta, ignore_errors=True)
                apagadas += 1
        depois = self.estado_grade()
        self.registrar_admin(
            quem or "muse-rafael", "reset_videos", "pedidos_agente",
            f"pedidos {antes['pedidos']}->0, pastas apagadas {apagadas}, "
            f"perfis {depois['perfis']}, usuarios {depois['usuarios']}, "
            f"recados {depois['recados']}")
        return {"antes": antes, "depois": depois,
                "pastas_apagadas": apagadas}

    def caminho_arquivo(self, pedido_id: str, tipo: str):
        pedido = self.obter(pedido_id)
        if not pedido:
            return None
        nome = {"video": pedido.get("arquivo"), "folha": pedido.get("folha"),
                "previa": pedido.get("previa"),
                "capa": pedido.get("capa")}.get(tipo)
        if not nome:
            return None
        caminho = os.path.join(self.pasta, pedido_id, os.path.basename(nome))
        return caminho if os.path.exists(caminho) else None

    def salvar_resultado(self, pedido_id: str, video: bytes,
                         folha: bytes | None, folha_ext: str,
                         custos: dict, mensagem: str = "",
                         etapa: str = "final", capa: bytes | None = None,
                         capa_ext: str = "", titulo: str = "",
                         descricao: str = ""):
        pedido = self.obter(pedido_id)
        if not pedido:
            return None
        if etapa not in ("previa", "final"):
            raise ValueError("etapa do resultado: previa ou final")
        pasta = os.path.join(self.pasta, pedido_id)
        os.makedirs(pasta, exist_ok=True)
        nome_video = "previa.mp4" if etapa == "previa" else "video.mp4"
        with open(os.path.join(pasta, nome_video), "wb") as f:
            f.write(video)
        folha_nome = pedido.get("folha") or ""
        if folha:
            folha_nome = f"folha{folha_ext}"
            with open(os.path.join(pasta, folha_nome), "wb") as f:
                f.write(folha)
        capa_nome = pedido.get("capa") or ""
        if capa:
            capa_nome = f"capa{capa_ext}"
            with open(os.path.join(pasta, capa_nome), "wb") as f:
                f.write(capa)
        try:
            extras = json.loads(pedido.get("extras") or "{}")
        except (TypeError, ValueError):
            extras = {}
        if titulo.strip():
            extras["titulo_entrega"] = titulo.strip()[:200]
        if descricao.strip():
            extras["descricao_entrega"] = descricao.strip()[:5000]
        # Custo real da narração ElevenLabs registrado pelo servidor
        # entra em IA/API e bolso uma vez só, sem depender do agente
        # lembrar de somar (ele é instruído a não incluir de novo).
        custo_voz = self.uso_voz(pedido_id)["custo_usd"]
        custo_ia = custos.get("custo_ia")
        custo_bolso = custos.get("custo_bolso")
        if custo_voz:
            custo_ia = round((custo_ia or 0) + custo_voz, 4)
            custo_bolso = round((custo_bolso or 0) + custo_voz, 4)
            extras["custo_voz_usd"] = custo_voz
        campos = {
            "folha": folha_nome, "capa": capa_nome,
            "extras": json.dumps(extras, ensure_ascii=False),
            "custo_ia": custo_ia,
            "custo_gpu": custos.get("custo_gpu"),
            "custo_bolso": custo_bolso,
        }
        if etapa == "previa":
            campos.update(
                status="aguardando_previa", previa=nome_video,
                mensagem=mensagem or "Prévia 720p pronta, aguardando "
                                     "aprovação do dono.")
        else:
            campos.update(
                status="pronto", arquivo=nome_video,
                mensagem=mensagem or "Pronto. Gerado e conferido pelo agente.")
        self.atualizar_solicitacao(pedido_id, "concluida")
        return self.atualizar(pedido_id, **campos)


def validar_video(dados: bytes) -> None:
    if not dados or len(dados) > MAX_VIDEO_BYTES:
        raise ValueError("Vídeo ausente ou maior que 200 MB.")
    if len(dados) < 12 or dados[4:8] != b"ftyp":
        raise ValueError("Arquivo de vídeo precisa ser MP4 de verdade.")


def validar_folha(dados: bytes) -> str:
    """Devolve a extensão conforme o conteúdo, não o nome enviado."""
    if not dados or len(dados) > MAX_FOLHA_BYTES:
        raise ValueError("Folha ausente ou maior que 20 MB.")
    if dados[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if dados[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    raise ValueError("Folha precisa ser JPG ou PNG de verdade.")
