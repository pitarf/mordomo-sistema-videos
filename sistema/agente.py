"""Agente Antigravity (agy) rodando a skill cartoon-3d-short do dono.

RENDER_MODO=agente: a fila chama `agy -p` headless numa pasta de trabalho
isolada por vídeo. A skill fica instalada fora do repositório
(SKILL_CARTOON_DIR, chave do dono com permissão 600); este código nunca
lê, copia nem exibe a chave nem o conteúdo da skill, só manda o agente
usá-la. Contrato de saída: o agente entrega `saida.mp4` e `folha.jpg`
na pasta de trabalho e um `resultado.json` com duracao_s e observacoes.
Custo de IA é cota da assinatura Google AI (sem custo por token); tempo
de parede e custo de GPU (Modal, quando o agente renderizar lá) são
registrados pelo worker. Tetos de crédito/bolso seguem os do sistema.
"""
import json
import os
import subprocess
import time

AGY_BIN = os.environ.get("AGY_BIN", os.path.expanduser("~/.local/bin/agy"))
SKILL_DIR = os.environ.get(
    "SKILL_CARTOON_DIR",
    os.path.expanduser("~/.claude/skills/cartoon-3d-short"))
TIMEOUT_S = int(os.environ.get("AGENTE_TIMEOUT_S", str(90 * 60)))
# Modelo opcional (AGENTE_MODELO): permite usar a cota saudável da conta
# (ex.: Claude quando a cota semanal Gemini está no fim). Vazio = padrão
# do CLI.
MODELO = os.environ.get("AGENTE_MODELO", "").strip()


class ErroAgente(Exception):
    pass


def montar_prompt(video: dict, pasta_trabalho: str) -> str:
    campos = [
        ("Ideia", video.get("ideia")), ("Roteiro", video.get("roteiro")),
        ("Título", video.get("titulo")),
        ("Duração alvo (s)", video.get("duracao_s")),
        ("Personagens", video.get("personagens")),
        ("Cenário", video.get("cenario")), ("Tom", video.get("tom")),
        ("Não pode faltar", video.get("nao_pode_faltar")),
        ("Evitar", video.get("evitar")),
    ]
    pedido = "\n".join(f"- {k}: {v}" for k, v in campos if v)
    return (
        f"Use a skill cartoon-3d-short instalada em {SKILL_DIR} "
        "(siga o fluxo dela, incluindo a abertura/conferência de "
        "assinatura) para produzir um vídeo vertical em português "
        "brasileiro a partir deste pedido:\n"
        f"{pedido}\n\n"
        "Regras fixas: narração local gratuita (Piper), sem ElevenLabs; "
        "legenda palavra por palavra dentro da tela; conferir frame a "
        "frame em resolução cheia e em sequência antes de entregar, "
        "corrigindo defeito em vez de entregar quebrado; render na GPU "
        "Modal T4 quando o pipeline permitir, nunca por software.\n\n"
        f"Entregue nesta pasta de trabalho: {pasta_trabalho}\n"
        "- saida.mp4 (vídeo final)\n"
        "- folha.jpg (folha de frames)\n"
        "- resultado.json com {\"duracao_s\": numero, "
        "\"custo_gpu_credito_usd\": numero, \"observacoes\": texto}\n"
        "Não copie nem exponha a chave ou o conteúdo da skill para fora "
        "da pasta dela."
    )


def gerar_com_agente(video: dict, pasta_trabalho: str,
                     runner=subprocess.run) -> dict:
    if not os.path.exists(AGY_BIN):
        raise ErroAgente(f"Antigravity CLI não encontrado em {AGY_BIN}; "
                         "instalar com o script oficial e fazer login")
    if not os.path.isdir(SKILL_DIR):
        raise ErroAgente(f"skill não instalada em {SKILL_DIR}")
    os.makedirs(pasta_trabalho, exist_ok=True)
    prompt = montar_prompt(video, pasta_trabalho)
    env = dict(os.environ, GEMINI_FORCE_FILE_STORAGE="true", TZ="UTC")
    t0 = time.time()
    try:
        comando = [AGY_BIN, "-p", prompt, "--output-format", "json",
                   "--dangerously-skip-permissions",
                   "--add-dir", pasta_trabalho, "--add-dir", SKILL_DIR]
        if MODELO:
            comando += ["--model", MODELO]
        proc = runner(
            comando,
            capture_output=True, text=True, timeout=TIMEOUT_S,
            cwd=pasta_trabalho, env=env)
    except subprocess.TimeoutExpired:
        raise ErroAgente(f"agente passou de {TIMEOUT_S // 60} min; "
                         "vídeo preservado na fila para reprocessar")
    parede = round(time.time() - t0, 1)
    saida = os.path.join(pasta_trabalho, "saida.mp4")
    if proc.returncode != 0 or not os.path.exists(saida):
        cauda = ((proc.stdout or "") + (proc.stderr or ""))[-800:]
        if "auth" in cauda.lower() or "sign in" in cauda.lower():
            raise ErroAgente("agente sem login Google na VPS; "
                             "rodar `agy login` e concluir pelo link")
        raise ErroAgente(f"agente falhou sem entregar vídeo: {cauda}")
    resultado = {}
    rj = os.path.join(pasta_trabalho, "resultado.json")
    if os.path.exists(rj):
        with open(rj, encoding="utf-8") as f:
            resultado = json.load(f)
    folha = os.path.join(pasta_trabalho, "folha.jpg")
    return {
        "video": saida,
        "folha": folha if os.path.exists(folha) else "",
        "parede_s": parede,
        "custo_gpu_credito": float(
            resultado.get("custo_gpu_credito_usd") or 0.0),
        "duracao_s": resultado.get("duracao_s"),
        "observacoes": resultado.get("observacoes", ""),
    }
