"""Testes da IA diretora com mock: nenhum gasto de IA ou GPU."""
import json
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sistema.diretor import DiretorIA, ErroDiretor, _extrair_codigo, _validar_codigo
from sistema.regras import validar_plano

RESPOSTA_DIRECAO = json.dumps({
    "titulo": "E se a gravidade sumisse?",
    "ceu": "interior",
    "roteiro_final": "Você toma café. Tudo flutua. O gato gira. E cai.",
    "beats": [
        {"frase": "Você está tomando café na cozinha.", "cenario": "cozinha de manhã",
         "objeto_heroi": "xícara de café na mesa", "acao": "boneco segura a xícara",
         "expressao": "neutro", "camera": "plano-medio-frontal",
         "transicao": "zoom-no-olho", "placa_ou_documento": ""},
        {"frase": "De repente, tudo começa a flutuar.", "cenario": "cozinha",
         "objeto_heroi": "xícara flutuando", "acao": "xícara e boneco sobem",
         "expressao": "assustado", "camera": "macro-objeto",
         "transicao": "subida-chao-ceu", "placa_ou_documento": ""},
        {"frase": "O gato gira no ar, sem entender nada.", "cenario": "cozinha",
         "objeto_heroi": "gato girando", "acao": "gato gira, boneco tenta pegar",
         "expressao": "surpreso", "camera": "orbita-lenta",
         "transicao": "giro-ao-redor-do-boneco", "placa_ou_documento": ""},
        {"frase": "E quando o minuto acaba, tudo despenca.", "cenario": "cozinha",
         "objeto_heroi": "mesa e xícara caindo", "acao": "tudo cai no chão",
         "expressao": "boca-aberta-choque", "camera": "plano-aberto-baixo",
         "transicao": "mergulho-ceu-chao", "placa_ou_documento": ""},
    ],
})

CODIGO = """```js
function cena(kit, beat, i) {
  const g = kit.grupo(kit.comodo({}));
  const boneco = kit.boneco({ expressao: beat.expressao, pose: "segurando" });
  g.add(kit.em(boneco, -0.8, 0, 0.4));
  return { grupo: g, camera: [0, 1.95, 7.6], alvo: [0, 1.55, 0] };
}
```"""


class TestDiretorMock(unittest.TestCase):
    def _diretor(self, respostas):
        d = DiretorIA()
        d.chave = "chave-de-teste"
        fila = list(respostas)
        d._chamar = lambda prompt, imagens=None, max_tokens=8192, **kw: fila.pop(0)
        return d

    def test_dirigir_gera_plano_valido(self):
        d = self._diretor([RESPOSTA_DIRECAO])
        plano = d.dirigir({"ideia": "gravidade some", "roteiro": "",
                           "duracao_s": 60})
        self.assertEqual(len(plano["beats"]), 4)
        self.assertEqual(plano["ceu"], "interior")
        self.assertEqual(validar_plano(plano), [])

    def test_gerar_codigo_extrai_e_valida(self):
        d = self._diretor([CODIGO])
        codigo = d.gerar_codigo({"titulo": "x", "ceu": "dia", "beats": [
            {"indice": 0, "inicio_s": 0, "fim_s": 4, "frase": "oi",
             "cenario": "rua", "objeto_heroi": "carro", "acao": "anda",
             "expressao": "neutro", "camera": "macro-objeto",
             "transicao": "zoom-no-olho", "placa_ou_documento": ""}]})
        self.assertIn("function cena", codigo)

    def test_asset_fora_do_catalogo_eh_rejeitado(self):
        with self.assertRaises(ErroDiretor):
            _validar_codigo('function cena(kit, beat, i) { return kit.asset("tanque"); }')
        _validar_codigo('function cena(kit, beat, i) { return kit.asset("carro"); }')

    def test_codigo_com_rede_eh_rejeitado(self):
        with self.assertRaises(ErroDiretor):
            _validar_codigo("function cena(){ fetch('http://x') }")

    def test_conferir_stills_reprova(self):
        d = self._diretor([json.dumps({"aprovado": False, "problemas": [
            {"beat": 1, "problema": "relógio aleatório",
             "correcao": "trocar pela xícara"}]})])
        plano = {"beats": [{"indice": 0, "frase": "a", "cenario": "c",
                            "objeto_heroi": "o", "acao": "x"}]}
        r = d.conferir_stills(plano, [])
        self.assertFalse(r["aprovado"])
        self.assertEqual(r["problemas"][0]["beat"], 1)

    def test_sem_chave_falha_claro(self):
        d = DiretorIA()
        d.chave = ""
        with self.assertRaises(ErroDiretor):
            d.conferir()

    def test_teto_de_custo(self):
        d = DiretorIA()
        d.chave = "x"
        d.custo_usd = d.teto_usd
        with self.assertRaises(ErroDiretor):
            d._chamar("oi")


if __name__ == "__main__":
    unittest.main()
