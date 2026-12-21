"""Bug 21/12/2026: salvar usuário mostrava toast
"Cannot read properties of null (reading 'reset')".

Causa: no React, e.currentTarget vira null depois que o handler
assíncrono passa do await; chamar e.currentTarget.reset() na volta
da API quebrava e mascarava o sucesso. Além disso, reset() no form
de editar voltava nome/admin para o defaultValue velho.
"""
import os
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ler(*partes):
    with open(os.path.join(RAIZ, *partes), encoding="utf-8") as f:
        return f.read()


class TestGerenciarUsuario(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pedidos = ler("premium", "web", "src", "pages", "Pedidos.tsx")

    def test_nenhum_reset_em_current_target(self):
        self.assertNotIn("currentTarget.reset", self.pedidos)

    def test_form_capturado_antes_do_await(self):
        self.assertIn(
            "const form=e?.currentTarget as HTMLFormElement|undefined",
            self.pedidos)
        self.assertIn("new FormData(form)", self.pedidos)

    def test_editar_nao_reseta_form(self):
        self.assertIn(
            "if(acao==='senha'||acao==='remover')form?.reset()",
            self.pedidos)

    def test_form_editar_acompanha_nome_e_admin(self):
        self.assertIn(
            "key={`${u.login}-${u.nome}-${u.admin?'1':'0'}`}",
            self.pedidos)
        self.assertIn("defaultValue={u.admin?'1':'0'}", self.pedidos)


if __name__ == "__main__":
    unittest.main()
