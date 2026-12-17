import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sistema import agente


class TestAgente(unittest.TestCase):
    def test_prompt_leva_pedido_e_contrato(self):
        p = agente.montar_prompt(
            {"ideia": "a ponte que caiu", "duracao_s": 60}, "/tmp/job")
        self.assertIn("a ponte que caiu", p)
        self.assertIn("saida.mp4", p)
        self.assertIn("resultado.json", p)
        self.assertNotIn("chave.txt", p)

    def test_gerar_com_runner_mock(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = os.path.join(tmp, "skill"); os.makedirs(skill)
            agy = os.path.join(tmp, "agy"); open(agy, "w").close()
            def runner(cmd, **kw):
                assert "-p" in cmd and "--dangerously-skip-permissions" in cmd
                with open(os.path.join(kw["cwd"], "saida.mp4"), "wb") as f:
                    f.write(b"x" * 20000)
                with open(os.path.join(kw["cwd"], "resultado.json"), "w") as f:
                    json.dump({"duracao_s": 61,
                               "custo_gpu_credito_usd": 0.6}, f)
                return mock.Mock(returncode=0, stdout="{}", stderr="")
            with mock.patch.object(agente, "AGY_BIN", agy), \
                 mock.patch.object(agente, "SKILL_DIR", skill):
                r = agente.gerar_com_agente(
                    {"ideia": "teste"}, os.path.join(tmp, "job"),
                    runner=runner)
            self.assertEqual(r["custo_gpu_credito"], 0.6)
            self.assertTrue(r["video"].endswith("saida.mp4"))

    def test_sem_login_erro_claro(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = os.path.join(tmp, "skill"); os.makedirs(skill)
            agy = os.path.join(tmp, "agy"); open(agy, "w").close()
            runner = lambda cmd, **kw: mock.Mock(
                returncode=1, stdout="", stderr="authentication required, sign in")
            with mock.patch.object(agente, "AGY_BIN", agy), \
                 mock.patch.object(agente, "SKILL_DIR", skill):
                with self.assertRaises(agente.ErroAgente) as ctx:
                    agente.gerar_com_agente({"ideia": "x"}, tmp, runner=runner)
            self.assertIn("agy login", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
