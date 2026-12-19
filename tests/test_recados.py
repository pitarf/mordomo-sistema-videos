"""Caixa de recados entre os Muse: enviar, listar, ler, responder, auth."""
import http.client
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("RENDER_MODO", "local-exemplo")
os.environ.setdefault("PAINEL_USUARIO", "rafael")
os.environ.setdefault("PAINEL_SENHA", "senha-de-teste")

from sistema.fila_agente import FilaAgente
from sistema.web import Painel


class TestRecados(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fila = FilaAgente(os.path.join(self.tmp.name, "sistema.db"),
                               self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_enviar_listar_ler_responder(self):
        r = self.fila.enviar_recado(
            "muse-rafael", "muse-matheus", "Treino 1: a ponte",
            "Leia a ponte frame a frame.", tipo="treino", referencia="ponte")
        self.assertEqual(r["lido_em"], "")
        nao_lidos = self.fila.listar_recados("muse-matheus", nao_lidos=True)
        self.assertEqual([x["id"] for x in nao_lidos], [r["id"]])
        self.assertEqual(self.fila.listar_recados("muse-rafael"), [])
        resumo = self.fila.resumo()
        self.assertEqual(resumo["recados_nao_lidos"]["muse-matheus"], 1)
        self.assertNotIn("ponte frame", json.dumps(resumo))  # sem conteúdo
        resposta = self.fila.responder_recado(
            r["id"], "muse-matheus", "Li e anotei as regras.")
        self.assertEqual(resposta["destinatario"], "muse-rafael")
        self.assertEqual(resposta["assunto"], "Re: Treino 1: a ponte")
        original = self.fila.obter_recado(r["id"])
        self.assertEqual(original["respondido_id"], resposta["id"])
        self.assertTrue(original["lido_em"])
        self.assertEqual(self.fila.resumo()["recados_nao_lidos"]
                         ["muse-matheus"], 0)
        lido = self.fila.marcar_recado_lido(resposta["id"])
        self.assertTrue(lido["lido_em"])
        self.assertIsNone(self.fila.marcar_recado_lido("nao-existe"))
        self.assertIsNone(self.fila.responder_recado(
            "nao-existe", "muse-matheus", "oi"))

    def test_validacao(self):
        with self.assertRaises(ValueError):
            self.fila.enviar_recado("desconhecido", "muse-matheus", "a", "b")
        with self.assertRaises(ValueError):
            self.fila.enviar_recado("muse-rafael", "muse-rafael", "a", "b")
        with self.assertRaises(ValueError):
            self.fila.enviar_recado("muse-rafael", "muse-matheus", "", "b")
        with self.assertRaises(ValueError):
            self.fila.enviar_recado("muse-rafael", "muse-matheus", "a", "  ")
        with self.assertRaises(ValueError):
            self.fila.enviar_recado("muse-rafael", "muse-matheus", "a", "b",
                                    tipo="inventado")
        with self.assertRaises(ValueError):
            self.fila.enviar_recado("muse-rafael", "muse-matheus",
                                    "a" * 201, "b")
        with self.assertRaises(ValueError):
            self.fila.listar_recados("desconhecido")


class TestRecadosHttp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        os.environ["AGENTE_WORKER_TOKEN"] = "token-de-teste-recados"
        cls.painel = Painel(cls.tmp)
        cls.servidor = cls.painel.servir("127.0.0.1", 0)
        cls.porta = cls.servidor.server_address[1]
        threading.Thread(target=cls.servidor.serve_forever,
                         daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.painel.fila.parar()
        cls.servidor.shutdown()
        os.environ.pop("AGENTE_WORKER_TOKEN", None)
        import shutil
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _req(self, rota, form, token=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=30)
        cab = {"Content-Type": "application/x-www-form-urlencoded"}
        if token:
            cab["X-Worker-Token"] = token
        conn.request("POST", rota, urllib.parse.urlencode(form), cab)
        resp = conn.getresponse()
        dados = resp.read()
        conn.close()
        return resp.status, json.loads(dados or b"{}")

    def test_api_worker_exige_token_e_fluxo_completo(self):
        form = {"remetente": "muse-rafael", "destinatario": "muse-matheus",
                "assunto": "TESTE treino", "texto": "Recado de teste.",
                "tipo": "treino"}
        status, _ = self._req("/api/worker/recados", form)
        self.assertEqual(status, 401)
        status, _ = self._req("/api/worker/recados", form, token="errado")
        self.assertEqual(status, 401)
        status, dados = self._req("/api/worker/recados", form,
                                  token="token-de-teste-recados")
        self.assertEqual(status, 200)
        recado_id = dados["recado"]["id"]
        status, dados = self._req(
            "/api/worker/recados/listar",
            {"destinatario": "muse-matheus", "nao_lidos": "1"},
            token="token-de-teste-recados")
        self.assertEqual(status, 200)
        self.assertIn(recado_id, [r["id"] for r in dados["recados"]])
        status, dados = self._req(
            f"/api/worker/recados/{recado_id}/responder",
            {"remetente": "muse-matheus", "texto": "Recebido."},
            token="token-de-teste-recados")
        self.assertEqual(status, 200)
        self.assertEqual(dados["recado"]["destinatario"], "muse-rafael")
        status, _ = self._req("/api/worker/recados/nao-existe/ler", {},
                              token="token-de-teste-recados")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
