"""Etapa exibida acompanha o estado real, sem voltar ao começo."""
import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("RENDER_MODO", "local-exemplo")

from sistema.fila_agente import FilaAgente, etapa_exibicao


class TestEtapasStatus(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "sistema.db")
        self.fila = FilaAgente(self.db, self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_roteiro_aprovado_nao_volta_para_etapa_um(self):
        p = self.fila.criar("E se a mochila falasse?")
        self.fila.pedir_espera(p["id"], "aguardando_roteiro", "roteiro")
        volta = self.fila.responder_etapa(p["id"], "aprovar", "", "admin",
                                          admin=True)
        self.assertEqual(volta["status"], "na_fila")  # claim do agente
        self.assertEqual(volta["etapa_indice"], 4)
        self.assertEqual(volta["etapa_nome"], "Gerando")
        self.assertIn("Roteiro aprovado", volta["status_exibicao"])
        self.assertIn("gerar a prévia", volta["proximo_passo"])
        self.assertIn("Roteiro aprovado", volta["mensagem"])
        self.assertNotIn("de volta à fila", volta["mensagem"])

    def test_previa_aprovada_vai_para_final(self):
        e = etapa_exibicao({"status": "na_fila",
                            "resposta_etapa": "previa:aprovar"})
        self.assertEqual((e["etapa_indice"], e["etapa_nome"]), (6, "Final"))
        e = etapa_exibicao({"status": "gerando",
                            "resposta_etapa": "previa:aprovar"})
        self.assertEqual(e["etapa_indice"], 6)

    def test_ajustes_e_fluxo_normal(self):
        casos = [
            ({"status": "na_fila"}, 0),
            ({"status": "aguardando_roteiro"}, 1),
            ({"status": "aguardando_vozes"}, 2),
            ({"status": "aguardando_autorizacao"}, 3),
            ({"status": "gerando"}, 4),
            ({"status": "aguardando_previa"}, 5),
            ({"status": "renderizando_final"}, 6),
            ({"status": "pronto"}, 7),
            ({"status": "na_fila",
              "resposta_etapa": "roteiro:pedir_ajuste"}, 1),
            ({"status": "na_fila",
              "resposta_etapa": "previa:pedir_ajuste"}, 4),
            ({"status": "na_fila", "resposta_etapa": "aprovar"}, 4),
        ]
        for pedido, indice in casos:
            self.assertEqual(etapa_exibicao(pedido)["etapa_indice"], indice,
                             pedido)

    def test_retorno_parado_precisa_atencao_e_monitoramento_coerente(self):
        p = self.fila.criar("E se o patinete voasse?")
        self.fila.pedir_espera(p["id"], "aguardando_roteiro", "roteiro")
        self.fila.responder_etapa(p["id"], "aprovar", "", "admin",
                                  admin=True)
        velho = (datetime.now(timezone.utc)
                 - timedelta(minutes=40)).isoformat(timespec="seconds")
        with sqlite3.connect(self.db) as c:
            c.execute("UPDATE pedidos_agente SET atualizado_em=? WHERE id=?",
                      (velho, p["id"]))
            c.commit()
        publico = self.fila.publico(self.fila.obter(p["id"]))
        self.assertTrue(publico["precisa_atencao"])
        self.assertGreaterEqual(publico["tempo_parado_min"], 39)
        mon = self.fila.monitoramento(admin=True)
        self.assertEqual([a["id"] for a in mon["precisa_atencao"]],
                         [p["id"]])
        self.assertEqual(mon["precisa_atencao"][0]["status_rotulo"],
                         publico["status_exibicao"])
        self.assertEqual(self.fila.resumo()["precisa_atencao"], 1)


if __name__ == "__main__":
    unittest.main()
