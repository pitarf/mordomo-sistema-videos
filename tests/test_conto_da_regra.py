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
        self.assertEqual(campos["duracao_alvo_s"]["padrao"], 60)
        for campo in ("personagens", "voz", "palavra_comentario", "observacoes"):
            self.assertIn(campo, campos)
        regra = regra_estilo("conto-da-regra")
        for trecho in ("primeira pessoa", "Bonecos 2D", "cenários 3D",
                       "uma palavra", "cartão de votação", "aguardando_roteiro"):
            self.assertIn(trecho, regra)
        self.assertIn("se reprova", regra_estilo("conto-da-regra", "qa"))
        self.assertTrue(instrucoes_estilo("conto-da-regra")["mandar"])
        self.assertIn("100 palavras", instrucoes_estilo("conto-da-regra")["exemplo_bom"])

    def test_perfil_e_pedido_de_prova(self):
        with tempfile.TemporaryDirectory() as tmp:
            fila = FilaAgente(os.path.join(tmp, "sistema.db"), tmp)
            perfil = fila.criar_perfil(
                "Conto da Regra teste Rafael", "conto-da-regra",
                {"duracao_alvo_s": 60, "palavra_comentario": "PALAVRAS"},
                usuario_id="admin",
                agente_nome="Agente Conto da Regra teste Rafael",
                agente_instrucoes="Feeling e QA antes de subir.")
            pedido = fila.criar(
                "A vila das 100 palavras: cada pessoa só pode dizer 100 palavras por dia",
                "", perfil_id=perfil["id"], usuario_id="admin", admin=True,
                extras={"palavra_comentario": "PALAVRAS",
                        "personagens": "criança narradora e avó",
                        "voz": "criança, primeira pessoa"})
            self.assertEqual(pedido["status"], "na_fila")
            self.assertEqual(pedido["estilo"], "conto-da-regra")
            self.assertEqual(pedido["extras"]["duracao_alvo_s"], 60)
            self.assertEqual(pedido["extras"]["palavra_comentario"], "PALAVRAS")
            self.assertEqual(pedido["extras"]["personagens"], "criança narradora e avó")
            self.assertEqual(pedido["extras"]["voz"], "criança, primeira pessoa")

if __name__ == "__main__":
    unittest.main()
