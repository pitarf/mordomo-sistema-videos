"""Testes do Garimpo: respostas simuladas, sem rede real."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sistema.garimpo import ErroGarimpo, GarimpoInstagram, normalizar_url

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


if __name__ == "__main__":
    unittest.main()
