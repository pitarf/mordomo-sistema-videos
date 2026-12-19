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
4. processa todos em sequência, gera prévia antes/depois por item,
   descrição do post por vídeo e ZIP final (montado na camada web).

Tudo determinístico e local. Nenhuma rede, nenhuma IA, nenhum gasto.
"""
import json
import os
import re
import statistics
import subprocess
import textwrap

from .parte2 import gerar_descricao, normalizar_arroba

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
        "titulo_tamanho": 35,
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
        # Aba Extras: anti-duplicidade
        "anti_duplicidade": True,
        "velocidade": 1.02,
        "espelhar": False,
        "limpar_metadados": True,
    }


def normalizar_config(bruto: dict | None) -> dict:
    cfg = config_padrao()
    for chave, valor in (bruto or {}).items():
        if chave in cfg and valor not in (None, ""):
            cfg[chave] = valor
    cfg["largura"] = max(240, min(2160, int(cfg["largura"]) // 2 * 2))
    cfg["altura"] = max(240, min(3840, int(cfg["altura"]) // 2 * 2))
    if cfg["fundo"] not in ("cor", "imagem", "desfocado", "preencher"):
        cfg["fundo"] = "cor"
    for cor in ("cor_fundo", "cor_texto", "cor_nome", "cor_arroba",
                "inferior_cor", "marca_cor"):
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
                  "inferior_fundo", "legendas", "anti_duplicidade"):
        cfg[chave] = bool(cfg[chave])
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
    topo = int(H * 0.225) if (cfg["perfil"] or cfg["headline"]) \
        else int(H * 0.04)
    caixa_h = H - topo - int(H * 0.03)
    escala = min(W / max(2, largura_fonte), caixa_h / max(2, altura_fonte))
    escala *= cfg["zoom"] / 100.0
    escala_w = max(2, int(largura_fonte * escala) // 2 * 2)
    escala_h = max(2, int(altura_fonte * escala) // 2 * 2)
    w = min(escala_w, W)
    h = min(escala_h, caixa_h)
    corte_x = int((escala_w - w) * cfg["pos_x"] / 100) // 2 * 2
    corte_y = int((escala_h - h) * cfg["pos_y"] / 100) // 2 * 2
    return {"x": (W - w) // 2, "y": topo, "w": w, "h": h, "topo": topo,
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
    """'x,y,largura,altura' em pixels -> crop válido ou None."""
    partes = re.findall(r"\d+", texto or "")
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


def gerar_overlay(destino_png, cfg, headline, pasta_tmp, foto_perfil="",
                  caixa=None, logo=""):
    """PNG transparente do canvas: perfil no topo, headline abaixo,
    rodapé sobre a parte baixa do vídeo (layout dos prints)."""
    W, H = cfg["largura"], cfg["altura"]
    caixa = caixa or {"x": 0, "y": int(H * 0.225), "w": W,
                      "h": int(H * 0.72)}
    margem = int(W * 0.055)
    fonte = cfg["fonte"]
    # fundo transparente de verdade: sem zerar o alfa, o PNG sai preto opaco
    filtros = ["format=rgba", "colorchannelmixer=aa=0"]
    tem_foto = bool(foto_perfil and os.path.exists(foto_perfil))
    mostrar_perfil = cfg["perfil"] and (cfg["nome_perfil"] or cfg["arroba"]
                                        or tem_foto)
    # -- topo: foto redonda + nome + selo azul + @ ----------------------
    diametro = int(W * 0.13)
    perfil_y = int(H * 0.028)
    nome_tam = int(W * 0.048)
    arroba_tam = int(W * 0.041)
    largura_nome = int(len(cfg["nome_perfil"]) * nome_tam * 0.66)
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
                selo_x = x_texto + largura_nome + int(W * 0.018)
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
    if cfg["legendas"] and headline.strip():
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
        filtros.append(_drawtext(
            cfg["arroba"], tamanho, str(marca_x), str(marca_y),
            cor_marca, nome_fonte=fonte, contorno=True,
            fundo_texto=True))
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
                   foto_perfil="", pasta_tmp=None, logo=""):
    """Edita um vídeo do lote. Devolve dict com o que foi aplicado."""
    cfg = normalizar_config(cfg)
    info = sondar(origem)
    if crop is None and cfg["remover_bordas"]:
        crop = detectar_bordas(origem, info)
    pasta_tmp = pasta_tmp or os.path.dirname(destino)
    os.makedirs(pasta_tmp, exist_ok=True)
    grafo_base, caixa, usa_imagem = _filtro_base(cfg, crop, info)
    overlay = os.path.join(pasta_tmp, "overlay-lote.png")
    gerar_overlay(overlay, cfg, headline, pasta_tmp, foto_perfil,
                  caixa=caixa, logo=logo or cfg.get("logo") or "")
    velocidade = cfg["velocidade"]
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
                "metadados_limpos": cfg["limpar_metadados"]}
    pos = f"setpts=PTS/{velocidade}" if abs(velocidade - 1.0) > 0.001 else "null"
    grafo = grafo_base + f";[base]{pos}[vel];[vel][1:v]overlay=0:0:shortest=1[out]"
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
    _rodar(cmd)
    return {"crop": crop, "info": info, "caixa": caixa, "tipo_midia": "video",
            "velocidade": velocidade,
            "espelhar": cfg["espelhar"],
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


def descricao_item(headline, cfg, nome_original="", transcricao="",
                   canal=None):
    """Descrição por vídeo/canal, do título + transcrição que ele deu.

    Determinística, custo zero, sem IA: gancho, transcrição como texto
    pesquisável, chamada, segue o @ do canal de destino, palavras-chave
    e hashtags. Pronta para copiar.
    """
    cfg = config_canal(cfg, canal)
    titulo = (headline or "").strip() or re.sub(
        r"[-_]+", " ", os.path.splitext(nome_original)[0]).strip()
    video = {"ideia": titulo, "titulo": titulo,
             "roteiro": (transcricao or "").strip()[:4000],
             "arroba": cfg.get("arroba", "")}
    return gerar_descricao(video, None, None)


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


def processar_lote(banco, lote_id):
    """Processa todos os itens em sequência; um falhar não derruba o lote."""
    lote = banco.obter_lote(lote_id)
    if not lote:
        raise RuntimeError("lote não encontrado")
    cfg = normalizar_config(json.loads(lote["config_json"] or "{}"))
    itens = banco.listar_lote_itens(lote_id)
    banco.atualizar_lote(lote_id, status="processando",
                         detalhe_status=f"0 de {len(itens)}")
    prontos = 0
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
            canais = cfg.get("canais") or [None]
            variantes = []
            for canal in canais:
                cfg_canal = config_canal(cfg, canal)
                nome_canal = (canal or {}).get("nome") or "principal"
                pasta_canal = os.path.join(
                    pasta, nome_seguro(nome_canal, "principal"))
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
                processar_item(item["arquivo_original"], destino, cfg_canal,
                               headline=headline, crop=crop,
                               foto_perfil=lote.get("foto_perfil") or "",
                               pasta_tmp=pasta_canal)
                depois_canal = os.path.join(pasta_canal, "depois.jpg")
                if eh_foto:
                    depois_canal = destino
                else:
                    extrair_frame(destino, depois_canal)
                descricao = descricao_item(
                    headline, cfg, item["nome_original"],
                    transcricao=item.get("transcricao") or "", canal=canal)
                with open(os.path.join(pasta_canal, "descricao.txt"), "w",
                          encoding="utf-8") as f:
                    f.write(descricao)
                variantes.append({"canal": nome_canal,
                                  "arroba": cfg_canal.get("arroba", ""),
                                  "arquivo": destino,
                                  "depois": depois_canal,
                                  "descricao": descricao})
            primeira = variantes[0]
            banco.atualizar_lote_item(
                item["id"], status="pronto",
                arquivo_final=primeira["arquivo"],
                depois=primeira["depois"],
                descricao_post=primeira["descricao"],
                variantes_json=json.dumps(variantes, ensure_ascii=False),
                detalhe_status=(f"{len(variantes)} canal(is) de destino, "
                                "custo US$ 0"))
            prontos += 1
        except Exception as exc:
            banco.atualizar_lote_item(item["id"], status="falhou",
                                      detalhe_status=str(exc))
    banco.atualizar_lote(
        lote_id, status="pronto" if prontos else "falhou",
        detalhe_status=f"{prontos} de {len(itens)} prontos")
    return prontos
