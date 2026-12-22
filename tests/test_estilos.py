"""Seletor de estilo: registro, banco, plano e prompts, sem gastar API."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("RENDER_MODO", "local-exemplo")

from sistema.db import Banco
from sistema.diretor import DiretorIA
from sistema.estilos import (ESTILO_PADRAO, listar_estilos,
                             normalizar_estilo, obter_estilo, regra_estilo)
from sistema.plano import gerar_plano


class TestRegistroEstilos(unittest.TestCase):
    def test_rick_pausado_fora_do_seletor_e_padrao_ativo_roblox(self):
        opcoes = listar_estilos()
        ids = [e["id"] for e in opcoes]
        self.assertNotIn("rick-bean-head", ids)
        self.assertIn("sen-yapardin-25d", ids)
        self.assertIn("roblox-e-se", ids)
        self.assertEqual(ESTILO_PADRAO, "rick-bean-head")
        self.assertTrue([e for e in opcoes if e["padrao"]][0]["id"]
                        == "roblox-e-se")
        roblox = [e for e in opcoes if e["id"] == "roblox-e-se"][0]
        self.assertEqual(roblox["nome"], "Short Roblox E se")
        self.assertTrue(roblox["aprovacao"])
        campos = {c["nome"]: c for c in roblox["campos"]}
        self.assertEqual(campos["duracao_alvo_s"]["padrao"], "")
        self.assertEqual(campos["cor_primaria"]["padrao"], "")

    def test_sem_escolha_ou_desconhecido_cai_no_rick(self):
        for valor in (None, "", "  ", "estilo-que-nao-existe"):
            self.assertEqual(normalizar_estilo(valor), "rick-bean-head")
        self.assertEqual(normalizar_estilo("sen-yapardin-25d"),
                         "sen-yapardin-25d")

    def test_regra_de_cada_estilo(self):
        self.assertIn("bean-head", regra_estilo("rick-bean-head"))
        self.assertIn("Quem manda é a skill",
                      regra_estilo("sen-yapardin-25d"))
        self.assertEqual(regra_estilo("sen-yapardin-25d", "qa"), "")
        self.assertEqual(obter_estilo(None)["nome"],
                         "Rick bean-head 2D no 3D")


class TestEstiloNoBancoEPlano(unittest.TestCase):
    def test_video_guarda_estilo_e_padrao(self):
        with tempfile.TemporaryDirectory() as tmp:
            banco = Banco(os.path.join(tmp, "sistema.db"))
            leva = banco.criar_leva("Teste")
            v1 = banco.criar_video(leva["id"], {"ideia": "a"}, 0.1)
            v2 = banco.criar_video(
                leva["id"],
                {"ideia": "b", "estilo": "sen-yapardin-25d"}, 0.1)
            v3 = banco.criar_video(
                leva["id"], {"ideia": "c", "estilo": "inventado"}, 0.1)
            self.assertEqual(banco.obter_video(v1["id"])["estilo"],
                             "roblox-e-se")
            self.assertEqual(banco.obter_video(v2["id"])["estilo"],
                             "sen-yapardin-25d")
            self.assertEqual(banco.obter_video(v3["id"])["estilo"],
                             "roblox-e-se")
            with self.assertRaisesRegex(ValueError, "pausado"):
                banco.criar_video(
                    leva["id"], {"ideia": "d", "estilo": "rick-bean-head"},
                    0.1)

    def test_plano_carrega_estilo(self):
        plano = gerar_plano({"ideia": "café", "duracao_s": 30,
                             "estilo": "sen-yapardin-25d"})
        self.assertEqual(plano["estilo"], "sen-yapardin-25d")
        self.assertIn("Sen Yapardın", plano["estilo_nome"])
        plano_padrao = gerar_plano({"ideia": "café", "duracao_s": 30})
        self.assertEqual(plano_padrao["estilo"], "rick-bean-head")


class _DiretorMock(DiretorIA):
    """Captura os prompts sem chamar API nenhuma."""

    def __init__(self, respostas):
        self.modelo = "mock"
        self.teto_usd = 0.50
        self.custo_usd = 0.0
        self.chamadas = 0
        self.tokens_entrada = 0
        self.tokens_saida = 0
        self._respostas = list(respostas)
        self.prompts = []

    def _chamar(self, prompt, imagens=None, max_tokens=8192,
                json_saida=False):
        self.prompts.append(prompt)
        return self._respostas.pop(0)


RESPOSTA_DIRECAO = json.dumps({
    "titulo": "Café", "ceu": "interior",
    "figurino_protagonista": "cidadao",
    "roteiro_final": "Um café. Outro café. Fim.",
    "beats": [{"frase": f"Frase {i}.", "cenario": "café",
               "objeto_heroi": "xícara", "acao": "segura a xícara",
               "expressao": "curioso", "camera": "macro-objeto",
               "transicao": "zoom-no-olho", "placa_ou_documento": ""}
              for i in range(4)],
})


class TestEstiloNosPrompts(unittest.TestCase):
    def test_direcao_codigo_e_qa_recebem_o_estilo(self):
        diretor = _DiretorMock([
            RESPOSTA_DIRECAO,
            "```js\nfunction cena(kit, beat, i) { return {}; }\n```",
            json.dumps({"aprovado": True, "problemas": []}),
        ])
        plano = diretor.dirigir({"ideia": "café", "duracao_s": 30,
                                 "estilo": "sen-yapardin-25d"})
        self.assertEqual(plano["estilo"], "sen-yapardin-25d")
        self.assertIn("Estilo visual escolhido: Sen Yapardın",
                      diretor.prompts[0])
        self.assertIn("ESTILO DO VÍDEO: Sen Yapardın", diretor.prompts[0])
        diretor.gerar_codigo(plano)
        self.assertIn("ESTILO DO VÍDEO: Sen Yapardın", diretor.prompts[1])
        diretor.conferir_stills(plano, [])
        # Sem regra de QA nossa por cima da skill (2026-12-22).
        self.assertNotIn("Confira o estilo Sen Yapardın",
                         diretor.prompts[2])

    def test_sem_estilo_prompt_vai_de_rick(self):
        diretor = _DiretorMock([RESPOSTA_DIRECAO])
        plano = diretor.dirigir({"ideia": "café", "duracao_s": 30})
        self.assertEqual(plano["estilo"], "rick-bean-head")
        self.assertIn("ESTILO DO VÍDEO: Rick bean-head",
                      diretor.prompts[0])


if __name__ == "__main__":
    unittest.main()
