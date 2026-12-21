"""Opção com/sem GPU escolhida ao pedir o vídeo."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("RENDER_MODO", "local-exemplo")

from sistema.fila_agente import FilaAgente
from sistema.web import extras_do_form

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestOpcaoGpu(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fila = FilaAgente(os.path.join(self.tmp.name, "sistema.db"),
                               self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_com_gpu_fica_no_pedido_e_no_claim(self):
        p = self.fila.criar("ideia com gpu", estilo="animacao-pixel-art",
                            extras={"usar_gpu": "com"})
        self.assertEqual(p["extras"]["usar_gpu"], "com")
        self.assertTrue(p["usar_gpu"])
        self.assertEqual(p["usar_gpu_rotulo"], "Com GPU")
        claim = self.fila.claim_proximo()
        self.assertEqual(claim["id"], p["id"])
        self.assertTrue(claim["usar_gpu"])
        self.assertIn("GPU de verdade", claim["instrucao_render"])
        self.assertIn("custo separado", claim["instrucao_render"])

    def test_sem_gpu_e_padrao_seguro(self):
        p = self.fila.criar("ideia sem gpu", estilo="palito-b6-meme",
                            extras={"usar_gpu": "sem"})
        self.assertEqual(p["extras"]["usar_gpu"], "sem")
        self.assertFalse(p["usar_gpu"])
        self.assertIn("sem GPU paga", p["instrucao_render"])
        antigo = self.fila.criar("ideia sem escolha",
                                 estilo="animacao-pixel-art", extras={})
        self.assertEqual(antigo["extras"]["usar_gpu"], "sem")
        self.assertFalse(antigo["usar_gpu"])

    def test_valor_invalido_nao_entra(self):
        with self.assertRaises(ValueError):
            self.fila.criar("ideia invalida", estilo="animacao-pixel-art",
                            extras={"usar_gpu": "talvez"})

    def test_form_e_telas_tem_o_seletor(self):
        self.assertEqual(extras_do_form({"usar_gpu": "com"}),
                         {"usar_gpu": "com"})
        for caminho in ("premium/web/src/pages/Pedidos.tsx",
                        "sistema/web.py"):
            with open(os.path.join(RAIZ, caminho), encoding="utf-8") as f:
                tela = f.read()
            self.assertIn('name="usar_gpu"', tela, caminho)
            self.assertIn("Com GPU (mais rápido, custo controlado",
                          tela, caminho)
            self.assertIn("Sem GPU (local, custo zero)", tela, caminho)


if __name__ == "__main__":
    unittest.main()
