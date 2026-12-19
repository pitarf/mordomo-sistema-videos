import pathlib
import tempfile
import unittest

from sistema.fila_agente import FilaAgente

RAIZ = pathlib.Path(__file__).resolve().parents[1]


class TestBotaoAutorizo(unittest.TestCase):
    def test_premium_tem_botao_grande_selo_e_limite(self):
        tsx = (RAIZ / "premium/web/src/pages/Pedidos.tsx").read_text()
        css = (RAIZ / "premium/web/src/styles.css").read_text()
        self.assertIn("btn-autorizo", tsx)
        self.assertIn("'Eu autorizo'", tsx)
        self.assertIn("Não autorizo", tsx)
        self.assertIn("Autorização esperando · toque para autorizar", tsx)
        self.assertIn("Limite honesto:", tsx)
        self.assertIn("sem fingir que destravou lá", tsx)
        self.assertIn(".btn-autorizo{min-height:64px", css)

    def test_classico_tem_botao_grande_selo_e_limite(self):
        web = (RAIZ / "sistema/web.py").read_text()
        css = (RAIZ / "static/style.css").read_text()
        self.assertIn('class="botao-autorizo"', web)
        self.assertIn(">Eu autorizo</button>", web)
        self.assertIn(">Não autorizo</button>", web)
        self.assertIn("selo-autorizacao", web)
        self.assertIn("sem fingir que", web)
        self.assertIn(".botao-autorizo{min-height:64px", css)

    def test_um_clique_registra_e_manda_eu_autorizo(self):
        with tempfile.TemporaryDirectory() as tmp:
            fila = FilaAgente(str(pathlib.Path(tmp)/"sistema.db"), tmp)
            pedido = fila.criar("E se teste?", estilo="roblox-e-se", extras={})
            fila.pedir_autorizacao(
                pedido["id"], "Segue mesmo assim? Se a conta exigir, "
                "autorização direta no chat do agente.")
            volta = fila.responder_autorizacao(
                pedido["id"], True, "admin", admin=True)
            self.assertEqual(volta["status"], "na_fila")
            self.assertEqual(volta["autorizacao_resposta"], "aprovado")
            self.assertEqual(volta["autorizacao_respondido_por"], "admin")
            self.assertTrue(volta["autorizacao_respondido_em"])
            self.assertIn("Eu autorizo registrado", volta["mensagem"])
            recados = fila.listar_recados("muse-matheus", nao_lidos=True)
            self.assertTrue(any("eu autorizo" in r["texto"]
                                and pedido["id"] in r["texto"]
                                for r in recados))
            sol = fila.obter(pedido["id"])
            self.assertTrue(sol)
            # Agrupado para front/API/claim: pergunta, resposta, quem, quando.
            dono = volta["autorizacao_dono"]
            self.assertIn("Segue mesmo assim?", dono["pergunta"])
            self.assertEqual(dono["resposta"], "aprovado")
            self.assertEqual(dono["respondido_por"], "admin")
            self.assertTrue(dono["respondido_em"])
            self.assertFalse(dono["aguardando"])


if __name__ == "__main__":
    unittest.main()
