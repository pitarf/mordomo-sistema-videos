"""Testes do cache temporário de resultados do Garimpo."""
import threading
import unittest
from unittest.mock import patch

from sistema.web import Painel


class TestCacheGarimpo(unittest.TestCase):
    def setUp(self):
        self.painel = Painel.__new__(Painel)
        self.painel.garimpo_resultados = {}
        self.painel.garimpo_lock = threading.Lock()

    def test_resultado_so_pode_ser_lido_pela_mesma_sessao(self):
        self.painel.guardar_garimpo_resultados("token", [{"id": 1}], "sessao-a")

        self.assertIsNone(
            self.painel.obter_garimpo_resultados("token", "sessao-b"))
        self.assertEqual(
            self.painel.obter_garimpo_resultados("token", "sessao-a"),
            [{"id": 1}],
        )

    def test_resultado_expira_apos_15_minutos(self):
        with patch("sistema.web.time.monotonic", side_effect=[100.0, 100.0 + 901]):
            self.painel.guardar_garimpo_resultados("token", [{"id": 1}], "sessao")

            resultado = self.painel.obter_garimpo_resultados("token", "sessao")

        self.assertIsNone(resultado)
        self.assertNotIn("token", self.painel.garimpo_resultados)

    def test_importacao_consume_token(self):
        self.painel.guardar_garimpo_resultados("token", [{"id": 1}], "sessao")

        resultado = self.painel.obter_garimpo_resultados(
            "token", "sessao", consumir=True)

        self.assertEqual(resultado, [{"id": 1}])
        self.assertIsNone(
            self.painel.obter_garimpo_resultados("token", "sessao"))


if __name__ == "__main__":
    unittest.main()
