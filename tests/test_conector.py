"""Conector HTTPS de saída: allowlist, assinatura, idempotência, queda."""
import http.client
import importlib.util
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
os.environ["CONECTOR_TOKEN"] = "token-conector-teste"
os.environ["CONECTOR_SEGREDO"] = "segredo-conector-teste"
os.environ["AGENTE_WORKER_TOKEN"] = "token-worker-teste"
os.environ["MORDOMO_SEM_CIRCUITO"] = "1"

from sistema.conector import FilaComandos, assinatura_ok
from sistema.fila_agente import FilaAgente
from sistema.web import Painel


def _carregar(nome, caminho):
    spec = importlib.util.spec_from_file_location(nome, caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestFilaComandos(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fila = FilaComandos(os.path.join(self.tmp.name, "sistema.db"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_allowlist_assinatura_e_idempotencia(self):
        c = self.fila.criar("status", {}, "muse-rafael", "chave-teste-1")
        self.assertTrue(assinatura_ok(c))
        repetido = self.fila.criar("status", {}, "muse-rafael",
                                   "chave-teste-1")
        self.assertEqual(repetido["id"], c["id"])
        self.assertTrue(repetido["duplicado_evitado"])
        with self.assertRaises(ValueError):
            self.fila.criar("shell", {"cmd": "id"}, "muse-rafael",
                            "chave-teste-2")
        with self.assertRaises(ValueError):
            self.fila.criar("status", {"extra": "x"}, "muse-rafael",
                            "chave-teste-3")
        with self.assertRaises(ValueError):
            self.fila.criar("deploy_commit", {"commit": "abc"},
                            "muse-rafael", "chave-teste-4")
        with self.assertRaises(ValueError):
            self.fila.criar("status", {}, "desconhecido", "chave-teste-5")
        adulterado = dict(c, tipo="backup")
        self.assertFalse(assinatura_ok(adulterado))

    def test_leitura_passa_escrita_ocupada_e_travado_volta(self):
        escrita = self.fila.criar("backup", {}, "rafael", "chave-escrita")
        leitura = self.fila.criar("status", {}, "rafael", "chave-leitura")
        outra_escrita = self.fila.criar("rollback", {}, "rafael",
                                        "chave-escrita-2")
        self.assertEqual(self.fila.claim("conector-vps")["id"],
                         escrita["id"])
        # Escrita ocupada não bloqueia leitura; segunda escrita espera.
        self.assertEqual(self.fila.claim("conector-vps")["id"],
                         leitura["id"])
        self.assertIsNone(self.fila.claim("conector-vps"))
        # Lease vencido: travado volta para a fila, sem duplicar.
        with self.fila._conn() as conn:
            conn.execute(
                "UPDATE comandos_admin SET claim_em='2020-01-01T00:00:00+00:00',"
                "proxima_tentativa_em='' WHERE id=?", (escrita["id"],))
            conn.execute(
                "UPDATE comandos_admin SET estado='concluido' WHERE id=?",
                (leitura["id"],))
            conn.commit()
        de_novo = self.fila.claim("conector-vps")
        self.assertEqual(de_novo["id"], escrita["id"])
        self.assertEqual(de_novo["tentativas"], 2)
        feito = self.fila.registrar_resultado(
            escrita["id"], True, {"backup": "ok"})
        self.assertEqual(feito["estado"], "concluido")
        repetido = self.fila.registrar_resultado(
            escrita["id"], True, {"backup": "ok"})
        self.assertTrue(repetido["duplicado_evitado"])
        self.assertEqual(self.fila.claim("conector-vps")["id"],
                         outra_escrita["id"])

    def test_heartbeat_e_estado_legivel(self):
        self.fila.criar("status", {}, "rafael", "chave-heartbeat")
        estado = self.fila.heartbeat("conector-vps", "aberto",
                                     "conexão caiu, tentando sozinho", 1,
                                     "2026-12-19.1")
        self.assertTrue(estado["sinais"][0]["online"])
        self.assertEqual(estado["comandos"]["pendente"], 1)
        comando = self.fila.listar()[0]
        self.assertIn("fila", comando["explicacao"])


class TestQuedaSimulada(unittest.TestCase):
    """Derrubar, enfileirar, voltar: entregou uma vez só, sem travar."""

    def test_executor_confirma_uma_vez_so(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        os.environ["CONECTOR_ESTADO"] = os.path.join(tmp.name, "estado.json")
        os.environ["CONECTOR_SIMULACAO"] = "1"
        executor = _carregar(
            "conector_executor", os.path.join(RAIZ, "conector",
                                              "conector.py"))
        fila = FilaComandos(os.path.join(tmp.name, "sistema.db"))
        comando = fila.criar("status", {}, "muse-rafael", "chave-queda-1")
        pegado = fila.claim("conector-vps")
        execucoes = [0]
        original = executor.executar

        def contar(c):
            execucoes[0] += 1
            return original(c)
        executor.executar = contar

        entregas = []
        queda = [True]

        def chamar_falso(caminho, dados=None, timeout=15):
            if caminho.endswith("/heartbeat"):
                return {"conector": fila.heartbeat("conector-vps")}
            if caminho.endswith("/poll"):
                return {"comando": pegado if not entregas else None}
            if caminho.endswith("/resultado"):
                if queda[0]:
                    raise executor.ErroRede("conexão caiu")
                entregas.append(dados)
                return {"comando": fila.registrar_resultado(
                    comando["id"], dados["ok"] == "1",
                    json.loads(dados["resultado"]))}
            raise AssertionError(caminho)
        executor.chamar = chamar_falso
        estado, circuito = {}, executor.Circuito({})
        with self.assertRaises(executor.ErroRede):
            executor.uma_rodada(estado, circuito, espera_poll=0)
        # Executou, gravou a confirmação pendente em disco, não perdeu.
        self.assertEqual(execucoes[0], 1)
        gravado = executor.ler_estado()
        self.assertIn("confirmacao_pendente", gravado)
        # Conexão volta: reenvia a confirmação, não executa de novo.
        queda[0] = False
        executor.uma_rodada(gravado, circuito, espera_poll=0)
        self.assertEqual(execucoes[0], 1)
        self.assertEqual(len(entregas), 1)
        self.assertEqual(fila.obter(comando["id"])["estado"], "concluido")
        self.assertNotIn("confirmacao_pendente", executor.ler_estado())

    def test_caixa_saida_worker_nao_duplica_nem_bloqueia(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        os.environ["MORDOMO_CAIXA_SAIDA"] = os.path.join(
            tmp.name, "caixa.json")
        os.environ["MORDOMO_CIRCUITO_ARQUIVO"] = os.path.join(
            tmp.name, "circuito.json")
        worker = _carregar(
            "agente_worker_caixa",
            os.path.join(RAIZ, "agente-worker", "worker.py"))
        for chave in ("chave-caixa-1", "chave-caixa-2"):
            worker.caixa_enfileirar({
                "caminho": "/api/worker/recados",
                "chave_idempotencia": chave,
                "dados": {"chave_idempotencia": chave}})
        # Repetir o enfileiramento não duplica.
        worker.caixa_enfileirar({
            "caminho": "/api/worker/recados",
            "chave_idempotencia": "chave-caixa-1",
            "dados": {"chave_idempotencia": "chave-caixa-1"}})
        self.assertEqual(len(worker.caixa_saida()), 2)

        def chamar_falho(caminho, dados=None, tentativas=None,
                         timeout=None):
            if dados["chave_idempotencia"] == "chave-caixa-1":
                raise SystemExit("rede caiu")
            return {"recado": {"id": "ok2"}}
        worker.chamar = chamar_falho
        saida = worker.caixa_enviar()
        # Travado não bloqueou o próximo; ficou guardado para retomar.
        self.assertEqual(saida["pendentes"], 1)
        self.assertEqual(len(saida["entregues"]), 1)
        worker.chamar = lambda *a, **k: {"recado": {"id": "ok1"}}
        saida = worker.caixa_enviar()
        self.assertEqual(saida["pendentes"], 0)

    def test_recado_idempotente_no_servidor(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        fila = FilaAgente(os.path.join(tmp.name, "sistema.db"), tmp.name)
        r1 = fila.enviar_recado("muse-rafael", "muse-matheus", "Oi",
                                "texto", chave_idempotencia="chave-rec-1")
        r2 = fila.enviar_recado("muse-rafael", "muse-matheus", "Oi",
                                "texto", chave_idempotencia="chave-rec-1")
        self.assertEqual(r1["id"], r2["id"])
        self.assertTrue(r2["duplicado_evitado"])
        self.assertEqual(len(fila.listar_recados("muse-matheus")), 1)


class TestConectorHttp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["AGENTE_WORKER_TOKEN"] = "token-worker-teste"
        os.environ["CONECTOR_TOKEN"] = "token-conector-teste"
        os.environ["CONECTOR_SEGREDO"] = "segredo-conector-teste"
        cls.tmp = tempfile.mkdtemp()
        cls.painel = Painel(cls.tmp)
        cls.servidor = cls.painel.servir("127.0.0.1", 0)
        cls.porta = cls.servidor.server_address[1]
        cls.thread = threading.Thread(
            target=cls.servidor.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()

    def _post(self, caminho, dados, headers=None):
        corpo = urllib.parse.urlencode(dados).encode()
        conn = http.client.HTTPConnection("127.0.0.1", self.porta,
                                          timeout=10)
        conn.request("POST", caminho, corpo, {
            "Content-Type": "application/x-www-form-urlencoded",
            **(headers or {})})
        resp = conn.getresponse()
        bruto = resp.read().decode()
        conn.close()
        return resp.status, json.loads(bruto) if bruto else {}

    def test_fluxo_comando_poll_resultado(self):
        codigo, _ = self._post("/api/conector/poll", {},
                               {"X-Conector-Token": "errado"})
        self.assertEqual(codigo, 401)
        codigo, saida = self._post(
            "/api/worker/comandos",
            {"tipo": "status", "identidade": "muse-rafael",
             "chave_idempotencia": "chave-http-1"},
            {"X-Worker-Token": "token-worker-teste",
             "X-Mordomo-Identidade": "muse-rafael"})
        self.assertEqual(codigo, 200)
        comando = saida["comando"]
        self.assertTrue(assinatura_ok(comando))
        codigo, saida = self._post(
            "/api/conector/poll", {"espera_s": "0"},
            {"X-Conector-Token": "token-conector-teste"})
        self.assertEqual(saida["comando"]["id"], comando["id"])
        codigo, saida = self._post(
            f"/api/conector/comandos/{comando['id']}/resultado",
            {"ok": "1", "resultado": json.dumps({"servico": "active"})},
            {"X-Conector-Token": "token-conector-teste"})
        self.assertEqual(saida["comando"]["estado"], "concluido")
        self.assertEqual(saida["comando"]["quem"], "muse-rafael")

    def test_aguardar_long_polling_recado(self):
        self.painel.pedidos.enviar_recado(
            "muse-matheus", "muse-rafael", "Novidade", "chegou")
        codigo, saida = self._post(
            "/api/worker/aguardar",
            {"identidade": "muse-rafael", "espera_s": "0"},
            {"X-Worker-Token": "token-worker-teste"})
        self.assertEqual(codigo, 200)
        self.assertTrue(saida["mudou"])
        self.assertTrue(saida["recados_nao_lidos"])
        self.assertIn("autorizacoes_pendentes", saida)


class TestFailoverCaminhos(unittest.TestCase):
    """Direto cai -> relay entrega uma vez; relay cai -> caixa GitHub
    assinada entrega; adulterada/vencida é ignorada sem travar próximas."""

    def test_relay_entrega_com_mesma_chave_e_caixa_assinada(self):
        from http.server import BaseHTTPRequestHandler, HTTPServer
        recebidos = []

        class RelayFalso(BaseHTTPRequestHandler):
            def do_POST(self):
                corpo = json.loads(self.rfile.read(
                    int(self.headers["Content-Length"])))
                recebidos.append((corpo, self.headers.get("X-Worker-Token")))
                saida = json.dumps({"ok": True}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(saida)))
                self.end_headers()
                self.wfile.write(saida)

            def log_message(self, *a):
                pass

        servidor = HTTPServer(("127.0.0.1", 0), RelayFalso)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        worker = _carregar("worker_failover",
                           os.path.join(RAIZ, "agente-worker", "worker.py"))
        os.environ["MORDOMO_WORKER_TOKEN"] = "token-worker-teste"
        os.environ["MORDOMO_RELAY_URL"] = (
            f"http://127.0.0.1:{servidor.server_port}/api/relay")
        try:
            dados = {"chave_idempotencia": "chave-failover-1", "x": "1"}
            saida = worker._via_relay("/api/worker/recados", dados, None)
            self.assertTrue(saida["ok"])
            self.assertEqual(recebidos[0][0]["dados"]["chave_idempotencia"],
                             "chave-failover-1")
            self.assertEqual(recebidos[0][1], "token-worker-teste")
            # Arquivo não passa pelo relay.
            self.assertIsNone(worker._via_relay(
                "/api/worker/recados", dados, {"arquivo": "x"}))
        finally:
            servidor.shutdown()
            os.environ.pop("MORDOMO_RELAY_URL", None)

        # Caixa de emergência: assinatura do worker confere no executor.
        executor = _carregar("executor_failover",
                             os.path.join(RAIZ, "conector", "conector.py"))
        mensagem = worker.assinar_caixa_emergencia({
            "tipo_mensagem": "comando", "quem": "muse-rafael",
            "chave_idempotencia": "chave-failover-1",
            "criado_em": "2026-12-19T12:00:00Z",
            "expira_em": "2999-01-01T00:00:00Z",
            "comando": {"tipo": "status", "params": {}},
        })
        self.assertTrue(executor.mensagem_caixa_ok(mensagem))
        adulterada = dict(mensagem,
                          comando={"tipo": "restart_servico", "params": {}})
        self.assertFalse(executor.mensagem_caixa_ok(adulterada))
        vencida = worker.assinar_caixa_emergencia(dict(
            mensagem, expira_em="2020-01-01T00:00:00Z"))
        self.assertFalse(executor.mensagem_caixa_ok(vencida))


if __name__ == "__main__":
    unittest.main()
