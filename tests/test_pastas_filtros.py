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
        pf1 = fila.criar_perfil("Roblox conta 1", "roblox-e-se",
                                usuario_id="rafael",
                                agente_nome="Agente Roblox conta 1")
        pf2 = fila.criar_perfil("Pixel teste", "animacao-pixel-art",
                                usuario_id="rafael",
                                agente_nome="Agente Pixel teste")
        fila.criar("E se o patinete voasse?", estilo="roblox-e-se",
                   extras={},
                   perfil_id=pf1["id"], usuario_id="rafael", admin=True)
        fila.criar("Um gato astronauta", estilo="animacao-pixel-art",
                   extras={},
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

    def _redir(self, rota):
        conn = http.client.HTTPConnection("127.0.0.1", self.porta)
        conn.request("GET", rota, headers={"Cookie": self.cookie})
        resp = conn.getresponse(); resp.read()
        destino = resp.getheader("Location")
        conn.close()
        self.assertEqual(resp.status, 303)
        return destino

    def test_layout_antigo_redireciona_pro_novo(self):
        # Rafael 2026-12-22: layout antigo não continua.
        esperado = {
            "/classico": "/visao",
            "/pedidos": "/novo/agente",
            "/galeria-skills": "/galeria",
            "/conector": "/configuracoes",
            "/editor-lote": "/lote",
            "/biblioteca": "/videos",
            "/leva/abc": "/videos",
            "/video/abc123": "/videos/abc123",
        }
        for rota, destino in esperado.items():
            self.assertEqual(self._redir(rota), destino, rota)
        # Rota limpa sem #: servidor entrega o app direto.
        for rota in ("/videos/abc123", "/novo/agente", "/galeria",
                     "/recados", "/usuarios", "/videos?estilos=a"):
            self.assertIn("Mordomo", self._get(rota), rota)
        html = self._get("/")
        self.assertIn("Mordomo", html)
        self.assertNotIn("Levas de vídeos", html)

    def test_premium_pastas_filtros(self):
        tsx = (RAIZ / "premium/web/src/pages/Pedidos.tsx").read_text()
        css = (RAIZ / "premium/web/src/styles.css").read_text()
        rota = (RAIZ / "premium/web/src/rota.ts").read_text()
        app = (RAIZ / "premium/web/src/App.tsx").read_text()
        for trecho in ("pastas-painel", "pastasEstilo", "pastasPerfil",
                       'type="checkbox"', "Todos os vídeos",
                       "precisa atenção", "Limpar filtro",
                       "Só precisa de atenção", "Só prioridade alta",
                       "Últimos 7 dias", "folder-group"):
            self.assertIn(trecho, tsx)
        self.assertNotIn("folder-grid", tsx)
        self.assertNotIn("Painel clássico", app)
        self.assertIn(".pastas-painel", css)
        self.assertIn("min-height:44px", css)
        # URL do filtro multi e link antigo de pasta.
        self.assertIn("estilos", rota)
        self.assertIn("perfis", rota)
        self.assertIn("pasta", rota)


if __name__ == "__main__":
    unittest.main()
