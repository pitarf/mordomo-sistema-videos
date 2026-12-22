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
import re
import subprocess
import threading
import unicodedata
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


def caminho_poster(pasta_dados: str, estilo_id: str) -> str:
    """Poster JPG da prévia, ao lado do vídeo e fora do git."""
    return os.path.join(pasta_dados, PASTA_PREVIAS,
                        _estilo_exato(estilo_id) + ".jpg")


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize(
        "NFKD", str(texto or "").lower())
        if not unicodedata.combining(c))


# Origens gravadas pelo back end vieram sem acento ("video de
# instalacao/teste confirmado por Rafael"). A origem gravada não
# muda, é ela que distingue oficial de prova; só a exibição ganha
# os acentos do pt-BR.
_ACENTOS_EXIBICAO = {
    "video": "vídeo", "videos": "vídeos",
    "instalacao": "instalação", "confirmacao": "confirmação",
    "previa": "prévia", "previas": "prévias",
    "animacao": "animação", "descricao": "descrição",
    "versao": "versão", "cafe": "café", "ultima": "última",
    "nao": "não", "apos": "após", "tambem": "também",
}


def origem_exibicao(origem: str) -> str:
    """Origem com acentos para a tela, sem tocar na gravada."""
    def trocar(m):
        palavra = m.group(0)
        corrigida = _ACENTOS_EXIBICAO.get(palavra.lower())
        if not corrigida:
            return palavra
        if palavra[:1].isupper():
            return corrigida[:1].upper() + corrigida[1:]
        return corrigida

    return re.sub(r"[A-Za-z]+", trocar, str(origem or ""))


def _previa_oficial(origem: str) -> bool:
    """Oficial só com origem de instalação confirmada.

    "video de instalacao/teste confirmado por Rafael" é oficial: a
    confirmação do Rafael é justamente o que marca. Prova/teste
    aguardando confirmação continua não oficial. A versão antiga
    tratava qualquer "confirma"/"teste" como negativo e marcava os
    6 oficiais confirmados como prova.
    """
    texto = _sem_acento(origem)
    if "instala" not in texto:
        return False
    if any(marca in texto for marca in (
            "aguardando", "sem confirmacao", "nao confirmad",
            "nao oficial")):
        return False
    confirmado_rafael = bool(re.search(
        r"confirmad[oa]\s+(?:por|pelo)\s+rafael", texto))
    if ("prova" in texto or "teste" in texto) \
            and not confirmado_rafael:
        return False
    return True


def _duracao_video(caminho: str) -> float:
    try:
        proc = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries",
             "format=duration", "-of", "csv=p=0", caminho],
            capture_output=True, text=True, timeout=30)
        return max(0.0, float((proc.stdout or "0").strip() or 0))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return 0.0


def _brilho_frame(caminho: str, instante: float) -> dict | None:
    """Brilho médio e faixa do frame, via signalstats do ffmpeg."""
    try:
        proc = subprocess.run(
            ["ffmpeg", "-v", "info", "-ss", f"{instante:.3f}",
             "-i", caminho, "-frames:v", "1", "-vf",
             "signalstats,metadata=print", "-f", "null", "-"],
            capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    valores = {}
    for nome in ("YAVG", "YMIN", "YMAX"):
        m = re.search(rf"lavfi\.signalstats\.{nome}=([\d.]+)",
                      proc.stderr or "")
        if m:
            valores[nome] = float(m.group(1))
    if "YAVG" not in valores:
        return None
    return {"instante": instante, "yavg": valores["YAVG"],
            "faixa": valores.get("YMAX", 0) - valores.get("YMIN", 0)}


def _instante_poster(caminho: str) -> dict | None:
    """Frame representativo: pula começo preto (ex.: A4).

    Testa instantes ao longo do vídeo e fica com o primeiro frame
    com brilho e contraste de cena de verdade; se nenhum passar,
    usa o de maior brilho combinado. Nunca inventa imagem: o
    poster sai sempre do próprio arquivo da prévia.
    """
    duracao = _duracao_video(caminho)
    if duracao > 1:
        fracoes = (0.04, 0.10, 0.18, 0.30, 0.45, 0.60, 0.75, 0.88)
        instantes = [min(duracao - 0.1, max(0.1, duracao * f))
                     for f in fracoes]
    else:
        instantes = [0.0]
    candidatos = []
    for instante in instantes:
        brilho = _brilho_frame(caminho, instante)
        if not brilho:
            continue
        candidatos.append(brilho)
        if brilho["yavg"] >= 24 and brilho["faixa"] >= 40:
            return brilho
    if not candidatos:
        return None
    return max(candidatos,
               key=lambda b: b["yavg"] + min(b["faixa"], 120) / 4)


def gerar_poster(pasta_dados: str, estilo_id: str) -> dict:
    """Gera o poster JPG da prévia existente, sem reenviar o vídeo."""
    estilo_id = _estilo_exato(estilo_id)
    video = caminho_previa(pasta_dados, estilo_id)
    poster = caminho_poster(pasta_dados, estilo_id)
    if not os.path.isfile(video) or os.path.getsize(video) == 0:
        return {"estilo": estilo_id, "poster": False,
                "motivo": "sem vídeo de prévia"}
    escolha = _instante_poster(video)
    if escolha is None:
        return {"estilo": estilo_id, "poster": False,
                "motivo": "ffmpeg não leu frame do vídeo"}
    temporario = poster + ".tmp.jpg"
    try:
        proc = subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-ss",
             f"{escolha['instante']:.3f}", "-i", video,
             "-frames:v", "1", "-vf",
             "scale='min(540,iw)':-2", "-q:v", "3", temporario],
            capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"estilo": estilo_id, "poster": False,
                "motivo": f"ffmpeg falhou: {e}"}
    if proc.returncode != 0 or not os.path.isfile(temporario) \
            or os.path.getsize(temporario) == 0:
        return {"estilo": estilo_id, "poster": False,
                "motivo": "ffmpeg não gerou o poster"}
    with _lock:
        os.replace(temporario, poster)
    return {"estilo": estilo_id, "poster": True,
            "instante": round(escolha["instante"], 2),
            "brilho": round(escolha["yavg"], 1),
            "tamanho": os.path.getsize(poster)}


def backfill_posters(pasta_dados: str) -> dict:
    """Poster para toda prévia já registrada, sem reenviar vídeo."""
    resultado = {}
    for estilo_id in ESTILOS:
        if os.path.isfile(caminho_previa(pasta_dados, estilo_id)):
            resultado[estilo_id] = gerar_poster(pasta_dados, estilo_id)
    return resultado


def backfill_oficiais(pasta_dados: str) -> dict:
    """Grava previa_oficial nos metadados já subidos, sem reenviar.

    Só marca a partir da origem já registrada: instalação
    confirmada pelo Rafael vira oficial, prova aguardando
    confirmação fica não oficial. Arquivo de vídeo não é tocado.
    """
    resultado = {}
    for estilo_id in ESTILOS:
        caminho = _caminho_meta(pasta_dados, estilo_id)
        try:
            with open(caminho, encoding="utf-8") as f:
                meta = json.load(f)
        except (OSError, ValueError):
            continue
        oficial = _previa_oficial(meta.get("origem") or "")
        resultado[estilo_id] = oficial
        if meta.get("previa_oficial") is not oficial:
            meta["previa_oficial"] = oficial
            with _lock:
                with open(caminho, "w", encoding="utf-8") as f:
                    json.dump(meta, f, ensure_ascii=False, indent=1)
    return resultado


def info_previa(pasta_dados: str, estilo_id: str) -> dict:
    """Estado da prévia de uma skill, sem expor caminho do servidor."""
    estilo_id = _estilo_exato(estilo_id)
    caminho = caminho_previa(pasta_dados, estilo_id)
    if not os.path.isfile(caminho) or os.path.getsize(caminho) == 0:
        return {"tem_previa": False, "previa_url": None,
                "previa_poster_url": None,
                "previa_origem": "", "previa_origem_exibicao": "",
                "previa_oficial": False,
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
    poster = caminho_poster(pasta_dados, estilo_id)
    tem_poster = os.path.isfile(poster) and os.path.getsize(poster) > 0
    return {
        "tem_previa": True,
        "previa_url": f"/galeria-skill/{estilo_id}/video?v={versao}",
        "previa_poster_url": (
            f"/galeria-skill/{estilo_id}/poster?v={versao}"
            if tem_poster else None),
        "previa_origem": str(meta.get("origem") or ""),
        "previa_origem_exibicao": origem_exibicao(
            meta.get("origem") or ""),
        "previa_oficial": (meta["previa_oficial"]
                           if isinstance(meta.get("previa_oficial"),
                                         bool)
                           else _previa_oficial(
                               meta.get("origem") or "")),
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
        "previa_oficial": _previa_oficial(origem),
        "enviado_por": str(enviado_por or "")[:80],
        "tamanho": len(dados),
        "sha256": hashlib.sha256(dados).hexdigest(),
        "atualizado_em": datetime.now(timezone.utc).isoformat(),
    }
    with _lock:
        with open(temporario, "wb") as f:
            f.write(dados)
        os.replace(temporario, destino)
        # Poster do vídeo anterior não pode fingir ser deste.
        try:
            os.remove(caminho_poster(pasta_dados, estilo_id))
        except OSError:
            pass
        with open(_caminho_meta(pasta_dados, estilo_id), "w",
                  encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=1)
    # Poster do próprio arquivo, pulando começo preto. Falha aqui
    # não derruba o upload: a galeria mostra sem poster e o
    # backfill tenta de novo.
    gerar_poster(pasta_dados, estilo_id)
    return info_previa(pasta_dados, estilo_id)


def listar_galeria(pasta_dados: str) -> list[dict]:
    """As 13 skills com instruções, prompt de referência e prévia."""
    saida = []
    for estilo in listar_estilos_info():
        saida.append({**estilo, **info_previa(pasta_dados, estilo["id"])})
    return saida
