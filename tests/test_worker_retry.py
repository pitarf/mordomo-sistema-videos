"""Retry de rede do agente-worker: túnel que reseta, 401 sem repetir."""
import importlib.util
import io
import os
import unittest
import urllib.error

os.environ["MORDOMO_ESPERA_INICIAL"] = "0"
_CAMINHO = os.path.join(os.path.dirname(__file__), "..",
                        "agente-worker", "worker.py")
_spec = importlib.util.spec_from_file_location("agente_worker", _CAMINHO)
worker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(worker)


class _Resp:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def read(self):
        return b'{"ok": true}'


class TestRetryWorker(unittest.TestCase):
    def setUp(self):
        self._urlopen = worker.urllib.request.urlopen

    def tearDown(self):
        worker.urllib.request.urlopen = self._urlopen

    def test_rede_falha_e_depois_passa(self):
        chamadas = [0]

        def instavel(req, timeout=None):
            chamadas[0] += 1
            if chamadas[0] < 3:
                raise urllib.error.URLError(
                    "Remote end closed connection without response")
            return _Resp()

        worker.urllib.request.urlopen = instavel
        self.assertEqual(worker.chamar("/x", com_token=False),
                         {"ok": True})
        self.assertEqual(chamadas[0], 3)

    def test_401_nao_repete(self):
        chamadas = [0]

        def negado(req, timeout=None):
            chamadas[0] += 1
            raise urllib.error.HTTPError(
                req.full_url, 401, "Unauthorized", {},
                io.BytesIO(b'{"erro":"token invalido"}'))

        worker.urllib.request.urlopen = negado
        with self.assertRaises(SystemExit) as ctx:
            worker.chamar("/x", com_token=False)
        self.assertIn("HTTP 401", str(ctx.exception))
        self.assertEqual(chamadas[0], 1)

    def test_5xx_repete(self):
        chamadas = [0]

        def ocupado(req, timeout=None):
            chamadas[0] += 1
            if chamadas[0] < 2:
                raise urllib.error.HTTPError(
                    req.full_url, 503, "Busy", {}, io.BytesIO(b"ocupado"))
            return _Resp()

        worker.urllib.request.urlopen = ocupado
        self.assertEqual(worker.chamar("/x", com_token=False),
                         {"ok": True})
        self.assertEqual(chamadas[0], 2)

    def test_rede_sempre_falha_erro_limpo(self):
        def fora(req, timeout=None):
            raise urllib.error.URLError("reset")

        worker.urllib.request.urlopen = fora
        with self.assertRaises(SystemExit) as ctx:
            worker.chamar("/x", com_token=False, tentativas=3)
        self.assertIn("após 3 tentativa", str(ctx.exception))

    def test_dedup_antes_de_repetir(self):
        chamadas = [0]

        def fora(req, timeout=None):
            chamadas[0] += 1
            raise urllib.error.URLError("reset")

        worker.urllib.request.urlopen = fora
        saida = worker.chamar(
            "/api/worker/recados", dados={"a": "b"}, com_token=False,
            tentativas=3,
            antes_de_repetir=lambda: {"recado": {"id": "abc"},
                                      "duplicado_evitado": True})
        self.assertTrue(saida["duplicado_evitado"])
        self.assertEqual(chamadas[0], 1)


if __name__ == "__main__":
    unittest.main()
