import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sistema import agente_api


def resposta(partes, entrada=1000, cache=0, saida=100):
    return {"candidates": [{"content": {"role": "model", "parts": partes}}],
            "usageMetadata": {"promptTokenCount": entrada,
                              "cachedContentTokenCount": cache,
                              "candidatesTokenCount": saida}}


def chamada(nome, args):
    return {"functionCall": {"name": nome, "args": args}}


class TestAgenteAPI(unittest.TestCase):
    def _agente(self, tmp, transporte):
        skill = os.path.join(tmp, "skill")
        os.makedirs(os.path.join(skill, "templates"))
        open(os.path.join(skill, "SKILL.md"), "w").write("instrucoes")
        open(os.path.join(skill, "chave.txt"), "w").write("segredo")
        with mock.patch.object(agente_api, "SKILL_DIR", skill), \
             mock.patch.dict(os.environ, {"GEMINI_API_KEY": "x"}):
            return agente_api.AgenteAPI(os.path.join(tmp, "job"),
                                        transporte=transporte)

    def test_loop_completo_e_custo(self):
        passos = [
            resposta([chamada("ler", {"caminho": "skill/SKILL.md"})]),
            resposta([chamada("escrever", {
                "caminho": "trabalho/resultado.json",
                "conteudo": json.dumps({"duracao_s": 60,
                                        "custo_gpu_credito_usd": 0.6,
                                        "template_skill": True,
                                        "engine": "remotion+three"})}),
                      chamada("escrever", {
                          "caminho": "trabalho/project/package.json",
                          "conteudo": json.dumps({"dependencies": {
                              "remotion": "4", "three": "0.187"}})}),
                      chamada("escrever", {
                          "caminho": "trabalho/project/src/index.tsx",
                          "conteudo": "export {}"}),
                      chamada("executar", {
                          "comando": "head -c 900000 /dev/zero > saida.mp4"
                                     " && head -c 9000 /dev/zero > folha.jpg"})]),
            resposta([chamada("concluir", {"resumo": "ok"})]),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            agente = self._agente(tmp, lambda corpo: passos.pop(0))
            r = agente.rodar({"ideia": "teste", "duracao_s": 60})
            self.assertEqual(r["custo_gpu_credito"], 0.6)
            self.assertGreater(r["custo_api_usd"], 0)
            self.assertEqual(r["tokens"]["chamadas"], 3)

    def test_chave_nunca_lida(self):
        with tempfile.TemporaryDirectory() as tmp:
            agente = self._agente(tmp, lambda corpo: resposta([]))
            resultado, _ = agente._ferramenta(
                "ler", {"caminho": "skill/chave.txt"})
            self.assertIn("erro", resultado)
            resultado, _ = agente._ferramenta(
                "executar", {"comando": "cat ../skill/chave.txt"})
            self.assertIn("erro", resultado)

    def test_gate_recusa_cena_propria_sem_template(self):
        # Sem project/ Remotion, concluir é recusado e o loop segue
        # mandando refazer; aqui o teto encerra depois da recusa.
        passos = [
            resposta([chamada("executar", {
                "comando": "head -c 900000 /dev/zero > saida.mp4"
                           " && head -c 9000 /dev/zero > folha.jpg"
                           " && echo '{}' > resultado.json"})]),
            resposta([chamada("concluir", {"resumo": "atalho"})]),
            resposta([chamada("listar", {"caminho": "trabalho"})],
                     entrada=900_000, saida=90_000),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            agente = self._agente(tmp, lambda corpo: passos.pop(0))
            with self.assertRaises(agente_api.ErroAgenteAPI):
                agente.rodar({"ideia": "teste"})
            self.assertTrue(agente._gate_template())

    def test_modelo_padrao_carbon(self):
        self.assertEqual(agente_api.MODELO, "gemini-4-carbon")

    def test_teto_duro_para_o_loop(self):
        with tempfile.TemporaryDirectory() as tmp:
            agente = self._agente(
                tmp, lambda corpo: resposta(
                    [chamada("listar", {"caminho": "trabalho"})],
                    entrada=900_000, saida=90_000))
            agente.teto = 2.0
            with self.assertRaises(agente_api.ErroAgenteAPI) as ctx:
                agente.rodar({"ideia": "teste"})
            self.assertIn("teto de API", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
