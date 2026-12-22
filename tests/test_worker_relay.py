"""Relay independente: circuito aberto e janela TLS leem a fila pelo relay."""
import importlib.util
import io
import json
import os
import ssl
import tempfile
import unittest
import time
import urllib.error
import urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _carregar_worker(tmp):
    os.environ["MORDOMO_CIRCUITO_ARQUIVO"] = os.path.join(tmp, "circuito.json")
    os.environ["MORDOMO_CAIXA_SAIDA"] = os.path.join(tmp, "caixa.json")
    os.environ.pop("MORDOMO_SEM_CIRCUITO", None)
    os.environ.pop("MORDOMO_RELAY", None)
    spec = importlib.util.spec_from_file_location(
        "worker_relay", os.path.join(RAIZ, "agente-worker", "worker.py"))
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    modulo.token = lambda: "token-worker-teste-1234"
    modulo.espera_com_jitter = lambda *_: 0
    return modulo


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class TestRelay(unittest.TestCase):
    def setUp(self):
        self._urlopen_real = urllib.request.urlopen
        self.tmp = tempfile.TemporaryDirectory()
        self.w = _carregar_worker(self.tmp.name)
        self.urls = []

    def tearDown(self):
        urllib.request.urlopen = self._urlopen_real
        self.tmp.cleanup()

    def _urlopen(self, direto_falha=True, relay_falhas=0):
        estado = {"relay": 0}

        def abrir(req, timeout=None):
            url = req.full_url
            self.urls.append(url)
            if "vercel.app" in url:
                estado["relay"] += 1
                if estado["relay"] <= relay_falhas:
                    raise ssl.SSLError("janela TLS")
                return _Resp(json.dumps({"fila": 1, "via": "relay"}).encode())
            if direto_falha:
                raise ssl.SSLError("janela TLS direto")
            return _Resp(json.dumps({"fila": 1, "via": "direto"}).encode())
        return abrir

    def test_circuito_aberto_le_pelo_relay_sem_desistir(self):
        for _ in range(5):
            self.w._circuito_registrar(False)
        self.assertGreater(self.w._circuito_bloqueia(), 0)
        self.w.urllib.request.urlopen = self._urlopen()
        saida = self.w.chamar("/api/fila-agente/resumo", tentativas=8, timeout=5)
        self.assertEqual(saida["via"], "relay")
        self.assertTrue(all("vercel.app" in u for u in self.urls))

    def test_tls_direto_troca_cedo_para_relay_com_retry(self):
        self.w.urllib.request.urlopen = self._urlopen(relay_falhas=2)
        saida = self.w.chamar("/api/worker/recados/listar",
                              dados={"destinatario": "muse-matheus"},
                              tentativas=8, timeout=5)
        self.assertEqual(saida["via"], "relay")
        diretos = [u for u in self.urls if "vercel.app" not in u]
        self.assertEqual(len(diretos), 2)  # não esperou esgotar 8


if __name__ == "__main__":
    unittest.main()
