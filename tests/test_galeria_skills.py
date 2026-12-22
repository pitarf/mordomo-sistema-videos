"""Galeria de skills: prévia de instalação, detalhe e botão gerar."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("RENDER_MODO", "local-exemplo")

from sistema.galeria_skills import (backfill_oficiais, backfill_posters,
                                    caminho_poster, info_previa,
                                    listar_galeria, origem_exibicao,
                                    salvar_previa)

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MP4_MINIMO = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64


def ler(*partes):
    with open(os.path.join(RAIZ, *partes), encoding="utf-8") as f:
        return f.read()


class TestGaleriaSkills(unittest.TestCase):
    def test_treze_skills_com_instrucoes_e_prompt(self):
        with tempfile.TemporaryDirectory() as dados:
            galeria = listar_galeria(dados)
        self.assertEqual(len(galeria), 13)
        for skill in galeria:
            self.assertTrue(skill["nome"], skill["id"])
            self.assertTrue(skill["descricao"], skill["id"])
            self.assertTrue(skill["skill"], skill["id"])
            ins = skill["instrucoes"]
            for chave in ("resumo", "mandar", "agente", "dicas",
                          "exemplo_prompt"):
                self.assertTrue(ins.get(chave), (skill["id"], chave))
            self.assertFalse(skill["tem_previa"], skill["id"])
            self.assertIsNone(skill["previa_url"], skill["id"])
        rick = next(s for s in galeria if s["id"] == "rick-bean-head")
        self.assertFalse(rick["ativo"])

    def test_previa_salva_com_origem_e_hash(self):
        with tempfile.TemporaryDirectory() as dados:
            previa = salvar_previa(
                dados, "roblox-e-se", MP4_MINIMO,
                origem="Vídeo gerado na instalação da skill",
                enviado_por="muse-matheus")
            self.assertTrue(previa["tem_previa"])
            self.assertTrue(previa["previa_url"].startswith(
                "/galeria-skill/roblox-e-se/video?v="))
            self.assertEqual(previa["previa_origem"],
                             "Vídeo gerado na instalação da skill")
            self.assertEqual(len(previa["previa_sha256"]), 64)
            galeria = {s["id"]: s for s in listar_galeria(dados)}
            self.assertTrue(galeria["roblox-e-se"]["tem_previa"])
            self.assertFalse(galeria["conto-da-regra"]["tem_previa"])
            self.assertEqual(info_previa(dados, "roblox-e-se"), previa)
            self.assertTrue(previa["previa_oficial"])

    def test_prova_teste_nao_e_oficial(self):
        with tempfile.TemporaryDirectory() as dados:
            previa = salvar_previa(
                dados, "conto-da-regra", MP4_MINIMO,
                origem="Vídeo de prova/teste da skill, aguardando "
                       "confirmação do vídeo oficial de instalação",
                enviado_por="muse-matheus")
            self.assertTrue(previa["tem_previa"])
            self.assertFalse(previa["previa_oficial"])

    def test_instalacao_confirmada_pelo_rafael_e_oficial(self):
        # Origem exata dos 6 vídeos subidos em 2026-12-21.
        with tempfile.TemporaryDirectory() as dados:
            previa = salvar_previa(
                dados, "animacao-pixel-art", MP4_MINIMO,
                origem="video de instalacao/teste confirmado por "
                       "Rafael em 2026-12-21",
                enviado_por="muse-matheus")
            self.assertTrue(previa["previa_oficial"])
            prova = salvar_previa(
                dados, "sen-yapardin-25d", MP4_MINIMO,
                origem="Vídeo de prova/teste da skill Sen Yapardın "
                       "(café); aguardando confirmação do vídeo "
                       "oficial de instalação",
                enviado_por="muse-rafael")
            self.assertFalse(prova["previa_oficial"])

    def test_backfill_marca_oficiais_sem_reenviar(self):
        import json as _json
        with tempfile.TemporaryDirectory() as dados:
            salvar_previa(
                dados, "conto-da-regra", MP4_MINIMO,
                origem="video de instalacao/teste confirmado por "
                       "Rafael em 2026-12-21",
                enviado_por="muse-matheus")
            salvar_previa(
                dados, "roblox-e-se", MP4_MINIMO,
                origem="Vídeo de prova/teste da skill; aguardando "
                       "confirmação do vídeo oficial de instalação",
                enviado_por="muse-rafael")
            # Simula metadado antigo sem o campo gravado.
            for estilo in ("conto-da-regra", "roblox-e-se"):
                caminho = os.path.join(
                    dados, "previews-skill", estilo + ".json")
                with open(caminho, encoding="utf-8") as f:
                    meta = _json.load(f)
                meta.pop("previa_oficial", None)
                with open(caminho, "w", encoding="utf-8") as f:
                    _json.dump(meta, f)
            resultado = backfill_oficiais(dados)
            self.assertTrue(resultado["conto-da-regra"])
            self.assertFalse(resultado["roblox-e-se"])
            self.assertTrue(
                info_previa(dados, "conto-da-regra")["previa_oficial"])
            self.assertFalse(
                info_previa(dados, "roblox-e-se")["previa_oficial"])

    def test_origem_exibicao_com_acento_sem_mudar_a_gravada(self):
        with tempfile.TemporaryDirectory() as dados:
            previa = salvar_previa(
                dados, "palito-a4-acolhedor", MP4_MINIMO,
                origem="video de instalacao/teste confirmado por "
                       "Rafael em 2026-12-21",
                enviado_por="muse-matheus")
            # Gravada intacta, oficial continua oficial.
            self.assertEqual(
                previa["previa_origem"],
                "video de instalacao/teste confirmado por "
                "Rafael em 2026-12-21")
            self.assertTrue(previa["previa_oficial"])
            # Tela em pt-BR acentuado.
            self.assertEqual(
                previa["previa_origem_exibicao"],
                "vídeo de instalação/teste confirmado por "
                "Rafael em 2026-12-21")
        self.assertEqual(
            origem_exibicao("aguardando confirmacao do video"),
            "aguardando confirmação do vídeo")

    def test_poster_pula_comeco_preto(self):
        import shutil
        import subprocess
        if not shutil.which("ffmpeg"):
            self.skipTest("sem ffmpeg")
        with tempfile.TemporaryDirectory() as dados:
            video = os.path.join(dados, "a4.mp4")
            # 1s preto e depois cena colorida, como a prévia do A4.
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error",
                 "-f", "lavfi", "-i", "color=black:s=270x480:d=1:r=10",
                 "-f", "lavfi", "-i",
                 "color=0xE8B84B:s=270x480:d=2:r=10",
                 "-filter_complex", "[0][1]concat=n=2:v=1:a=0",
                 "-pix_fmt", "yuv420p", video],
                check=True, capture_output=True, timeout=60)
            with open(video, "rb") as f:
                previa = salvar_previa(
                    dados, "palito-a4-acolhedor", f.read(),
                    origem="video de instalacao/teste confirmado "
                           "por Rafael em 2026-12-21",
                    enviado_por="muse-matheus")
            self.assertTrue(previa["previa_poster_url"].startswith(
                "/galeria-skill/palito-a4-acolhedor/poster?v="))
            poster = caminho_poster(dados, "palito-a4-acolhedor")
            self.assertTrue(os.path.getsize(poster) > 0)
            with open(poster, "rb") as f:
                self.assertEqual(f.read(2), b"\xff\xd8")  # JPEG
            # Poster não é o frame preto do começo.
            from sistema.galeria_skills import _brilho_frame
            brilho = _brilho_frame(poster, 0)
            self.assertGreater(brilho["yavg"], 40)
            # Backfill regenera sem reenviar o vídeo.
            os.remove(poster)
            resultado = backfill_posters(dados)
            self.assertTrue(
                resultado["palito-a4-acolhedor"]["poster"])
            self.assertGreater(
                resultado["palito-a4-acolhedor"]["instante"], 1)
            self.assertTrue(os.path.isfile(poster))

    def test_previa_rejeita_estilo_e_video_invalidos(self):
        with tempfile.TemporaryDirectory() as dados:
            with self.assertRaises(ValueError):
                salvar_previa(dados, "estilo-inventado", MP4_MINIMO)
            with self.assertRaises(ValueError):
                salvar_previa(dados, "roblox-e-se", b"nao e mp4")
            with self.assertRaises(ValueError):
                info_previa(dados, "../sistema")

    def test_premium_aba_detalhe_e_gerar(self):
        app = ler("premium", "web", "src", "App.tsx")
        galeria = ler("premium", "web", "src", "pages", "GaleriaSkills.tsx")
        pedidos = ler("premium", "web", "src", "pages", "Pedidos.tsx")
        self.assertIn("Galeria de skills", app)
        self.assertIn("GaleriaSkills", app)
        for trecho in ("Gerar nessa skill", "Aguardando vídeo de instalação",
                       "O que é a skill", "Como fazer o vídeo",
                       "Prompt de referência", "Copiar exemplo",
                       "Usar como base no formulário", "estilo pausado",
                       "/api/galeria-skills",
                       "/api/admin/galeria-skills/"):
            self.assertIn(trecho, galeria)
        # Gerar nessa skill pousa no formulário certo, sem o segundo
        # formulário ambíguo, e o texto da prévia é honesto.
        self.assertIn("!novoInicial", app)
        self.assertIn("window.scrollTo", app)
        self.assertIn("previa_oficial", galeria)
        self.assertIn("previa_poster_url", galeria)
        self.assertIn("poster={", galeria)
        self.assertIn("previa_origem_exibicao", galeria)
        self.assertIn("Prova/teste aguardando confirmação", galeria)
        self.assertIn("Escolher vídeo MP4", galeria)
        self.assertIn("Gerar nessa skill (pausado)", galeria)
        self.assertIn("Conte a ideia do vídeo neste estilo", pedidos)
        self.assertIn("inicial?.estilo", pedidos)
        self.assertIn("inicial?.perfilId", pedidos)
        self.assertIn("usarExemplo", pedidos)

    def test_rotas_e_worker(self):
        web = ler("sistema", "web.py")
        worker = ler("agente-worker", "worker.py")
        for trecho in ('"/api/galeria-skills"', '"/galeria-skills"',
                       "/galeria-skill/([\\w-]+)/video",
                       "/galeria-skill/([\\w-]+)/poster",
                       "previa_poster_url", "previa_origem_exibicao",
                       "/api/admin/galeria-skills/([\\w-]+)/previa",
                       "/api/worker/galeria-skills/([\\w-]+)/previa",
                       "Gerar nessa skill", "novo_estilo"):
            self.assertIn(trecho, web)
        self.assertIn("previa-skill", worker)
        self.assertIn("/api/worker/galeria-skills/", worker)


if __name__ == "__main__":
    unittest.main()
