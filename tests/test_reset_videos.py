"""Reset de vídeos: zera pedidos e levas, preserva o resto."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sistema.db import Banco
from sistema.fila_agente import FilaAgente


class TestResetVideos(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "sistema.db")
        self.banco = Banco(self.db)
        self.fila = FilaAgente(self.db, self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_reset_preserva_perfis_usuarios_recados_e_lote(self):
        perfis_antes = self.fila.estado_grade()["perfis"]
        perfil = self.fila.criar_perfil("Teste", "palito-a4-acolhedor")
        self.fila.criar_usuario("Pessoa", "pessoa1", "senha-teste-123")
        self.fila.enviar_recado("muse-rafael", "muse-matheus",
                                "Assunto", "Texto")
        pedido = self.fila.criar("ideia de teste do reset",
                                 estilo="palito-a4-acolhedor")
        pasta = os.path.join(self.fila.pasta, pedido["id"])
        os.makedirs(pasta, exist_ok=True)
        with open(os.path.join(pasta, "video.mp4"), "wb") as f:
            f.write(b"x")
        leva = self.banco.criar_leva("Leva teste")
        self.banco.criar_video(leva["id"], {"ideia": "video antigo"}, 0)

        with self.assertRaises(ValueError):
            self.fila.resetar_pedidos("muse-rafael", "errado")
        self.assertEqual(self.fila.estado_grade()["pedidos"], 1)

        resultado = self.fila.resetar_pedidos("muse-rafael",
                                              "RESETAR VIDEOS")
        levas = self.banco.resetar_levas()
        grade = self.fila.estado_grade()
        self.assertEqual(resultado["antes"]["pedidos"], 1)
        self.assertEqual(grade["pedidos"], 0)
        self.assertEqual(grade["solicitacoes"], 0)
        self.assertEqual(grade["eventos"], 0)
        self.assertFalse(os.path.isdir(pasta))
        self.assertEqual(grade["perfis"], perfis_antes + 1)
        self.assertEqual(grade["usuarios"], 1)
        self.assertEqual(grade["recados"], 1)
        self.assertIsNotNone(self.fila.obter_perfil(perfil["id"],
                                                    admin=True))
        self.assertEqual(levas["depois"]["levas"], 0)
        self.assertEqual(levas["depois"]["videos"], 0)


if __name__ == "__main__":
    unittest.main()
