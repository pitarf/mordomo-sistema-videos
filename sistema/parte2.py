"""Parte 2 (preparação local, sem deploy e sem gasto de API).

Três peças:
1. Marca d'água com o @ do perfil, queimada no vídeo via ffmpeg,
   configurável e posicionada para não tampar a legenda (que fica
   por volta de 68-72% da altura; os padrões evitam essa faixa).
2. Descrição do post gerada a partir do roteiro/transcrição, de forma
   determinística (sem chamar IA): gancho, transcrição, palavras-chave,
   hashtags e chamada. Pronta para copiar e colar na rede social.
3. Base de edição em massa: expandir um modelo + lista de variações em
   vários pedidos de vídeo de uma vez (estilo Fábrica de Reels), para a
   fila existente processar um por vez. O desenho completo, incluindo o
   que ainda falta decidir, está em PARTE-2.md.
"""
import os
import re
import subprocess
import unicodedata
from collections import Counter

POSICOES = ("inferior-esquerda", "inferior-direita", "superior-esquerda",
            "superior-direita", "centro-inferior")
TAMANHOS = {"pequeno": 0.028, "medio": 0.038, "grande": 0.052}  # fração da largura


def normalizar_arroba(valor: str) -> str:
    """'@Perfil ' -> '@perfil'; vazio continua vazio; rejeita lixo."""
    v = (valor or "").strip().lstrip("@").strip().lower()
    if not v:
        return ""
    v = re.sub(r"[^a-z0-9._]", "", v)
    if not v or len(v) > 30:
        return ""
    return "@" + v


def config_marca(video: dict, leva: dict | None = None) -> dict:
    """Config efetiva da marca: vídeo manda, leva é o padrão da pasta."""
    import json
    bruto = {}
    if video.get("marca_json"):
        try:
            bruto = json.loads(video["marca_json"]) or {}
        except ValueError:
            bruto = {}
    arroba = normalizar_arroba(video.get("arroba") or (leva or {}).get("arroba") or "")
    posicao = bruto.get("posicao") or "inferior-esquerda"
    if posicao not in POSICOES:
        posicao = "inferior-esquerda"
    tamanho = bruto.get("tamanho") or "medio"
    if tamanho not in TAMANHOS:
        tamanho = "medio"
    try:
        opacidade = float(bruto.get("opacidade", 0.9))
    except (TypeError, ValueError):
        opacidade = 0.9
    opacidade = min(1.0, max(0.2, opacidade))
    return {"arroba": arroba, "posicao": posicao, "tamanho": tamanho,
            "opacidade": opacidade, "fundo": bool(bruto.get("fundo", True))}


def _escapar_drawtext(texto: str) -> str:
    return (texto.replace("\\", "\\\\").replace(":", "\\:")
            .replace("'", "\\'").replace("%", "\\%"))


def filtro_marca(config: dict) -> str:
    """Filtro drawtext do ffmpeg. Margem segura de 4% da largura.

    Posições inferiores ficam a 6% da altura da base: abaixo da legenda
    (68-72%) e acima da interface típica de Reels/Shorts/TikTok.
    """
    margem = "w*0.04"
    pos = config["posicao"]
    x = {"inferior-esquerda": margem, "superior-esquerda": margem,
         "inferior-direita": f"w-text_w-{margem}",
         "superior-direita": f"w-text_w-{margem}",
         "centro-inferior": "(w-text_w)/2"}[pos]
    y = (f"h-text_h-h*0.06" if pos.startswith(("inferior", "centro"))
         else "h*0.04")
    fonte = TAMANHOS[config["tamanho"]]
    partes = [f"drawtext=text='{_escapar_drawtext(config['arroba'])}'",
              f"fontsize=w*{fonte}", f"x={x}", f"y={y}",
              f"fontcolor=white@{config['opacidade']:.2f}",
              "borderw=2", f"bordercolor=black@{config['opacidade']:.2f}"]
    if config["fundo"]:
        partes += ["box=1", f"boxcolor=black@{0.45 * config['opacidade']:.2f}",
                   "boxborderw=10"]
    return ":".join(partes)


def aplicar_marca_dagua(origem: str, destino: str, config: dict) -> str:
    """Queima o @ no vídeo (re-encode). Sem @, só devolve a origem."""
    if not config.get("arroba"):
        return origem
    proc = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", origem,
         "-vf", filtro_marca(config), "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "19", "-c:a", "copy", "-movflags", "+faststart", destino],
        capture_output=True, text=True, timeout=600)
    if proc.returncode != 0 or not os.path.exists(destino):
        raise RuntimeError("ffmpeg falhou na marca d'água: " + proc.stderr[-300:])
    return destino


# -- descrição do post -----------------------------------------------------

_PARADAS = set("""a o e de do da dos das em no na nos nas um uma uns umas que
para por com sem se ao aos à às ele ela eles elas isso esse essa este esta
foi foram ser são era eram mais muito já não sim mas ou como quando onde
quem qual quais porque porquê então também só apenas ainda depois antes
sobre entre até desde pelo pela pelos pelas lhe lhes meu minha seu sua
nosso nossa você voces vocês eu nós dia dias ano anos coisa coisas vez
vezes outro outra outros outras todo toda todos todas mesmo mesma
tudo está estão estava estavam tem têm tinha vai vão vem vêm faz fazem
fez pode podem quer querem sabe sabem fica ficam ficou diz dizem""".split())


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto)
                   if not unicodedata.combining(c))


def palavras_chave(texto: str, limite: int = 8) -> list[str]:
    palavras = re.findall(r"[a-zà-ÿ]{3,}", texto.lower())
    contagem = Counter(p for p in palavras if p not in _PARADAS)
    return [p for p, _ in contagem.most_common(limite)]


def _transcricao(video: dict, plano: dict | None) -> str:
    frases = [b.get("frase", "").strip() for b in (plano or {}).get("beats", [])]
    frases = [f for f in frases if f]
    if frases:
        return " ".join(frases)
    roteiro = re.sub(r"\[.*?\]", "", video.get("roteiro") or "").strip()
    return re.sub(r"\s+", " ", roteiro) or (video.get("ideia") or "").strip()


def gerar_descricao(video: dict, plano: dict | None = None,
                    leva: dict | None = None) -> str:
    """Descrição pronta para copiar. Determinística: custo zero, sem IA.

    Estrutura pensada para engajamento e busca na rede social:
    gancho na primeira linha, transcrição (texto pesquisável), chamada
    para comentar/seguir, palavras-chave e hashtags no fim.
    """
    config = config_marca(video, leva)
    titulo = (video.get("titulo") or video.get("ideia") or "").strip()
    transcricao = _transcricao(video, plano)
    chaves = palavras_chave(f"{titulo} {transcricao}")
    hashtags = ["#" + _sem_acento(c).replace(" ", "") for c in chaves[:6]]
    for fixa in ("#curiosidades", "#vocesabia", "#shorts"):
        if fixa not in hashtags:
            hashtags.append(fixa)
    linhas = []
    if titulo:
        linhas += [titulo if titulo.endswith(("?", "!", ".")) else titulo + "?", ""]
    if transcricao and transcricao.lower() != titulo.lower():
        linhas += [transcricao, ""]
    linhas.append("Você já sabia disso? Comenta aqui embaixo 👇")
    if config["arroba"]:
        linhas.append(f"Segue {config['arroba']} para mais vídeos assim todos os dias.")
    if chaves:
        linhas += ["", "Palavras-chave: " + ", ".join(chaves)]
    linhas += ["", " ".join(hashtags[:9])]
    return "\n".join(linhas).strip() + "\n"


# -- edição em massa (base) ------------------------------------------------

def expandir_massa(modelo: dict, variacoes: list[dict]) -> list[dict]:
    """Modelo + variações -> lista de pedidos prontos para criar_video.

    Cada variação é um dict de campos; texto do modelo pode usar
    {chave} para interpolar valores da variação (ex.: ideia
    "E se {tema}?" com variações [{"tema": "a Lua sumisse"}, ...]).
    Campo presente na variação sobrescreve o do modelo.
    """
    pedidos = []
    for variacao in variacoes:
        pedido = {}
        for chave, valor in {**modelo, **variacao}.items():
            if isinstance(valor, str) and "{" in valor:
                try:
                    valor = valor.format(**variacao)
                except (KeyError, IndexError):
                    pass  # placeholder sem valor fica como está, visível p/ corrigir
            pedido[chave] = valor
        if (pedido.get("ideia") or "").strip():
            pedidos.append(pedido)
    return pedidos


def variacoes_de_linhas(texto: str, campo: str = "ideia") -> list[dict]:
    """Uma ideia por linha (colar lista pronta) -> variações."""
    return [{campo: linha.strip()} for linha in (texto or "").splitlines()
            if linha.strip()]
