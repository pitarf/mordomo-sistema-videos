"""Garimpo público do Instagram, sem API da Meta e sem contornar restrições.

Acesso HTTP comum a páginas públicas. Não autentica, não usa cookies,
não resolve CAPTCHA, não segue proxies de terceiros e não tenta contornar
bloqueios. O Instagram pode não entregar metadados ou mídia.
"""
import html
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

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag.lower() == "meta":
            chave = (a.get("property") or a.get("name") or "").lower()
            valor = a.get("content", "")
            if chave and valor and chave not in self.meta:
                self.meta[chave] = html.unescape(valor)
        elif tag.lower() == "link" and "canonical" in (a.get("rel") or "").lower():
            self.canonical = a.get("href", "")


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

    def inspecionar(self, valor):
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
        return {
            "url": canonica, "tipo": tipo, "titulo": titulo[:300],
            "descricao": descricao[:2000],
            "miniatura": imagem if imagem.startswith("https://") else "",
            "video_url": video, "disponivel": bool(video),
            "observacao": (
                "Mídia pública encontrada. Confirme que você tem autorização para reutilizá-la."
                if video else
                "A página não expôs um arquivo de vídeo acessível. O Instagram pode ocultar "
                "mídias e listagens; não fazemos login nem contornamos bloqueios."
            ),
        }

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
