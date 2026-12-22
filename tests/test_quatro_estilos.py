"""Palito A1, A2, B3 e B5: seletor, campos, perfil e pedido."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("RENDER_MODO", "local-exemplo")
from sistema.estilos import listar_estilos, regra_estilo, instrucoes_estilo
from sistema.fila_agente import FilaAgente

CASOS = [
    ("palito-a1-preto-e-branco", "Palito A1 Preto e Branco", 40,
     "personagem", "Um palito procura a própria sombra que sumiu",
     "SOMBRA"),
    ("palito-a2-pop-moderno", "Palito A2 Pop Moderno", 35,
     "personagem", "Um palito tenta acompanhar as notificações",
     "NOTIFICA"),
    ("palito-b3-tv-retro", "Palito B3 TV Retrô", 40,
     "personagem", "Um palito apresenta o jornal da vila na TV antiga",
     "CANAL"),
    ("palito-b5-explicador", "Palito B5 Explicador", 60,
     "tema", "Um palito explica por que a lua muda de formato", "LUA"),
]

class TestQuatroEstilos(unittest.TestCase):
    def test_seletor_campos_e_info(self):
        opcoes = {e["id"]: e for e in listar_estilos()}
        for estilo_id, nome, duracao, campo, ideia, palavra in CASOS:
            self.assertIn(estilo_id, opcoes)
            estilo = opcoes[estilo_id]
            self.assertEqual(estilo["nome"], nome)
            self.assertTrue(estilo["aprovacao"])
            campos = {c["nome"]: c for c in estilo["campos"]}
            self.assertEqual(campos["duracao_alvo_s"]["padrao"], duracao)
            self.assertIn(campo, campos)
            self.assertIn("aguardando_roteiro", regra_estilo(estilo_id))
            self.assertIn("se reprova", regra_estilo(estilo_id, "qa"))
            self.assertTrue(instrucoes_estilo(estilo_id)["mandar"])
            self.assertTrue(instrucoes_estilo(estilo_id)["exemplo_prompt"])

    def test_perfil_e_pedido_de_prova(self):
        with tempfile.TemporaryDirectory() as tmp:
            fila = FilaAgente(os.path.join(tmp, "sistema.db"), tmp)
            for estilo_id, nome, duracao, campo, ideia, palavra in CASOS:
                perfil = fila.criar_perfil(
                    f"{nome} teste Rafael", estilo_id,
                    {"duracao_alvo_s": duracao,
                     "palavra_comentario": palavra},
                    usuario_id="admin",
                    agente_nome=f"Agente {nome} teste Rafael",
                    agente_instrucoes="Feeling e QA antes de subir.")
                self.assertEqual(perfil["estilo"], estilo_id)
                pedido = fila.criar(
                    ideia, "", perfil_id=perfil["id"],
                    usuario_id="admin", admin=True,
                    extras={"palavra_comentario": palavra})
                self.assertEqual(pedido["status"], "na_fila")
                self.assertEqual(pedido["estilo"], estilo_id)
                self.assertEqual(pedido["extras"]["duracao_alvo_s"],
                                 duracao)
                self.assertEqual(pedido["extras"]["palavra_comentario"],
                                 palavra)

if __name__ == "__main__":
    unittest.main()
