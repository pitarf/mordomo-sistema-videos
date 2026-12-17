"""Narração Piper local gratuita e ajuste dos tempos dos beats.

Cada frase do plano vira um wav do Piper; a duração real da fala define
inicio_s/fim_s do beat (com respiro curto), então legenda, câmera e
transição acompanham a voz. Sem API paga, sem ElevenLabs.
"""
import math
import os
import struct
import subprocess
import wave

PROVA = os.environ.get(
    "PASTA_PROVA", os.path.expanduser("~/workspace/prova-2d-dentro-3d"))
PIPER_BIN = os.environ.get("PIPER_BIN", os.path.join(PROVA, "tools/venv/bin/piper"))
PIPER_MODELO = os.environ.get(
    "PIPER_MODELO", os.path.join(PROVA, "tools/pt_BR-faber-medium.onnx"))
RESPIRO_S = 0.18
ABERTURA_S = 0.25


class ErroNarracao(Exception):
    pass


def _ler_wav(caminho):
    with wave.open(caminho) as w:
        n, ch, fr = w.getnframes(), w.getnchannels(), w.getframerate()
        raw = w.readframes(n)
    amostras = list(struct.unpack(f"<{len(raw) // 2}h", raw))
    if ch == 2:
        amostras = [(amostras[i] + amostras[i + 1]) // 2
                    for i in range(0, len(amostras) - 1, 2)]
    return amostras, fr


def gerar_narracao(plano: dict, pasta: str, duracao_alvo: float | None = None) -> dict:
    """Gera narracao.wav em `pasta` e devolve o plano com tempos reais."""
    if not os.path.exists(PIPER_BIN) or not os.path.exists(PIPER_MODELO):
        raise ErroNarracao(
            f"Piper local não encontrado (bin={PIPER_BIN}, modelo={PIPER_MODELO}); "
            "configure PIPER_BIN/PIPER_MODELO")
    os.makedirs(pasta, exist_ok=True)
    # velocidade da fala ajustada para a duração alvo: roteiro curto não
    # vira vídeo de 35s quando pediram 60s, e roteiro longo não estoura.
    palavras = sum(len(b["frase"].split()) for b in plano["beats"])
    alvo = duracao_alvo or plano.get("duracao_alvo_s") or plano.get("duracao_s") or 60
    # Piper fala ~2,9 palavras/s em escala 1,0; mirar 96% do alvo deixa
    # espaço para respiros e abertura sem estourar a duração pedida.
    escala = 0.96 * float(alvo) * 2.9 / max(palavras, 1)
    escala = max(0.72, min(1.15, escala))
    faixas = []          # (inicio_s, amostras, fr)
    t = ABERTURA_S
    for i, beat in enumerate(plano["beats"]):
        tmp = os.path.join(pasta, f"frase-{i:02d}.wav")
        proc = subprocess.run(
            [PIPER_BIN, "-m", PIPER_MODELO, "-f", tmp,
             "--length-scale", f"{escala:.3f}", "--sentence-silence", "0.08"],
            input=beat["frase"].encode(), capture_output=True, timeout=180)
        if proc.returncode != 0 or not os.path.exists(tmp):
            raise ErroNarracao(f"Piper falhou na frase {i}: "
                               + proc.stderr.decode(errors="ignore")[-300:])
        amostras, fr = _ler_wav(tmp)
        dur = len(amostras) / fr
        beat["inicio_s"] = round(t, 2)
        beat["fim_s"] = round(t + dur + RESPIRO_S, 2)
        faixas.append((t, amostras, fr))
        t = beat["fim_s"]
    plano["duracao_s"] = round(t + 0.35, 2)

    fr = faixas[0][2]
    total = int(plano["duracao_s"] * fr)
    mix = [0.0] * total
    for inicio, amostras, _ in faixas:
        s0 = int(inicio * fr)
        for j, a in enumerate(amostras):
            if s0 + j < total:
                mix[s0 + j] += a / 32768.0 * 0.92
    pico = max(0.001, max(abs(a) for a in mix))
    ganho = min(1.0, 0.95 / pico)
    destino = os.path.join(pasta, "narracao.wav")
    with wave.open(destino, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(fr)
        w.writeframes(struct.pack(
            f"<{total}h", *[int(max(-1, min(1, a * ganho)) * 32767) for a in mix]))
    plano["narracao"] = {"arquivo": "narracao.wav", "voz": "Piper pt_BR-faber-medium (local, grátis)"}
    return plano
