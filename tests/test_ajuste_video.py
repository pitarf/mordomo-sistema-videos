"""Ajuste só deste vídeo: prévia aprovada e final pronto."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("RENDER_MODO", "local-exemplo")

from sistema.fila_agente import FilaAgente


class TestAjusteVideo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fila = FilaAgente(os.path.join(self.tmp.name, "sistema.db"),
                               self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_ajuste_previa_aprovada_volta_fila_escopado(self):
        p = self.fila.criar("porta de giz",
                            estilo="palito-a1-preto-e-branco")
        self.fila.atualizar(p["id"], status="na_fila", previa="previa.mp4",
                            resposta_etapa="previa:aprovar")
        atualizado = self.fila.pedir_ajuste_video(
            p["id"], "deixar a última cena mais lenta", "admin", True)
        self.assertEqual(atualizado["status"], "na_fila")
        self.assertEqual(atualizado["resposta_etapa"],
                         "previa:pedir_ajuste")
        self.assertEqual(atualizado["ajuste_video"]["texto"],
                         "deixar a última cena mais lenta")
        self.assertIn("só para este vídeo",
                      atualizado["instrucao_ajuste"])
        self.assertIn("sem virar aprendizado",
                      atualizado["instrucao_ajuste"])
        self.assertTrue(atualizado["prioridade_alta"])
        textos = [e["descricao"] for e in atualizado["linha_do_tempo"]]
        self.assertTrue(any("última cena mais lenta" in t
                            for t in textos))
        claim = self.fila.claim_proximo()
        self.assertEqual(claim["id"], p["id"])
        self.assertIn("última cena mais lenta",
                      claim["instrucao_ajuste"])

    def test_ajuste_pendente_e_historico_no_publico(self):
        p = self.fila.criar("porta de giz",
                            estilo="palito-a1-preto-e-branco")
        self.fila.atualizar(p["id"], status="na_fila", previa="previa.mp4",
                            resposta_etapa="previa:aprovar")
        atualizado = self.fila.pedir_ajuste_video(
            p["id"], "mostrar o semáforo", "admin", True)
        self.assertTrue(atualizado["ajuste_video"]["pendente"])
        self.assertEqual(atualizado["ajuste_video"]["estado"], "enviada")
        self.assertEqual(
            atualizado["ajuste_video"]["historico"][0]["texto"],
            "mostrar o semáforo")
        self.fila.atualizar_solicitacao(p["id"], "concluida")
        concluido = self.fila.publico(self.fila.obter(p["id"]))
        self.assertFalse(concluido["ajuste_video"]["pendente"])
        self.assertEqual(
            concluido["ajuste_video"]["historico"][0]["texto"],
            "mostrar o semáforo")

    def test_ajuste_final_pronto_etapa_final(self):
        p = self.fila.criar("vídeo pronto",
                            estilo="palito-a1-preto-e-branco")
        self.fila.atualizar(p["id"], status="pronto", previa="previa.mp4",
                            arquivo="video.mp4")
        atualizado = self.fila.pedir_ajuste_video(
            p["id"], "trocar a cor da maçaneta", "admin", True)
        self.assertEqual(atualizado["status"], "na_fila")
        self.assertEqual(atualizado["resposta_etapa"],
                         "final:pedir_ajuste")
        self.assertEqual(atualizado["etapa_nome"], "Final")

    def test_sem_previa_nem_final_recusa(self):
        p = self.fila.criar("ainda sem vídeo",
                            estilo="palito-a1-preto-e-branco")
        with self.assertRaises(ValueError):
            self.fila.pedir_ajuste_video(p["id"], "ajusta aí",
                                         "admin", True)

    def test_gerando_recusa_sem_travar(self):
        p = self.fila.criar("renderizando",
                            estilo="palito-a1-preto-e-branco")
        self.fila.atualizar(p["id"], status="renderizando_final",
                            previa="previa.mp4")
        with self.assertRaises(ValueError):
            self.fila.pedir_ajuste_video(p["id"], "ajusta aí",
                                         "admin", True)


if __name__ == "__main__":
    unittest.main()
