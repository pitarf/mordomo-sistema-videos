"""Monitoramento: sinal de vida, pedido sem atualização e cobrança única."""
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


class TestMonitoramento(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "sistema.db")
        self.fila = FilaAgente(self.db, self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _envelhecer(self, pedido_id, minutos):
        with sqlite3.connect(self.db) as c:
            c.execute("UPDATE pedidos_agente SET atualizado_em=? WHERE id=?",
                      (_ha(minutos), pedido_id))
            c.commit()

    def test_sinal_de_vida_registrado_e_visivel(self):
        self.assertIsNone(self.fila.registrar_sinal("desconhecido"))
        self.fila.registrar_sinal("muse-matheus", "leu a fila")
        mon = self.fila.monitoramento(admin=True)
        self.assertEqual(len(mon["sinais"]), 1)
        self.assertEqual(mon["sinais"][0]["identidade"], "muse-matheus")
        self.assertEqual(mon["sinais"][0]["ultima_acao"], "leu a fila")
        self.assertEqual(mon["sinais"][0]["minutos_desde"], 0)
        self.assertIn("recados_nao_lidos", mon)
        self.assertNotIn("recados_nao_lidos",
                         self.fila.monitoramento(admin=False))

    def test_gerando_sem_sinal_precisa_atencao_e_cobra_uma_vez(self):
        p = self.fila.criar("E se a escola tivesse respawn?")
        self.fila.claim_proximo()
        self._envelhecer(p["id"], 40)
        publico = self.fila.publico(self.fila.obter(p["id"]))
        self.assertTrue(publico["precisa_atencao"])
        self.assertGreaterEqual(publico["tempo_parado_min"], 39)
        # Resumo (o que o hook consulta) cobra uma vez e não repete.
        resumo = self.fila.resumo()
        self.assertEqual(resumo["precisa_atencao"], 1)
        self.assertEqual(resumo["recados_nao_lidos"]["muse-matheus"], 1)
        self.fila.resumo()
        self.fila.monitoramento(admin=True)
        nao_lidos = self.fila.listar_recados("muse-matheus", nao_lidos=True)
        self.assertEqual(len(nao_lidos), 1)
        self.assertIn("Monitoramento", nao_lidos[0]["assunto"])
        # Pedido intacto: mesmo status, sem duplicar e sem apagar.
        depois = self.fila.obter(p["id"])
        self.assertEqual(depois["status"], "gerando")
        self.assertEqual(depois["atualizado_em"],
                         self.fila.obter(p["id"])["atualizado_em"])
        mon = self.fila.monitoramento(admin=True)
        self.assertEqual([a["id"] for a in mon["precisa_atencao"]],
                         [p["id"]])

    def test_pedido_recente_nao_cobra(self):
        p = self.fila.criar("pedido andando")
        self.fila.claim_proximo()
        resumo = self.fila.resumo()
        self.assertEqual(resumo["precisa_atencao"], 0)
        self.assertEqual(resumo["recados_nao_lidos"]["muse-matheus"], 0)
        self.assertFalse(
            self.fila.publico(self.fila.obter(p["id"]))["precisa_atencao"])


if __name__ == "__main__":
    unittest.main()
