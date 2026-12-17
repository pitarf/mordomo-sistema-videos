"""Testes do cache temporário de resultados do Garimpo."""
import threading
import unittest
from unittest.mock import patch

from sistema.web import Painel, indices_garimpo_validos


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



class TestSelecaoGarimpo(unittest.TestCase):
    def setUp(self):
        self.itens = [
            {"disponivel": True},
            {"disponivel": False},
            {"disponivel": True},
        ]

    def test_aceita_indices_disponiveis_e_remove_duplicados(self):
        self.assertEqual(indices_garimpo_validos(["2", "0", "2"], self.itens), [0, 2])

    def test_rejeita_indice_fora_da_lista(self):
        with self.assertRaises(ValueError):
            indices_garimpo_validos(["3"], self.itens)

    def test_rejeita_item_sem_midia_direta(self):
        with self.assertRaises(ValueError):
            indices_garimpo_validos(["1"], self.itens)

    def test_rejeita_selecao_vazia_ou_malformada(self):
        for valores in ([], ["abc"], [""]):
            with self.subTest(valores=valores), self.assertRaises(ValueError):
                indices_garimpo_validos(valores, self.itens)


if __name__ == "__main__":
    unittest.main()
