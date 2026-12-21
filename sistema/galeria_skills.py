"""Galeria de skills: prévia de cada estilo.

A prévia oficial é o vídeo gerado na instalação da skill, guardado nos
dados do sistema (fora do git): ``previews-skill/<estilo>.mp4`` com um
JSON ao lado registrando origem, tamanho, hash e quem enviou. Sem
vídeo registrado, a galeria mostra "aguardando vídeo de instalação" —
nunca vídeo de outra leva fingindo ser a prévia da skill.
"""
import hashlib
import json
import os
import threading
from datetime import datetime, timezone

from .estilos import ESTILOS, listar_estilos_info
from .fila_agente import validar_video

PASTA_PREVIAS = "previews-skill"
MAX_ORIGEM = 300
_lock = threading.Lock()


def _estilo_exato(estilo_id: str) -> str:
    estilo_id = str(estilo_id or "").strip()
    if estilo_id not in ESTILOS:
        raise ValueError(f"Skill/estilo desconhecido: {estilo_id or '(vazio)'}")
    return estilo_id


def caminho_previa(pasta_dados: str, estilo_id: str) -> str:
    return os.path.join(pasta_dados, PASTA_PREVIAS,
                        _estilo_exato(estilo_id) + ".mp4")


def _caminho_meta(pasta_dados: str, estilo_id: str) -> str:
    return os.path.join(pasta_dados, PASTA_PREVIAS,
                        _estilo_exato(estilo_id) + ".json")


def _previa_oficial(origem: str) -> bool:
    """Oficial só com origem de instalação confirmada.

    Prova/teste aguardando confirmação não vira "oficial" no texto:
    a galeria mostra o que a origem registrada realmente diz.
    """
    texto = str(origem or "").lower()
    if any(marca in texto for marca in (
            "aguardando", "confirma", "prova", "teste", "não oficial",
            "nao oficial")):
        return False
    return "instala" in texto


def info_previa(pasta_dados: str, estilo_id: str) -> dict:
    """Estado da prévia de uma skill, sem expor caminho do servidor."""
    estilo_id = _estilo_exato(estilo_id)
    caminho = caminho_previa(pasta_dados, estilo_id)
    if not os.path.isfile(caminho) or os.path.getsize(caminho) == 0:
        return {"tem_previa": False, "previa_url": None,
                "previa_origem": "", "previa_oficial": False,
                "previa_tamanho": None,
                "previa_atualizado_em": "", "previa_sha256": ""}
    meta = {}
    try:
        with open(_caminho_meta(pasta_dados, estilo_id),
                  encoding="utf-8") as f:
            meta = json.load(f)
    except (OSError, ValueError):
        meta = {}
    sha = str(meta.get("sha256") or "")
    versao = sha[:12] or str(int(os.path.getmtime(caminho)))
    return {
        "tem_previa": True,
        "previa_url": f"/galeria-skill/{estilo_id}/video?v={versao}",
        "previa_origem": str(meta.get("origem") or ""),
        "previa_oficial": _previa_oficial(meta.get("origem") or ""),
        "previa_tamanho": os.path.getsize(caminho),
        "previa_atualizado_em": str(meta.get("atualizado_em") or ""),
        "previa_sha256": sha,
    }


def salvar_previa(pasta_dados: str, estilo_id: str, dados: bytes,
                  origem: str = "", enviado_por: str = "") -> dict:
    """Grava a prévia de instalação de uma skill, com origem registrada."""
    estilo_id = _estilo_exato(estilo_id)
    validar_video(dados)
    origem = str(origem or "").strip()[:MAX_ORIGEM] or \
        "Vídeo gerado na instalação da skill"
    pasta = os.path.join(pasta_dados, PASTA_PREVIAS)
    os.makedirs(pasta, exist_ok=True)
    destino = caminho_previa(pasta_dados, estilo_id)
    temporario = destino + ".tmp"
    meta = {
        "estilo": estilo_id,
        "origem": origem,
        "enviado_por": str(enviado_por or "")[:80],
        "tamanho": len(dados),
        "sha256": hashlib.sha256(dados).hexdigest(),
        "atualizado_em": datetime.now(timezone.utc).isoformat(),
    }
    with _lock:
        with open(temporario, "wb") as f:
            f.write(dados)
        os.replace(temporario, destino)
        with open(_caminho_meta(pasta_dados, estilo_id), "w",
                  encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=1)
    return info_previa(pasta_dados, estilo_id)


def listar_galeria(pasta_dados: str) -> list[dict]:
    """As 9 skills com instruções, prompt de referência e prévia."""
    saida = []
    for estilo in listar_estilos_info():
        saida.append({**estilo, **info_previa(pasta_dados, estilo["id"])})
    return saida
