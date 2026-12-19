"""Retorno visível da solicitação do usuário no painel."""
import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("RENDER_MODO", "local-exemplo")

from sistema.fila_agente import FilaAgente


def _ha(minutos):
    return (datetime.now(timezone.utc)
            - timedelta(minutes=minutos)).isoformat(timespec="seconds")


class TestSolicitacoes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "sistema.db")
        self.fila = FilaAgente(self.db, self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _pedido_aguardando_previa(self):
        p = self.fila.criar("E se o dinheiro fosse moeda de jogo?")
        self.fila.claim_proximo()
        self.fila.pedir_espera(p["id"], "aguardando_previa", "prévia pronta")
        return p

    def test_ajuste_cria_linha_do_tempo_e_avanca(self):
        p = self._pedido_aguardando_previa()
        atualizado = self.fila.responder_etapa(
            p["id"], "pedir_ajuste", "mudar o cenário", "admin", admin=True)
        sol = atualizado["solicitacao_atual"]
        self.assertEqual(sol["estado"], "enviada")
        self.assertEqual(sol["decisao_rotulo"], "Ajuste pedido")
        self.assertEqual(sol["texto"], "mudar o cenário")
        self.assertEqual([e["rotulo"] for e in sol["linha_do_tempo"]],
                         ["Você enviou", "Agente recebeu", "Agente leu",
                          "Em execução", "Concluída"])
        # Recado automático lido pelo back end marca recebida e lida.
        recados = self.fila.listar_recados("muse-matheus")
        self.assertEqual(
            self.fila.solicitacao_aberta(p["id"])["estado"], "recebida")
        self.fila.marcar_recado_lido(recados[0]["id"])
        self.assertEqual(
            self.fila.solicitacao_aberta(p["id"])["estado"], "lida")
        # Claim marca em execução; nova prévia conclui.
        self.fila.claim_proximo()
        sol = self.fila.solicitacao_aberta(p["id"])
        self.assertEqual(sol["estado"], "em_execucao")
        self.assertTrue(sol["iniciado_em"])
        self.fila.pedir_espera(p["id"], "aguardando_previa", "nova prévia")
        sol = self.fila.listar_solicitacoes(p["id"])[0]
        self.assertEqual(sol["estado"], "concluida")
        self.assertTrue(sol["concluido_em"])

    def test_sem_resposta_destaca_e_cobra_uma_vez(self):
        p = self._pedido_aguardando_previa()
        self.fila.responder_etapa(p["id"], "aprovar", "", "admin",
                                  admin=True)
        with sqlite3.connect(self.db) as c:
            c.execute("UPDATE solicitacoes_pedido SET criado_em=? "
                      "WHERE pedido_id=?", (_ha(9), p["id"]))
            c.commit()
        sol = self.fila.solicitacao_aberta(p["id"])
        self.assertTrue(sol["aguardando_resposta"])
        self.assertEqual(sol["estado_exibicao"], "aguardando_resposta")
        self.assertIn("cobrado", sol["proxima_acao"])
        antes = len(self.fila.listar_recados("muse-matheus"))
        self.fila.resumo()
        self.fila.resumo()
        depois = self.fila.listar_recados("muse-matheus")
        self.assertEqual(len(depois), antes + 1)
        self.assertTrue(any("sem resposta" in r["assunto"] for r in depois))

    def test_falha_mostra_motivo_e_nao_volta(self):
        p = self._pedido_aguardando_previa()
        self.fila.responder_etapa(p["id"], "aprovar", "", "admin",
                                  admin=True)
        self.fila.claim_proximo()
        self.fila.atualizar(p["id"], status="erro",
                            mensagem="A voz gratuita não respondeu.")
        sol = self.fila.listar_solicitacoes(p["id"])[0]
        self.assertEqual(sol["estado"], "falhou")
        self.assertEqual(sol["motivo"], "A voz gratuita não respondeu.")
        self.assertIn("peça ajuste", sol["proxima_acao"])
        self.assertIsNone(
            self.fila.atualizar_solicitacao(p["id"], "recebida"))

    def test_worker_registra_recebimento_e_inicio(self):
        p = self._pedido_aguardando_previa()
        self.fila.responder_etapa(p["id"], "pedir_ajuste", "trocar cenário",
                                  "admin", admin=True)
        self.assertEqual(self.fila.atualizar_solicitacao(
            p["id"], "recebida")["estado"], "recebida")
        self.assertEqual(self.fila.atualizar_solicitacao(
            p["id"], "iniciar")["estado"], "em_execucao")
        with self.assertRaises(ValueError):
            self.fila.atualizar_solicitacao(p["id"], "voando")

    def test_backfill_de_resposta_antiga(self):
        p = self.fila.criar("pedido antigo")
        with sqlite3.connect(self.db) as c:
            c.execute("UPDATE pedidos_agente SET status='gerando', "
                      "resposta_etapa='previa:pedir_ajuste', "
                      "resposta_texto='mudar cenário', resposta_em=?, "
                      "resposta_por='admin' WHERE id=?", (_ha(3), p["id"]))
            c.commit()
        outra = FilaAgente(self.db, self.tmp.name)
        sol = outra.solicitacao_aberta(p["id"])
        self.assertEqual(sol["estado"], "em_execucao")
        self.assertEqual(sol["texto"], "mudar cenário")


if __name__ == "__main__":
    unittest.main()
