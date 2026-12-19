"""Testes do fluxo principal. Rodar: python3 -m unittest discover -s tests -v"""
import http.client
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
import urllib.parse
import zipfile
import io

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["PAINEL_USUARIO"] = "rafael"
os.environ["PAINEL_SENHA"] = "senha-de-teste"
os.environ["RENDER_MODO"] = "local-exemplo"  # testes nunca gastam Modal

from sistema.auth import Auth, conferir_hash, gerar_hash
from sistema.plano import beats_no_trecho, custo_estimado_credito, gerar_plano
from sistema.regras import validar_plano
from sistema.web import Painel
from sistema.worker import ErroRender, WorkerModal


class TestRegrasEPlano(unittest.TestCase):
    def test_plano_valido_sem_carimbo(self):
        plano = gerar_plano({"ideia": "dinossauros voltam hoje", "duracao_s": 60})
        self.assertEqual(validar_plano(plano), [])
        expressoes = [b["expressao"] for b in plano["beats"]]
        self.assertTrue(all(a != b for a, b in zip(expressoes, expressoes[1:])))

    def test_roteiro_com_marcacao(self):
        plano = gerar_plano({
            "ideia": "duelo", "duracao_s": 30,
            "roteiro": "Ele nunca sacava primeiro.\n[bala cruzando a rua]\nO outro caía."})
        self.assertEqual(len(plano["beats"]), 2)
        self.assertEqual(plano["beats"][1]["marcacao_usuario"], "bala cruzando a rua")

    def test_regra_bicho_2d_e_objeto_3d(self):
        plano = gerar_plano({"ideia": "gato", "duracao_s": 30})
        plano["beats"][0]["seres_vivos"][0]["tipo"] = "3d-lowpoly"
        plano["beats"][0]["objetos"][0]["licenca"] = ""
        erros = validar_plano(plano)
        self.assertTrue(any("2d-cartoon" in e for e in erros))
        self.assertTrue(any("licença" in e for e in erros))

    def test_beats_no_trecho_e_custo(self):
        plano = gerar_plano({"ideia": "lua", "duracao_s": 60})
        self.assertTrue(beats_no_trecho(plano, 10, 20))
        self.assertGreater(custo_estimado_credito(60), 0)

    def test_hash_senha(self):
        h = gerar_hash("abc")
        self.assertTrue(conferir_hash("abc", h))
        self.assertFalse(conferir_hash("errada", h))

    def test_modal_travas(self):
        os.environ["MODAL_ATIVADO"] = "0"
        try:
            with self.assertRaises(ErroRender):  # desligado não gasta
                WorkerModal().conferir_travas(0.10)
        finally:
            os.environ.pop("MODAL_ATIVADO", None)
        with self.assertRaises(ErroRender):  # acima do teto
            WorkerModal().conferir_travas(99.0)
        with self.assertRaises(ErroRender):  # anti-software
            WorkerModal().conferir_travas(0.10, "ANGLE SwiftShader")
        WorkerModal().conferir_travas(0.10, "NVIDIA Tesla T4")  # ok

    def test_narracao_piper_tempos_reais(self):
        import tempfile
        from sistema.narracao import PIPER_BIN, gerar_narracao
        if not os.path.exists(PIPER_BIN):
            self.skipTest("Piper local ausente")
        plano = gerar_plano({"ideia": "o relógio da praça", "duracao_s": 15,
                             "roteiro": "O relógio da praça atrasava todo dia. "
                                        "Um dia ele parou de vez."})
        with tempfile.TemporaryDirectory() as tmp:
            gerar_narracao(plano, tmp)
            self.assertTrue(os.path.getsize(os.path.join(tmp, "narracao.wav")) > 10000)
        self.assertEqual(validar_plano(plano), [])
        self.assertGreater(plano["beats"][1]["inicio_s"], plano["beats"][0]["inicio_s"])
        self.assertLess(plano["duracao_s"], 30)


class TestFluxoPainel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(dir=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        # Fixtures locais para o modo de demonstração: o CI não possui
        # os vídeos privados da máquina de desenvolvimento.
        import subprocess
        import sistema.worker as worker_module
        pasta_exemplos = os.path.join(cls.tmp, "exemplos")
        os.makedirs(pasta_exemplos, exist_ok=True)
        amostra = os.path.join(pasta_exemplos, "amostra.mp4")
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
             "testsrc2=size=360x640:rate=24:duration=5",
             "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt",
             "yuv420p", amostra],
            check=True, capture_output=True, timeout=30)
        for nome in (
            "01-dinossauros-v7-leve.mp4",
            "02-segunda-lua-v7-leve.mp4",
            "03-vulcoes-v7-leve.mp4",
        ):
            shutil.copy2(amostra, os.path.join(pasta_exemplos, nome))
        worker_module.PASTA_V7 = pasta_exemplos

        cls.painel = Painel(cls.tmp)
        cls.servidor = cls.painel.servir("127.0.0.1", 0)
        cls.porta = cls.servidor.server_address[1]
        threading.Thread(target=cls.servidor.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.painel.fila.parar()
        cls.servidor.shutdown()
        import shutil; shutil.rmtree(cls.tmp, ignore_errors=True)

    def _req(self, metodo, rota, form=None, cookie=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=300)
        corpo = urllib.parse.urlencode(form or {})
        cab = {"Content-Type": "application/x-www-form-urlencoded"}
        if cookie:
            cab["Cookie"] = cookie
        conn.request(metodo, rota, corpo if form is not None else None, cab)
        resp = conn.getresponse()
        dados = resp.read()
        conn.close()
        return resp.status, dict(resp.getheaders()), dados

    def test_fluxo_completo(self):
        # Sem login: se o build premium estiver presente, a raiz serve o SPA.
        # No CI/testes sem os artefatos do frontend, a rota protegida redireciona.
        premium = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               "premium", "web", "dist", "index.html")
        status, cab, corpo = self._req("GET", "/")
        if os.path.exists(premium):
            self.assertEqual(status, 200)
            self.assertIn(b'id="root"', corpo)
        else:
            self.assertEqual(status, 303)
            self.assertEqual(cab.get("Location"), "/login")
        status, _, _ = self._req("GET", "/api/dashboard")
        self.assertEqual(status, 401)
        # login errado e certo
        status, _, _ = self._req("POST", "/login", {"usuario": "rafael", "senha": "x"})
        self.assertEqual(status, 401)
        status, cab, _ = self._req("POST", "/login",
                                   {"usuario": "rafael", "senha": "senha-de-teste"})
        self.assertEqual(status, 303)
        cookie = cab["Set-Cookie"].split(";")[0]

        # nova leva com nome aleatório e renomear
        status, cab, _ = self._req("POST", "/leva/nova", {}, cookie)
        leva_id = cab["Location"].split("/")[-1]
        leva = self.painel.banco.obter_leva(leva_id)
        self.assertTrue(leva["nome"].startswith("Projeto "))
        self._req("POST", f"/leva/{leva_id}/renomear", {"nome": "Curiosidades"}, cookie)
        self.assertEqual(self.painel.banco.obter_leva(leva_id)["nome"], "Curiosidades")

        # ideia obrigatória
        status, _, _ = self._req("POST", f"/leva/{leva_id}/video", {"ideia": ""}, cookie)
        self.assertEqual(status, 400)

        # dois prompts na fila, um por vez, até pronto
        ids = []
        for ideia in ("E se os dinossauros voltassem hoje?",
                      "E se a Terra ganhasse uma segunda Lua?"):
            status, cab, _ = self._req("POST", f"/leva/{leva_id}/video",
                                       {"ideia": ideia, "duracao_s": "60"}, cookie)
            self.assertEqual(status, 303)
            ids.append(cab["Location"].split("/")[-1])
        limite = time.time() + 120
        while time.time() < limite:
            if all(self.painel.banco.obter_video(i)["status"] == "pronto" for i in ids):
                break
            time.sleep(0.5)
        for i in ids:
            v = self.painel.banco.obter_video(i)
            self.assertEqual(v["status"], "pronto", v["detalhe_status"])
            self.assertEqual(v["custo_real"], 0.0)
            self.assertGreater(v["custo_estimado"], 0)
            plano = json.loads(v["plano_json"])
            self.assertEqual(validar_plano(plano), [])

        # página do vídeo, download e folha
        status, _, corpo = self._req("GET", f"/video/{ids[0]}", cookie=cookie)
        self.assertEqual(status, 200)
        self.assertIn("Editar por trecho", corpo.decode())
        status, cab, dados = self._req("GET", f"/arquivo/{ids[0]}/1", cookie=cookie)
        self.assertEqual(status, 200)
        self.assertGreater(len(dados), 10_000)
        status, _, _ = self._req("GET", f"/folha/{ids[0]}/1", cookie=cookie)
        self.assertEqual(status, 200)

        # edição por trecho preserva anterior e cria v2
        status, _, _ = self._req("POST", f"/video/{ids[0]}/editar-trecho",
                                 {"inicio": "10", "fim": "16",
                                  "prompt": "mandíbula gigante na câmera"}, cookie)
        self.assertEqual(status, 303)
        versoes = self.painel.banco.listar_versoes(ids[0])
        self.assertEqual([x["numero"] for x in versoes], [1, 2])
        self.assertTrue(json.loads(versoes[1]["beats_afetados"]))
        self.assertTrue(os.path.exists(versoes[0]["arquivo"]))

        # ZIP da leva
        status, _, dados = self._req("GET", f"/leva/{leva_id}/zip", cookie=cookie)
        self.assertEqual(status, 200)
        nomes = zipfile.ZipFile(io.BytesIO(dados)).namelist()
        self.assertTrue(any(n.endswith(".mp4") for n in nomes))


if __name__ == "__main__":
    unittest.main()
