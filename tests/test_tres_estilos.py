"""Cidade Absurda, Palito A4 e Palito B6: seletor, campos, perfil e pedido."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("RENDER_MODO", "local-exemplo")
from sistema.estilos import listar_estilos, regra_estilo, instrucoes_estilo
from sistema.fila_agente import FilaAgente

CASOS = [
    ("cidade-absurda", "Cidade Absurda", 40, "regra_cidade",
     "Uma cidade onde ninguém pode andar, só pular", "PULO"),
    ("palito-a4-acolhedor", "Palito A4 Acolhedor", 45, "personagem",
     "Um palito tímido faz um amigo no ponto de ônibus", "AMIGO"),
    ("palito-b6-meme", "Palito B6 Meme", 30, "personagem",
     "Um palito tenta não olhar o celular por um minuto", "FOCO"),
]

class TestTresEstilos(unittest.TestCase):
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
        self.assertIn("1,5s a 2s", regra_estilo("palito-a4-acolhedor"))

    def test_perfil_e_pedido_de_prova(self):
        with tempfile.TemporaryDirectory() as tmp:
            fila = FilaAgente(os.path.join(tmp, "sistema.db"), tmp)
            for estilo_id, nome, duracao, campo, ideia, palavra in CASOS:
                perfil = fila.criar_perfil(
                    f"{nome} teste Rafael", estilo_id,
                    {"duracao_alvo_s": duracao, "palavra_comentario": palavra},
                    usuario_id="admin",
                    agente_nome=f"Agente {nome} teste Rafael",
                    agente_instrucoes="Feeling e QA antes de subir.")
                pedido = fila.criar(
                    ideia, "", perfil_id=perfil["id"], usuario_id="admin",
                    admin=True, extras={"palavra_comentario": palavra})
                self.assertEqual(pedido["status"], "na_fila")
                self.assertEqual(pedido["estilo"], estilo_id)
                self.assertEqual(pedido["extras"]["duracao_alvo_s"], duracao)
                self.assertEqual(pedido["extras"]["palavra_comentario"], palavra)

if __name__ == "__main__":
    unittest.main()
