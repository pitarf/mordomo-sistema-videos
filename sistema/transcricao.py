"""Transcrição local do áudio real do vídeo (faster-whisper, custo zero).

Sem rede e sem API: o modelo roda na própria máquina. No servidor o
faster-whisper vive num venv dedicado
(``/var/lib/novo-sistema-videos/transcricao/``, modelos ``base`` e
``small`` já baixados); quando o processo atual não consegue importar
``faster_whisper``, este módulo chama o Python desse venv como
subprocesso e lê o resultado em JSON. Em ambiente sem o pacote e sem
o venv (ex.: máquina de desenvolvimento), degrada graciosamente:
devolve ``status="indisponivel"`` em vez de derrubar o lote.

Contrato de :func:`transcrever_video` (nunca levanta por falta de
modelo/fala; quem chama decide o que fazer com cada status):

- ``ok``: houve fala; ``texto`` e ``segmentos`` (com timestamps por
  segmento e por palavra) vêm do áudio real.
- ``sem_fala``: o vídeo não tem trilha de áudio ou o modelo não
  detectou fala. Nada é inventado.
- ``indisponivel``: faster-whisper/modelo não encontrados localmente.
- ``erro``: arquivo ilegível ou falha inesperada (detalhe em ``detalhe``).

Variáveis de ambiente (todas opcionais):
``TRANSCRICAO_PASTA`` (padrão ``/var/lib/novo-sistema-videos/transcricao``),
``TRANSCRICAO_PYTHON`` (Python do venv), ``TRANSCRICAO_MODELO``
(caminho ou nome do modelo, sobrescreve o pedido) e
``TRANSCRICAO_MODELO_BASE`` / ``TRANSCRICAO_MODELO_SMALL`` (caminho
local de cada modelo).
"""
import json
import os
import subprocess
import sys
import tempfile

PASTA_PADRAO = "/var/lib/novo-sistema-videos/transcricao"
MODELOS = ("base", "small")
# Repositórios oficiais dos modelos convertidos, só para localizar o
# cache local (nunca para baixar: local_files_only fica sempre ligado).
_REPO_MODELO = {"base": "models--Systran--faster-whisper-base",
                "small": "models--Systran--faster-whisper-small"}

_modelos_carregados = {}


def _pasta():
    return os.environ.get("TRANSCRICAO_PASTA") or PASTA_PADRAO


def _resultado(status, detalhe="", **extra):
    base = {"status": status, "texto": "", "segmentos": [],
            "idioma": "", "duracao_s": 0.0, "modelo": "",
            "fonte": "faster-whisper-local", "custo_usd": 0.0,
            "detalhe": detalhe}
    base.update(extra)
    return base


def _tem_audio(caminho):
    """True/False pela trilha de áudio; None se o ffprobe não respondeu."""
    try:
        proc = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a",
             "-show_entries", "stream=index", "-of", "csv=p=0", caminho],
            capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.strip() != ""


def _extrair_audio(caminho, pasta_tmp):
    """WAV 16 kHz mono para o modelo; devolve o caminho ou ''."""
    destino = os.path.join(pasta_tmp, "audio-transcricao.wav")
    proc = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", caminho, "-vn",
         "-ac", "1", "-ar", "16000", destino],
        capture_output=True, text=True, timeout=900)
    if proc.returncode != 0 or not os.path.exists(destino):
        return ""
    return destino


def _caminho_modelo_local(nome):
    """Pasta local do modelo (com model.bin) ou '' se não achar.

    Procura, nesta ordem: variável de ambiente, pastas convencionais
    dentro de TRANSCRICAO_PASTA e o cache do Hugging Face (na pasta de
    transcrição ou no home). Sem rede: é só leitura de disco.
    """
    candidatos = []
    env = (os.environ.get(f"TRANSCRICAO_MODELO_{nome.upper()}")
           or os.environ.get("TRANSCRICAO_MODELO") or "")
    if env:
        candidatos.append(env)
    pasta = _pasta()
    candidatos += [os.path.join(pasta, "modelos", nome),
                   os.path.join(pasta, "models", nome),
                   os.path.join(pasta, nome),
                   os.path.join(pasta, f"modelo-{nome}"),
                   os.path.join(pasta, f"faster-whisper-{nome}")]
    repo = _REPO_MODELO.get(nome, "")
    if repo:
        for raiz in (os.path.join(pasta, "modelos"),
                     os.path.join(pasta, "huggingface", "hub"),
                     os.path.join(pasta, "hub"),
                     os.path.expanduser("~/.cache/huggingface/hub")):
            snapshots = os.path.join(raiz, repo, "snapshots")
            if os.path.isdir(snapshots):
                for versao in sorted(os.listdir(snapshots)):
                    candidatos.append(os.path.join(snapshots, versao))
    for candidato in candidatos:
        if candidato and os.path.isfile(os.path.join(candidato, "model.bin")):
            return candidato
    return ""


def _referencia_modelo(nome):
    """Caminho local do modelo, ou o nome (cache local, sem baixar)."""
    return _caminho_modelo_local(nome) or nome


def _importar_faster_whisper():
    import faster_whisper
    return faster_whisper


def _normalizar_segmentos(brutos):
    """Segmentos do faster-whisper (objetos ou dicts) -> dicts limpos.

    Descarta segmento vazio e o que o próprio modelo marca como
    provavelmente sem fala (no_speech_prob alto com confiança baixa),
    que é onde mora a alucinação em trecho de música/silêncio.
    """
    segmentos = []
    for seg in brutos or []:
        if isinstance(seg, dict):
            inicio = float(seg.get("inicio", seg.get("start", 0)) or 0)
            fim = float(seg.get("fim", seg.get("end", 0)) or 0)
            texto = str(seg.get("texto", seg.get("text", "")) or "").strip()
            palavras_brutas = seg.get("palavras") or seg.get("words") or []
            no_speech = seg.get("no_speech_prob")
            avg_logprob = seg.get("avg_logprob")
        else:
            inicio = float(getattr(seg, "start", 0) or 0)
            fim = float(getattr(seg, "end", 0) or 0)
            texto = str(getattr(seg, "text", "") or "").strip()
            palavras_brutas = getattr(seg, "words", None) or []
            no_speech = getattr(seg, "no_speech_prob", None)
            avg_logprob = getattr(seg, "avg_logprob", None)
        if not texto or fim <= inicio:
            continue
        if (no_speech is not None and float(no_speech) > 0.6
                and avg_logprob is not None and float(avg_logprob) < -1.0):
            continue
        palavras = []
        for palavra in palavras_brutas:
            if isinstance(palavra, dict):
                p_inicio = float(palavra.get("inicio",
                                             palavra.get("start", 0)) or 0)
                p_fim = float(palavra.get("fim", palavra.get("end", 0)) or 0)
                p_texto = str(palavra.get("palavra",
                                          palavra.get("word", "")) or "").strip()
                p_prob = palavra.get("probabilidade",
                                     palavra.get("probability"))
            else:
                p_inicio = float(getattr(palavra, "start", 0) or 0)
                p_fim = float(getattr(palavra, "end", 0) or 0)
                p_texto = str(getattr(palavra, "word", "") or "").strip()
                p_prob = getattr(palavra, "probability", None)
            if p_texto and p_fim > p_inicio:
                palavras.append({
                    "inicio": round(p_inicio, 3), "fim": round(p_fim, 3),
                    "palavra": p_texto,
                    "probabilidade": (round(float(p_prob), 3)
                                      if p_prob is not None else None)})
        segmentos.append({"inicio": round(inicio, 3), "fim": round(fim, 3),
                          "texto": texto, "palavras": palavras})
    return segmentos


def _carregar_wav(caminho):
    """WAV 16kHz mono 16-bit -> array float32, sem depender do PyAV.

    O PyAV do venv do servidor é incompatível com o faster-whisper
    instalado (metadata_errors), então o áudio já extraído pelo
    ffmpeg entra como array, que o modelo aceita direto.
    """
    import wave
    import numpy as np
    with wave.open(caminho, "rb") as w:
        quadros = w.readframes(w.getnframes())
        canais = w.getnchannels()
    dados = np.frombuffer(quadros, dtype=np.int16).astype(np.float32)
    if canais > 1:
        dados = dados.reshape(-1, canais).mean(axis=1)
    return dados / 32768.0


def _transcrever_com_modelo(audio, referencia, nome_modelo, idioma):
    """Roda o faster-whisper neste processo. Levanta se indisponível."""
    faster_whisper = _importar_faster_whisper()
    chave = (referencia, nome_modelo)
    modelo = _modelos_carregados.get(chave)
    if modelo is None:
        modelo = faster_whisper.WhisperModel(
            referencia, device="cpu", compute_type="int8",
            local_files_only=True)
        _modelos_carregados[chave] = modelo
    segmentos_brutos, info = modelo.transcribe(
        _carregar_wav(audio), language=idioma or None, beam_size=5,
        word_timestamps=True, vad_filter=True,
        condition_on_previous_text=False)
    segmentos = _normalizar_segmentos(list(segmentos_brutos))
    return segmentos, {
        "idioma": getattr(info, "language", "") or idioma or "",
        "duracao_s": float(getattr(info, "duration", 0) or 0)}


# Worker executado pelo Python do venv dedicado do servidor. Recebe
# áudio, referência do modelo e idioma; imprime um JSON por stdout.
_CODIGO_WORKER = r"""
import json, sys, wave
import numpy as np
audio, referencia, idioma = sys.argv[1], sys.argv[2], sys.argv[3]
with wave.open(audio, "rb") as w:
    quadros = w.readframes(w.getnframes()); canais = w.getnchannels()
dados = np.frombuffer(quadros, dtype=np.int16).astype(np.float32)
if canais > 1:
    dados = dados.reshape(-1, canais).mean(axis=1)
dados = dados / 32768.0
from faster_whisper import WhisperModel
modelo = WhisperModel(referencia, device="cpu", compute_type="int8",
                      local_files_only=True)
segmentos, info = modelo.transcribe(
    dados, language=idioma or None, beam_size=5, word_timestamps=True,
    vad_filter=True, condition_on_previous_text=False)
saida = {"segmentos": [], "idioma": getattr(info, "language", "") or "",
         "duracao_s": float(getattr(info, "duration", 0) or 0)}
for seg in segmentos:
    saida["segmentos"].append({
        "inicio": seg.start, "fim": seg.end, "texto": seg.text,
        "no_speech_prob": getattr(seg, "no_speech_prob", None),
        "avg_logprob": getattr(seg, "avg_logprob", None),
        "palavras": [{"inicio": p.start, "fim": p.end, "palavra": p.word,
                      "probabilidade": getattr(p, "probability", None)}
                     for p in (seg.words or [])]})
print(json.dumps(saida, ensure_ascii=False))
"""


def _python_venv():
    """Python do venv de transcrição do servidor, ou ''."""
    candidatos = []
    env = os.environ.get("TRANSCRICAO_PYTHON") or ""
    if env:
        candidatos.append(env)
    pasta = _pasta()
    candidatos += [os.path.join(pasta, "bin", "python"),
                   os.path.join(pasta, "venv", "bin", "python"),
                   os.path.join(pasta, ".venv", "bin", "python")]
    for candidato in candidatos:
        # O python do venv costuma ser symlink para o python do
        # sistema; o que distingue é o pyvenv.cfg ao lado da pasta bin.
        if candidato and os.path.isfile(candidato) \
                and os.access(candidato, os.X_OK) \
                and os.path.isfile(os.path.join(
                    os.path.dirname(os.path.dirname(candidato)),
                    "pyvenv.cfg")):
            return candidato
    return ""


def _transcrever_via_venv(audio, referencia, idioma):
    """Subprocesso no venv dedicado. Levanta RuntimeError se falhar."""
    python = _python_venv()
    if not python:
        raise RuntimeError("venv de transcrição não encontrado")
    env = dict(os.environ)
    # Sem rede por construção: modelo só do disco/cache local.
    env["HF_HUB_OFFLINE"] = "1"
    env["TRANSFORMERS_OFFLINE"] = "1"
    proc = subprocess.run(
        [python, "-c", _CODIGO_WORKER, audio, referencia, idioma or ""],
        capture_output=True, text=True, timeout=1800, env=env)
    if proc.returncode != 0:
        raise RuntimeError("worker de transcrição falhou: "
                           + (proc.stderr or "")[-300:])
    dados = json.loads(proc.stdout.strip().splitlines()[-1])
    segmentos = _normalizar_segmentos(dados.get("segmentos"))
    return segmentos, {"idioma": dados.get("idioma") or idioma or "",
                       "duracao_s": float(dados.get("duracao_s") or 0)}


def transcrever_video(caminho, modelo="base", idioma="pt", pasta_tmp=None):
    """Transcreve o áudio real do vídeo, localmente e sem custo.

    ``modelo``: ``base`` (padrão, rápido) ou ``small`` (mais preciso).
    ``idioma``: ``pt`` por padrão; ``auto``/vazio deixa o modelo detectar.
    """
    nome_modelo = modelo if modelo in MODELOS else "base"
    idioma = "" if (idioma or "").strip().lower() in ("", "auto") \
        else idioma.strip().lower()
    if not caminho or not os.path.exists(caminho):
        return _resultado("erro", "arquivo não encontrado",
                          modelo=nome_modelo)
    tem_audio = _tem_audio(caminho)
    if tem_audio is False:
        return _resultado("sem_fala", "vídeo sem trilha de áudio",
                          modelo=nome_modelo)
    referencia = _referencia_modelo(nome_modelo)
    pasta_tmp = pasta_tmp or tempfile.mkdtemp(prefix="transcricao-")
    os.makedirs(pasta_tmp, exist_ok=True)
    try:
        audio = _extrair_audio(caminho, pasta_tmp)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return _resultado("erro", f"não consegui extrair o áudio: {exc}",
                          modelo=nome_modelo)
    if not audio:
        # Sem áudio extraível: se o ffprobe nem viu trilha, é sem fala;
        # senão é falha de leitura, declarada como erro.
        status = "sem_fala" if tem_audio is False else "erro"
        return _resultado(status, "não consegui extrair o áudio do vídeo",
                          modelo=nome_modelo)
    erros = []
    # 1) neste processo, se o pacote estiver instalado aqui;
    # 2) no venv dedicado do servidor, via subprocesso.
    for tentativa in (_transcrever_com_modelo, _transcrever_via_venv):
        try:
            if tentativa is _transcrever_com_modelo:
                segmentos, meta = tentativa(audio, referencia, nome_modelo,
                                            idioma)
            else:
                segmentos, meta = tentativa(audio, referencia, idioma)
            break
        except Exception as exc:  # ImportError, modelo ausente, worker...
            erros.append(f"{tentativa.__name__}: {exc}")
    else:
        return _resultado(
            "indisponivel",
            "faster-whisper local indisponível (" + "; ".join(erros)[:300] + ")",
            modelo=nome_modelo)
    texto = " ".join(seg["texto"] for seg in segmentos).strip()
    if not texto:
        return _resultado("sem_fala", "nenhuma fala detectada no áudio",
                          modelo=nome_modelo, idioma=meta["idioma"],
                          duracao_s=meta["duracao_s"])
    return _resultado("ok", "fala transcrita do áudio real (local)",
                      texto=texto, segmentos=segmentos,
                      idioma=meta["idioma"], duracao_s=meta["duracao_s"],
                      modelo=nome_modelo)


def _tempo_srt(segundos):
    segundos = max(0.0, float(segundos))
    horas = int(segundos // 3600)
    minutos = int(segundos % 3600 // 60)
    resto = segundos % 60
    return f"{horas:02d}:{minutos:02d}:{resto:06.3f}".replace(".", ",")


def segmentos_para_srt(segmentos, velocidade=1.0):
    """SRT dos segmentos; velocidade > 1 encurta os tempos (vídeo 1.02x)."""
    velocidade = float(velocidade or 1.0) or 1.0
    blocos = []
    for i, seg in enumerate(segmentos or [], 1):
        texto = str(seg.get("texto") or "").strip()
        if not texto:
            continue
        blocos.append(
            f"{len(blocos) + 1}\n"
            f"{_tempo_srt(seg['inicio'] / velocidade)} --> "
            f"{_tempo_srt(seg['fim'] / velocidade)}\n{texto}\n")
    return "\n".join(blocos)
