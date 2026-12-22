"""Estilo Sociedade Simulada: seletor, campos, perfil e pedido."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("RENDER_MODO", "local-exemplo")
from sistema.estilos import listar_estilos, regra_estilo, instrucoes_estilo
from sistema.fila_agente import FilaAgente

class TestSociedadeSimulada(unittest.TestCase):
    def test_seletor_e_campos(self):
        opcoes = {e["id"]: e for e in listar_estilos()}
        self.assertIn("sociedade-simulada", opcoes)
        estilo = opcoes["sociedade-simulada"]
        self.assertEqual(estilo["nome"], "Sociedade Simulada")
        self.assertTrue(estilo["aprovacao"])
        campos = {c["nome"]: c for c in estilo["campos"]}
        self.assertEqual(campos["duracao_alvo_s"]["padrao"], "")
        self.assertIn("foco_simulacao", campos)
        self.assertIn("Quem manda é a skill", regra_estilo("sociedade-simulada"))
        self.assertEqual(regra_estilo("sociedade-simulada", "qa"), "")

    def test_perfil_e_pedido_roma(self):
        with tempfile.TemporaryDirectory() as tmp:
            fila = FilaAgente(os.path.join(tmp, "sistema.db"), tmp)
            perfil = fila.criar_perfil(
                "Sociedade Simulada teste Rafael", "sociedade-simulada",
                {"duracao_alvo_s": 60, "palavra_comentario": "ROMA"},
                usuario_id="admin",
                agente_nome="Agente Sociedade Simulada teste Rafael",
                agente_instrucoes="Feeling e QA antes de subir.")
            pedido = fila.criar(
                "E se Roma ficasse sem trigo por um ano?", "",
                perfil_id=perfil["id"], usuario_id="admin", admin=True,
                extras={"palavra_comentario": "ROMA",
                        "foco_simulacao": "estoque e preço do pão"})
            self.assertEqual(pedido["status"], "na_fila")
            self.assertEqual(pedido["estilo"], "sociedade-simulada")
            self.assertNotIn("duracao_alvo_s", pedido["extras"])
            self.assertEqual(pedido["extras"]["palavra_comentario"], "ROMA")

if __name__ == "__main__":
    unittest.main()
