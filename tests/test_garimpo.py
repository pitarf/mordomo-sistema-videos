"""Testes do Garimpo: respostas simuladas, sem rede real."""
import http.client
import os
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("PAINEL_USUARIO", "rafael")
os.environ.setdefault("PAINEL_SENHA", "senha-de-teste")
os.environ.setdefault("RENDER_MODO", "local-exemplo")
from sistema.garimpo import ErroGarimpo, GarimpoInstagram, normalizar_url
from sistema.web import Painel

HTML = b"""<html><head>
<meta property="og:title" content="Reel de teste">
<meta property="og:description" content="Legenda de teste">
<meta property="og:image" content="https://scontent.cdninstagram.com/thumb.jpg">
<meta property="og:video" content="https://scontent.cdninstagram.com/video.mp4">
</head></html>"""


class TestGarimpo(unittest.TestCase):
    def test_normaliza_perfil_e_link(self):
        self.assertEqual(normalizar_url("@perfil"), "https://www.instagram.com/perfil/")
        self.assertEqual(normalizar_url("https://www.instagram.com/reel/ABC/"),
                         "https://www.instagram.com/reel/ABC/")

    def test_recusa_host_estranho(self):
        with self.assertRaises(ErroGarimpo):
            normalizar_url("https://instagram.com.evil.test/perfil")

    def test_inspeciona_link_publico(self):
        g = GarimpoInstagram(abrir=lambda url: HTML)
        item = g.inspecionar("https://www.instagram.com/reel/ABC/")
        self.assertEqual(item["tipo"], "publicacao")
        self.assertEqual(item["titulo"], "Reel de teste")
        self.assertTrue(item["disponivel"])

    def test_perfil_sem_video_nao_inventa_listagem(self):
        g = GarimpoInstagram(abrir=lambda url: b"<html><head><title>Perfil</title></head></html>")
        item = g.inspecionar("@perfil")
        self.assertEqual(item["tipo"], "perfil")
        self.assertFalse(item["disponivel"])

    def test_extrai_reels_de_json_publico_embutido(self):
        pagina = b"""<html><head></head><body><script type="application/json">
        {"items":[{"shortcode":"ABC123","video_url":"https://scontent.cdninstagram.com/video.mp4",
        "display_url":"https://scontent.cdninstagram.com/thumb.jpg",
        "caption":{"text":"Legenda publica"}}]}
        </script></body></html>"""
        g = GarimpoInstagram(abrir=lambda url: pagina)
        itens = g.inspecionar_varios("@perfil")
        self.assertEqual(len(itens), 1)
        self.assertEqual(itens[0]["url"], "https://www.instagram.com/reel/ABC123/")
        self.assertEqual(itens[0]["descricao"], "Legenda publica")
        self.assertTrue(itens[0]["disponivel"])

    def test_script_sem_type_com_video_versions_e_permalink_reels(self):
        pagina = b"""<html><script>
        {"items":[{"permalink":"https://www.instagram.com/reels/XYZ123/",
        "video_versions":[{"url":"https://scontent.cdninstagram.com/video.mp4"}],
        "edge_media_to_caption":{"edges":[{"node":{"text":"Legenda via edge"}}]}}]}
        </script></html>"""
        g = GarimpoInstagram(abrir=lambda url: pagina)
        itens = g.inspecionar_varios("@perfil")
        self.assertEqual(len(itens), 1)
        self.assertEqual(itens[0]["url"], "https://www.instagram.com/reels/XYZ123/")
        self.assertEqual(itens[0]["descricao"], "Legenda via edge")
        self.assertTrue(itens[0]["disponivel"])

    def test_json_muito_profundo_nao_derruba_garimpo(self):
        aninhado = "{}"
        for _ in range(120):
            aninhado = "{\"nivel\":" + aninhado + "}"
        pagina = ("<script type=\"application/json\">" + aninhado + "</script>").encode()
        g = GarimpoInstagram(abrir=lambda url: pagina)
        itens = g.inspecionar_varios("@perfil")
        self.assertEqual(len(itens), 1)
        self.assertEqual(itens[0]["tipo"], "perfil")
        self.assertFalse(itens[0]["disponivel"])

    def test_json_nao_autoriza_host_de_video_externo(self):
        pagina = b"""<script type="application/json">
        {"items":[{"shortcode":"ABC123","video_url":"https://evil.test/video.mp4"}]}
        </script>"""
        g = GarimpoInstagram(abrir=lambda url: pagina)
        itens = g.inspecionar_varios("@perfil")
        self.assertEqual(len(itens), 1)
        self.assertEqual(itens[0]["tipo"], "perfil")
        self.assertFalse(itens[0]["disponivel"])

    def test_nao_contorna_bloqueio(self):
        def bloqueado(url):
            raise ErroGarimpo("O Instagram restringiu o acesso público.")
        g = GarimpoInstagram(abrir=bloqueado)
        with self.assertRaises(ErroGarimpo):
            g.inspecionar("@perfil")

    def test_download_so_host_cdn_permitido(self):
        g = GarimpoInstagram(abrir=lambda url: HTML,
                             baixar=lambda url, destino, limite: 123)
        self.assertEqual(g.baixar_video(
            {"video_url": "https://scontent.cdninstagram.com/v.mp4"}, "x"), 123)
        with self.assertRaises(ErroGarimpo):
            g.baixar_video({"video_url": "https://evil.test/v.mp4"}, "x")


class TestGarimpoPainel(unittest.TestCase):
    def test_busca_por_link_e_importa_para_editor(self):
        with tempfile.TemporaryDirectory() as tmp:
            painel = Painel(os.path.join(tmp, "dados"))
            painel.garimpo.inspecionar_varios = lambda url: [{
                "url": url, "tipo": "publicacao", "titulo": "Reel teste",
                "descricao": "Legenda do vídeo", "miniatura": "",
                "video_url": "https://scontent.cdninstagram.com/video.mp4",
                "disponivel": True, "observacao": "Mídia pública encontrada."
            }]

            def baixar(item, destino, limite=0):
                with open(destino, "wb") as arquivo:
                    arquivo.write(b"video autorizado")
                return 16

            painel.garimpo.baixar_video = baixar
            servidor = ThreadingHTTPServer(("127.0.0.1", 0), painel.handler())
            threading.Thread(target=servidor.serve_forever, daemon=True).start()
            porta = servidor.server_address[1]

            def req(metodo, rota, corpo=None, cab=None):
                conn = http.client.HTTPConnection("127.0.0.1", porta)
                conn.request(metodo, rota, corpo, cab or {})
                resp = conn.getresponse()
                dados = resp.read()
                headers = dict(resp.getheaders())
                conn.close()
                return resp.status, headers, dados

            try:
                _, headers, _ = req(
                    "POST", "/login", "usuario=rafael&senha=senha-de-teste",
                    {"Content-Type": "application/x-www-form-urlencoded"})
                cookie = headers["Set-Cookie"].split(";")[0]
                status, _, pagina = req("GET", "/garimpo", cab={"Cookie": cookie})
                self.assertEqual(status, 200)
                self.assertIn("links individuais".encode(), pagina)

                status, _, pagina = req(
                    "POST", "/garimpo/inspecionar", "links=https%3A%2F%2Fwww.instagram.com%2Freel%2FABC%2F",
                    {"Cookie": cookie, "Content-Type": "application/x-www-form-urlencoded"})
                self.assertEqual(status, 200)
                self.assertIn(b"Reel teste", pagina)
                token = pagina.decode().split("name=\"token\" value=\"")[1].split("\"")[0]
                with patch("sistema.web.preparar_item", return_value={}):
                    status, headers, _ = req(
                        "POST", "/garimpo/importar",
                        "token=" + token + "&indices=0&autorizo=1",
                        {"Cookie": cookie, "Content-Type": "application/x-www-form-urlencoded"})
                self.assertEqual(status, 303)
                self.assertTrue(headers["Location"].startswith("/editor-lote/"))
                lote_id = headers["Location"].rsplit("/", 1)[1]
                itens = painel.banco.listar_lote_itens(lote_id)
                self.assertEqual(len(itens), 1)
                self.assertEqual(itens[0]["headline"], "Reel teste")
                self.assertTrue(os.path.exists(itens[0]["arquivo_original"]))
                # Uma falha de download não deve deixar lote nem pasta órfãos.
                status, _, pagina = req(
                    "POST", "/garimpo/inspecionar",
                    "links=https%3A%2F%2Fwww.instagram.com%2Freel%2FABC%2F",
                    {"Cookie": cookie, "Content-Type": "application/x-www-form-urlencoded"})
                self.assertEqual(status, 200)
                token_falha = pagina.decode().split(
                    'name="token" value="')[1].split('"')[0]
                lotes_antes = {l["id"] for l in painel.banco.listar_lotes()}
                pasta_lotes = os.path.join(painel.pasta_dados, "lotes")
                pastas_antes = set(os.listdir(pasta_lotes))

                def falhar_download(item, destino, limite=0):
                    raise ErroGarimpo("download indisponível")

                painel.garimpo.baixar_video = falhar_download
                status, _, pagina = req(
                    "POST", "/garimpo/importar",
                    "token=" + token_falha + "&indices=0&autorizo=1",
                    {"Cookie": cookie, "Content-Type": "application/x-www-form-urlencoded"})
                self.assertEqual(status, 200)
                self.assertIn(b"Nenhum v", pagina)
                self.assertEqual(
                    {l["id"] for l in painel.banco.listar_lotes()}, lotes_antes)
                self.assertEqual(set(os.listdir(pasta_lotes)), pastas_antes)
            finally:
                servidor.shutdown()
                servidor.server_close()




if __name__ == "__main__":
    unittest.main()
