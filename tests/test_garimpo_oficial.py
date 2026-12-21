"""Garimpo oficial: unidade + integração com fonte controlada.

A fonte controlada imita o contrato da Business Discovery e do CDN da
Meta; não é prova de conta real da Meta (isso exige app/token do dono).
"""
import http.client
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["PAINEL_USUARIO"] = "rafael"
os.environ["PAINEL_SENHA"] = "senha-de-teste"
os.environ["RENDER_MODO"] = "local-exemplo"

from sistema.garimpo import (ErroGarimpo, GarimpoOficial, _RedirectSeguro,
                             normalizar_perfil)
from sistema.web import Painel

MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64
PAYLOAD = {"business_discovery": {
    "username": "canal.teste", "name": "Canal Teste", "media_count": 3,
    "media": {"data": [
        {"id": "111", "caption": "Vídeo um\nlegenda", "media_type": "VIDEO",
         "media_product_type": "REELS",
         "media_url": "https://scontent.cdninstagram.com/v/um.mp4",
         "thumbnail_url": "https://scontent.cdninstagram.com/t/um.jpg",
         "permalink": "https://www.instagram.com/reel/abc/",
         "timestamp": "2026-12-01T10:00:00+0000"},
        {"id": "222", "caption": "Sem arquivo", "media_type": "VIDEO",
         "media_product_type": "REELS", "permalink": "https://x/2",
         "timestamp": "2026-12-02T10:00:00+0000"},
        {"id": "333", "caption": "Carrossel", "media_type": "CAROUSEL_ALBUM",
         "children": {"data": [
             {"id": "334", "media_type": "VIDEO",
              "media_url": "https://video.fbcdn.net/v/dois.mp4",
              "permalink": "https://www.instagram.com/p/xyz/",
              "timestamp": "2026-12-03T10:00:00+0000"}]}},
        {"id": "444", "media_type": "IMAGE",
         "media_url": "https://scontent.cdninstagram.com/i.jpg"},
    ]}}}


def fonte_controlada(status=200, payload=None):
    chamadas = []

    def abrir(url, headers, timeout):
        chamadas.append((url, headers, timeout))
        return status, {}, json.dumps(PAYLOAD if payload is None else payload).encode()

    def baixar(url, destino, limite, timeout):
        with open(destino, "wb") as f:
            f.write(MP4)
        return len(MP4)

    return abrir, baixar, chamadas


def servico(status=200, payload=None):
    abrir, baixar, chamadas = fonte_controlada(status, payload)
    return GarimpoOficial("1234567890", "token-oficial-de-teste-123456",
                          abrir=abrir, baixar=baixar,
                          intervalo_minimo=0), chamadas


class TestNormalizacao(unittest.TestCase):
    def test_aceita_arroba_nome_e_url(self):
        for valor in ("@Canal.Teste", "canal.teste",
                      "https://www.instagram.com/canal.teste/",
                      "instagram.com/canal.teste?igsh=abc"):
            self.assertEqual(normalizar_perfil(valor), "canal.teste")

    def test_recusa_ssrf_post_e_host_estranho(self):
        for valor in ("https://169.254.169.254/latest/meta-data",
                      "http://www.instagram.com/canal.teste",
                      "https://www.instagram.com/reel/abc/",
                      "https://evil.example/canal.teste",
                      "https://user:pass@www.instagram.com/canal.teste",
                      "@../etc", "", "@p"):
            with self.assertRaises(ErroGarimpo, msg=valor):
                normalizar_perfil(valor)


class TestBuscaOficial(unittest.TestCase):
    def test_sem_configuracao_explica_limitacao(self):
        g = GarimpoOficial("", "", intervalo_minimo=0)
        with self.assertRaises(ErroGarimpo) as ctx:
            g.buscar("@canal.teste")
        self.assertEqual(ctx.exception.status, 503)
        self.assertIn("não permite descobrir", str(ctx.exception))

    def test_descoberta_parseia_video_carrossel_e_indisponivel(self):
        g, chamadas = servico()
        busca = g.buscar("https://www.instagram.com/canal.teste/")
        self.assertEqual([v["id"] for v in busca["videos"]],
                         ["111", "222", "334"])
        self.assertTrue(busca["videos"][0]["disponivel"])
        self.assertFalse(busca["videos"][1]["disponivel"])
        self.assertEqual(busca["videos"][1]["media_url"], "")
        url, headers, _ = chamadas[0]
        self.assertTrue(url.startswith("https://graph.facebook.com/"))
        self.assertIn("business_discovery.username(canal.teste)",
                      urllib.parse.unquote(url))
        self.assertNotIn("token-oficial", url)  # token só no header
        self.assertTrue(headers["Authorization"].startswith("Bearer "))

    def test_erros_401_403_429_e_timeout(self):
        for status, esperado in ((401, 403), (403, 403), (429, 429)):
            g, _ = servico(status, {"error": {"code": status,
                                              "message": "recusado"}})
            with self.assertRaises(ErroGarimpo) as ctx:
                g.buscar("@canal.teste")
            self.assertEqual(ctx.exception.status, esperado)

        def abrir_timeout(url, headers, timeout):
            raise TimeoutError("lento")

        g = GarimpoOficial("1234567890", "token-oficial-de-teste-123456",
                           abrir=abrir_timeout, intervalo_minimo=0)
        with self.assertRaises(ErroGarimpo) as ctx:
            g.buscar("@canal.teste")
        self.assertEqual(ctx.exception.status, 502)

    def test_perfil_sem_descoberta_eh_404_honesto(self):
        g, _ = servico(payload={})
        with self.assertRaises(ErroGarimpo) as ctx:
            g.buscar("@pessoal")
        self.assertEqual(ctx.exception.status, 404)
        self.assertIn("profissional", str(ctx.exception))


class TestDownloadSeguro(unittest.TestCase):
    def test_baixa_so_cdn_meta_e_valida_magic(self):
        g, _ = servico()
        busca = g.buscar("@canal.teste")
        with tempfile.TemporaryDirectory() as tmp:
            destino = os.path.join(tmp, "v.mp4")
            self.assertEqual(g.baixar(busca["videos"][0], destino), len(MP4))
            with self.assertRaises(ErroGarimpo):
                g.baixar(busca["videos"][1], destino)
            for url in ("https://169.254.169.254/x.mp4",
                        "http://scontent.cdninstagram.com/x.mp4",
                        "https://cdninstagram.com.evil.example/x.mp4"):
                with self.assertRaises(ErroGarimpo, msg=url):
                    g.baixar({"disponivel": True, "media_url": url}, destino)

    def test_conteudo_que_nao_e_video_e_recusado_e_apagado(self):
        abrir, _, _ = fonte_controlada()

        def baixar_html(url, destino, limite, timeout):
            with open(destino, "wb") as f:
                f.write(b"<html>nao e video</html>")
            return 24

        g = GarimpoOficial("1234567890", "token-oficial-de-teste-123456",
                           abrir=abrir, baixar=baixar_html,
                           intervalo_minimo=0)
        with tempfile.TemporaryDirectory() as tmp:
            destino = os.path.join(tmp, "v.mp4")
            with self.assertRaises(ErroGarimpo):
                g.baixar({"disponivel": True,
                          "media_url": "https://video.fbcdn.net/v.mp4"},
                         destino)
            self.assertFalse(os.path.exists(destino))

    def test_redirect_para_fora_do_cdn_e_recusado(self):
        handler = _RedirectSeguro((".cdninstagram.com", ".fbcdn.net"))
        with self.assertRaises(ErroGarimpo):
            handler.redirect_request(
                None, None, 302, "Found", {},
                "https://169.254.169.254/latest/meta-data")


class TestFluxoCompletoControlado(unittest.TestCase):
    """perfil -> descoberta -> seleção -> download -> Editor em lote."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.painel = Painel(cls.tmp)
        g, _ = servico()
        cls.painel.garimpo = g
        cls.servidor = cls.painel.servir(porta=0)
        cls.porta = cls.servidor.server_address[1]
        cls.thread = threading.Thread(target=cls.servidor.serve_forever,
                                      daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()

    def _req(self, metodo, rota, form=None, cookie=""):
        corpo = urllib.parse.urlencode(form or {}, doseq=True)
        conn = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=10)
        conn.request(metodo, rota, corpo,
                     {"Content-Type": "application/x-www-form-urlencoded",
                      "Cookie": cookie})
        resp = conn.getresponse()
        dados = resp.read()
        cab = {k: v for k, v in resp.getheaders()}
        conn.close()
        return resp.status, cab, dados

    def test_buscar_selecionar_importar_para_lote(self):
        status, _, _ = self._req("POST", "/api/garimpo/buscar",
                                 {"perfil": "@canal.teste"})
        self.assertEqual(status, 401)  # sem login não busca
        status, cab, _ = self._req(
            "POST", "/login",
            {"usuario": "rafael", "senha": "senha-de-teste"})
        self.assertIn(status, (200, 302, 303))
        cookie = cab.get("Set-Cookie", "").split(";")[0]
        status, _, dados = self._req("POST", "/api/garimpo/buscar",
                                     {"perfil": "@canal.teste"}, cookie)
        self.assertEqual(status, 200)
        busca = json.loads(dados)
        self.assertEqual(len(busca["videos"]), 3)
        self.assertNotIn(b"media_url", dados)  # URL de download não vaza
        status, _, dados = self._req(
            "POST", "/api/garimpo/importar",
            {"perfil": "canal.teste", "media_ids": ["111", "334"]}, cookie)
        self.assertEqual(status, 200, dados)
        resultado = json.loads(dados)
        self.assertEqual(resultado["importados"], 2)
        itens = self.painel.banco.listar_lote_itens(resultado["lote_id"])
        self.assertEqual(len(itens), 2)
        for item in itens:
            self.assertTrue(os.path.exists(item["arquivo_original"]))
        status, _, dados = self._req("GET", "/editor-lote/garimpo",
                                     cookie=cookie)
        self.assertEqual(status, 200)
        self.assertIn("Garimpo".encode(), dados)


if __name__ == "__main__":
    unittest.main()
