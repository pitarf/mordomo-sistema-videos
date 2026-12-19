import os
import pathlib
import sqlite3
import tempfile
import unittest
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer


from sistema.auth import Auth, validar_senha_forte
from sistema.fila_agente import FilaAgente
from sistema.web import Painel


class TestRecuperacaoSenha(unittest.TestCase):
    def setUp(self):
        self._env_antigo = dict(os.environ)
        os.environ.update({
            "PAINEL_USUARIO": "rafael",
            "PAINEL_SENHA": "senha-antiga-teste-123",
            "PAINEL_SEGREDO": "segredo-teste-recuperacao",
            "AGENTE_WORKER_TOKEN": "token-worker-teste",
        })
        os.environ.pop("PAINEL_SENHA_HASH", None)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._env_antigo)

    def _fila(self, tmp):
        return FilaAgente(str(pathlib.Path(tmp) / "sistema.db"), tmp)

    def test_senha_fraca_recusada(self):
        for fraca in ("curta1", "123456789012", "aaaaaaaaaaaa1",
                      "rafael-123456", "senha123456"):
            with self.assertRaises(ValueError):
                validar_senha_forte(fraca, "rafael")
        validar_senha_forte("cavalo-bateria-42-grampeador", "rafael")

    def test_token_uso_unico_e_hash_no_banco(self):
        with tempfile.TemporaryDirectory() as tmp:
            fila = self._fila(tmp)
            gerado = fila.gerar_recuperacao_principal("muse-rafael")
            token = gerado["token"]
            conn = sqlite3.connect(str(pathlib.Path(tmp) / "sistema.db"))
            linhas = conn.execute(
                "SELECT token_hash FROM recuperacao_senha").fetchall()
            self.assertNotIn(token, [l[0] for l in linhas])
            fila.redefinir_senha_principal(
                token, "cavalo-bateria-42-grampeador")
            with self.assertRaises(ValueError):
                fila.redefinir_senha_principal(
                    token, "outra-senha-forte-99")
            self.assertTrue(fila.hash_senha_principal())
            self.assertEqual(fila.versao_sessao_principal(), 1)

    def test_token_novo_invalida_anterior_e_expirado_recusa(self):
        with tempfile.TemporaryDirectory() as tmp:
            fila = self._fila(tmp)
            antigo = fila.gerar_recuperacao_principal("muse-rafael")
            novo = fila.gerar_recuperacao_principal("muse-rafael")
            with self.assertRaises(ValueError):
                fila.redefinir_senha_principal(
                    antigo["token"], "cavalo-bateria-42-grampeador")
            conn = sqlite3.connect(str(pathlib.Path(tmp) / "sistema.db"))
            conn.execute("UPDATE recuperacao_senha SET "
                         "expira_em='2000-01-01T00:00:00+00:00' "
                         "WHERE usado_em=''")
            conn.commit()
            with self.assertRaises(ValueError):
                fila.redefinir_senha_principal(
                    novo["token"], "cavalo-bateria-42-grampeador")

    def test_auth_usa_hash_novo_e_derruba_sessao_antiga(self):
        with tempfile.TemporaryDirectory() as tmp:
            fila = self._fila(tmp)
            auth = Auth()
            auth.hash_principal = fila.hash_senha_principal
            auth.versao_sessao_principal = fila.versao_sessao_principal
            cookie_antigo = auth.cookie_sessao("rafael")
            self.assertEqual(auth.sessao_usuario(cookie_antigo), "rafael")
            gerado = fila.gerar_recuperacao_principal("muse-rafael")
            fila.redefinir_senha_principal(
                gerado["token"], "cavalo-bateria-42-grampeador")
            self.assertIsNone(auth.autenticar(
                "rafael", "senha-antiga-teste-123"))
            self.assertIsNotNone(auth.autenticar(
                "rafael", "cavalo-bateria-42-grampeador"))
            self.assertIsNone(auth.sessao_usuario(cookie_antigo))
            self.assertEqual(
                auth.sessao_usuario(auth.cookie_sessao("rafael")), "rafael")

    def test_fluxo_http_completo(self):
        with tempfile.TemporaryDirectory() as tmp:
            painel = Painel(os.path.join(tmp, "dados"))
            servidor = ThreadingHTTPServer(
                ("127.0.0.1", 0), painel.handler())
            import threading
            fio = threading.Thread(target=servidor.serve_forever,
                                   daemon=True)
            fio.start()
            base = f"http://127.0.0.1:{servidor.server_address[1]}"
            try:
                # Tela pública não gera token.
                with urllib.request.urlopen(
                        base + "/recuperar-senha") as r:
                    self.assertIn("não é gerado nesta tela pública",
                                  r.read().decode())
                # Geração exige token do worker.
                req = urllib.request.Request(
                    base + "/api/worker/recuperacao-senha",
                    data=b"identidade=muse-rafael", method="POST")
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req)
                self.assertEqual(ctx.exception.code, 401)
                req.add_header("X-Worker-Token", "token-worker-teste")
                import json
                with urllib.request.urlopen(req) as r:
                    dados = json.loads(r.read())
                caminho = dados["recuperacao"]["caminho"]
                with urllib.request.urlopen(base + caminho) as r:
                    pagina = r.read().decode()
                    self.assertIn("Definir senha nova", pagina)
                    self.assertEqual(
                        r.headers.get("Referrer-Policy"), "no-referrer")
                token = dados["recuperacao"]["token"]
                corpo = urllib.parse.urlencode({
                    "token": token,
                    "senha": "cavalo-bateria-42-grampeador",
                    "confirmacao": "cavalo-bateria-42-grampeador",
                }).encode()
                with urllib.request.urlopen(
                        base + "/recuperar-senha", data=corpo) as r:
                    self.assertIn("Senha trocada", r.read().decode())
                # Login com a senha nova funciona; antiga não.
                corpo = urllib.parse.urlencode({
                    "usuario": "rafael",
                    "senha": "cavalo-bateria-42-grampeador"}).encode()
                with urllib.request.urlopen(
                        base + "/api/login", data=corpo) as r:
                    self.assertIn('"ok": true', r.read().decode())
                corpo = urllib.parse.urlencode({
                    "usuario": "rafael",
                    "senha": "senha-antiga-teste-123"}).encode()
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(base + "/api/login", data=corpo)
                self.assertEqual(ctx.exception.code, 401)
            finally:
                servidor.shutdown()


if __name__ == "__main__":
    unittest.main()
