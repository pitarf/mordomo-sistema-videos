"""Transcrição local, descrição pelo conteúdo e legenda sincronizada.

Tudo com mocks: nenhum modelo de verdade, nenhuma rede, nenhum gasto.
O faster-whisper é substituído por um módulo falso (neste processo e
num venv falso via subprocesso) e o lote recebe transcrições prontas.
"""
import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("PAINEL_USUARIO", "rafael")
os.environ.setdefault("PAINEL_SENHA", "senha-de-teste")
os.environ.setdefault("RENDER_MODO", "local-exemplo")

from sistema import lote as lote_mod
from sistema import transcricao as transcricao_mod
from sistema.db import Banco
from sistema.lote import (cues_legenda, descricao_item, gerar_ass_legenda,
                          normalizar_config, parece_caption_spam,
                          preparar_item, processar_item, processar_lote,
                          sondar, texto_transcricao)
from sistema.transcricao import segmentos_para_srt, transcrever_video
from sistema.web import _config_transcricao_do_form

SEGMENTOS = [
    {"inicio": 0.0, "fim": 1.6,
     "texto": "A mesa amarela mudou a sala inteira.",
     "palavras": [
         {"inicio": 0.0, "fim": 0.3, "palavra": "A", "probabilidade": 0.99},
         {"inicio": 0.3, "fim": 0.7, "palavra": "mesa", "probabilidade": 0.98},
         {"inicio": 0.7, "fim": 1.1, "palavra": "amarela",
          "probabilidade": 0.97},
         {"inicio": 1.1, "fim": 1.6, "palavra": "mudou a sala inteira.",
          "probabilidade": 0.95}]},
    {"inicio": 1.6, "fim": 2.8,
     "texto": "Ninguém acreditou no resultado final.",
     "palavras": []},
]
TEXTO_FALA = ("A mesa amarela mudou a sala inteira. "
              "Ninguém acreditou no resultado final.")
CAPTION_SPAM = ("Olha isso 😱🔥 segue @outroperfil link na bio "
                "#fyp #viral #mesa")


def _video(destino, audio=True, duracao=3):
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
           "-i", f"color=c=navy:s=360x640:r=15:d={duracao}"]
    if audio:
        cmd += ["-f", "lavfi", "-i", f"sine=f=440:d={duracao}"]
    cmd += ["-c:v", "libx264"]
    if audio:
        cmd += ["-c:a", "aac", "-shortest"]
    cmd.append(destino)
    subprocess.run(cmd, check=True)


def _resultado_ok():
    return {"status": "ok", "texto": TEXTO_FALA, "segmentos": SEGMENTOS,
            "idioma": "pt", "duracao_s": 3.0, "modelo": "base",
            "fonte": "faster-whisper-local", "custo_usd": 0.0,
            "detalhe": "mock"}


class TestTranscreverVideo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.com_audio = os.path.join(cls.tmp, "com-audio.mp4")
        _video(cls.com_audio, audio=True)
        cls.sem_audio = os.path.join(cls.tmp, "sem-audio.mp4")
        _video(cls.sem_audio, audio=False)

    def test_sem_trilha_de_audio_e_sem_fala(self):
        resultado = transcrever_video(self.sem_audio, pasta_tmp=self.tmp)
        self.assertEqual(resultado["status"], "sem_fala")
        self.assertEqual(resultado["texto"], "")
        self.assertEqual(resultado["custo_usd"], 0.0)

    def test_arquivo_inexistente_e_erro_sem_levantar(self):
        resultado = transcrever_video(os.path.join(self.tmp, "nada.mp4"))
        self.assertEqual(resultado["status"], "erro")

    def test_indisponivel_sem_pacote_e_sem_venv(self):
        with mock.patch.object(transcricao_mod, "_importar_faster_whisper",
                               side_effect=ImportError("sem pacote")), \
                mock.patch.object(transcricao_mod, "_python_venv",
                                  return_value=""):
            resultado = transcrever_video(self.com_audio,
                                          pasta_tmp=self.tmp)
        self.assertEqual(resultado["status"], "indisponivel")
        self.assertEqual(resultado["texto"], "")

    def test_com_modulo_falso_neste_processo(self):
        palavra = types.SimpleNamespace(start=0.0, end=0.5, word=" Olá",
                                        probability=0.9)
        segmento = types.SimpleNamespace(
            start=0.0, end=1.2, text=" Olá, mundo da mesa amarela.",
            words=[palavra], no_speech_prob=0.01, avg_logprob=-0.2)
        silencio = types.SimpleNamespace(
            start=1.2, end=2.0, text=" Legendas pela comunidade.",
            words=[], no_speech_prob=0.95, avg_logprob=-2.0)

        class ModeloFalso:
            def __init__(self, referencia, **kwargs):
                assert kwargs["local_files_only"] is True  # sem rede

            def transcribe(self, audio, **kwargs):
                assert kwargs["word_timestamps"] is True
                assert kwargs["language"] == "pt"
                info = types.SimpleNamespace(language="pt", duration=3.0)
                return iter([segmento, silencio]), info

        falso = types.SimpleNamespace(WhisperModel=ModeloFalso)
        with mock.patch.dict(sys.modules, {"faster_whisper": falso}):
            transcricao_mod._modelos_carregados.clear()
            resultado = transcrever_video(self.com_audio,
                                          pasta_tmp=self.tmp)
        self.assertEqual(resultado["status"], "ok")
        self.assertEqual(resultado["texto"], "Olá, mundo da mesa amarela.")
        self.assertEqual(len(resultado["segmentos"]), 1)  # silêncio fora
        seg = resultado["segmentos"][0]
        self.assertEqual((seg["inicio"], seg["fim"]), (0.0, 1.2))
        self.assertEqual(seg["palavras"][0]["palavra"], "Olá")

    def test_via_venv_falso_subprocesso(self):
        # venv dedicado do servidor: outro Python com faster_whisper.
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "faster_whisper.py"), "w") as f:
                f.write(
                    "class _Seg:\n"
                    "    start, end = 0.0, 1.0\n"
                    "    text = ' Fala vinda do venv.'\n"
                    "    words = []\n"
                    "    no_speech_prob, avg_logprob = 0.0, -0.1\n"
                    "class _Info:\n"
                    "    language, duration = 'pt', 3.0\n"
                    "class WhisperModel:\n"
                    "    def __init__(self, ref, **kw):\n"
                    "        assert kw['local_files_only']\n"
                    "    def transcribe(self, audio, **kw):\n"
                    "        return iter([_Seg()]), _Info()\n")
            env = dict(os.environ, PYTHONPATH=tmp)
            with mock.patch.object(transcricao_mod, "_importar_faster_whisper",
                                   side_effect=ImportError("sem pacote")), \
                    mock.patch.object(transcricao_mod, "_python_venv",
                                      return_value=sys.executable), \
                    mock.patch.dict(os.environ, env):
                resultado = transcrever_video(self.com_audio,
                                              pasta_tmp=self.tmp)
        self.assertEqual(resultado["status"], "ok")
        self.assertEqual(resultado["texto"], "Fala vinda do venv.")


class TestDescricaoPeloConteudo(unittest.TestCase):
    def test_gancho_resumo_fiel_cta_e_hashtags_do_tema(self):
        cfg = normalizar_config({"arroba": "@perfil.teste"})
        texto = descricao_item("A mesa que ninguém esperava", cfg,
                               "video.mp4", transcricao=TEXTO_FALA,
                               status_transcricao="ok")
        self.assertIn("A mesa que ninguém esperava", texto)      # gancho
        self.assertIn("mesa amarela mudou a sala inteira", texto)  # resumo
        self.assertIn("Ninguém acreditou no resultado final", texto)
        self.assertIn("Comenta aqui", texto)                     # CTA
        self.assertIn("Segue @perfil.teste", texto)
        self.assertIn("Palavras-chave:", texto)
        self.assertIn("#mesa", texto)                            # tema
        self.assertNotIn("#curiosidades", texto)  # nada genérico inventado
        self.assertNotIn("#fyp", texto)

    def test_sem_headline_gancho_e_a_primeira_frase_da_fala(self):
        cfg = normalizar_config({"arroba": "@x"})
        texto = descricao_item("", cfg, "", transcricao=TEXTO_FALA,
                               status_transcricao="ok")
        self.assertTrue(texto.startswith("A mesa amarela"))
        # a frase do gancho não se repete no resumo
        self.assertEqual(texto.count("mesa amarela mudou"), 1)

    def test_sem_fala_declara_sem_inventar(self):
        cfg = normalizar_config({"arroba": "@perfil.teste"})
        texto = descricao_item("Vídeo da praça", cfg, "praca.mp4",
                               transcricao="",
                               status_transcricao="sem_fala")
        self.assertIn("sem fala detectada", texto)
        self.assertIn("Segue @perfil.teste", texto)
        self.assertNotIn("mesa", texto)

    def test_indisponivel_declara(self):
        cfg = normalizar_config({})
        texto = descricao_item("Título qualquer", cfg, "v.mp4",
                               status_transcricao="indisponivel")
        self.assertIn("indisponível", texto)
        self.assertIn("sem inventar", texto)

    def test_caption_spam(self):
        self.assertTrue(parece_caption_spam(CAPTION_SPAM))
        self.assertTrue(parece_caption_spam("veja em https://exemplo.com"))
        self.assertFalse(parece_caption_spam(
            "Ele colocou a mesa amarela no meio da sala."))
        self.assertFalse(parece_caption_spam(""))


class TestLegendaSincronizada(unittest.TestCase):
    def test_cues_respeitam_palavras_e_velocidade(self):
        cues = cues_legenda(SEGMENTOS, velocidade=2.0)
        self.assertEqual(cues[0][2], "A mesa amarela mudou a sala inteira.")
        self.assertAlmostEqual(cues[0][1], 0.8)  # 1.6s / 2x
        longo = [{"inicio": 0.0, "fim": 4.0,
                  "texto": " ".join(["palavra"] * 20), "palavras": []}]
        cues = cues_legenda(longo, max_caracteres=42)
        self.assertGreater(len(cues), 1)
        self.assertTrue(all(len(c[2]) <= 42 for c in cues))
        self.assertAlmostEqual(cues[-1][1], 4.0, delta=0.01)

    def test_ass_dentro_da_tela_e_na_faixa(self):
        cfg = normalizar_config({"largura": 1080, "altura": 1920})
        ass = gerar_ass_legenda(SEGMENTOS, cfg)
        self.assertIn("PlayResX: 1080", ass)
        self.assertIn("Dialogue: 0,0:00:00.00,0:00:01.60", ass)
        self.assertIn("mesa amarela", ass)
        estilo = [l for l in ass.splitlines() if l.startswith("Style:")][0]
        campos = estilo.split(",")
        margem_v = int(campos[-2])
        self.assertGreaterEqual(margem_v, 24)
        self.assertLessEqual(margem_v, int(1920 * 0.45))
        self.assertEqual(gerar_ass_legenda([], cfg), "")

    def test_srt_com_velocidade(self):
        srt = segmentos_para_srt(SEGMENTOS, velocidade=1.0)
        self.assertIn("00:00:00,000 --> 00:00:01,600", srt)
        self.assertIn("mesa amarela", srt)

    def test_queima_no_video_e_desliga_na_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            origem = os.path.join(tmp, "origem.mp4")
            _video(origem, audio=True)
            base = {"largura": 360, "altura": 640, "rodape": "",
                    "fundo": "preencher",
                    "perfil": False, "headline": False,
                    "anti_duplicidade": False, "legenda_tamanho": 48}
            com = os.path.join(tmp, "com.mp4")
            resultado = processar_item(
                origem, com, normalizar_config(
                    {**base, "legenda_sincronizada": True}),
                segmentos=SEGMENTOS, pasta_tmp=tmp)
            self.assertTrue(resultado["legenda_sincronizada"])
            sem = os.path.join(tmp, "sem.mp4")
            resultado = processar_item(
                origem, sem, normalizar_config(
                    {**base, "legenda_sincronizada": False}),
                segmentos=SEGMENTOS, pasta_tmp=tmp)
            self.assertFalse(resultado["legenda_sincronizada"])

            def faixa(video):
                # faixa da legenda (pos_y 78% de 640 = ~499)
                proc = subprocess.run(
                    ["ffmpeg", "-v", "error", "-ss", "0.8", "-i", video,
                     "-frames:v", "1", "-vf", "crop=360:140:0:450",
                     "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                    capture_output=True, check=True)
                return proc.stdout
            faixa_com, faixa_sem = faixa(com), faixa(sem)
            self.assertNotEqual(faixa_com, faixa_sem)
            # texto branco da legenda aparece na faixa
            self.assertGreater(sum(1 for b in faixa_com if b > 200), 50)
            self.assertEqual(sum(1 for b in faixa_sem if b > 200), 0)


class TestLoteComTranscricao(unittest.TestCase):
    def _lote_com_item(self, tmp, transcricao_inicial, cfg_extra=None):
        origem = os.path.join(tmp, "meu.mp4")
        _video(origem, audio=True)
        banco = Banco(os.path.join(tmp, "t.db"))
        cfg = normalizar_config({"largura": 360, "altura": 640,
                                 "arroba": "@principal",
                                 **(cfg_extra or {})})
        lote = banco.criar_lote(cfg)
        pasta = os.path.join(tmp, "item-01")
        os.makedirs(pasta)
        caminho = os.path.join(pasta, "meu.mp4")
        os.replace(origem, caminho)
        item = banco.criar_lote_item(
            lote["id"], 1, "meu.mp4", caminho, headline="Meu vídeo",
            transcricao=transcricao_inicial)
        preparar_item(banco, item, cfg)
        return banco, lote

    def test_fala_real_substitui_caption_do_garimpo(self):
        with tempfile.TemporaryDirectory() as tmp:
            banco, lote = self._lote_com_item(tmp, CAPTION_SPAM)
            with mock.patch.object(lote_mod, "transcrever_video",
                                   return_value=_resultado_ok()):
                self.assertEqual(processar_lote(banco, lote["id"]), 1)
            item = banco.listar_lote_itens(lote["id"])[0]
            self.assertEqual(item["transcricao"], TEXTO_FALA)
            self.assertNotIn("#fyp", item["descricao_post"])
            self.assertIn("mesa amarela", item["descricao_post"])
            self.assertIn("Segue @principal", item["descricao_post"])
            segmentos = json.loads(item["transcricao_segmentos_json"])
            self.assertEqual(segmentos["status"], "ok")
            self.assertEqual(len(segmentos["segmentos"]), 2)
            variante = json.loads(item["variantes_json"])[0]
            self.assertTrue(variante["legenda_sincronizada"])
            self.assertIn("00:00:00,000", variante["transcricao_srt"])
            self.assertIn("legenda sincronizada queimada",
                          item["detalhe_status"])
            pasta_canal = os.path.dirname(variante["arquivo"])
            self.assertTrue(os.path.exists(
                os.path.join(pasta_canal, "transcricao.srt")))

    def test_sem_fala_descarta_spam_e_declara(self):
        with tempfile.TemporaryDirectory() as tmp:
            banco, lote = self._lote_com_item(tmp, CAPTION_SPAM)
            sem_fala = {"status": "sem_fala", "texto": "", "segmentos": [],
                        "idioma": "pt", "modelo": "base", "detalhe": "mock"}
            with mock.patch.object(lote_mod, "transcrever_video",
                                   return_value=sem_fala):
                self.assertEqual(processar_lote(banco, lote["id"]), 1)
            item = banco.listar_lote_itens(lote["id"])[0]
            self.assertEqual(item["transcricao"], "")
            self.assertIn("sem fala detectada", item["descricao_post"])
            self.assertNotIn("#fyp", item["descricao_post"])
            variante = json.loads(item["variantes_json"])[0]
            self.assertFalse(variante["legenda_sincronizada"])
            self.assertEqual(variante["transcricao_status"], "sem_fala")

    def test_texto_manual_limpo_e_mantido_sem_modelo(self):
        with tempfile.TemporaryDirectory() as tmp:
            banco, lote = self._lote_com_item(
                tmp, "Transcrição que eu forneci do meu vídeo.")
            indisponivel = {"status": "indisponivel", "texto": "",
                            "segmentos": [], "detalhe": "mock"}
            with mock.patch.object(lote_mod, "transcrever_video",
                                   return_value=indisponivel):
                self.assertEqual(processar_lote(banco, lote["id"]), 1)
            item = banco.listar_lote_itens(lote["id"])[0]
            self.assertEqual(item["transcricao"],
                             "Transcrição que eu forneci do meu vídeo.")
            self.assertIn("Transcrição que eu forneci",
                          item["descricao_post"])

    def test_texto_transcricao_txt_com_e_sem_fala(self):
        self.assertEqual(texto_transcricao(TEXTO_FALA, "ok"),
                         TEXTO_FALA + "\n")
        sem_fala = texto_transcricao("", "sem_fala")
        self.assertIn("sem fala detectada", sem_fala)
        self.assertTrue(sem_fala.endswith("\n"))

    def test_config_nova_padrao_e_validacao(self):
        cfg = normalizar_config({})
        self.assertTrue(cfg["legenda_sincronizada"])
        self.assertTrue(cfg["transcrever_audio"])
        self.assertEqual(cfg["modelo_transcricao"], "base")
        cfg = normalizar_config({"legenda_sincronizada": False,
                                 "modelo_transcricao": "gigante",
                                 "idioma_transcricao": "xx!"})
        self.assertFalse(cfg["legenda_sincronizada"])
        self.assertEqual(cfg["modelo_transcricao"], "base")
        self.assertEqual(cfg["idioma_transcricao"], "pt")
        cfg = normalizar_config({"modelo_transcricao": "small",
                                 "idioma_transcricao": "auto"})
        self.assertEqual(cfg["modelo_transcricao"], "small")
        self.assertEqual(cfg["idioma_transcricao"], "auto")

    def test_toggle_legenda_no_reprocessar(self):
        with tempfile.TemporaryDirectory() as tmp:
            banco = Banco(os.path.join(tmp, "t.db"))
            lote = banco.criar_lote(normalizar_config({"arroba": "@x"}))
            _config_transcricao_do_form(
                banco, lote, {"legenda_sincronizada": "0"})
            cfg = json.loads(banco.obter_lote(lote["id"])["config_json"])
            self.assertFalse(cfg["legenda_sincronizada"])
            self.assertEqual(cfg["arroba"], "@x")  # resto intacto
            _config_transcricao_do_form(banco, lote, {})  # sem campo, mantém
            cfg = json.loads(banco.obter_lote(lote["id"])["config_json"])
            self.assertFalse(cfg["legenda_sincronizada"])


if __name__ == "__main__":
    unittest.main()
