"""Ícone de info: instruções por estilo no premium e no clássico."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("RENDER_MODO", "local-exemplo")

from sistema.estilos import (INSTRUCOES_ESTILO, instrucoes_estilo,
                             listar_estilos, listar_estilos_info)
from sistema.web import botao_info_estilo, linha_info_estilos, modal_info_estilo

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ler(*partes):
    with open(os.path.join(RAIZ, *partes), encoding="utf-8") as f:
        return f.read()


class TestInstrucoesEstilos(unittest.TestCase):
    def test_todos_os_estilos_tem_instrucoes_completas(self):
        info = {e["id"]: e for e in listar_estilos_info()}
        self.assertEqual(
            set(info),
            {"rick-bean-head", "sen-yapardin-25d", "roblox-e-se",
             "animacao-pixel-art", "sociedade-simulada",
             "cidade-absurda", "palito-a4-acolhedor", "palito-b6-meme",
             "conto-da-regra"})
        for estilo in info.values():
            ins = estilo["instrucoes"]
            for chave in ("resumo", "mandar", "exemplo_bom",
                          "exemplo_ruim", "agente", "aprovacao",
                          "custo", "dicas"):
                self.assertTrue(ins.get(chave), (estilo["id"], chave))
        self.assertFalse(info["rick-bean-head"]["ativo"])
        self.assertIn("pausado", info["rick-bean-head"]["instrucoes"]["resumo"])
        self.assertIn("MOCHILA", instrucoes_estilo("roblox-e-se")["exemplo_bom"])
        self.assertIn("gato", instrucoes_estilo("animacao-pixel-art")["exemplo_bom"])
        for ativo in listar_estilos():
            self.assertTrue(ativo["instrucoes"]["mandar"])
        self.assertEqual(set(INSTRUCOES_ESTILO), set(info))

    def test_classico_botao_linha_e_modal(self):
        botao = botao_info_estilo("roblox-e-se")
        self.assertIn('data-info-estilo="roblox-e-se"', botao)
        self.assertIn("aria-label=", botao)
        linha = linha_info_estilos()
        for nome in ("Short Roblox E se", "Animação Pixel Art",
                     "Sen Yapardın", "Rick bean-head", "Sociedade Simulada",
                     "Cidade Absurda", "Palito A4 Acolhedor", "Palito B6 Meme", "Conto da Regra"):
            self.assertIn(nome, linha)
        self.assertIn("(pausado)", linha)
        modal = modal_info_estilo()
        self.assertIn('role="dialog"', modal)
        self.assertIn('aria-modal="true"', modal)
        self.assertIn("info-estilos-json", modal)
        js = ler("static", "app.js")
        self.assertIn("data-info-estilo", js)
        self.assertIn("Escape", js)
        css = ler("static", "style.css")
        self.assertIn(".info-estilo-modal", css)

    def test_premium_modal_acessivel_e_ligado(self):
        comp = ler("premium", "web", "src", "components", "InfoEstilo.tsx")
        self.assertIn('role="dialog"', comp)
        self.assertIn('aria-modal="true"', comp)
        self.assertIn("Escape", comp)
        self.assertIn("e.target === e.currentTarget", comp)
        pedidos = ler("premium", "web", "src", "pages", "Pedidos.tsx")
        self.assertIn("BotaoInfoEstilo", pedidos)
        self.assertIn("LinhaEstilosInfo", pedidos)
        self.assertIn("estilos_info", pedidos)
        app = ler("premium", "web", "src", "App.tsx")
        self.assertIn("LinhaEstilosInfo", app)
        web = ler("sistema", "web.py")
        self.assertGreaterEqual(web.count('"estilos_info"'), 3)


if __name__ == "__main__":
    unittest.main()
