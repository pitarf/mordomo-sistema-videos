"""ElevenLabs em duas etapas: roteiro vazio, papéis depois da skill."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("RENDER_MODO", "local-exemplo")

from sistema.fila_agente import FilaAgente


class TestVozesDuasEtapas(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fila = FilaAgente(os.path.join(self.tmp.name, "sistema.db"),
                               self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _pedido(self):
        return self.fila.criar(
            "palito desenha uma porta de giz",
            estilo="palito-a1-preto-e-branco",
            extras={"voz_provedor": "elevenlabs"})

    def test_roteiro_vazio_entra_sem_voz_e_para_aguardando_vozes(self):
        p = self._pedido()
        self.assertEqual(p["extras"]["voz_fluxo"], "duas_etapas")
        self.assertNotIn("voz_papeis", p["extras"])
        self.assertIn("aguardando_vozes", p["instrucao_voz"])
        claim = self.fila.claim_proximo()
        self.assertEqual(claim["id"], p["id"])
        parado = self.fila.registrar_papeis_vozes(
            p["id"],
            [{"papel": "Narrador", "falas": 3, "caracteres": 420},
             {"papel": "Palito", "falas": 2, "caracteres": 60}],
            roteiro="Narrador: era uma vez.\nPalito: abre!")
        self.assertEqual(parado["status"], "aguardando_vozes")
        self.assertEqual(parado["etapa_nome"], "Vozes")
        self.assertTrue(parado["voz"]["aguardando_vozes"])
        self.assertEqual(len(parado["voz"]["papeis_detectados"]), 2)
        self.assertAlmostEqual(
            parado["voz"]["estimativa"]["custo_usd"], 0.0384)
        self.assertEqual(self.fila.resumo()["aguardando"], 1)

    def test_confirmar_congela_e_volta_com_prioridade(self):
        p = self._pedido()
        self.fila.claim_proximo()
        self.fila.registrar_papeis_vozes(
            p["id"], [{"papel": "Narrador", "falas": 1, "caracteres": 100},
                      {"papel": "Palito", "falas": 1, "caracteres": 20}])
        with self.assertRaises(ValueError):
            self.fila.confirmar_vozes(
                p["id"], [{"papel": "Narrador", "voz_id": "voz12345"}],
                usuario_id="admin", admin=True)
        volta = self.fila.confirmar_vozes(
            p["id"],
            [{"papel": "Narrador", "voz_id": "voz12345",
              "voz_nome": "Voz BR Narrador"},
             {"papel": "Palito", "voz_id": "voz67890",
              "voz_nome": "Voz BR Palito"}],
            usuario_id="admin", admin=True)
        self.assertEqual(volta["status"], "na_fila")
        self.assertTrue(volta["prioridade_alta"])
        self.assertEqual(volta["extras"]["voz_fluxo"], "confirmado")
        self.assertEqual(len(volta["voz"]["papeis"]), 2)
        self.assertEqual(volta["voz"]["papeis"][1]["voz_nome"],
                         "Voz BR Palito")
        claim = self.fila.claim_proximo()
        self.assertIn("Voz BR Palito", claim["instrucao_voz"])

    def test_roteiro_pronto_e_piper_nao_param(self):
        p = self.fila.criar(
            "ideia com roteiro", roteiro="Narrador: oi.",
            estilo="palito-a1-preto-e-branco",
            extras={"voz_provedor": "elevenlabs", "voz_id": "voz12345",
                    "voz_nome": "Voz BR"})
        self.assertNotIn("voz_fluxo", p["extras"])
        with self.assertRaises(ValueError):
            self.fila.registrar_papeis_vozes(
                p["id"], [{"papel": "Narrador", "falas": 1,
                           "caracteres": 10}])
        q = self.fila.criar(
            "ideia piper", estilo="palito-a1-preto-e-branco",
            extras={"voz_provedor": "piper"})
        self.assertNotIn("voz_fluxo", q["extras"])

    def test_ja_gerou_audio_nao_volta(self):
        p = self._pedido()
        self.fila.registrar_uso_voz(
            p["id"], "Narrador",
            {"provedor": "elevenlabs", "voz_id": "voz12345",
             "caracteres": 10, "custo_usd": 0.001})
        with self.assertRaises(ValueError):
            self.fila.registrar_papeis_vozes(
                p["id"], [{"papel": "Narrador", "falas": 1,
                           "caracteres": 10}])


if __name__ == "__main__":
    unittest.main()
