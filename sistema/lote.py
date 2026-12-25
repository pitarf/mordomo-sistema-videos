"""Editor em lote (parte 2): vídeos enviados pelo usuário, edição em massa.

Fluxo estilo Fábrica de Reels, sem baixar nada de terceiros: o usuário
envia os arquivos dele (até 50 por lote) e o sistema, localmente com
ffmpeg (custo zero, sem API):

1. detecta bordas pretas/brancas (cropdetect em vários pontos do vídeo,
   incluindo versão invertida para borda branca) e mostra a prévia do
   corte; ajuste manual simples por item (x,y,largura,altura) sobrescreve;
2. monta o quadro final (9:16 por padrão) com fundo (cor, desfocado ou
   preencher), headline individual por vídeo, overlay de perfil
   (foto redonda, nome, @, selo opcional), rodapé padrão e @ marca
   d'água opcional;
3. anti-duplicidade opcional: velocidade (1.02x padrão), espelhar e
   limpar metadados. São transformações no arquivo, sem promessa de
   furar detecção de nenhuma plataforma;
4. transcreve o áudio real de cada vídeo localmente (faster-whisper,
   sistema/transcricao.py), grava a transcrição no item, gera a
   descrição do post pelo conteúdo falado e, se ligado na config,
   queima legenda sincronizada com a fala no vídeo editado;
5. processa todos em sequência, gera prévia antes/depois por item e
   ZIP final (montado na camada web).

Tudo local. Nenhuma rede, nenhum gasto: a transcrição é o modelo
rodando na própria máquina, e sem fala/modelo o item declara isso em
vez de inventar texto (a caption importada do Garimpo não vira
transcrição nem descrição).
"""
import json
import os
import re
import statistics
import subprocess
import textwrap
import unicodedata

from .parte2 import normalizar_arroba, palavras_chave
from .transcricao import segmentos_para_srt, transcrever_video

MAX_VIDEOS_LOTE = 50
MAX_FOTO_BYTES = 20 * 1024 * 1024
MAX_VIDEO_BYTES = 500 * 1024 * 1024
EXTENSOES_VIDEO = (".mp4", ".mov", ".mkv", ".webm", ".m4v")
EXTENSOES_FOTO = (".jpg", ".jpeg", ".png", ".webp")
EXTENSOES_MIDIA = EXTENSOES_VIDEO + EXTENSOES_FOTO


def tipo_midia(nome="", dados=None, caminho="", estrito=False):
    """Foto ou vídeo pelo conteúdo, não só pela extensão."""
    cab = b""
    if dados is not None:
        cab = bytes(dados[:64])
    elif caminho and os.path.exists(caminho):
        with open(caminho, "rb") as f:
            cab = f.read(64)
    if cab.startswith(b"\xff\xd8\xff") or cab.startswith(b"\x89PNG\r\n\x1a\n") or (cab[:4] == b"RIFF" and cab[8:12] == b"WEBP"):
        return "foto"
    if len(cab) >= 12 and cab[4:8] == b"ftyp":
        return "video"
    if cab.startswith(b"\x1a\x45\xdf\xa3"):
        return "video"
    if estrito:
        return ""
    ext = os.path.splitext(nome or caminho)[1].lower()
    if ext in EXTENSOES_FOTO:
        return "foto"
    if ext in EXTENSOES_VIDEO:
        return "video"
    return ""


def validar_midia(nome, dados):
    """Valida conteúdo e tamanho. Devolve foto/video ou erro simples."""
    tipo = tipo_midia(nome, dados, estrito=True)
    ext = os.path.splitext(nome or "")[1].lower()
    if not dados:
        raise ValueError(f"{nome}: arquivo vazio. Envie uma foto ou um vídeo.")
    if tipo == "foto":
        if ext not in EXTENSOES_FOTO:
            raise ValueError(f"{nome}: parece foto, mas a extensão não é JPG, PNG ou WebP.")
        if len(dados) > MAX_FOTO_BYTES:
            raise ValueError(f"{nome}: foto grande demais. O limite é 20 MB por foto.")
        return tipo
    if tipo == "video":
        if ext not in EXTENSOES_VIDEO:
            raise ValueError(f"{nome}: parece vídeo, mas a extensão não é MP4, MOV, MKV ou WebM.")
        if len(dados) > MAX_VIDEO_BYTES:
            raise ValueError(f"{nome}: vídeo grande demais. O limite é 500 MB por vídeo.")
        return tipo
    raise ValueError(f"{nome}: não reconheci como foto nem vídeo. Envie JPG, PNG, WebP, MP4, MOV, MKV ou WebM.")


FONTES = ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
          "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
          "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")

# Fontes do Criador de Overlay / título / inferior (aba Fonte dos prints).
FONTES_NOMEADAS = {
    "padrao": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "leve": "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "serifada": "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "mono": "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
}


def _fonte(nome: str = "padrao") -> str:
    caminho = FONTES_NOMEADAS.get(nome or "padrao", "")
    if caminho and os.path.exists(caminho):
        return caminho
    for caminho in FONTES:
        if os.path.exists(caminho):
            return caminho
    return ""


def _rodar(cmd, timeout=900):
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg falhou: " + (proc.stderr or "")[-400:])
    return proc


# -- configuração ----------------------------------------------------------

def config_padrao() -> dict:
    # Layout dos prints da Fábrica de Reels: canvas vertical claro novo
    # em volta do vídeo enviado. Topo: foto redonda + nome + selo + @;
    # headline abaixo do perfil; vídeo no meio sem bordas; rodapé
    # sobre a parte baixa do vídeo.
    return {
        "largura": 1080, "altura": 1920,
        "fundo": "cor",            # cor | imagem | desfocado | preencher
        "cor_fundo": "white",
        "imagem_fundo": "",        # caminho local da arte de fundo
        "cor_texto": "black",
        "remover_bordas": True,
        # Aba Bordas: zoom e posição do vídeo dentro do canvas
        "zoom": 100,               # %
        "pos_x": 50,               # % (recorte horizontal quando sobra)
        "pos_y": 50,               # % (recorte vertical quando sobra)
        # Aba Título: 1 headline por vídeo
        "headline": True,
        "titulo_tamanho": 19,
        "titulo_pos_x": 50,        # %
        "titulo_pos_y": 13,        # % da altura (abaixo do perfil)
        "titulo_contorno": False,
        "titulo_fundo": False,
        # Aba Inferior: texto padrão em todos, sobre o vídeo
        "rodape": "link na bio!",
        "inferior_tamanho": 35,
        "inferior_pos_x": 50,      # %
        "inferior_pos_y": 0,       # 0 = automático sobre o vídeo; % fixa
        "inferior_contorno": True,
        "inferior_fundo": False,
        "inferior_cor": "white",
        # Aba Overlay: Criador de Overlay (perfil)
        "perfil": True,
        "nome_perfil": "",
        "arroba": "",
        "cor_nome": "",            # vazio = cor_texto
        "cor_arroba": "#707070",
        "alinhamento": "esquerda",  # esquerda | centro | direita
        "fonte": "padrao",         # padrao | leve | serifada | mono
        "selo": False,
        "marca_dagua": False,
        "marca_pos_x": 6,          # % da largura (arrastável no preview)
        "marca_pos_y": 88,         # % da altura (arrastável no preview)
        "marca_tamanho": 34,       # referência em 1000px de largura
        "marca_cor": "#ffffff",    # cor do @ sobre foto ou vídeo
        "marca_fundo": "",         # cor da caixa de fundo do @ (vazio = sem fundo)
        "espelhar": False,         # inverter vídeo horizontalmente (hflip)
        "modo_limpo": False,       # pular canvas/bordas e só limpar metadados
        "logo": "",                # caminho local da logo própria
        "logo_pos_x": 84,          # % (centro da logo)
        "logo_pos_y": 8,           # % (centro da logo)
        "logo_tamanho": 16,        # % da largura do canvas
        # Canais de destino dele: variação legítima por canal
        # [{nome, arroba, nome_perfil, cor_fundo, cor_texto, rodape,
        #   headline}] — vazio = um canal só, a config da tela.
        "canais": [],
        # Aba Legendas: headline queimada como legenda (sem transcrição)
        "legendas": False,
        "legenda_tamanho": 30,
        "legenda_pos_y": 78,       # %
        # Transcrição do áudio real + legenda sincronizada com a fala.
        # legenda_tamanho/legenda_pos_y valem para as duas legendas.
        "transcrever_audio": True,
        "legenda_sincronizada": True,
        "modelo_transcricao": "base",   # base | small (local, custo zero)
        "idioma_transcricao": "pt",     # pt | auto
        # Aba Extras: anti-duplicidade
        "anti_duplicidade": True,
        "velocidade": 1.02,
        "espelhar": False,
        "limpar_metadados": True,
    }


def normalizar_config(bruto: dict | None) -> dict:
    cfg = config_padrao()
    for chave, valor in (bruto or {}).items():
        if chave in cfg and (valor is not None and (valor != "" or chave in ("rodape", "nome_perfil"))):
            cfg[chave] = valor
    cfg["largura"] = max(240, min(2160, int(cfg["largura"]) // 2 * 2))
    cfg["altura"] = max(240, min(3840, int(cfg["altura"]) // 2 * 2))
    if cfg["fundo"] not in ("cor", "imagem", "desfocado", "preencher"):
        cfg["fundo"] = "cor"
    for cor in ("cor_fundo", "cor_texto", "cor_nome", "cor_arroba",
                "inferior_cor", "marca_cor", "marca_fundo"):
        if cfg[cor] and not re.fullmatch(
                r"[a-zA-Z]{3,20}|#[0-9a-fA-F]{6}", str(cfg[cor])):
            cfg[cor] = config_padrao()[cor]
    cfg["velocidade"] = min(2.0, max(0.5, float(cfg["velocidade"] or 1.0)))
    cfg["arroba"] = normalizar_arroba(str(cfg["arroba"]))
    cfg["nome_perfil"] = str(cfg["nome_perfil"])[:60].strip()
    cfg["rodape"] = str(cfg["rodape"])[:80].strip()
    cfg["imagem_fundo"] = str(cfg["imagem_fundo"] or "")
    cfg["logo"] = str(cfg.get("logo") or "")
    cfg["canais"] = _normalizar_canais(cfg.get("canais"))
    if cfg["alinhamento"] not in ("esquerda", "centro", "direita"):
        cfg["alinhamento"] = "esquerda"
    if cfg["fonte"] not in FONTES_NOMEADAS:
        cfg["fonte"] = "padrao"
    limites = {"zoom": (50, 300), "pos_x": (0, 100), "pos_y": (0, 100),
               "titulo_tamanho": (16, 72), "titulo_pos_x": (0, 100),
               "titulo_pos_y": (0, 96), "inferior_tamanho": (16, 72),
               "inferior_pos_x": (0, 100), "inferior_pos_y": (0, 96),
               "legenda_tamanho": (16, 64), "legenda_pos_y": (0, 96),
               "marca_pos_x": (0, 96), "marca_pos_y": (0, 96),
               "marca_tamanho": (18, 72), "logo_pos_x": (0, 100),
               "logo_pos_y": (0, 100), "logo_tamanho": (4, 60)}
    for chave, (minimo, maximo) in limites.items():
        try:
            valor = float(cfg[chave])
        except (TypeError, ValueError):
            valor = float(config_padrao()[chave])
        cfg[chave] = int(min(maximo, max(minimo, valor)))
    for chave in ("remover_bordas", "headline", "perfil", "selo",
                  "marca_dagua", "espelhar", "limpar_metadados",
                  "titulo_contorno", "titulo_fundo", "inferior_contorno",
                  "inferior_fundo", "legendas", "anti_duplicidade",
                  "transcrever_audio", "legenda_sincronizada"):
        cfg[chave] = bool(cfg[chave])
    if cfg["modelo_transcricao"] not in ("base", "small"):
        cfg["modelo_transcricao"] = "base"
    idioma = str(cfg["idioma_transcricao"] or "pt").strip().lower()
    cfg["idioma_transcricao"] = idioma if re.fullmatch(
        r"[a-z]{2,3}|auto", idioma) else "pt"
    if not cfg["anti_duplicidade"]:
        cfg["velocidade"] = 1.0
        cfg["espelhar"] = False
        # limpar metadados dos arquivos dele é independente
    return cfg


def _normalizar_canais(bruto) -> list:
    canais = []
    for item in bruto or []:
        if not isinstance(item, dict):
            continue
        canal = {"nome": str(item.get("nome") or "")[:60].strip(),
                 "arroba": normalizar_arroba(str(item.get("arroba") or "")),
                 "nome_perfil": str(item.get("nome_perfil") or "")[:60].strip(),
                 "rodape": str(item.get("rodape") or "")[:80].strip(),
                 "headline": str(item.get("headline") or "")[:160].strip()}
        for cor in ("cor_fundo", "cor_texto"):
            valor = str(item.get(cor) or "")
            canal[cor] = valor if re.fullmatch(
                r"[a-zA-Z]{3,20}|#[0-9a-fA-F]{6}", valor) else ""
        if canal["nome"] or canal["arroba"]:
            canais.append(canal)
        if len(canais) >= 10:
            break
    return canais


def interpretar_canais(texto: str) -> list:
    """1 canal por linha: Nome | @arroba | #cor-fundo | rodapé | nome perfil.

    Só os dois primeiros campos são obrigatórios na prática. É a
    variação legítima para repostar o vídeo dele nos canais dele:
    canvas, @, borda/cor, rodapé e descrição mudam por destino.
    """
    texto = (texto or "").strip()
    if texto.startswith("["):
        try:
            return _normalizar_canais(json.loads(texto))
        except ValueError:
            return []
    canais = []
    for linha in texto.splitlines():
        if not linha.strip():
            continue
        partes = [p.strip() for p in linha.split("|")]
        partes += [""] * (5 - len(partes))
        canais.append({"nome": partes[0], "arroba": partes[1],
                       "cor_fundo": partes[2], "rodape": partes[3],
                       "nome_perfil": partes[4]})
    return _normalizar_canais(canais)


def canais_para_texto(canais) -> str:
    return "\n".join(
        " | ".join([c.get("nome", ""), c.get("arroba", ""),
                    c.get("cor_fundo", ""), c.get("rodape", ""),
                    c.get("nome_perfil", "")]).rstrip(" |")
        for c in _normalizar_canais(canais))


def config_canal(cfg: dict, canal: dict | None) -> dict:
    """Config efetiva de um canal de destino sobre a config do lote."""
    if not canal:
        return normalizar_config(cfg)
    mesclado = dict(cfg)
    for chave in ("arroba", "nome_perfil", "cor_fundo", "cor_texto",
                  "rodape"):
        if canal.get(chave):
            mesclado[chave] = canal[chave]
    # contraste automático: borda/fundo escuro do canal pede texto claro
    fundo = canal.get("cor_fundo") or ""
    if re.fullmatch(r"#[0-9a-fA-F]{6}", fundo) and not canal.get("cor_texto"):
        r, g, b = (int(fundo[i:i+2], 16) for i in (1, 3, 5))
        claro = (0.299 * r + 0.587 * g + 0.114 * b) < 128
        mesclado["cor_texto"] = "white" if claro else "black"
        mesclado["cor_nome"] = "white" if claro else "black"
        mesclado["cor_arroba"] = "#c8c8c8" if claro else "#707070"
    mesclado["canais"] = []
    return normalizar_config(mesclado)


def caixa_video(cfg: dict, largura_fonte: int, altura_fonte: int) -> dict:
    """Onde o vídeo enviado entra no canvas novo (layout dos prints).

    Reserva o topo para perfil + headline e encaixa o vídeo (já sem
    bordas) na largura do canvas, com zoom/posição do recorte quando
    o vídeo escalado sobra da caixa. Devolve posição/tamanho finais e
    o tamanho escalado + deslocamento do recorte para o ffmpeg.
    """
    W, H = cfg["largura"], cfg["altura"]
    if cfg["fundo"] == "preencher":
        return {"x": 0, "y": 0, "w": W, "h": H, "topo": 0,
                "escala_w": W, "escala_h": H, "corte_x": 0, "corte_y": 0}
    topo = int(H * 0.17) if (cfg["perfil"] or cfg["headline"]) \
        else int(H * 0.04)
    caixa_h = H - topo - int(H * 0.03)
    escala = (W / max(2, largura_fonte)) * (cfg["zoom"] / 100.0)
    escala_w = max(2, int(largura_fonte * escala) // 2 * 2)
    escala_h = max(2, int(altura_fonte * escala) // 2 * 2)
    w = min(escala_w, W)
    h = min(escala_h, caixa_h)
    corte_x = int((escala_w - w) * cfg["pos_x"] / 100) // 2 * 2
    corte_y = int((escala_h - h) * cfg["pos_y"] / 100) // 2 * 2
    y_centro = max(topo, (H - h) // 2)
    return {"x": (W - w) // 2, "y": y_centro, "w": w, "h": h, "topo": topo,
            "escala_w": escala_w, "escala_h": escala_h,
            "corte_x": corte_x, "corte_y": corte_y}


# -- sondagem e detecção de bordas -----------------------------------------

def sondar(arquivo: str) -> dict:
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height,codec_name",
         "-show_entries", "format=duration", "-of", "json", arquivo],
        capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise RuntimeError("arquivo não é uma foto nem um vídeo legível")
    dados = json.loads(proc.stdout or "{}")
    fluxo = (dados.get("streams") or [{}])[0]
    if not fluxo.get("width"):
        raise RuntimeError("arquivo sem imagem legível")
    tem_audio = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a",
         "-show_entries", "stream=index", "-of", "csv=p=0", arquivo],
        capture_output=True, text=True, timeout=60).stdout.strip() != ""
    return {"largura": int(fluxo["width"]), "altura": int(fluxo["height"]),
            "duracao_s": float((dados.get("format") or {}).get("duration") or 0),
            "audio": tem_audio, "tipo_midia": tipo_midia(caminho=arquivo)}


def _cropdetect_amostra(arquivo, instante, inverter):
    filtro = ("negate," if inverter else "") + "cropdetect=limit=24:round=2:reset=0"
    proc = subprocess.run(
        ["ffmpeg", "-v", "info", "-ss", f"{instante:.2f}", "-i", arquivo,
         "-frames:v", "5", "-an", "-vf", filtro, "-f", "null", "-"],
        capture_output=True, text=True, timeout=120)
    achados = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", proc.stderr or "")
    if not achados:
        return None
    w, h, x, y = (int(v) for v in achados[-1])
    return {"x": x, "y": y, "w": w, "h": h}


def detectar_bordas(arquivo: str, info: dict | None = None) -> dict:
    """Crop que remove bordas pretas E brancas, mediano entre amostras.

    Amostra 5 pontos do vídeo. Em cada ponto roda cropdetect normal
    (borda escura) e invertido (borda clara) e intersecta os dois.
    Mediana entre amostras evita um frame escuro/claro de cena mandar
    no corte. Salvaguarda: se o corte comeria mais de 60% da área ou
    é quase o quadro inteiro, devolve o quadro inteiro (sem corte).
    """
    info = info or sondar(arquivo)
    W, H, dur = info["largura"], info["altura"], info["duracao_s"]
    inteiro = {"x": 0, "y": 0, "w": W - W % 2, "h": H - H % 2, "cortou": False}
    instantes = [dur * f for f in (0.15, 0.5, 0.85)] if dur > 1 else [0.0]
    amostras = []
    for t in instantes:
        escuro = _cropdetect_amostra(arquivo, t, inverter=False)
        claro = _cropdetect_amostra(arquivo, t, inverter=True)
        if not escuro and not claro:
            continue
        x = max((escuro or inteiro)["x"], (claro or inteiro)["x"])
        y = max((escuro or inteiro)["y"], (claro or inteiro)["y"])
        direita = min((escuro or inteiro)["x"] + (escuro or inteiro)["w"],
                      (claro or inteiro)["x"] + (claro or inteiro)["w"])
        base = min((escuro or inteiro)["y"] + (escuro or inteiro)["h"],
                   (claro or inteiro)["y"] + (claro or inteiro)["h"])
        if direita > x and base > y:
            amostras.append({"x": x, "y": y, "w": direita - x, "h": base - y})
    if not amostras:
        return inteiro
    corte = {k: int(statistics.median(a[k] for a in amostras))
             for k in ("x", "y", "w", "h")}
    corte["x"] -= corte["x"] % 2
    corte["y"] -= corte["y"] % 2
    corte["w"] -= corte["w"] % 2
    corte["h"] -= corte["h"] % 2
    if corte["w"] < 64 or corte["h"] < 64:
        return inteiro
    if corte["w"] * corte["h"] < 0.4 * W * H:
        return inteiro  # provável cena escura/clara, não borda
    corte["cortou"] = (corte["x"] > 2 or corte["y"] > 2
                       or corte["w"] < W - 4 or corte["h"] < H - 4)
    if not corte["cortou"]:
        return inteiro
    return corte


def interpretar_crop_manual(texto: str, info: dict) -> dict | None:
    """Crop manual -> crop válido ou None.

    Formato da tela premium: ``pct:x,y,largura,altura`` em porcentagem
    do original, o mesmo retângulo desenhado sobre a foto e mostrado
    no Preview do canvas. Formato clássico sem prefixo continua em
    pixels (ex.: ``0,160,640,640``).
    """
    texto = (texto or "").strip()
    if texto.lower().startswith("pct:"):
        partes = re.findall(r"\d+(?:\.\d+)?", texto[4:])
        if len(partes) != 4:
            return None
        px, py, pw, ph = (float(p) for p in partes)
        if pw <= 0 or ph <= 0:
            return None
        x = int(info["largura"] * min(max(px, 0), 100) / 100)
        y = int(info["altura"] * min(max(py, 0), 100) / 100)
        w = int(info["largura"] * min(pw, 100) / 100)
        h = int(info["altura"] * min(ph, 100) / 100)
    else:
        partes = re.findall(r"\d+", texto)
        if len(partes) != 4:
            return None
        x, y, w, h = (int(p) for p in partes)
    x = min(max(0, x), info["largura"] - 64)
    y = min(max(0, y), info["altura"] - 64)
    w = min(w, info["largura"] - x)
    h = min(h, info["altura"] - y)
    w -= w % 2
    h -= h % 2
    if w < 64 or h < 64:
        return None
    return {"x": x - x % 2, "y": y - y % 2, "w": w, "h": h, "cortou": True}


# -- overlay (headline, perfil, rodapé, marca) ------------------------------

def _escapar(texto: str) -> str:
    return (texto.replace("\\", "\\\\").replace(":", "\\:")
            .replace("'", "\\'").replace("%", "\\%"))


def _drawtext(texto, tamanho, x, y, cor, arquivo_texto=None,
              nome_fonte="padrao", contorno=False, fundo_texto=False):
    fonte = _fonte(nome_fonte)
    partes = []
    if arquivo_texto:
        partes.append(f"drawtext=textfile='{arquivo_texto}'")
    else:
        partes.append(f"drawtext=text='{_escapar(texto)}'")
    if fonte:
        partes.append(f"fontfile='{fonte}'")
    partes += [f"fontsize={tamanho}", f"x={x}", f"y={y}",
               f"fontcolor={cor}", "line_spacing=8"]
    if contorno:
        partes += ["borderw=3", "bordercolor=black@0.85",
                   "shadowcolor=black@0.6", "shadowx=2", "shadowy=2"]
    if fundo_texto:
        partes += ["box=1", "boxcolor=black@0.55", "boxborderw=14"]
    return ":".join(partes)


def _x_alinhado(cfg, margem):
    """Expressão x do drawtext conforme alinhamento + posição X (%)."""
    desloc = int((cfg.get("_pos_x_texto", 50) - 50) * 4)
    if cfg["alinhamento"] == "centro":
        base = "(w-text_w)/2"
    elif cfg["alinhamento"] == "direita":
        base = f"w-text_w-{margem}"
    else:
        base = str(margem)
    return f"{base}+{desloc}" if desloc else base


def _quebrar(texto: str, largura_px: int, tamanho_fonte: int, max_linhas=3):
    # ~0,58 * fonte por caractere em fonte bold; margem de segurança.
    por_linha = max(8, int(largura_px / (tamanho_fonte * 0.68)))
    linhas = textwrap.wrap(texto.strip(), por_linha) or [""]
    return "\n".join(linhas[:max_linhas])


def posicao_marca(cfg, largura=None, altura=None):
    """Posição final do @ em px, sempre inteira dentro do canvas.

    A tela guarda x/y em % do canto superior esquerdo do texto. Aqui a
    largura estimada do @ entra na conta para posição rápida à direita
    ou arrasto até a borda nunca cortar o texto no arquivo final.
    """
    W = int(largura or cfg["largura"])
    H = int(altura or cfg["altura"])
    tamanho = max(12, int(cfg["marca_tamanho"] * W / 1000))
    largura_texto = int(len(cfg.get("arroba") or "") * tamanho * 0.68)
    margem_x = max(8, int(W * 0.02))
    margem_y = max(8, int(H * 0.012))
    x = int(W * cfg["marca_pos_x"] / 100)
    y = int(H * cfg["marca_pos_y"] / 100)
    x = min(max(margem_x, x), max(margem_x, W - largura_texto - margem_x))
    y = min(max(margem_y, y), max(margem_y, H - tamanho - margem_y))
    return x, y, tamanho


def _gerar_overlay_html(destino_png, cfg, headline, pasta_tmp, foto_perfil="",
                        caixa=None, logo="", legenda_sincronizada_ativa=False):
    import base64, html as _html, shutil
    navegador = shutil.which("chromium-browser") or shutil.which("chromium") or "/snap/bin/chromium"
    if not navegador or not os.path.exists(navegador):
        return False
    W, H = cfg["largura"], cfg["altura"]
    cor_texto = cfg.get("cor_texto") or "#000000"
    cor_nome = cfg.get("cor_nome") or cor_texto
    cor_arroba = cfg.get("cor_arroba") or cor_texto
    peso = "400" if cfg.get("fonte") == "leve" else "700"
    tam_tit = max(24, int((cfg.get("titulo_tamanho") or 22) * W / 380))
    avatar_html = ""
    if foto_perfil and os.path.exists(foto_perfil):
        with open(foto_perfil, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        avatar_html = f'<img src="data:image/jpeg;base64,{b64}" style="width:100%;height:100%;object-fit:cover;border-radius:50%"/>'
    else:
        letra = _html.escape((cfg.get("nome_perfil") or cfg.get("arroba") or "M").lstrip("@")[:1].upper())
        avatar_html = f'<div style="width:100%;height:100%;border-radius:50%;background:linear-gradient(135deg,#f97316,#ea580c);color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:{int(W*0.07)}px">{letra}</div>'
    selo_svg = '<svg viewBox="0 0 24 24" style="width:1em;height:1em;vertical-align:-0.15em;margin-left:6px;display:inline-block"><path fill="#1d9bf0" d="M22.25 12c0-1.43-.88-2.67-2.19-3.34.46-1.39.2-2.9-.81-3.91s-2.52-1.27-3.91-.81c-.66-1.31-1.91-2.19-3.34-2.19s-2.67.88-3.33 2.19c-1.4-.46-2.91-.2-3.92.81s-1.26 2.52-.8 3.91c-1.31.67-2.2 1.91-2.2 3.34s.89 2.67 2.2 3.34c-.46 1.39-.21 2.9.8 3.91s2.52 1.26 3.91.81c.67 1.31 1.91 2.19 3.34 2.19s2.68-.88 3.34-2.19c1.39.45 2.9.2 3.91-.81s1.27-2.52.81-3.91c1.31-.67 2.19-1.91 2.19-3.34zm-11.71 4.2L6.8 12.46l1.41-1.42 2.26 2.26 4.8-5.23 1.47 1.36-6.2 6.77z"/></svg>' if cfg.get("selo") else ""
    perfil_html = ""
    if cfg.get("perfil") and (cfg.get("nome_perfil") or cfg.get("arroba")):
        nome_esc = _html.escape(cfg.get("nome_perfil") or "")
        arr_esc = _html.escape(cfg.get("arroba") or "")
        perfil_html = f'<div style="display:flex;align-items:center;gap:{int(W*0.03)}px"><div style="width:{int(W*0.14)}px;height:{int(W*0.14)}px;flex-shrink:0">{avatar_html}</div><div><div style="font-size:{int(W*0.042)}px;font-weight:700;color:{cor_nome};line-height:1.15">{nome_esc}{selo_svg}</div><div style="font-size:{int(W*0.034)}px;color:{cor_arroba};opacity:0.75">{arr_esc}</div></div></div>'
    hl_html = f'<div style="margin-top:{int(H*0.012)}px;font-size:{tam_tit}px;font-weight:{peso};color:{cor_texto};line-height:1.25;word-wrap:break-word">{_html.escape(headline or "")}</div>' if cfg.get("headline") and headline else ""
    rodape_html = f'<div style="position:absolute;bottom:{int(H*0.03)}px;left:0;right:0;text-align:center;font-size:{int(W*0.045)}px;font-weight:800;color:{cfg.get("inferior_cor") or "#ffffff"};text-shadow:0 2px 6px rgba(0,0,0,0.8)">{_html.escape(cfg.get("rodape") or "")}</div>' if cfg.get("rodape") else ""
    marca_html = ""
    if cfg.get("marca_dagua") and cfg.get("arroba"):
        mf = cfg.get("marca_fundo") or "rgba(0,0,0,0.55)"
        mc = cfg.get("marca_cor") or "#ffffff"
        mx, my = cfg.get("marca_pos_x", 6), cfg.get("marca_pos_y", 88)
        mt = max(20, int((cfg.get("marca_tamanho") or 34) * W / 620))
        marca_html = f'<div style="position:absolute;left:{mx}%;top:{my}%;font-size:{mt}px;font-weight:700;color:{mc};background:{mf};padding:4px 12px;border-radius:8px">{_html.escape(cfg["arroba"])}</div>'
    doc = f'<!doctype html><html><meta charset="utf-8"><body style="margin:0;width:{W}px;height:{H}px;background:transparent;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;overflow:hidden;position:relative"><div style="height:{int(H*0.17)}px;padding:{int(H*0.018)}px {int(W*0.05)}px;box-sizing:border-box;display:flex;flex-direction:column;justify-content:center">{perfil_html}{hl_html}</div>{rodape_html}{marca_html}</body></html>'
    html_path = os.path.join(pasta_tmp, "overlay.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(doc)
    proc = subprocess.run([navegador, "--headless", "--no-sandbox", "--disable-gpu", f"--screenshot={destino_png}", f"--window-size={W},{H}", "--default-background-color=00000000", f"file://{html_path}"], capture_output=True, timeout=30)
    return proc.returncode == 0 and os.path.exists(destino_png)


def gerar_overlay(destino_png, cfg, headline, pasta_tmp, foto_perfil="",
                  caixa=None, logo="", legenda_sincronizada_ativa=False):
    if _gerar_overlay_html(destino_png, cfg, headline, pasta_tmp, foto_perfil, caixa, logo, legenda_sincronizada_ativa):
        return destino_png
    """PNG transparente do canvas: perfil no topo, headline abaixo,
    rodapé sobre a parte baixa do vídeo (layout dos prints)."""
    W, H = cfg["largura"], cfg["altura"]
    caixa = caixa or {"x": 0, "y": int(H * 0.17), "w": W,
                      "h": int(H * 0.72)}
    margem = int(W * 0.055)
    fonte = cfg["fonte"]
    # fundo transparente de verdade: sem zerar o alfa, o PNG sai preto opaco
    filtros = ["format=rgba", "colorchannelmixer=aa=0"]
    tem_foto = bool(foto_perfil and os.path.exists(foto_perfil))
    mostrar_perfil = cfg["perfil"] and (cfg["nome_perfil"] or cfg["arroba"]
                                        or tem_foto)
    # -- topo: foto redonda + nome + selo azul + @ ----------------------
    diametro = int(W * 0.16)
    perfil_y = int(H * 0.028)
    nome_tam = int(W * 0.048)
    arroba_tam = int(W * 0.041)
    largura_nome = int(len(cfg["nome_perfil"]) * nome_tam * 0.50)
    largura_arroba = int(len(cfg["arroba"]) * arroba_tam * 0.62)
    bloco_w = (diametro + int(W * 0.03) if tem_foto else 0) + max(
        largura_nome + (int(W * 0.06) if cfg["selo"] else 0), largura_arroba)
    if cfg["alinhamento"] == "centro":
        bloco_x = max(margem, (W - bloco_w) // 2)
    elif cfg["alinhamento"] == "direita":
        bloco_x = max(margem, W - margem - bloco_w)
    else:
        bloco_x = margem
    x_texto = bloco_x + (diametro + int(W * 0.03) if tem_foto else 0)
    if mostrar_perfil:
        cor_nome = cfg["cor_nome"] or cfg["cor_texto"]
        if cfg["nome_perfil"]:
            filtros.append(_drawtext(
                cfg["nome_perfil"], nome_tam, str(x_texto),
                str(perfil_y + int(diametro * 0.08)), cor_nome,
                nome_fonte=fonte))
            if cfg["selo"]:
                selo_x = x_texto + largura_nome + int(W * 0.012)
                selo_y = perfil_y + int(diametro * 0.08)
                filtros.append(_drawtext(
                    "●", int(nome_tam * 0.95), str(selo_x), str(selo_y),
                    "#1d9bf0", nome_fonte=fonte))
                filtros.append(_drawtext(
                    "✓", int(nome_tam * 0.58),
                    str(selo_x + int(nome_tam * 0.21)),
                    str(selo_y + int(nome_tam * 0.20)), "white",
                    nome_fonte=fonte))
        if cfg["arroba"]:
            filtros.append(_drawtext(
                cfg["arroba"], arroba_tam, str(x_texto),
                str(perfil_y + int(diametro * 0.55)), cfg["cor_arroba"],
                nome_fonte=fonte))
    # -- headline abaixo do perfil --------------------------------------
    if cfg["headline"] and headline.strip():
        tamanho = int(cfg["titulo_tamanho"] * W / 620)
        texto = _quebrar(headline, int(W * 0.89), tamanho)
        arq = os.path.join(pasta_tmp, "headline.txt")
        with open(arq, "w", encoding="utf-8") as f:
            f.write(texto)
        cfg_txt = dict(cfg, _pos_x_texto=cfg["titulo_pos_x"])
        filtros.append(_drawtext(
            "", tamanho, _x_alinhado(cfg_txt, margem),
            str(int(H * cfg["titulo_pos_y"] / 100)), cfg["cor_texto"],
            arquivo_texto=arq, nome_fonte=fonte,
            contorno=cfg["titulo_contorno"],
            fundo_texto=cfg["titulo_fundo"]))
    # -- legenda queimada (headline como legenda, sem transcrição) ------
    # Com a legenda sincronizada ativa, a estática sai: as duas ocupam a
    # mesma faixa e a fala sincronizada é a que vale.
    if cfg["legendas"] and headline.strip() \
            and not legenda_sincronizada_ativa:
        tamanho = int(cfg["legenda_tamanho"] * W / 620)
        texto = _quebrar(headline, int(W * 0.86), tamanho)
        arq = os.path.join(pasta_tmp, "legenda.txt")
        with open(arq, "w", encoding="utf-8") as f:
            f.write(texto)
        filtros.append(_drawtext(
            "", tamanho, "(w-text_w)/2",
            str(int(H * cfg["legenda_pos_y"] / 100)), "white",
            arquivo_texto=arq, nome_fonte=fonte, contorno=True,
            fundo_texto=True))
    # -- rodapé padrão sobre a parte baixa do vídeo ---------------------
    if cfg["rodape"]:
        tamanho = int(cfg["inferior_tamanho"] * W / 620)
        if cfg["inferior_pos_y"] > 0:
            y_rodape = int(H * cfg["inferior_pos_y"] / 100)
        else:
            y_rodape = caixa["y"] + caixa["h"] - tamanho - int(H * 0.022)
        desloc = int((cfg["inferior_pos_x"] - 50) * 4)
        filtros.append(_drawtext(
            cfg["rodape"], tamanho, f"(w-text_w)/2+{desloc}",
            str(max(0, y_rodape)), cfg["inferior_cor"], nome_fonte=fonte,
            contorno=cfg["inferior_contorno"],
            fundo_texto=cfg["inferior_fundo"]))
    # -- @ marca d'água na posição arrastada no preview (% do canvas) ---
    if cfg["marca_dagua"] and cfg["arroba"]:
        marca_x, marca_y, tamanho = posicao_marca(cfg, W, H)
        cor_marca = cfg.get("marca_cor") or "#ffffff"
        if cor_marca.startswith("#"):
            cor_marca += "@0.92"
        dt = _drawtext(
            cfg["arroba"], tamanho, str(marca_x), str(marca_y),
            cor_marca, nome_fonte=fonte, contorno=True,
            fundo_texto=True)
        if cfg.get("marca_fundo"):
            dt = dt.replace("boxcolor=black@0.55", f"boxcolor={cfg['marca_fundo']}@0.92")
        filtros.append(dt)
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "lavfi", "-i", f"color=c=black@0.0:s={W}x{H}:r=1"]
    grafos = ["[0:v]" + ",".join(filtros) + "[base0]"]
    atual, entrada = "base0", 1
    if tem_foto and mostrar_perfil:
        raio = diametro // 2
        cmd += ["-i", foto_perfil]
        grafos.append(
            f"[{entrada}:v]scale={diametro}:{diametro}:"
            "force_original_aspect_ratio=increase,"
            f"crop={diametro}:{diametro},format=rgba,"
            f"geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':"
            f"a='if(lt(hypot(X-{raio},Y-{raio}),{raio-2}),255,0)'[foto]")
        grafos.append(f"[{atual}][foto]overlay={bloco_x}:{perfil_y}[base1]")
        atual, entrada = "base1", entrada + 1
    logo = logo or cfg.get("logo") or ""
    if logo and os.path.exists(logo):
        largura_logo = max(24, int(W * cfg["logo_tamanho"] / 100))
        cmd += ["-i", logo]
        grafos.append(f"[{entrada}:v]scale={largura_logo}:-1,format=rgba[logo]")
        grafos.append(
            f"[{atual}][logo]overlay="
            f"x='W*{cfg['logo_pos_x']/100:.4f}-w/2':"
            f"y='H*{cfg['logo_pos_y']/100:.4f}-h/2'[base2]")
        atual = "base2"
    cmd += ["-filter_complex", ";".join(grafos), "-map", f"[{atual}]"]
    cmd += ["-frames:v", "1", destino_png]
    _rodar(cmd, timeout=180)
    return destino_png


# -- legenda sincronizada (ASS queimado sobre o overlay) --------------------

def cues_legenda(segmentos, velocidade=1.0, max_caracteres=42):
    """Segmentos -> cues curtos sincronizados [(inicio, fim, texto)].

    Segmento longo quebra em cues de até ``max_caracteres``, com o
    tempo de cada cue vindo dos timestamps por palavra quando existem
    (senão, proporcional ao tamanho do pedaço). A velocidade do lote
    (1.02x) encurta os tempos para acompanhar o vídeo editado.
    """
    velocidade = float(velocidade or 1.0) or 1.0
    cues = []
    for seg in segmentos or []:
        texto = str(seg.get("texto") or "").strip()
        if not texto:
            continue
        inicio, fim = float(seg["inicio"]), float(seg["fim"])
        palavras = seg.get("palavras") or []
        pedacos = []  # (texto, inicio, fim)
        if palavras:
            atual, p_inicio, p_fim = "", None, None
            for palavra in palavras:
                candidato = f"{atual} {palavra['palavra']}".strip()
                if atual and len(candidato) > max_caracteres:
                    pedacos.append((atual, p_inicio, p_fim))
                    atual, p_inicio = palavra["palavra"], palavra["inicio"]
                else:
                    atual = candidato
                    if p_inicio is None:
                        p_inicio = palavra["inicio"]
                p_fim = palavra["fim"]
            if atual:
                pedacos.append((atual, p_inicio, p_fim))
        else:
            linhas = textwrap.wrap(texto, max_caracteres) or [texto]
            total = sum(len(linha) for linha in linhas) or 1
            cursor = inicio
            for linha in linhas:
                duracao = (fim - inicio) * len(linha) / total
                pedacos.append((linha, cursor, cursor + duracao))
                cursor += duracao
        for texto_cue, ini, fim_cue in pedacos:
            ini = max(inicio, float(ini))
            fim_cue = min(fim, max(float(fim_cue), ini + 0.4))
            cues.append((ini / velocidade, fim_cue / velocidade, texto_cue))
    return cues


def _tempo_ass(segundos):
    segundos = max(0.0, float(segundos))
    return (f"{int(segundos // 3600)}:{int(segundos % 3600 // 60):02d}:"
            f"{segundos % 60:05.2f}")


def gerar_ass_legenda(segmentos, cfg, velocidade=1.0, caixa=None):
    """ASS básico e legível, dentro da tela, na faixa da legenda.

    Fonte grande branca com contorno e caixa escura semitransparente,
    centrada, com margem lateral de 6% e posição vertical vinda de
    ``legenda_pos_y`` (a mesma faixa da legenda estática, abaixo da
    headline/perfil e acima do rodapé). Devolve '' sem segmentos.
    """
    W, H = cfg["largura"], cfg["altura"]
    tamanho = max(18, int(cfg["legenda_tamanho"] * W / 620))
    margem_x = int(W * 0.06)
    # cue cabe em até 2 linhas na largura útil: nada de texto cortado
    por_linha = max(12, int((W - 2 * margem_x) / (tamanho * 0.58)))
    cues = cues_legenda(segmentos, velocidade,
                        max_caracteres=por_linha * 2)
    if not cues:
        return ""
    # legenda_pos_y é o topo da faixa; no ASS (alinhamento inferior) a
    # margem de baixo é o que sobra da tela abaixo da faixa, limitada
    # para nunca sair da tela nem subir para cima da headline.
    margem_v = int(H * (100 - cfg["legenda_pos_y"]) / 100) - tamanho
    if cfg["rodape"]:
        # nunca cobrir o rodapé do overlay: a legenda sobe para cima dele
        tamanho_rodape = int(cfg["inferior_tamanho"] * W / 620)
        if cfg["inferior_pos_y"] > 0:
            y_rodape = int(H * cfg["inferior_pos_y"] / 100)
        elif caixa:
            y_rodape = caixa["y"] + caixa["h"] - tamanho_rodape \
                - int(H * 0.022)
        else:
            y_rodape = H
        margem_v = max(margem_v, H - y_rodape + 12)
    margem_v = min(max(24, margem_v), int(H * 0.5))
    linhas = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {W}",
        f"PlayResY: {H}",
        "WrapStyle: 0",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
        "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Legenda,DejaVu Sans,{tamanho},&H00FFFFFF,&H00FFFFFF,"
        f"&H00000000,&H96000000,-1,0,0,0,100,100,0,0,3,3,1,2,"
        f"{margem_x},{margem_x},{margem_v},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, "
        "MarginV, Effect, Text",
    ]
    for inicio, fim, texto in cues:
        texto = texto.replace("{", "(").replace("}", ")")
        quebrado = "\\N".join(textwrap.wrap(texto, por_linha))
        linhas.append(
            f"Dialogue: 0,{_tempo_ass(inicio)},{_tempo_ass(fim)},"
            f"Legenda,,0,0,0,,{quebrado}")
    return "\n".join(linhas) + "\n"


def _escapar_caminho_filtro(caminho):
    return (caminho.replace("\\", "/").replace(":", "\\:")
            .replace("'", "\\'"))


# -- processamento de um item ----------------------------------------------

def _filtro_base(cfg, crop, info):
    """Crop das bordas -> espelhar -> vídeo na caixa do canvas novo.

    Devolve (grafo, caixa, usa_imagem_fundo). O grafo termina em [base]
    no tamanho do canvas, pronto para receber o overlay por cima.
    """
    W, H = cfg["largura"], cfg["altura"]
    fonte_w = crop["w"] if crop and crop.get("cortou") else info["largura"]
    fonte_h = crop["h"] if crop and crop.get("cortou") else info["altura"]
    caixa = caixa_video(cfg, fonte_w, fonte_h)
    partes = []
    if crop and crop.get("cortou"):
        partes.append(f"crop={crop['w']}:{crop['h']}:{crop['x']}:{crop['y']}")
    if cfg["espelhar"]:
        partes.append("hflip")
    if cfg["fundo"] == "preencher":
        partes += [f"scale={W}:{H}:force_original_aspect_ratio=increase",
                   f"crop={W}:{H}"]
        return f"[0:v]{','.join(partes)}[base]", caixa, False
    encaixe = (f"scale={caixa['escala_w']}:{caixa['escala_h']},"
               f"crop={caixa['w']}:{caixa['h']}:"
               f"{caixa['corte_x']}:{caixa['corte_y']}")
    video = ",".join(partes + [encaixe])
    if cfg["fundo"] == "desfocado":
        grafo = (f"[0:v]{','.join(partes) if partes else 'null'},split=2[bg][fg];"
                 f"[bg]scale={W}:{H}:force_original_aspect_ratio=increase,"
                 f"crop={W}:{H},gblur=sigma=40,eq=brightness=-0.08[bgb];"
                 f"[fg]{encaixe}[fgs];"
                 f"[bgb][fgs]overlay={caixa['x']}:{caixa['y']}[base]")
        return grafo, caixa, False
    if cfg["fundo"] == "imagem" and cfg["imagem_fundo"] \
            and os.path.exists(cfg["imagem_fundo"]):
        # entrada 2 = imagem de fundo (0 vídeo, 1 overlay)
        grafo = (f"[2:v]scale={W}:{H}:force_original_aspect_ratio=increase,"
                 f"crop={W}:{H}[fundo];[0:v]{video}[vid];"
                 f"[fundo][vid]overlay={caixa['x']}:{caixa['y']}[base]")
        return grafo, caixa, True
    grafo = (f"[0:v]{video},"
             f"pad={W}:{H}:{caixa['x']}:{caixa['y']}:color={cfg['cor_fundo']}[base]")
    return grafo, caixa, False


def processar_item(origem, destino, cfg, headline="", crop=None,
                   foto_perfil="", pasta_tmp=None, logo="",
                   segmentos=None):
    """Edita um vídeo do lote. Devolve dict com o que foi aplicado.

    ``segmentos`` é a transcrição do áudio real (sistema/transcricao.py);
    com ``legenda_sincronizada`` ligada na config, a fala vira legenda
    ASS queimada sobre o overlay (headline/perfil/rodapé continuam).
    """
    cfg = normalizar_config(cfg)
    info = sondar(origem)
    if cfg.get("modo_limpo"):
        os.makedirs(os.path.dirname(destino) or ".", exist_ok=True)
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", origem, "-map_metadata", "-1"]
        if cfg.get("espelhar"):
            cmd += ["-vf", "hflip", "-c:a", "copy"]
        else:
            cmd += ["-c", "copy"]
        cmd.append(destino)
        _rodar(cmd, timeout=300)
        return {"arquivo": destino, "caixa": {"x": 0, "y": 0, "w": info["largura"], "h": info["altura"]}}
    if crop is None and cfg["remover_bordas"]:
        crop = detectar_bordas(origem, info)
    pasta_tmp = pasta_tmp or os.path.dirname(destino)
    os.makedirs(pasta_tmp, exist_ok=True)
    grafo_base, caixa, usa_imagem = _filtro_base(cfg, crop, info)
    if cfg.get("espelhar"):
        grafo_base = grafo_base.replace("[base]", ",hflip[base]")
    velocidade = cfg["velocidade"]
    eh_video = info.get("tipo_midia") != "foto"
    render_mjs = os.path.join(os.path.dirname(os.path.dirname(__file__)), "motor", "render_lote.mjs")
    if eh_video and os.path.exists(render_mjs) and not os.environ.get("LOTE_SEM_REMOTION"):
        crop_pct = None
        if crop and info.get("largura") and info.get("altura"):
            crop_pct = {
                "x": round(crop["x"] * 100 / info["largura"], 2),
                "y": round(crop["y"] * 100 / info["altura"], 2),
                "w": round(crop["w"] * 100 / info["largura"], 2),
                "h": round(crop["h"] * 100 / info["altura"], 2),
            }
        props_path = os.path.join(pasta_tmp, "remotion_props.json")
        with open(props_path, "w", encoding="utf-8") as fp:
            json.dump({
                "videoPath": os.path.abspath(origem),
                "fotoPath": os.path.abspath(foto_perfil) if foto_perfil and os.path.exists(foto_perfil) else "",
                "headline": headline,
                "cfg": cfg,
                "cropPct": crop_pct,
                "duracao": float(info.get("duracao") or 5),
                "largura": cfg["largura"],
                "altura": cfg["altura"],
            }, fp, ensure_ascii=False)
        try:
            proc = subprocess.run(["node", render_mjs, f"--props={props_path}", f"--out={destino}"], cwd=os.path.dirname(render_mjs), capture_output=True, text=True, timeout=600)
            if proc.returncode == 0 and os.path.exists(destino):
                return {"arquivo": destino, "caixa": {"x": 0, "y": int(cfg["altura"] * 0.17), "w": cfg["largura"], "h": int(cfg["altura"] * 0.80)}}
        except (OSError, subprocess.SubprocessError):
            pass
    ass_legenda = ""
    if eh_video and cfg["legenda_sincronizada"] and segmentos:
        ass_legenda = gerar_ass_legenda(segmentos, cfg, velocidade,
                                        caixa=caixa)
    overlay = os.path.join(pasta_tmp, "overlay-lote.png")
    gerar_overlay(overlay, cfg, headline, pasta_tmp, foto_perfil,
                  caixa=caixa, logo=logo or cfg.get("logo") or "",
                  legenda_sincronizada_ativa=bool(ass_legenda))
    if info.get("tipo_midia") == "foto":
        grafo = grafo_base + ";[base][1:v]overlay=0:0[out]"
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", origem, "-i", overlay]
        if usa_imagem:
            cmd += ["-i", cfg["imagem_fundo"]]
        cmd += ["-filter_complex", grafo, "-map", "[out]", "-frames:v", "1"]
        if cfg["limpar_metadados"]:
            cmd += ["-map_metadata", "-1"]
        cmd += ["-q:v", "2", destino]
        _rodar(cmd)
        return {"crop": crop, "info": info, "caixa": caixa,
                "tipo_midia": "foto", "velocidade": 1.0,
                "espelhar": cfg["espelhar"],
                "legenda_sincronizada": False,
                "metadados_limpos": cfg["limpar_metadados"]}
    pos = f"setpts=PTS/{velocidade}" if abs(velocidade - 1.0) > 0.001 else "null"
    grafo_sem_legenda = (grafo_base + f";[base]{pos}[vel];"
                         "[vel][1:v]overlay=0:0:shortest=1[out]")

    def _comando(grafo):
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", origem, "-loop", "1",
               "-i", overlay]
        if usa_imagem:
            cmd += ["-loop", "1", "-i", cfg["imagem_fundo"]]
        cmd += ["-filter_complex", grafo, "-map", "[out]"]
        if info["audio"]:
            if abs(velocidade - 1.0) > 0.001:
                cmd += ["-filter:a", f"atempo={velocidade}"]
            cmd += ["-map", "0:a", "-c:a", "aac", "-b:a", "160k"]
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                "-pix_fmt", "yuv420p", "-r", "30"]
        if cfg["limpar_metadados"]:
            cmd += ["-map_metadata", "-1", "-map_chapters", "-1"]
        cmd += ["-movflags", "+faststart", destino]
        return cmd

    legenda_aplicada = False
    if ass_legenda:
        caminho_ass = os.path.join(pasta_tmp, "legenda-sincronizada.ass")
        with open(caminho_ass, "w", encoding="utf-8") as f:
            f.write(ass_legenda)
        grafo = (grafo_base + f";[base]{pos}[vel];"
                 "[vel][1:v]overlay=0:0:shortest=1[com_overlay];"
                 f"[com_overlay]ass=filename="
                 f"'{_escapar_caminho_filtro(caminho_ass)}'[out]")
        try:
            _rodar(_comando(grafo))
            legenda_aplicada = True
        except RuntimeError:
            # ffmpeg sem libass ou ASS rejeitado: o vídeo sai sem a
            # legenda sincronizada em vez de o item falhar inteiro.
            _rodar(_comando(grafo_sem_legenda))
    else:
        _rodar(_comando(grafo_sem_legenda))
    return {"crop": crop, "info": info, "caixa": caixa, "tipo_midia": "video",
            "velocidade": velocidade,
            "espelhar": cfg["espelhar"],
            "legenda_sincronizada": legenda_aplicada,
            "metadados_limpos": cfg["limpar_metadados"]}


def extrair_frame(video, destino_jpg, instante=None, crop=None):
    """Frame de prévia; com crop, desenha o retângulo do corte (antes)."""
    info = sondar(video)
    t = instante if instante is not None else max(0.0, info["duracao_s"] / 2)
    cmd = ["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", video,
           "-frames:v", "1"]
    if crop and crop.get("cortou"):
        cmd += ["-vf", f"drawbox=x={crop['x']}:y={crop['y']}:w={crop['w']}:"
                       f"h={crop['h']}:color=red@0.9:t=6"]
    cmd += ["-q:v", "3", destino_jpg]
    _rodar(cmd, timeout=120)
    return destino_jpg


def parece_caption_spam(texto):
    """Caption de rede social (Garimpo) disfarçada de transcrição?

    O campo ``transcricao`` do item nasce, no Garimpo, com a caption
    do post de origem: hashtags, @ de terceiros, link, chamada para
    seguir/compartilhar. Isso não é fala do vídeo e não pode virar
    descrição. Texto limpo digitado pelo usuário não casa aqui.
    """
    texto = (texto or "").strip()
    if not texto:
        return False
    hashtags = len(re.findall(r"#\w+", texto))
    pontos = 0
    if hashtags >= 2:
        pontos += 2
    elif hashtags == 1:
        pontos += 1
    if re.search(r"https?://|www\.|\.com\.br\b", texto, re.I):
        pontos += 2
    if re.search(r"@[\w.]{2,}", texto):
        pontos += 1
    if re.search(r"link na bio|segue (o|a|lá|ai|aí)|compartilha|"
                 r"salva (esse|este)|marca (um|uma|o|a) amigo|"
                 r"comenta (aqui|aí|ai)", texto, re.I):
        pontos += 1
    if len(re.findall(r"[\U0001F300-\U0001FAFF☀-➿]", texto)) >= 3:
        pontos += 1
    return pontos >= 2


def _sem_acento(texto):
    return "".join(c for c in unicodedata.normalize("NFKD", texto)
                   if not unicodedata.combining(c))


def _frases(texto):
    texto = re.sub(r"\s+", " ", (texto or "")).strip()
    if not texto:
        return []
    return [f.strip() for f in re.findall(r"[^.!?…]+[.!?…]*", texto)
            if f.strip()]


def _resumo_fiel(transcricao, gancho="", limite=560):
    """Resumo extrativo: frases reais da fala, na ordem, sem inventar.

    Pula a frase que já é o gancho e corta no limite de caracteres
    com reticências, para a descrição não virar a transcrição inteira.
    """
    escolhidas, total = [], 0
    for frase in _frases(transcricao):
        if gancho and frase.lower().strip(".!?") == \
                gancho.lower().strip(".!?"):
            continue
        if escolhidas and total + len(frase) + 1 > limite:
            escolhidas.append("…")
            break
        escolhidas.append(frase)
        total += len(frase) + 1
    return " ".join(escolhidas).strip()


# Declaração honesta quando não há fala para descrever: a descrição
# diz o que aconteceu em vez de inventar conteúdo do vídeo.
_DECLARACAO_SEM_FALA = {
    "sem_fala": "Vídeo sem fala detectada na transcrição automática.",
    "indisponivel": "Transcrição automática indisponível neste servidor; "
                    "descrição gerada só pelo título, sem inventar o "
                    "conteúdo do vídeo.",
    "erro": "Não consegui transcrever o áudio deste vídeo; descrição "
            "gerada só pelo título, sem inventar o conteúdo.",
}


def texto_transcricao(transcricao="", status_transcricao=""):
    """Texto puro da legenda/transcrição para o .txt do ZIP.

    Com fala, é a transcrição real. Sem fala ou sem transcrição,
    declara o que aconteceu em vez de inventar conteúdo.
    """
    texto = (transcricao or "").strip()
    if texto:
        return texto + "\n"
    return _DECLARACAO_SEM_FALA.get(
        status_transcricao,
        "Vídeo sem fala detectada na transcrição automática.") + "\n"


def descricao_item(headline, cfg, nome_original="", transcricao="",
                   canal=None, status_transcricao=""):
    """Descrição do post pelo conteúdo falado, por vídeo/canal.

    Determinística, custo zero, sem IA: gancho (headline ou primeira
    frase da fala), resumo fiel extrativo da transcrição, chamada para
    comentar e seguir o @ do canal, palavras-chave e hashtags do tema
    falado. ``status_transcricao``: ``ok``/``manual`` com texto;
    ``sem_fala``/``indisponivel``/``erro`` declaram a ausência de fala
    sem inventar; vazio mantém o comportamento antigo (texto dado).
    """
    cfg = config_canal(cfg, canal)
    titulo = (headline or "").strip() or re.sub(
        r"[-_]+", " ", os.path.splitext(nome_original)[0]).strip()
    texto = re.sub(r"\s+", " ", (transcricao or "")).strip()[:4000]
    frases = _frases(texto)
    gancho = titulo or (frases[0] if frases else "")
    linhas = []
    if gancho:
        linhas += [gancho if gancho.endswith(("?", "!", ".", "…"))
                   else gancho + "!", ""]
    if texto:
        resumo = _resumo_fiel(texto, gancho=gancho)
        if resumo:
            linhas += [resumo, ""]
    elif status_transcricao in _DECLARACAO_SEM_FALA:
        linhas += [_DECLARACAO_SEM_FALA[status_transcricao], ""]
    linhas.append("O que você achou? Comenta aqui embaixo 👇")
    if cfg.get("arroba"):
        linhas.append(f"Segue {cfg['arroba']} para mais vídeos assim.")
    chaves = palavras_chave(f"{titulo} {texto}")
    if chaves:
        linhas += ["", "Palavras-chave: " + ", ".join(chaves)]
        hashtags = ["#" + _sem_acento(c) for c in chaves[:6]]
        linhas += ["", " ".join(hashtags)]
    return "\n".join(linhas).strip() + "\n"


def nome_seguro(nome, padrao="video"):
    base = os.path.splitext(os.path.basename(nome or ""))[0]
    base = re.sub(r"[^\w-]+", "-", base).strip("-")[:60]
    return base or padrao


# -- orquestração do lote (banco + arquivos) --------------------------------

def preparar_item(banco, item, cfg):
    """Detecta bordas e gera a prévia 'antes' com o retângulo do corte."""
    try:
        info = sondar(item["arquivo_original"])
        crop = detectar_bordas(item["arquivo_original"], info) \
            if cfg["remover_bordas"] else {"x": 0, "y": 0, "w": info["largura"],
                                           "h": info["altura"], "cortou": False}
        antes = os.path.join(os.path.dirname(item["arquivo_original"]), "antes.jpg")
        extrair_frame(item["arquivo_original"], antes, crop=crop)
        banco.atualizar_lote_item(
            item["id"], crop_json=json.dumps(crop), antes=antes,
            status="aguardando",
            detalhe_status=(("foto pronta para editar. " if info.get("tipo_midia") == "foto" else "vídeo pronto para editar. ") +
                            (f"bordas detectadas: corta para {crop['w']}x{crop['h']} em {crop['x']},{crop['y']}"
                             if crop.get("cortou") else "sem bordas para remover")))
        return crop
    except Exception as exc:
        banco.atualizar_lote_item(item["id"], status="falhou",
                                  detalhe_status=str(exc))
        return None


def _conteudo_do_item(banco, item, cfg, info, pasta):
    """Transcreve o áudio real e decide o texto que vale para o item.

    Devolve (texto, status, segmentos). Regras:
    - fala detectada: a transcrição real substitui o campo
      ``transcricao`` (a caption do Garimpo sai) e manda na descrição
      e na legenda sincronizada;
    - sem fala / modelo indisponível: caption spam é descartada e o
      campo é limpo, com declaração na descrição; texto limpo que o
      usuário digitou é mantido como manual;
    - foto ou transcrição desligada: mantém texto limpo, descarta spam.
    O resultado é gravado no banco na hora, mesmo se o render falhar.
    """
    existente = (item.get("transcricao") or "").strip()
    segmentos = []
    if info.get("tipo_midia") == "foto":
        texto = "" if parece_caption_spam(existente) else existente
        status = "manual" if texto else "foto"
        resultado = {"status": status, "segmentos": []}
    elif not cfg["transcrever_audio"]:
        texto = "" if parece_caption_spam(existente) else existente
        status = "manual" if texto else ""
        resultado = {"status": status or "desligada", "segmentos": []}
    else:
        banco.atualizar_lote_item(
            item["id"], status="processando",
            detalhe_status="transcrevendo o áudio real (local, custo zero)…")
        resultado = transcrever_video(
            item["arquivo_original"], modelo=cfg["modelo_transcricao"],
            idioma=cfg["idioma_transcricao"], pasta_tmp=pasta)
        if resultado.get("status") == "ok" and resultado.get("texto"):
            texto, status = resultado["texto"], "ok"
            segmentos = resultado.get("segmentos") or []
        elif existente and not parece_caption_spam(existente):
            texto, status = existente, "manual"
        else:
            texto, status = "", resultado.get("status") or "erro"
    banco.atualizar_lote_item(
        item["id"], transcricao=texto,
        transcricao_segmentos_json=json.dumps(
            {"status": status, "segmentos": segmentos,
             "idioma": resultado.get("idioma", ""),
             "modelo": resultado.get("modelo", ""),
             "detalhe": resultado.get("detalhe", "")},
            ensure_ascii=False))
    return texto, status, segmentos


_DETALHE_TRANSCRICAO = {
    "ok": "fala transcrita do áudio real (local)",
    "manual": "texto manual mantido",
    "sem_fala": "sem fala detectada",
    "indisponivel": "transcrição indisponível neste servidor",
    "erro": "falha ao transcrever o áudio",
    "foto": "foto, sem transcrição",
    "": "sem transcrição",
}


def processar_lote(banco, lote_id):
    """Processa todos os itens em sequência; um falhar não derruba o lote."""
    lote = banco.obter_lote(lote_id)
    if not lote:
        raise RuntimeError("lote não encontrado")
    prontos = 0
    itens = []
    try:
        cfg = normalizar_config(json.loads(lote["config_json"] or "{}"))
        itens = banco.listar_lote_itens(lote_id)
        banco.atualizar_lote(lote_id, status="processando",
                             detalhe_status=f"0 de {len(itens)}")
        for i, item in enumerate(itens, 1):
            banco.atualizar_lote(lote_id, detalhe_status=f"{i-1} de {len(itens)}")
            try:
                banco.atualizar_lote_item(item["id"], status="processando",
                                          detalhe_status="")
                info = sondar(item["arquivo_original"])
                crop = interpretar_crop_manual(item.get("crop_manual") or "", info)
                if crop is None and item.get("crop_json"):
                    crop = json.loads(item["crop_json"])
                pasta = os.path.dirname(item["arquivo_original"])
                texto_conteudo, status_transcricao, segmentos = \
                    _conteudo_do_item(banco, item, cfg, info, pasta)
                srt = segmentos_para_srt(segmentos, cfg["velocidade"]) \
                    if segmentos else ""
                canais = cfg.get("canais") or [None]
                variantes = []
                for canal in canais:
                    cfg_canal = config_canal(cfg, canal)
                    nome_da_pasta = (canal or {}).get("nome") or "principal"
                    pasta_canal = os.path.join(
                        pasta, nome_seguro(nome_da_pasta, "principal"))
                    os.makedirs(pasta_canal, exist_ok=True)
                    headline = item.get("headline") or ""
                    if canal and canal.get("headline"):
                        headline = canal["headline"].replace(
                            "{headline}", headline)
                    eh_foto = info.get("tipo_midia") == "foto"
                    destino = os.path.join(
                        pasta_canal,
                        nome_seguro(item["nome_original"]) +
                        ("-editado.jpg" if eh_foto else "-editado.mp4"))
                    if item.get("config_json"):
                        try:
                            extra_cfg = json.loads(item["config_json"])
                            if isinstance(extra_cfg, dict) and extra_cfg:
                                cfg_canal = normalizar_config({**cfg_canal, **extra_cfg})
                        except Exception:
                            pass
                    foto_item = cfg_canal.get("foto_perfil") or ""
                    if not foto_item and os.path.isdir(pasta):
                        for nome in os.listdir(pasta):
                            if nome.startswith("perfil."):
                                foto_item = os.path.join(pasta, nome)
                                break
                    aplicado = processar_item(
                        item["arquivo_original"], destino, cfg_canal,
                        headline=headline, crop=crop,
                        foto_perfil=foto_item or lote.get("foto_perfil") or "",
                        pasta_tmp=pasta_canal, segmentos=segmentos)
                    depois_canal = os.path.join(pasta_canal, "depois.jpg")
                    if eh_foto:
                        depois_canal = destino
                    else:
                        extrair_frame(destino, depois_canal)
                    descricao = descricao_item(
                        headline, cfg, item["nome_original"],
                        transcricao=texto_conteudo, canal=canal,
                        status_transcricao=status_transcricao)
                    with open(os.path.join(pasta_canal, "descricao.txt"), "w",
                              encoding="utf-8") as f:
                        f.write(descricao)
                    with open(os.path.join(pasta_canal, "transcricao.txt"),
                              "w", encoding="utf-8") as f:
                        f.write(texto_transcricao(texto_conteudo,
                                              status_transcricao))
                    if srt:
                        with open(os.path.join(pasta_canal, "transcricao.srt"),
                                  "w", encoding="utf-8") as f:
                            f.write(srt)
                    variantes.append({
                        "canal": nome_da_pasta,
                        "arroba": cfg_canal.get("arroba", ""),
                        "arquivo": destino,
                        "depois": depois_canal,
                        "descricao": descricao,
                        "transcricao": texto_conteudo,
                        "transcricao_status": status_transcricao,
                        "transcricao_srt": srt,
                        "legenda_sincronizada": bool(
                            aplicado.get("legenda_sincronizada"))})
                primeira = variantes[0]
                banco.atualizar_lote_item(
                    item["id"], status="pronto",
                    arquivo_final=primeira["arquivo"],
                    depois=primeira["depois"],
                    descricao_post=primeira["descricao"],
                    variantes_json=json.dumps(variantes, ensure_ascii=False),
                    detalhe_status=(
                        f"{len(variantes)} canal(is) de destino, custo US$ 0; "
                        + _DETALHE_TRANSCRICAO.get(status_transcricao,
                                                   status_transcricao)
                        + ("; legenda sincronizada queimada"
                           if primeira["legenda_sincronizada"] else "")))
                prontos += 1
            except Exception as exc:
                banco.atualizar_lote_item(item["id"], status="falhou",
                                          detalhe_status=str(exc))
        for item_atual in banco.listar_lote_itens(lote_id):
            if item_atual.get("status") == "processando":
                banco.atualizar_lote_item(
                    item_atual["id"], status="falhou",
                    detalhe_status="processamento interrompido")
        banco.atualizar_lote(
            lote_id, status="pronto" if prontos else "falhou",
            detalhe_status=f"{prontos} de {len(itens)} prontos")
    except Exception as exc:
        for item_atual in banco.listar_lote_itens(lote_id):
            if item_atual.get("status") == "processando":
                banco.atualizar_lote_item(
                    item_atual["id"], status="falhou",
                    detalhe_status=str(exc) or "processamento interrompido")
        banco.atualizar_lote(
            lote_id, status="pronto" if prontos else "falhou",
            detalhe_status=str(exc) or "processamento interrompido")
    return prontos
