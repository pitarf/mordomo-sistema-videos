"""Garimpo público do Instagram, sem API da Meta e sem contornar restrições.

Acesso HTTP comum a páginas públicas. Não autentica, não usa cookies,
não resolve CAPTCHA, não segue proxies de terceiros e não tenta contornar
bloqueios. O Instagram pode não entregar metadados ou mídia.
"""
import html
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

MAX_HTML = 2 * 1024 * 1024
MAX_VIDEO = 500 * 1024 * 1024
HOSTS_INSTAGRAM = ("instagram.com", "www.instagram.com")
HOSTS_MIDIA = (".cdninstagram.com", ".fbcdn.net")


class ErroGarimpo(Exception):
    """Erro seguro para exibição no painel."""


def normalizar_url(valor):
    valor = (valor or "").strip()
    if not valor:
        raise ErroGarimpo("Informe um link ou perfil do Instagram.")
    if valor.startswith("@"):
        valor = "https://www.instagram.com/" + valor[1:].strip("/")
    elif re.fullmatch(r"[A-Za-z0-9._]{1,30}", valor):
        valor = "https://www.instagram.com/" + valor
    elif valor.startswith("instagram.com/"):
        valor = "https://" + valor
    try:
        p = urllib.parse.urlparse(valor)
    except ValueError as exc:
        raise ErroGarimpo("Link inválido.") from exc
    if p.scheme != "https" or (p.hostname or "").lower() not in HOSTS_INSTAGRAM:
        raise ErroGarimpo("Por segurança, só aceito links HTTPS do instagram.com.")
    partes = [x for x in p.path.split("/") if x]
    if not partes:
        raise ErroGarimpo("O link não identifica um perfil ou publicação.")
    return urllib.parse.urlunparse(("https", "www.instagram.com",
                                    "/" + "/".join(partes) + "/", "", "", ""))


def _url_midia_ok(url):
    try:
        p = urllib.parse.urlparse(url or "")
    except ValueError:
        return False
    host = (p.hostname or "").lower()
    return p.scheme == "https" and any(host.endswith(s) for s in HOSTS_MIDIA)


class _RedirectSeguro(urllib.request.HTTPRedirectHandler):
    def __init__(self, hosts):
        super().__init__()
        self.hosts = tuple(hosts)

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        p = urllib.parse.urlparse(newurl)
        host = (p.hostname or "").lower()
        if p.scheme != "https" or not any(
                host == h.lstrip(".") or host.endswith("." + h.lstrip(".")) for h in self.hosts):
            raise ErroGarimpo("Redirecionamento para host não permitido.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _abrir_seguro(url, headers, hosts, timeout, limite=None, destino=None):
    opener = urllib.request.build_opener(_RedirectSeguro(hosts))
    req = urllib.request.Request(url, headers=headers)
    with opener.open(req, timeout=timeout) as resp:
        if destino is None:
            return resp.read((limite or MAX_HTML) + 1)
        total = 0
        with open(destino, "wb") as f:
            while True:
                bloco = resp.read(1024 * 1024)
                if not bloco:
                    break
                total += len(bloco)
                if total > limite:
                    raise ErroGarimpo("O vídeo excede o limite de importação.")
                f.write(bloco)
        return total


class _Metadados(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta = {}
        self.canonical = ""
        self.scripts = []
        self._script_tipo = ""
        self._script_partes = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag.lower() == "meta":
            chave = (a.get("property") or a.get("name") or "").lower()
            valor = a.get("content", "")
            if chave and valor and chave not in self.meta:
                self.meta[chave] = html.unescape(valor)
        elif tag.lower() == "link" and "canonical" in (a.get("rel") or "").lower():
            self.canonical = a.get("href", "")
        elif tag.lower() == "script":
            self._script_tipo = (a.get("type") or "script").lower()
            self._script_partes = []

    def handle_data(self, data):
        if self._script_tipo:
            self._script_partes.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "script":
            if self._script_tipo:
                self.scripts.append((self._script_tipo, "".join(self._script_partes)))
            self._script_tipo = ""
            self._script_partes = []


class GarimpoInstagram:
    """Lê apenas metadados que a página pública entregar espontaneamente.

    O callback de rede é injetável em testes. Não há fallback para login,
    Graph API, endpoints privados, browser automatizado ou cookies.
    """
    def __init__(self, abrir=None, baixar=None):
        self._abrir = abrir or self._abrir_real
        self._baixar = baixar or self._baixar_real

    @staticmethod
    def _abrir_real(url):
        # O redirect handler impede que um redirect da página vire SSRF.
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (compatible; GarimpoConteudo/1.0)",
            "Accept": "text/html,application/xhtml+xml"})
        opener = urllib.request.build_opener(_RedirectSeguro(HOSTS_INSTAGRAM))
        with opener.open(req, timeout=12) as resp:
            tipo = resp.headers.get("Content-Type", "")
            if "text/html" not in tipo:
                raise ErroGarimpo("O Instagram não retornou uma página HTML pública.")
            return resp.read(MAX_HTML + 1)

    def _ler_pagina(self, valor):
        url = normalizar_url(valor)
        try:
            bruto = self._abrir(url)
        except ErroGarimpo:
            raise
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as exc:
            codigo = getattr(exc, "code", None)
            if codigo in (401, 403, 429):
                raise ErroGarimpo(
                    "O Instagram restringiu o acesso público a esta página. "
                    "Não tentaremos contornar a restrição.") from exc
            raise ErroGarimpo(
                "Não foi possível acessar a página pública agora. "
                "Tente novamente ou envie o arquivo autorizado.") from exc
        if len(bruto) > MAX_HTML:
            raise ErroGarimpo("A página excedeu o limite de leitura.")
        texto = bruto.decode("utf-8", "replace") if isinstance(bruto, bytes) else str(bruto)
        parser = _Metadados()
        parser.feed(texto)
        m = parser.meta
        video = m.get("og:video:secure_url") or m.get("og:video") or ""
        if video and not _url_midia_ok(video):
            video = ""
        imagem = m.get("og:image", "")
        tipo = "publicacao" if re.search(r"/(p|reel|reels|tv)/", url) else "perfil"
        titulo = m.get("og:title") or m.get("twitter:title") or ""
        descricao = m.get("og:description") or m.get("description") or ""
        canonica = parser.canonical
        if not canonica.startswith("https://www.instagram.com/"):
            canonica = url
        item = {
            "url": canonica, "tipo": tipo, "titulo": titulo[:300],
            "descricao": descricao[:2000],
            "miniatura": imagem if _url_midia_ok(imagem) else "",
            "video_url": video, "disponivel": bool(video),
            "observacao": (
                "Mídia pública encontrada. Confirme que você tem autorização para reutilizá-la."
                if video else
                "A página não expôs um arquivo de vídeo acessível. O Instagram pode ocultar "
                "mídias e listagens; não fazemos login nem contornamos bloqueios."
            ),
        }
        return item, parser

    def inspecionar(self, valor):
        return self._ler_pagina(valor)[0]

    @staticmethod
    def _texto_legenda(obj):
        caption = obj.get("caption") or obj.get("edge_media_to_caption") or ""
        if isinstance(caption, dict):
            edges = caption.get("edges") or []
            if edges and isinstance(edges[0], dict):
                caption = (edges[0].get("node") or {}).get("text", "")
            else:
                caption = caption.get("text", "")
        if isinstance(caption, list):
            caption = " ".join(str(x) for x in caption)
        return str(caption or "")

    @staticmethod
    def _valor_video(obj):
        for chave in ("video_url", "videoUrl", "contentUrl", "og:video"):
            valor = obj.get(chave)
            if isinstance(valor, str) and _url_midia_ok(valor):
                return valor
        versoes = obj.get("video_versions") or obj.get("videoVersions") or []
        if isinstance(versoes, list):
            for versao in versoes:
                if isinstance(versao, dict):
                    valor = versao.get("url")
                    if isinstance(valor, str) and _url_midia_ok(valor):
                        return valor
        return ""

    def _posts_embutidos(self, parser, perfil_url, limite=50):
        encontrados, vistos = [], set()
        nos_visitados = 0
        max_nos = 100000
        max_profundidade = 80

        def visitar(obj, profundidade=0):
            nonlocal nos_visitados
            nos_visitados += 1
            if (len(encontrados) >= limite or nos_visitados > max_nos
                    or profundidade > max_profundidade):
                return
            if isinstance(obj, list):
                for filho in obj:
                    visitar(filho, profundidade + 1)
                    if len(encontrados) >= limite or nos_visitados > max_nos:
                        break
                return
            if not isinstance(obj, dict):
                return

            video = self._valor_video(obj)
            codigo = (obj.get("shortcode") or obj.get("code") or
                      obj.get("shortCode") or "")
            permalink = obj.get("permalink") or obj.get("url") or ""
            if not (isinstance(permalink, str) and
                    permalink.startswith("https://www.instagram.com/") and
                    re.search(r"/(p|reel|reels|tv)/", permalink)):
                permalink = (f"https://www.instagram.com/reel/{codigo}/"
                             if isinstance(codigo, str) and
                             re.fullmatch(r"[A-Za-z0-9_-]{4,30}", codigo)
                             else "")
            if video and permalink and permalink not in vistos:
                vistos.add(permalink)
                caption = self._texto_legenda(obj)
                titulo = obj.get("title") or (caption[:120] if caption else "Vídeo público")
                thumb = (obj.get("thumbnail_url") or obj.get("display_url") or
                         obj.get("thumbnailUrl") or "")
                if not thumb:
                    imagens = obj.get("image_versions2") or {}
                    candidatas = imagens.get("candidates", []) if isinstance(imagens, dict) else []
                    if candidatas and isinstance(candidatas[0], dict):
                        thumb = candidatas[0].get("url", "")
                encontrados.append({
                    "url": permalink, "tipo": "publicacao",
                    "titulo": str(titulo)[:300], "descricao": caption[:2000],
                    "miniatura": thumb if _url_midia_ok(thumb) else "",
                    "video_url": video, "disponivel": True,
                    "observacao": "Mídia encontrada nos dados incorporados à página pública. "
                                  "Confirme que você tem autorização para reutilizá-la."
                })
            for valor in obj.values():
                if isinstance(valor, (dict, list)):
                    visitar(valor, profundidade + 1)
                    if len(encontrados) >= limite or nos_visitados > max_nos:
                        break

        for tipo, conteudo in parser.scripts:
            if "json" not in tipo and not conteudo.lstrip().startswith(("{", "[")):
                continue
            try:
                dados = json.loads(conteudo.strip())
            except (ValueError, TypeError, RecursionError):
                # json.loads também pode exceder a pilha em JSON profundamente aninhado.
                continue
            try:
                visitar(dados)
            except RecursionError:
                # JSON excessivamente profundo não deve derrubar a requisição.
                continue
            if len(encontrados) >= limite or nos_visitados > max_nos:
                break
        return encontrados

    def inspecionar_varios(self, valor):
        item, parser = self._ler_pagina(valor)
        if item["tipo"] != "perfil":
            return [item]
        posts = self._posts_embutidos(parser, item["url"])
        return posts if posts else [item]

    def baixar_video(self, item, destino, limite=MAX_VIDEO):
        url = (item or {}).get("video_url", "")
        if not _url_midia_ok(url):
            raise ErroGarimpo(
                "Não há URL direta de mídia pública compatível para importar.")
        return self._baixar(url, destino, limite)

    @staticmethod
    def _baixar_real(url, destino, limite):
        parcial = destino + ".parcial"
        try:
            total = _abrir_seguro(url, {
                "User-Agent": "Mozilla/5.0 (compatible; GarimpoConteudo/1.0)"
            }, HOSTS_MIDIA, 60, limite=limite, destino=parcial)
            if not total:
                raise ErroGarimpo("O arquivo de vídeo veio vazio.")
            os.replace(parcial, destino)
            return total
        except BaseException:
            try:
                os.remove(parcial)
            except OSError:
                pass
            raise
