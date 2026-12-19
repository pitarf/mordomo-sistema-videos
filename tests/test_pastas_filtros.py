import http.client
import os
import pathlib
import tempfile
import threading
import unittest
import urllib.parse

os.environ.setdefault("PAINEL_USUARIO", "rafael")
os.environ.setdefault("PAINEL_SENHA", "senha-de-teste")
os.environ.setdefault("RENDER_MODO", "local-exemplo")

from sistema.web import Painel

RAIZ = pathlib.Path(__file__).resolve().parents[1]


class TestPastasFiltros(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.painel = Painel(cls.tmp)
        fila = cls.painel.pedidos
        pf1 = fila.criar_perfil("Roblox conta 1", "roblox-e-se", {},
                                usuario_id="rafael",
                                agente_nome="Agente Roblox conta 1")
        pf2 = fila.criar_perfil("Pixel teste", "animacao-pixel-art", {},
                                usuario_id="rafael",
                                agente_nome="Agente Pixel teste")
        fila.criar("E se o patinete voasse?", estilo="roblox-e-se",
                   extras={"palavra_comentario": "PATINETE"},
                   perfil_id=pf1["id"], usuario_id="rafael", admin=True)
        fila.criar("Um gato astronauta", estilo="animacao-pixel-art",
                   extras={"palavra_comentario": "LUA"},
                   perfil_id=pf2["id"], usuario_id="rafael", admin=True)
        cls.pf1 = pf1
        cls.servidor = cls.painel.servir("127.0.0.1", 0)
        cls.porta = cls.servidor.server_address[1]
        threading.Thread(target=cls.servidor.serve_forever,
                         daemon=True).start()
        conn = http.client.HTTPConnection("127.0.0.1", cls.porta)
        conn.request("POST", "/login",
                     urllib.parse.urlencode(
                         {"usuario": "rafael", "senha": "senha-de-teste"}),
                     {"Content-Type": "application/x-www-form-urlencoded"})
        resp = conn.getresponse(); resp.read()
        cls.cookie = resp.getheader("Set-Cookie").split(";")[0]
        conn.close()

    @classmethod
    def tearDownClass(cls):
        cls.painel.fila.parar()
        cls.servidor.shutdown()
        import shutil
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _get(self, rota):
        conn = http.client.HTTPConnection("127.0.0.1", self.porta)
        conn.request("GET", rota, headers={"Cookie": self.cookie})
        resp = conn.getresponse()
        corpo = resp.read().decode()
        conn.close()
        self.assertEqual(resp.status, 200)
        return corpo

    def test_classico_pastas_e_contagem(self):
        html = self._get("/pedidos")
        self.assertIn("Pedidos por pasta", html)
        self.assertIn("Todos os vídeos <b>2</b>", html)
        self.assertIn("Short Roblox E se", html)
        self.assertIn("Animação Pixel Art", html)
        self.assertIn("Buscar por título ou palavra", html)
        self.assertIn("Precisa de atenção", html)
        self.assertIn("Prioridade", html)
        self.assertIn("Data de criação", html)
        self.assertIn("<b>2</b> de 2 vídeo(s)", html)

    def test_classico_filtros_combinam(self):
        html = self._get("/pedidos?q=PATINETE&estilo=roblox-e-se"
                         f"&perfil={self.pf1['id']}&etapa=na_fila"
                         "&data=hoje&prioridade=normal&atencao=ok")
        self.assertIn("patinete voasse", html)
        self.assertNotIn("gato astronauta</h3>", html)
        self.assertIn("<b>1</b> de 2 vídeo(s)", html)
        self.assertIn("Limpar filtros", html)

    def test_premium_pastas_filtros(self):
        tsx = (RAIZ / "premium/web/src/pages/Pedidos.tsx").read_text()
        css = (RAIZ / "premium/web/src/styles.css").read_text()
        for trecho in ("Pastas por estilo e perfil", "pastasEstilo",
                       "pastasPerfil", "Limpar filtros",
                       "Só precisa de atenção", "Só prioridade alta",
                       "Últimos 7 dias", "folder-group", "breadcrumb"):
            self.assertIn(trecho, tsx)
        self.assertIn(".folder-grid", css)
        self.assertIn("@media(max-width:640px){.folder-grid", css)


if __name__ == "__main__":
    unittest.main()
