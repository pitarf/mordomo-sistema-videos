"""Testes da parte 2: @/marca, descrição e massa. Sem gasto, sem rede."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sistema.db import Banco
from sistema.parte2 import (aplicar_marca_dagua, config_marca, expandir_massa,
                            filtro_marca, gerar_descricao, normalizar_arroba,
                            palavras_chave, variacoes_de_linhas)


class TestArrobaEMarca(unittest.TestCase):
    def test_normalizar(self):
        self.assertEqual(normalizar_arroba(" @Fora.Do.Roteiro "), "@fora.do.roteiro")
        self.assertEqual(normalizar_arroba("perfil"), "@perfil")
        self.assertEqual(normalizar_arroba(""), "")
        self.assertEqual(normalizar_arroba("@@@"), "")

    def test_config_video_manda_leva_e_padrao(self):
        video = {"arroba": "", "marca_json": json.dumps(
            {"posicao": "superior-direita", "tamanho": "grande",
             "opacidade": 5, "fundo": False})}
        cfg = config_marca(video, {"arroba": "@doperfil"})
        self.assertEqual(cfg["arroba"], "@doperfil")
        self.assertEqual(cfg["posicao"], "superior-direita")
        self.assertEqual(cfg["opacidade"], 1.0)  # limitado
        self.assertFalse(cfg["fundo"])
        cfg2 = config_marca({"arroba": "@outro", "marca_json": "lixo"}, {"arroba": "@leva"})
        self.assertEqual(cfg2["arroba"], "@outro")
        self.assertEqual(cfg2["posicao"], "inferior-esquerda")

    def test_filtro_nao_tampa_legenda(self):
        filtro = filtro_marca(config_marca({"arroba": "@perfil"}, None))
        self.assertIn("@perfil", filtro)
        self.assertIn("y=h-text_h-h*0.06", filtro)  # base, longe dos 68-72%
        self.assertIn("box=1", filtro)

    def test_queima_no_video_de_verdade(self):
        with tempfile.TemporaryDirectory() as tmp:
            origem = os.path.join(tmp, "origem.mp4")
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                 "-i", "color=c=navy:s=360x640:d=1:r=10",
                 "-c:v", "libx264", origem], check=True)
            destino = os.path.join(tmp, "com-marca.mp4")
            aplicar_marca_dagua(origem, destino,
                                config_marca({"arroba": "@perfil"}, None))
            self.assertGreater(os.path.getsize(destino), 1000)
            # sem @ não re-encoda, devolve a origem
            self.assertEqual(aplicar_marca_dagua(origem, destino,
                                                 config_marca({}, None)), origem)


class TestDescricao(unittest.TestCase):
    def test_descricao_completa(self):
        video = {"ideia": "E se os oceanos secassem de repente?",
                 "titulo": "", "arroba": "@curiosidades",
                 "roteiro": "Os oceanos secaram de repente. Navios encalharam "
                            "no fundo seco e a chuva praticamente acabou."}
        plano = {"beats": [{"frase": "Os oceanos secaram de repente."},
                           {"frase": "Navios encalharam no fundo seco."}]}
        texto = gerar_descricao(video, plano, None)
        self.assertTrue(texto.startswith("E se os oceanos secassem"))
        self.assertIn("Navios encalharam no fundo seco.", texto)  # transcrição
        self.assertIn("@curiosidades", texto)
        self.assertIn("Palavras-chave:", texto)
        self.assertIn("#oceanos", texto)
        self.assertIn("#curiosidades", texto)

    def test_palavras_chave_sem_paradas(self):
        chaves = palavras_chave("a lua e a lua sobre o oceano e a lua")
        self.assertEqual(chaves[0], "lua")
        self.assertNotIn("sobre", chaves)


class TestMassaEBanco(unittest.TestCase):
    def test_expandir_modelo(self):
        pedidos = expandir_massa(
            {"ideia": "E se {tema}?", "duracao_s": 60, "tom": "curioso"},
            [{"tema": "a Lua sumisse"}, {"tema": "o Sol apagasse", "tom": "sério"},
             {"tema": ""}])
        # variação vazia gera ideia "E se ?" — continua válida como texto,
        # então filtramos no painel; aqui só conferimos a interpolação.
        self.assertEqual(pedidos[0]["ideia"], "E se a Lua sumisse?")
        self.assertEqual(pedidos[1]["tom"], "sério")
        self.assertEqual(pedidos[0]["duracao_s"], 60)

    def test_linhas(self):
        self.assertEqual(len(variacoes_de_linhas("um\n\ndois\n")), 2)

    def test_banco_parte2_e_migracao(self):
        with tempfile.TemporaryDirectory() as tmp:
            banco = Banco(os.path.join(tmp, "sistema.db"))
            leva = banco.criar_leva("Teste", arroba="@doperfil")
            self.assertEqual(banco.obter_leva(leva["id"])["arroba"], "@doperfil")
            video = banco.criar_video(leva["id"], {
                "ideia": "teste", "arroba": "@video",
                "marca_json": '{"posicao":"superior-esquerda"}'}, 0.1)
            lido = banco.obter_video(video["id"])
            self.assertEqual(lido["arroba"], "@video")
            banco.atualizar_video(video["id"], descricao_post="oi\n")
            self.assertEqual(banco.obter_video(video["id"])["descricao_post"], "oi\n")
            # reabrir o banco não quebra a migração
            Banco(os.path.join(tmp, "sistema.db"))


if __name__ == "__main__":
    unittest.main()
