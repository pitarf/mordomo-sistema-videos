"""Atualização do kit pelo mordomo: manifesto, hash, versão e worker."""
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("RENDER_MODO", "local-exemplo")
os.environ["AGENTE_WORKER_TOKEN"] = "token-de-teste-kit"

from sistema.fila_agente import FilaAgente
from sistema.kit_backend import (ARQUIVOS_KIT, KIT_VERSAO, manifesto,
                                 pacote_zip)
from sistema.web import Painel

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestKitPacote(unittest.TestCase):
    def test_manifesto_hash_e_lista_fechada(self):
        m = manifesto()
        self.assertEqual(m["versao"], KIT_VERSAO)
        pacote = pacote_zip()
        self.assertEqual(hashlib.sha256(pacote).hexdigest(),
                         m["pacote_sha256"])
        with zipfile.ZipFile(io.BytesIO(pacote)) as z:
            self.assertEqual(sorted(z.namelist()), sorted(ARQUIVOS_KIT))
            for arquivo in m["arquivos"]:
                dados = z.read(arquivo["caminho"])
                self.assertEqual(hashlib.sha256(dados).hexdigest(),
                                 arquivo["sha256"])
        texto = pacote.decode("utf-8", "replace")
        self.assertNotIn("token-de-teste-kit", texto)
        self.assertIn("solicitacao", texto)
        self.assertIn("claim --perfil", texto)

    def test_versao_reportada_e_atraso(self):
        with tempfile.TemporaryDirectory() as tmp:
            fila = FilaAgente(os.path.join(tmp, "sistema.db"), tmp)
            self.assertFalse(fila.estado_kit()["atrasado"])
            fila.registrar_versao_kit("muse-matheus", "2000-01-01.0")
            estado = fila.estado_kit()
            self.assertTrue(estado["atrasado"])
            self.assertEqual(estado["publicada"], KIT_VERSAO)
            fila.registrar_versao_kit("muse-matheus", KIT_VERSAO)
            self.assertFalse(fila.estado_kit()["atrasado"])
            self.assertIsNone(
                fila.registrar_versao_kit("inventado", KIT_VERSAO))


class TestKitPeloServidor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["AGENTE_WORKER_TOKEN"] = "token-de-teste-kit"
        cls.tmp = tempfile.mkdtemp()
        cls.painel = Painel(cls.tmp)
        cls.servidor = cls.painel.servir("127.0.0.1", 0)
        cls.porta = cls.servidor.server_address[1]
        cls.fio = threading.Thread(target=cls.servidor.serve_forever,
                                   daemon=True)
        cls.fio.start()

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()

    def _get(self, caminho, token=None):
        headers = {"X-Worker-Token": token} if token else {}
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.porta}{caminho}", headers=headers)
        return urllib.request.urlopen(req, timeout=10)

    def test_sem_token_recusa(self):
        with self.assertRaises(urllib.error.HTTPError) as erro:
            self._get("/api/worker/kit/manifest")
        self.assertEqual(erro.exception.code, 401)

    def test_worker_atualizar_ponta_a_ponta(self):
        # Kit velho simulado: worker antigo sem solicitacao, identidade
        # e token ao lado, que a atualização não pode tocar.
        with tempfile.TemporaryDirectory() as kit:
            pasta_worker = os.path.join(kit, "agente-worker")
            os.makedirs(pasta_worker)
            with open(os.path.join(pasta_worker, "worker.py"), "w") as f:
                f.write("# worker velho\n")
            config = os.path.join(kit, "config")
            os.makedirs(config)
            with open(os.path.join(config, "identidade"), "w") as f:
                f.write("muse-matheus\n")
            ambiente = {
                **os.environ,
                "MORDOMO_URL": f"http://127.0.0.1:{self.porta}",
                "AGENTE_WORKER_TOKEN": "token-de-teste-kit",
                "MORDOMO_IDENTIDADE": "muse-matheus",
                "MORDOMO_TENTATIVAS": "2",
                "MORDOMO_ESPERA_INICIAL": "0",
            }
            # O worker novo ainda não existe lá: roda o daqui apontando
            # a raiz do kit velho pela cópia temporária do arquivo.
            with open(os.path.join(RAIZ, "agente-worker", "worker.py"),
                      encoding="utf-8") as f:
                fonte = f.read().replace(
                    f'VERSAO_KIT = "{KIT_VERSAO}"',
                    'VERSAO_KIT = "2000-01-01.0"')
            caminho_worker = os.path.join(pasta_worker, "worker.py")
            with open(caminho_worker, "w", encoding="utf-8") as f:
                f.write(fonte)
            saida = subprocess.run(
                [sys.executable, caminho_worker, "atualizar"],
                capture_output=True, text=True, env=ambiente, timeout=60)
            self.assertEqual(saida.returncode, 0, saida.stderr)
            resultado = json.loads(saida.stdout)
            self.assertEqual(resultado["para"], KIT_VERSAO)
            with open(caminho_worker, encoding="utf-8") as f:
                novo = f.read()
            self.assertIn(f'VERSAO_KIT = "{KIT_VERSAO}"', novo)
            self.assertIn("solicitacao", novo)
            ajuda = subprocess.run(
                [sys.executable, caminho_worker, "--help"],
                capture_output=True, text=True, timeout=60)
            self.assertIn("solicitacao", ajuda.stdout)
            self.assertIn("atualizar", ajuda.stdout)
            with open(os.path.join(config, "identidade")) as f:
                self.assertEqual(f.read(), "muse-matheus\n")
            estado = self.painel.pedidos.estado_kit()
            self.assertFalse(estado["atrasado"])
            # Segunda vez: já está na versão publicada.
            saida = subprocess.run(
                [sys.executable, caminho_worker, "atualizar"],
                capture_output=True, text=True, env=ambiente, timeout=60)
            self.assertEqual(saida.returncode, 0, saida.stderr)
            self.assertIn("já está na versão publicada", saida.stdout)


if __name__ == "__main__":
    unittest.main()
