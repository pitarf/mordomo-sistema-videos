"""Estilo Animação Pixel Art: seletor, campos, perfil e pedido."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("RENDER_MODO", "local-exemplo")
from sistema.estilos import listar_estilos, regra_estilo
from sistema.fila_agente import FilaAgente

class TestPixelArt(unittest.TestCase):
    def test_seletor_e_campos(self):
        opcoes = {e["id"]: e for e in listar_estilos()}
        self.assertIn("animacao-pixel-art", opcoes)
        pixel = opcoes["animacao-pixel-art"]
        self.assertEqual(pixel["nome"], "Animação Pixel Art")
        self.assertTrue(pixel["aprovacao"])
        campos = {c["nome"]: c for c in pixel["campos"]}
        self.assertEqual(campos["duracao_alvo_s"]["padrao"], "")
        self.assertEqual(set(campos), {"duracao_alvo_s"})
        self.assertIn("Pixel Art", regra_estilo("animacao-pixel-art"))
        self.assertEqual(regra_estilo("animacao-pixel-art", "qa"), "")

    def test_perfil_e_pedido_so_ideia(self):
        with tempfile.TemporaryDirectory() as tmp:
            fila = FilaAgente(os.path.join(tmp, "sistema.db"), tmp)
            perfil = fila.criar_perfil(
                "Pixel Art teste Rafael", "animacao-pixel-art",
                usuario_id="admin",
                agente_nome="Agente Pixel Art teste Rafael",)
            self.assertEqual(perfil["estilo"], "animacao-pixel-art")
            pedido = fila.criar(
                "Um gato que queria ser astronauta", "",
                perfil_id=perfil["id"], usuario_id="admin", admin=True,
                extras={})
            self.assertEqual(pedido["status"], "na_fila")
            self.assertEqual(pedido["estilo"], "animacao-pixel-art")
            self.assertEqual(pedido["perfil_nome"], "Pixel Art teste Rafael")
            self.assertEqual(pedido["agente_nome"],
                             "Agente Pixel Art teste Rafael")
            self.assertEqual(pedido["extras"], {})

if __name__ == "__main__":
    unittest.main()
