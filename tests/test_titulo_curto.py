import unittest

from sistema.web import separar_ideia


class SepararIdeiaTest(unittest.TestCase):
    def test_titulo_e_prompt_juntos(self):
        titulo, partes = separar_ideia(
            "E se o semáforo da rua virasse juiz de futebol? "
            "Regra absurda: apita falta para quem atravessa fora da faixa. "
            "Onde piora: a rua inteira para para discutir. "
            "Virada: todo mundo aprende a respeitar a faixa.")
        self.assertEqual(
            titulo, "E se o semáforo da rua virasse juiz de futebol?")
        self.assertEqual([r for r, _ in partes],
                         ["Regra absurda", "Onde piora", "Virada"])
        self.assertIn("apita falta", partes[0][1])

    def test_titulo_curto_sem_prompt(self):
        titulo, partes = separar_ideia("E se a vida tivesse lag?")
        self.assertEqual(titulo, "E se a vida tivesse lag?")
        self.assertEqual(partes, [])

    def test_prompt_no_roteiro(self):
        titulo, partes = separar_ideia(
            "E se a mochila falasse?",
            "Regra absurda: conta segredo. Virada: vira amiga.")
        self.assertEqual(titulo, "E se a mochila falasse?")
        self.assertEqual([r for r, _ in partes], ["Regra absurda", "Virada"])


if __name__ == "__main__":
    unittest.main()
