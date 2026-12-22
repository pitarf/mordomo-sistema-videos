"""Conto da Regra: seletor, campos, perfil e pedido de prova."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("RENDER_MODO", "local-exemplo")
from sistema.estilos import listar_estilos, regra_estilo, instrucoes_estilo
from sistema.fila_agente import FilaAgente

class TestContoDaRegra(unittest.TestCase):
    def test_seletor_campos_e_info(self):
        opcoes = {e["id"]: e for e in listar_estilos()}
        self.assertIn("conto-da-regra", opcoes)
        estilo = opcoes["conto-da-regra"]
        self.assertEqual(estilo["nome"], "Conto da Regra")
        self.assertTrue(estilo["aprovacao"])
        campos = {c["nome"]: c for c in estilo["campos"]}
        self.assertEqual(campos["duracao_alvo_s"]["padrao"], "")
        self.assertEqual(set(campos), {"duracao_alvo_s"})
        regra = regra_estilo("conto-da-regra")
        for trecho in ("Quem manda é a skill", "aguardando_roteiro"):
            self.assertIn(trecho, regra)
        self.assertEqual(regra_estilo("conto-da-regra", "qa"), "")
        self.assertTrue(instrucoes_estilo("conto-da-regra")["mandar"])

    def test_perfil_e_pedido_de_prova(self):
        with tempfile.TemporaryDirectory() as tmp:
            fila = FilaAgente(os.path.join(tmp, "sistema.db"), tmp)
            perfil = fila.criar_perfil(
                "Conto da Regra teste Rafael", "conto-da-regra",
                usuario_id="admin",
                agente_nome="Agente Conto da Regra teste Rafael",)
            pedido = fila.criar(
                "A vila das 100 palavras: cada pessoa só pode dizer 100 palavras por dia",
                "", perfil_id=perfil["id"], usuario_id="admin", admin=True,
                extras={})
            self.assertEqual(pedido["status"], "na_fila")
            self.assertEqual(pedido["estilo"], "conto-da-regra")
            self.assertEqual(pedido["extras"], {})

if __name__ == "__main__":
    unittest.main()
