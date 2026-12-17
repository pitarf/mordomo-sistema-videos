"""Importação oficial dos vídeos do próprio canal (parte 2).

Dois caminhos legítimos, sem scraping e sem senha do Instagram:
1) exportação oficial em ZIP enviada pelo dono (já no editor em lote);
2) Instagram API with Instagram Login (Meta): conta profissional
   (Business/Creator), permissão `instagram_business_basic`, token de
   longa duração (60 dias) gerado pelo dono no painel do app Meta e
   colado aqui. Lista só as mídias da conta do token e importa as
   escolhidas pelo `media_url` que a própria API devolve.

O token fica em arquivo 0600 na pasta de dados, nunca é exibido,
nunca vai para log/erro e nunca é enviado a outro host além de
graph.instagram.com (Authorization: Bearer, fora da URL).
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

GRAPH = "https://graph.instagram.com"
# Hosts de onde a API devolve media_url/thumbnail_url.
HOSTS_MIDIA = (".fbcdn.net", ".cdninstagram.com", ".instagram.com",
               "fbcdn.net", "cdninstagram.com")
MAX_BYTES_VIDEO = 500 * 1024 * 1024


class ErroInstagram(Exception):
    """Erro seguro para mostrar na tela (nunca contém o token)."""


def _host_ok(url):
    try:
        p = urllib.parse.urlparse(url or "")
    except ValueError:
        return False
    host = (p.hostname or "").lower()
    return p.scheme == "https" and any(
        host == h.lstrip(".") or host.endswith(h) for h in HOSTS_MIDIA)


class InstagramImport:
    """Cliente da API oficial + cofre local do token.

    `abrir` é injetável para testes mock (sem rede/gasto): recebe
    (url, headers) e devolve bytes; para download, (url, headers, destino,
    limite) grava o arquivo e devolve o tamanho.
    """

    def __init__(self, pasta_dados, abrir=None, baixar=None):
        self.pasta = pasta_dados
        self.caminho_token = os.path.join(pasta_dados, "instagram.json")
        self._abrir = abrir or self._abrir_real
        self._baixar = baixar or self._baixar_real

    # -- cofre do token ----------------------------------------------------
    def estado(self):
        """Estado público da conexão: sem token, nunca."""
        dados = self._ler()
        if not dados:
            return {"conectado": False}
        return {"conectado": True, "username": dados.get("username", ""),
                "ig_id": dados.get("ig_id", ""),
                "account_type": dados.get("account_type", ""),
                "salvo_em": dados.get("salvo_em", "")}

    def _ler(self):
        try:
            with open(self.caminho_token, encoding="utf-8") as f:
                dados = json.load(f)
            return dados if dados.get("token") else None
        except (OSError, ValueError):
            return None

    def salvar_token(self, token, perfil, salvo_em=""):
        os.makedirs(self.pasta, exist_ok=True)
        dados = {"token": token.strip(), "ig_id": str(perfil["ig_id"]),
                 "username": perfil.get("username", ""),
                 "account_type": perfil.get("account_type", ""),
                 "salvo_em": salvo_em}
        # escreve já restrito: cria 0600 antes de gravar o conteúdo
        fd = os.open(self.caminho_token,
                     os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.fchmod(fd, 0o600)
            os.write(fd, json.dumps(dados).encode())
        finally:
            os.close(fd)
        return self.estado()

    def desconectar(self):
        try:
            os.remove(self.caminho_token)
        except OSError:
            pass

    # -- API oficial ---------------------------------------------------------
    def _get_json(self, caminho, token, params=None):
        url = GRAPH + caminho
        if params:
            url += "?" + urllib.parse.urlencode(params)
        try:
            bruto = self._abrir(url, {"Authorization": f"Bearer {token}"})
        except ErroInstagram:
            raise
        except Exception as exc:  # rede/HTTP: mensagem sem token nem URL
            raise ErroInstagram(
                "A Meta não respondeu ou recusou a chamada. Confira se o "
                "token é de longa duração, se a conta é profissional e se "
                "a permissão instagram_business_basic foi concedida.") from exc
        try:
            dados = json.loads(bruto.decode("utf-8", "replace")
                               if isinstance(bruto, bytes) else bruto)
        except ValueError as exc:
            raise ErroInstagram("Resposta inválida da Meta.") from exc
        if isinstance(dados, dict) and dados.get("error"):
            erro = dados["error"]
            msg = str(erro.get("message") or "erro da API")
            # nunca ecoar nada que possa conter o token
            if token and token in msg:
                msg = "token recusado pela Meta"
            raise ErroInstagram(f"Meta recusou: {msg[:200]}")
        return dados

    def validar_token(self, token):
        """Confere o token no /me e devolve o perfil do próprio canal."""
        token = (token or "").strip()
        if len(token) < 20:
            raise ErroInstagram("Cole o token de longa duração gerado no "
                                "painel do app da Meta.")
        dados = self._get_json("/me", token, {
            "fields": "user_id,username,account_type"})
        ig_id = dados.get("user_id") or dados.get("id")
        if not ig_id:
            raise ErroInstagram("A Meta não devolveu o id da conta; "
                                "confira a permissão do token.")
        return {"ig_id": str(ig_id), "username": dados.get("username", ""),
                "account_type": dados.get("account_type", "")}

    def conectar(self, token, salvo_em=""):
        perfil = self.validar_token(token)
        return self.salvar_token(token, perfil, salvo_em)

    def listar_videos(self, limite=50):
        """Vídeos do próprio canal (media_type=VIDEO com media_url)."""
        dados = self._ler()
        if not dados:
            raise ErroInstagram("Nenhum canal conectado. Cole o token "
                                "oficial ou use upload/exportação ZIP.")
        campos = ("id,caption,media_type,media_product_type,media_url,"
                  "thumbnail_url,permalink,timestamp")
        videos, caminho, params = [], f"/{dados['ig_id']}/media", {
            "fields": campos, "limit": min(max(limite, 1), 100)}
        while caminho and len(videos) < limite:
            pagina = self._get_json(caminho, dados["token"], params)
            for item in pagina.get("data") or []:
                if item.get("media_type") != "VIDEO":
                    continue
                if not _host_ok(item.get("media_url")):
                    # media_url pode vir omitido (áudio licenciado etc.)
                    continue
                videos.append({
                    "id": str(item["id"]),
                    "caption": item.get("caption") or "",
                    "media_product_type": item.get("media_product_type", ""),
                    "media_url": item["media_url"],
                    "thumbnail_url": item.get("thumbnail_url") or "",
                    "permalink": item.get("permalink") or "",
                    "timestamp": item.get("timestamp") or ""})
                if len(videos) >= limite:
                    break
            prox = ((pagina.get("paging") or {}).get("next") or "")
            # paging.next já traz token na URL: nunca seguir nem exibir;
            # paginar pelo cursor com o token só no header.
            cursor = ((pagina.get("paging") or {}).get("cursors") or {}
                      ).get("after")
            if not prox or not cursor:
                break
            caminho = f"/{dados['ig_id']}/media"
            params = {"fields": campos, "limit": 100, "after": cursor}
        return videos

    def baixar_video(self, media_url, destino, limite=MAX_BYTES_VIDEO):
        if not _host_ok(media_url):
            raise ErroInstagram("URL de mídia fora dos hosts da Meta; "
                                "importação recusada.")
        os.makedirs(os.path.dirname(destino) or ".", exist_ok=True)
        tamanho = self._baixar(media_url, {}, destino, limite)
        if not tamanho:
            raise ErroInstagram("Download vazio da mídia escolhida.")
        return tamanho

    # -- rede real (só quando o dono conecta de verdade) --------------------
    @staticmethod
    def _abrir_real(url, headers):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read(2 * 1024 * 1024)
        except urllib.error.HTTPError as exc:
            corpo = exc.read(64 * 1024)
            if corpo:
                return corpo  # _get_json traduz o erro da Meta
            raise

    @staticmethod
    def _baixar_real(url, headers, destino, limite):
        req = urllib.request.Request(url, headers=headers)
        total = 0
        parcial = destino + ".parcial"
        try:
            with urllib.request.urlopen(req, timeout=120) as resp, \
                    open(parcial, "wb") as f:
                while True:
                    bloco = resp.read(1024 * 1024)
                    if not bloco:
                        break
                    total += len(bloco)
                    if total > limite:
                        raise ErroInstagram(
                            "Vídeo maior que o limite de importação.")
                    f.write(bloco)
            os.replace(parcial, destino)
            return total
        except BaseException:
            try:
                os.remove(parcial)
            except OSError:
                pass
            raise
