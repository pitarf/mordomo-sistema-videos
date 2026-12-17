"""Música e efeitos sintetizados, mix travado a 50% do nível da voz.

Incorporado da skill cartoon-audio-short: cama musical e SFX por evento
sentam a -6 dB do RMS gated da voz, picos de SFX limitados a 0,7x o pico
da voz, um único ganho linear + limitador de pico no mix final e loudness
consistente. Níveis medidos são devolvidos para o QA registrar no plano.
Tudo sintetizado localmente, custo zero, sem ElevenLabs.
"""
import math
import os
import random
import struct
import wave

# progressão alegre em dó maior (Hz): C F Am G
PROGRESSAO = [(130.81, 164.81, 196.00), (174.61, 220.00, 261.63),
              (110.00, 130.81, 164.81), (98.00, 123.47, 146.83)]
BPM = 112.0


def _ler_wav(caminho):
    with wave.open(caminho) as w:
        n, ch, fr = w.getnframes(), w.getnchannels(), w.getframerate()
        raw = w.readframes(n)
    amostras = [a / 32768.0 for a in struct.unpack(f"<{len(raw) // 2}h", raw)]
    if ch == 2:
        amostras = [(amostras[i] + amostras[i + 1]) / 2
                    for i in range(0, len(amostras) - 1, 2)]
    return amostras, fr


def _gravar_wav(caminho, amostras, fr):
    with wave.open(caminho, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(fr)
        w.writeframes(struct.pack(
            f"<{len(amostras)}h",
            *[int(max(-1, min(1, a)) * 32767) for a in amostras]))


def rms_gated(amostras, fr):
    """RMS só dos trechos com voz (janelas de 50ms acima de -45 dBFS)."""
    janela = max(1, int(fr * 0.05))
    soma, conta = 0.0, 0
    for i in range(0, len(amostras) - janela, janela):
        seg = amostras[i:i + janela]
        r = math.sqrt(sum(a * a for a in seg) / janela)
        if r > 0.0056:  # -45 dBFS
            soma += r * r; conta += 1
    if not conta:
        return math.sqrt(sum(a * a for a in amostras) / max(1, len(amostras)))
    return math.sqrt(soma / conta)


def _rms(amostras):
    return math.sqrt(sum(a * a for a in amostras) / max(1, len(amostras)))


def _musica(total, fr, duracao, t_virada):
    """Loop marchinha sintetizado; para na virada e vira drone grave."""
    out = [0.0] * total
    batida = 60.0 / BPM
    compasso = batida * 4
    rnd = random.Random(42)
    for j in range(total):
        t = j / fr
        env = min(1.0, t / 0.8, max(0.0, (duracao - t) / 1.0))
        if t >= t_virada:  # sting já tocou; drone baixo até o fim
            out[j] = env * 0.5 * (math.sin(2 * math.pi * 65.41 * t)
                                  + 0.5 * math.sin(2 * math.pi * 98.0 * t))
            continue
        acorde = PROGRESSAO[int(t / compasso) % len(PROGRESSAO)]
        pos_batida = (t % batida) / batida
        pos_compasso = t % compasso
        v = 0.0
        # baixo pulsado na raiz
        v += 0.55 * math.sin(2 * math.pi * acorde[0] / 2 * t) * math.exp(-3 * pos_batida)
        # acorde dedilhado
        for k, f in enumerate(acorde):
            fase = (pos_compasso - k * batida / 2) % compasso
            if fase < batida:
                v += 0.22 * math.sin(2 * math.pi * f * 2 * t) * math.exp(-6 * fase / batida)
        # bumbo e caixa sintetizados
        if pos_batida < 0.12:
            v += 0.7 * math.sin(2 * math.pi * (90 - 300 * pos_batida) * t) * (1 - pos_batida / 0.12)
        if int(t / batida) % 2 == 1 and pos_batida < 0.08:
            v += 0.35 * (rnd.random() * 2 - 1) * (1 - pos_batida / 0.08)
        out[j] = env * v
    return out


def _evento_sfx(tipo, fr):
    """Um efeito sintetizado curto, determinístico."""
    rnd = random.Random(hash(tipo) & 0xffff)
    if tipo == "whoosh":
        n = int(fr * 0.45); out = []; ultimo = 0.0
        for j in range(n):
            u = j / n
            ultimo = ultimo * (0.92 - 0.5 * u) + (rnd.random() * 2 - 1) * 0.5
            out.append(ultimo * math.sin(math.pi * u) ** 2)
        return out
    if tipo == "impacto":
        n = int(fr * 0.5); out = []
        for j in range(n):
            t = j / fr; u = j / n
            out.append((math.sin(2 * math.pi * (70 - 60 * u) * t)
                        + 0.5 * (rnd.random() * 2 - 1) * math.exp(-18 * u))
                       * math.exp(-7 * u))
        return out
    if tipo == "sting":
        n = int(fr * 1.1); out = []
        for j in range(n):
            t = j / fr; u = j / n
            out.append((math.sin(2 * math.pi * 55 * t)
                        + 0.7 * math.sin(2 * math.pi * 82.4 * t)
                        + 0.4 * math.sin(2 * math.pi * 110 * t)) * math.exp(-3.2 * u))
        return out
    if tipo == "ting":
        n = int(fr * 0.6)
        return [math.sin(2 * math.pi * 1568 * j / fr) * math.exp(-9 * j / n)
                + 0.5 * math.sin(2 * math.pi * 2093 * j / fr) * math.exp(-12 * j / n)
                for j in range(n)]
    if tipo == "splash":
        n = int(fr * 0.7); out = []; ultimo = 0.0
        for j in range(n):
            u = j / n
            ultimo = ultimo * 0.86 + (rnd.random() * 2 - 1) * 0.45
            out.append(ultimo * math.sin(math.pi * min(1, u * 1.3)) * math.exp(-2.5 * u))
        return out
    if tipo == "rumble":
        n = int(fr * 1.2); out = []; ultimo = 0.0
        for j in range(n):
            u = j / n
            ultimo = ultimo * 0.97 + (rnd.random() * 2 - 1) * 0.3
            out.append((ultimo + 0.6 * math.sin(2 * math.pi * 42 * j / fr))
                       * math.sin(math.pi * u))
        return out
    if tipo == "pop":
        n = int(fr * 0.18)
        return [math.sin(2 * math.pi * (500 + 900 * j / n) * j / fr)
                * math.exp(-14 * j / n) for j in range(n)]
    return []


def _tipo_evento(beat):
    texto = (beat.get("frase", "") + " " + beat.get("acao", "")).lower()
    if any(p in texto for p in ("despenca", "cai", "cair", "bate", "colid",
                                 "explode", "desaba", "quebra", "aterra")):
        return "impacto"
    if any(p in texto for p in ("oceano", "água", "agua", "mar ", "onda",
                                 "inunda", "mergulha", "chuva")):
        return "splash"
    if any(p in texto for p in ("terremoto", "treme", "erupç", "vulcão",
                                 "vulcao", "rugido")):
        return "rumble"
    if any(p in texto for p in ("descobre", "revela", "segredo", "brilha",
                                 "tesouro", "coroa")):
        return "ting"
    return "whoosh"


def gerar_trilha(plano: dict, pasta: str, voz_wav: str) -> dict:
    """Mix voz + música + SFX a -6 dB; grava audio-final.wav e mede."""
    voz, fr = _ler_wav(voz_wav)
    duracao = float(plano.get("duracao_s") or len(voz) / fr)
    total = int(duracao * fr)
    voz = (voz + [0.0] * total)[:total]
    beats = plano.get("beats") or []
    t_virada = duracao * 0.75
    for b in beats:  # virada = beat que começa perto de 75%
        if b.get("inicio_s", 0) >= duracao * 0.7:
            t_virada = float(b["inicio_s"]); break

    musica = _musica(total, fr, duracao, t_virada)
    sfx = [0.0] * total
    eventos = []
    for b in beats:
        tipo = _tipo_evento(b)
        inicio = max(0.0, float(b.get("inicio_s", 0)) - 0.05)
        eventos.append({"beat": b.get("indice"), "tipo": tipo,
                        "tempo_s": round(inicio, 2)})
        som = _evento_sfx(tipo, fr)
        s0 = int(inicio * fr)
        for j, a in enumerate(som):
            if s0 + j < total:
                sfx[s0 + j] += a
    # sting na virada, música para e drone continua
    som = _evento_sfx("sting", fr)
    s0 = int(t_virada * fr)
    for j, a in enumerate(som):
        if s0 + j < total:
            sfx[s0 + j] += a
    eventos.append({"beat": None, "tipo": "sting-virada",
                    "tempo_s": round(t_virada, 2)})

    voz_rms = rms_gated(voz, fr) or 0.1
    voz_pico = max(0.001, max(abs(a) for a in voz))
    alvo = voz_rms / 2.0  # -6 dB, metade do nível da voz
    g_musica = alvo / max(1e-6, _rms(musica))
    musica = [a * g_musica for a in musica]
    g_sfx = alvo / max(1e-6, _rms(sfx))
    sfx = [a * g_sfx for a in sfx]
    pico_sfx = max(0.001, max(abs(a) for a in sfx))
    if pico_sfx > 0.7 * voz_pico:
        sfx = [a * (0.7 * voz_pico / pico_sfx) for a in sfx]

    mix = [v + m + s for v, m, s in zip(voz, musica, sfx)]
    # um ganho linear para loudness consistente (~-16 dBFS RMS) + limitador
    ganho = 0.158 / max(1e-6, _rms(mix))
    ganho = max(0.4, min(2.5, ganho))
    final = []
    for a in mix:
        x = a * ganho
        if abs(x) > 0.89:  # limitador de pico em -1 dBFS, suave
            x = math.copysign(0.89 + 0.11 * math.tanh((abs(x) - 0.89) / 0.11), x)
        final.append(x)

    destino = os.path.join(pasta, "audio-final.wav")
    _gravar_wav(destino, final, fr)
    _gravar_wav(os.path.join(pasta, "musica.wav"), musica, fr)
    _gravar_wav(os.path.join(pasta, "sfx.wav"), sfx, fr)

    def db(r):
        return round(20 * math.log10(max(1e-9, r / voz_rms)), 2)
    niveis = {
        "voz_rms_gated_dbfs": round(20 * math.log10(max(1e-9, voz_rms)), 2),
        "musica_vs_voz_db": db(_rms(musica)),
        "sfx_vs_voz_db": db(_rms(sfx)),
        "sfx_pico_vs_voz": round(max(abs(a) for a in sfx) / voz_pico, 3),
        "mix_rms_dbfs": round(20 * math.log10(max(1e-9, _rms(final))), 2),
        "mix_pico_dbfs": round(20 * math.log10(max(1e-9, max(abs(a) for a in final))), 2),
        "eventos": eventos,
    }
    plano["audio"] = {"arquivo": "audio-final.wav", "niveis": niveis,
                      "regra": "música e SFX a 50% do nível da voz (-6 dB RMS gated)"}
    return niveis
