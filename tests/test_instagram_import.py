"""Importação oficial dos canais dele: mock, sem rede e sem gasto."""
import http.client
import json
import os
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("PAINEL_USUARIO", "rafael")
os.environ.setdefault("PAINEL_SENHA", "senha-de-teste")
os.environ.setdefault("RENDER_MODO", "local-exemplo")

from sistema.instagram_import import ErroInstagram, InstagramImport
from sistema.web import Painel

TOKEN = "token-de-teste-com-mais-de-vinte-caracteres"
MIDIA = {
    "data": [
        {"id": "111", "caption": "Meme da mesa\n#humor",
         "media_type": "VIDEO", "media_product_type": "REELS",
         "media_url": "https://video.fbcdn.net/v/mesa.mp4",
         "thumbnail_url": "https://scontent.cdninstagram.com/t.jpg",
         "permalink": "https://www.instagram.com/reel/x/",
         "timestamp": "2026-12-10T12:00:00+0000"},
        {"id": "222", "caption": "foto", "media_type": "IMAGE",
         "media_url": "https://scontent.cdninstagram.com/f.jpg"},
        {"id": "333", "caption": "sem arquivo", "media_type": "VIDEO",
         "media_product_type": "REELS"},
        {"id": "444", "caption": "host estranho", "media_type": "VIDEO",
         "media_url": "https://exemplo.com/video.mp4"},
    ],
    "paging": {"cursors": {"after": "cursor1"},
               "next": "https://graph.instagram.com/x?access_token=SEGREDO"},
}


def _abrir(url, headers):
    assert headers["Authorization"] == f"Bearer {TOKEN}"
    assert TOKEN not in url  # token nunca na URL
    if url.startswith("https://graph.instagram.com/me"):
        return json.dumps({"user_id": "999", "username": "meucanal",
                           "account_type": "Media_Creator"}).encode()
    if "/999/media" in url and "after=cursor1" in url:
        return json.dumps({"data": [], "paging": {}}).encode()
    if "/999/media" in url:
        return json.dumps(MIDIA).encode()
    raise AssertionError(url)


def _baixar(url, headers, destino, limite):
    # vídeo sintético de verdade para a prévia do lote funcionar
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                    "-i", "testsrc2=s=360x640:r=15:d=1", "-c:v", "libx264",
                    destino], check=True)
    return os.path.getsize(destino)


class TestClienteOficial(unittest.TestCase):
    def test_conectar_listar_e_token_restrito(self):
        with tempfile.TemporaryDirectory() as tmp:
            ig = InstagramImport(tmp, abrir=_abrir, baixar=_baixar)
            estado = ig.conectar(TOKEN, salvo_em="2026-12-16")
            self.assertEqual(estado["username"], "meucanal")
            self.assertNotIn(TOKEN, json.dumps(estado))
            modo = stat.S_IMODE(os.stat(ig.caminho_token).st_mode)
            self.assertEqual(modo, 0o600)
            videos = ig.listar_videos()
            # só vídeo do canal com media_url de host da Meta
            self.assertEqual([v["id"] for v in videos], ["111"])
            destino = os.path.join(tmp, "v.mp4")
            self.assertGreater(
                ig.baixar_video(videos[0]["media_url"], destino), 0)
            with self.assertRaises(ErroInstagram):
                ig.baixar_video("https://exemplo.com/v.mp4", destino)
            ig.desconectar()
            self.assertFalse(ig.estado()["conectado"])
            with self.assertRaises(ErroInstagram):
                ig.listar_videos()

    def test_erro_da_meta_sem_vazar_token(self):
        def abrir_erro(url, headers):
            return json.dumps({"error": {
                "message": f"token {TOKEN} inválido"}}).encode()
        with tempfile.TemporaryDirectory() as tmp:
            ig = InstagramImport(tmp, abrir=abrir_erro)
            with self.assertRaises(ErroInstagram) as ctx:
                ig.validar_token(TOKEN)
            self.assertNotIn(TOKEN, str(ctx.exception))


class TestFluxoPainel(unittest.TestCase):
    def test_grade_e_importacao_para_lote(self):
        with tempfile.TemporaryDirectory() as tmp:
            painel = Painel(os.path.join(tmp, "dados"))
            painel.instagram = InstagramImport(
                painel.pasta_dados, abrir=_abrir, baixar=_baixar)
            servidor = ThreadingHTTPServer(("127.0.0.1", 0),
                                           painel.handler())
            threading.Thread(target=servidor.serve_forever,
                             daemon=True).start()
            porta = servidor.server_address[1]

            def req(metodo, rota, corpo=None, cookie=""):
                conn = http.client.HTTPConnection("127.0.0.1", porta)
                conn.request(metodo, rota, body=corpo, headers={
                    "Cookie": cookie,
                    "Content-Type": "application/x-www-form-urlencoded"})
                resp = conn.getresponse()
                dados = resp.read().decode("utf-8", "replace")
                return resp.status, resp.getheader("Location"), \
                    resp.getheader("Set-Cookie"), dados

            try:
                _, _, set_cookie, _ = req(
                    "POST", "/login",
                    "usuario=rafael&senha=senha-de-teste")
                cookie = set_cookie.split(";")[0]
                status, _, _, html = req("GET", "/editor-lote", cookie=cookie)
                self.assertEqual(status, 200)
                self.assertIn("Importar dos meus canais", html)
                self.assertIn("Exportar suas informações", html)
                status, destino, _, _ = req(
                    "POST", "/editor-lote/instagram/token",
                    f"token={TOKEN}", cookie)
                self.assertEqual((status, destino),
                                 (303, "/editor-lote/instagram"))
                status, _, _, html = req(
                    "GET", "/editor-lote/instagram", cookie=cookie)
                self.assertEqual(status, 200)
                self.assertIn("@meucanal", html)
                self.assertIn("Meme da mesa", html)
                self.assertIn('name="media_ids" value="111"', html)
                self.assertNotIn(TOKEN, html)
                # id fora da lista oficial é ignorado; 111 entra no lote
                status, destino, _, _ = req(
                    "POST", "/editor-lote/instagram/importar",
                    "media_ids=111&media_ids=999999", cookie)
                self.assertEqual(status, 303)
                self.assertTrue(destino.startswith("/editor-lote/"))
                lote_id = destino.rsplit("/", 1)[1]
                itens = painel.banco.listar_lote_itens(lote_id)
                self.assertEqual(len(itens), 1)
                self.assertEqual(itens[0]["headline"], "Meme da mesa")
                self.assertTrue(os.path.exists(itens[0]["arquivo_original"]))
                status, _, _, html = req("GET", destino, cookie=cookie)
                self.assertEqual(status, 200)
                self.assertIn("1 vídeos", html)
            finally:
                servidor.shutdown()


if __name__ == "__main__":
    unittest.main()
