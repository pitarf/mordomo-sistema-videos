"""Garimpo de vídeos do Instagram somente pela API oficial da Meta.

Caminho suportado: Business Discovery do Instagram Graph API. Uma conta
profissional (Business/Creator) conectada ao app da Meta consulta outra
conta profissional pública pelo @ e recebe metadados e, quando a Meta
disponibiliza, o ``media_url`` do vídeo.

Limites honestos (não contornados aqui):
- conta pessoal, privada ou sem vínculo profissional não é descoberta;
- sem app/token oficial configurado não há busca por @ de terceiro;
- vídeo sem ``media_url`` (ex.: áudio licenciado) aparece como
  indisponível e nunca é baixado por outro caminho;
- nada de scraping de HTML, cookie de sessão, endpoint privado,
  proxy, CAPTCHA ou bypass de rate limit/autenticação.

Configuração por ambiente (nunca exibida nem registrada em log):
- ``GARIMPO_IG_BUSINESS_ID``: id numérico da conta profissional conectada;
- ``GARIMPO_META_TOKEN``: token oficial do app/Página com as permissões
  exigidas pela Meta para Business Discovery;
- ``GARIMPO_GRAPH_VERSION``: opcional, padrão ``v21.0``.
"""
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

GRAPH_HOST = "graph.facebook.com"
RAPIDAPI_HOST = "instagram360.p.rapidapi.com"
HOSTS_MIDIA = (".cdninstagram.com", ".fbcdn.net")
MAX_BYTES_VIDEO = 500 * 1024 * 1024
MAX_RESULTADOS = 50
TIMEOUT_BUSCA = 30
TIMEOUT_DOWNLOAD = 120
_RE_USUARIO = re.compile(r"[a-z0-9._]{1,30}")
_RE_ID = re.compile(r"\d{5,30}")
_RESERVADOS = {"p", "reel", "reels", "stories", "explore", "accounts",
               "direct", "tv", "about", "developer"}


class ErroGarimpo(Exception):
    """Erro seguro para a tela; ``status`` orienta o HTTP da rota."""

    def __init__(self, mensagem, status=400):
        super().__init__(mensagem)
        self.status = status


def normalizar_perfil(valor):
    """'@perfil', 'perfil' ou URL do perfil -> username minúsculo."""
    texto = (valor or "").strip()
    if not texto:
        raise ErroGarimpo("Informe um @perfil ou a URL do perfil.")
    if texto.startswith("@"):
        texto = texto[1:]
    elif "/" in texto or "." in texto and not _RE_USUARIO.fullmatch(texto.lower()):
        bruto = texto if "://" in texto else "https://" + texto
        try:
            p = urllib.parse.urlparse(bruto)
        except ValueError as exc:
            raise ErroGarimpo("URL de perfil inválida.") from exc
        if p.scheme != "https" or (p.hostname or "").lower() not in (
                "instagram.com", "www.instagram.com"):
            raise ErroGarimpo(
                "Por segurança, só aceito @perfil ou URL HTTPS do "
                "instagram.com.")
        if p.username or p.password or p.port:
            raise ErroGarimpo("URL de perfil inválida.")
        partes = [x for x in p.path.split("/") if x]
        if len(partes) != 1:
            raise ErroGarimpo(
                "Informe a URL do perfil, não de post, reel ou story.")
        texto = partes[0]
    usuario = texto.strip().strip("/").lower()
    if (not _RE_USUARIO.fullmatch(usuario) or usuario in _RESERVADOS
            or usuario.startswith(".") or usuario.endswith(".")
            or ".." in usuario):
        raise ErroGarimpo("Perfil do Instagram inválido.")
    return usuario


def _host_midia_ok(url):
    try:
        p = urllib.parse.urlparse(url or "")
    except ValueError:
        return False
    host = (p.hostname or "").lower()
    return (p.scheme == "https" and not p.username and not p.password
            and any(host.endswith(s) for s in HOSTS_MIDIA))


class _RedirectSeguro(urllib.request.HTTPRedirectHandler):
    """Redirect só HTTPS e só para host da lista; resto é SSRF recusado."""

    def __init__(self, hosts):
        super().__init__()
        self.hosts = hosts

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        p = urllib.parse.urlparse(newurl)
        host = (p.hostname or "").lower()
        ok = p.scheme == "https" and any(
            host == h.lstrip(".") or host.endswith(h) for h in self.hosts)
        if not ok or p.username or p.password:
            raise ErroGarimpo(
                "Redirecionamento para host não permitido; download "
                "recusado.", 502)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _abrir_real(url, headers, timeout):
    """GET JSON no host fixo da Graph API ou RapidAPI. Devolve (status, headers, bytes)."""
    p = urllib.parse.urlparse(url)
    host = (p.hostname or "").lower()
    if p.scheme != "https" or host not in (GRAPH_HOST, RAPIDAPI_HOST):
        raise ErroGarimpo("Destino fora das APIs permitidas.", 502)
    opener = urllib.request.build_opener(_RedirectSeguro((host,)))
    req = urllib.request.Request(url, headers=headers)
    try:
        with opener.open(req, timeout=timeout) as resp:
            return resp.status, resp.headers, resp.read(4 * 1024 * 1024 + 1)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers, exc.read(256 * 1024)


def _baixar_real(url, destino, limite, timeout):
    """Download em fluxo do CDN da Meta, com teto e limpeza do parcial."""
    if not _host_midia_ok(url):
        raise ErroGarimpo("URL de mídia fora do CDN da Meta; recusada.", 502)
    opener = urllib.request.build_opener(_RedirectSeguro(HOSTS_MIDIA))
    req = urllib.request.Request(url, headers={"Accept": "video/*"})
    parcial = destino + ".parcial"
    total = 0
    try:
        with opener.open(req, timeout=timeout) as resp:
            tipo = (resp.headers.get_content_type() or "").lower()
            if tipo not in ("video/mp4", "video/quicktime",
                            "application/octet-stream"):
                raise ErroGarimpo(
                    f"A Meta devolveu conteúdo que não é vídeo ({tipo or 'sem tipo'}); "
                    "importação recusada.", 502)
            declarado = resp.headers.get("Content-Length")
            if declarado and declarado.isdigit() and int(declarado) > limite:
                raise ErroGarimpo("Vídeo maior que o limite de 500 MB.", 413)
            with open(parcial, "wb") as f:
                while True:
                    bloco = resp.read(1024 * 1024)
                    if not bloco:
                        break
                    total += len(bloco)
                    if total > limite:
                        raise ErroGarimpo(
                            "Vídeo maior que o limite de 500 MB.", 413)
                    f.write(bloco)
        os.replace(parcial, destino)
        return total
    except BaseException:
        try:
            os.remove(parcial)
        except OSError:
            pass
        raise


class GarimpoOficial:
    """Descoberta e download oficiais, com rate limit e concorrência baixa.

    ``abrir(url, headers, timeout) -> (status, headers, bytes)`` e
    ``baixar(url, destino, limite, timeout) -> bytes`` são injetáveis
    para teste com fonte controlada; produção usa a rede real acima.
    """

    def __init__(self, business_id=None, token=None, versao=None,
                 abrir=None, baixar=None, intervalo_minimo=1.0,
                 rapidapi_key=None):
        self.business_id = (business_id if business_id is not None else
                            os.environ.get("GARIMPO_IG_BUSINESS_ID", "")).strip()
        self.token = (token if token is not None else
                      os.environ.get("GARIMPO_META_TOKEN", "")).strip()
        self.rapidapi_key = (rapidapi_key if rapidapi_key is not None else
                             os.environ.get("GARIMPO_RAPIDAPI_KEY") or
                             os.environ.get("RAPID_API_KEY") or "").strip()
        self.versao = (versao or os.environ.get(
            "GARIMPO_GRAPH_VERSION", "v21.0")).strip()
        if not re.fullmatch(r"v\d+\.\d+", self.versao):
            self.versao = "v21.0"
        self._abrir = abrir or _abrir_real
        self._baixar = baixar or _baixar_real
        self._intervalo = intervalo_minimo
        self._ultima_busca = 0.0
        self._trava = threading.Lock()
        self._semaforo = threading.BoundedSemaphore(2)

    def estado(self):
        if len(self.rapidapi_key or "") >= 20:
            return {"configurado": True, "faltam": [], "provedor": "rapidapi"}
        faltam = []
        if not _RE_ID.fullmatch(self.business_id or ""):
            faltam.append("GARIMPO_IG_BUSINESS_ID")
        if len(self.token or "") < 20:
            faltam.append("GARIMPO_META_TOKEN")
        return {"configurado": not faltam, "faltam": faltam, "provedor": "meta"}

    def _exigir_config(self):
        estado = self.estado()
        if not estado["configurado"]:
            raise ErroGarimpo(
                "Garimpo por @ ainda não está conectado à API oficial da "
                "Meta neste servidor (falta configurar "
                + " e ".join(estado["faltam"]) + "). Sem isso, o Instagram "
                "não permite descobrir vídeos de outro perfil só pelo @. "
                "Use upload, exportação oficial em ZIP ou conecte o seu "
                "próprio canal na tela do Instagram.", 503)

    def buscar(self, perfil, limite=MAX_RESULTADOS):
        usuario = normalizar_perfil(perfil)
        self._exigir_config()
        limite = min(max(int(limite or MAX_RESULTADOS), 1), MAX_RESULTADOS)
        if len(self.rapidapi_key or "") >= 20:
            return self._buscar_rapidapi(usuario, limite)
        campos_midia = ("id,caption,media_type,media_product_type,media_url,"
                        "thumbnail_url,permalink,timestamp,"
                        "children{id,media_type,media_url,thumbnail_url,"
                        "permalink,timestamp}")
        campos = (f"business_discovery.username({usuario})"
                  "{username,name,profile_picture_url,media_count,"
                  f"media.limit({limite}){{{campos_midia}}}}}")
        url = (f"https://{GRAPH_HOST}/{self.versao}/{self.business_id}?"
               + urllib.parse.urlencode({"fields": campos}))
        with self._trava:
            espera = self._intervalo - (time.monotonic() - self._ultima_busca)
            if espera > 0:
                time.sleep(min(espera, self._intervalo))
            self._ultima_busca = time.monotonic()
        with self._semaforo:
            try:
                status, _headers, bruto = self._abrir(
                    url, {"Authorization": f"Bearer {self.token}"},
                    TIMEOUT_BUSCA)
            except ErroGarimpo:
                raise
            except Exception as exc:
                raise ErroGarimpo(
                    "A API oficial da Meta não respondeu (timeout ou rede). "
                    "Tente de novo em instantes.", 502) from exc
        dados = self._json(bruto, status)
        descoberta = dados.get("business_discovery") if isinstance(dados, dict) else None
        if not descoberta:
            raise ErroGarimpo(
                f"A Meta não devolveu vídeos para @{usuario}. Business "
                "Discovery só enxerga conta profissional (Business/Creator) "
                "pública; conta pessoal, privada ou inexistente fica fora.",
                404)
        resultados = []
        for item in ((descoberta.get("media") or {}).get("data") or []):
            resultados.extend(self._resultados_do_item(item, usuario))
        return {
            "perfil": usuario,
            "nome": descoberta.get("name") or "",
            "foto_url": descoberta.get("profile_picture_url") or "",
            "total_midia": descoberta.get("media_count"),
            "videos": resultados[:limite],
        }

    def _buscar_rapidapi(self, usuario, limite):
        headers = {
            "x-rapidapi-key": self.rapidapi_key,
            "x-rapidapi-host": RAPIDAPI_HOST,
            "User-Agent": "Mozilla/5.0",
        }
        q = urllib.parse.urlencode({"username_or_id": usuario})
        url_perfil = f"https://{RAPIDAPI_HOST}/userinfo/?{q}"
        url_reels = f"https://{RAPIDAPI_HOST}/userreels/?{q}"

        with self._trava:
            espera = self._intervalo - (time.monotonic() - self._ultima_busca)
            if espera > 0:
                time.sleep(min(espera, self._intervalo))
            self._ultima_busca = time.monotonic()

        with self._semaforo:
            try:
                st_p, _hp, br_p = self._abrir(url_perfil, headers, 8)
                st_r, _hr, br_r = self._abrir(url_reels, headers, 10)
            except ErroGarimpo:
                raise
            except Exception as exc:
                raise ErroGarimpo(
                    "A API Instagram360 (RapidAPI) não respondeu (timeout ou rede).",
                    502) from exc

        dados_p = self._json_rapidapi(br_p, st_p)
        dados_r = self._json_rapidapi(br_r, st_r)

        user_obj = (dados_p.get("data") or {}).get("user") or dados_p.get("data") or dados_p.get("user") or {}
        if not isinstance(user_obj, dict):
            user_obj = {}

        bloco_r = dados_r.get("data") if isinstance(dados_r.get("data"), dict) else dados_r
        itens = (bloco_r.get("items") or bloco_r.get("posts") or
                 dados_r.get("items") or dados_r.get("posts") or [])

        resultados = []
        for item in itens:
            res = self._extrair_reel_rapidapi(item, usuario)
            if res:
                resultados.append(res)
            if len(resultados) >= limite:
                break

        return {
            "perfil": user_obj.get("username") or usuario,
            "nome": user_obj.get("full_name") or "",
            "foto_url": user_obj.get("profile_pic_url_hd") or user_obj.get("profile_pic_url") or "",
            "total_midia": user_obj.get("media_count"),
            "videos": resultados[:limite],
        }

    @staticmethod
    def _json_rapidapi(bruto, status):
        try:
            dados = json.loads(bruto.decode("utf-8", "replace")
                               if isinstance(bruto, bytes) else bruto)
        except (ValueError, AttributeError) as exc:
            raise ErroGarimpo("Resposta inválida da RapidAPI.", 502) from exc
        if not isinstance(dados, dict) or status >= 400 or dados.get("status") == "error":
            msg = str((dados or {}).get("message") or (dados or {}).get("detail") or "erro na RapidAPI")
            raise ErroGarimpo(f"RapidAPI recusou a busca: {msg[:200]}",
                              status if 400 <= status < 600 else 502)
        return dados

    @staticmethod
    def _extrair_reel_rapidapi(item, usuario):
        if not isinstance(item, dict):
            return None
        media = (item.get("node") or {}).get("media") or item.get("media") or item.get("node") or item
        if not isinstance(media, dict):
            return None
        code = media.get("code") or media.get("shortcode") or ""
        mid = str(media.get("id") or media.get("pk") or code or "")
        if not mid:
            return None
        video_versions = media.get("video_versions") or []
        url = ""
        if isinstance(video_versions, list) and video_versions:
            url = (video_versions[0] or {}).get("url") or ""
        url = url or media.get("video_url") or media.get("media_url") or ""
        disponivel = _host_midia_ok(url)
        img_cand = ((media.get("image_versions2") or {}).get("candidates") or [])
        thumb = ""
        if isinstance(img_cand, list) and img_cand:
            thumb = (img_cand[0] or {}).get("url") or ""
        thumb = thumb or media.get("thumbnail_url") or media.get("display_url") or ""
        cap = media.get("caption")
        if isinstance(cap, dict):
            cap = cap.get("text") or ""
        return {
            "id": mid,
            "perfil": usuario,
            "caption": str(cap or ""),
            "tipo": "REELS",
            "media_url": url if disponivel else "",
            "thumbnail_url": thumb,
            "permalink": f"https://www.instagram.com/reel/{code}/" if code else "",
            "timestamp": str(media.get("taken_at") or ""),
            "disponivel": disponivel,
            "status": "disponível" if disponivel else "sem url de vídeo na RapidAPI",
        }

    def buscar_por_links(self, links_texto):
        self._exigir_config()
        if len(self.rapidapi_key or "") < 20:
            raise ErroGarimpo("Importação por links exige GARIMPO_RAPIDAPI_KEY configurada.", 503)
        codigos = []
        for linha in (links_texto or "").splitlines():
            m = re.search(r"instagram\.com/(?:[^/]+/)?(?:reel|reels|p|tv)/([A-Za-z0-9_-]+)", linha.strip())
            if m and m.group(1) not in codigos:
                codigos.append(m.group(1))
        if not codigos:
            raise ErroGarimpo("Nenhum link válido do Instagram encontrado (/reel/ ou /p/).")
        headers = {
            "x-rapidapi-key": self.rapidapi_key,
            "x-rapidapi-host": RAPIDAPI_HOST,
            "User-Agent": "Mozilla/5.0",
        }
        videos = []
        for code in codigos[:MAX_RESULTADOS]:
            q = urllib.parse.urlencode({"code_or_id": code})
            url = f"https://{RAPIDAPI_HOST}/postinfo/?{q}"
            try:
                st, _h, br = self._abrir(url, headers, 10)
                dados = self._json_rapidapi(br, st)
                item = (dados.get("data") or {}).get("items")
                alvo = item[0] if isinstance(item, list) and item else (dados.get("data") or dados)
                res = self._extrair_reel_rapidapi(alvo, "links")
                if res:
                    videos.append(res)
            except Exception:
                continue
        return {"perfil": "links", "nome": "Links importados", "videos": videos}

    @staticmethod
    def _resultados_do_item(item, usuario):
        filhos = ((item.get("children") or {}).get("data") or [])
        itens = filhos if filhos else [item]
        saida = []
        for midia in itens:
            if midia.get("media_type") != "VIDEO":
                continue
            url = midia.get("media_url") or ""
            disponivel = _host_midia_ok(url)
            saida.append({
                "id": str(midia.get("id") or item.get("id") or ""),
                "perfil": usuario,
                "caption": item.get("caption") or midia.get("caption") or "",
                "tipo": midia.get("media_product_type")
                        or item.get("media_product_type") or "VIDEO",
                "media_url": url if disponivel else "",
                "thumbnail_url": midia.get("thumbnail_url")
                                 or item.get("thumbnail_url") or "",
                "permalink": midia.get("permalink")
                             or item.get("permalink") or "",
                "timestamp": midia.get("timestamp")
                             or item.get("timestamp") or "",
                "disponivel": disponivel,
                "status": "disponível" if disponivel else
                          "sem arquivo na API oficial",
            })
        return [r for r in saida if r["id"]]

    def _json(self, bruto, status):
        try:
            dados = json.loads(bruto.decode("utf-8", "replace")
                               if isinstance(bruto, bytes) else bruto)
        except (ValueError, AttributeError) as exc:
            raise ErroGarimpo("Resposta inválida da API da Meta.", 502) from exc
        erro = dados.get("error") if isinstance(dados, dict) else None
        if erro or status >= 400:
            codigo = (erro or {}).get("code")
            if status == 429 or codigo in (4, 17, 32, 613):
                raise ErroGarimpo(
                    "Limite de chamadas da Meta atingido (429). Aguarde e "
                    "tente de novo; o Garimpo não contorna rate limit.", 429)
            if status in (401, 403) or codigo in (10, 190, 200, 294):
                raise ErroGarimpo(
                    "A Meta recusou a autorização do Garimpo "
                    f"({status}). Confira o app, as permissões de Business "
                    "Discovery e se o token oficial segue válido.", 403)
            msg = str((erro or {}).get("message") or "erro da API")
            if self.token and self.token in msg:
                msg = "token recusado pela Meta"
            raise ErroGarimpo(f"Meta recusou a busca: {msg[:200]}",
                              status if 400 <= status < 600 else 502)
        return dados

    def baixar(self, resultado, destino, limite=MAX_BYTES_VIDEO):
        """Baixa só resultado que a busca oficial acabou de devolver."""
        url = (resultado or {}).get("media_url") or ""
        if not resultado.get("disponivel") or not _host_midia_ok(url):
            raise ErroGarimpo(
                "Este vídeo não veio com arquivo na API oficial; "
                "importação recusada.", 422)
        os.makedirs(os.path.dirname(destino) or ".", exist_ok=True)
        with self._semaforo:
            try:
                tamanho = self._baixar(url, destino, limite, TIMEOUT_DOWNLOAD)
            except ErroGarimpo:
                raise
            except Exception as exc:
                raise ErroGarimpo(
                    "Download do CDN da Meta falhou (timeout ou rede).",
                    502) from exc
        if not tamanho or not os.path.exists(destino):
            raise ErroGarimpo("Download vazio da mídia escolhida.", 502)
        with open(destino, "rb") as f:
            cabeca = f.read(16)
        if len(cabeca) < 12 or cabeca[4:8] != b"ftyp":
            os.remove(destino)
            raise ErroGarimpo(
                "O arquivo baixado não é um vídeo MP4/MOV válido; "
                "importação recusada.", 422)
        return tamanho
