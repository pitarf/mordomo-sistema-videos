"""Áudio a -6 dB e QA final, sem gastar IA/GPU."""
import math
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import wave

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sistema.audio import gerar_trilha, rms_gated
from sistema.diretor import API_KIT, REGRAS_VISUAIS
from sistema.worker import _qa_ffmpeg


def _voz(caminho, dur=8.0, fr=22050):
    amostras = []
    for j in range(int(dur * fr)):
        t = j / fr
        fala = 0.5 * math.sin(2 * math.pi * 140 * t) if (t % 1.0) < 0.7 else 0.0
        amostras.append(int(fala * 32767))
    with wave.open(caminho, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(fr)
        w.writeframes(struct.pack(f"<{len(amostras)}h", *amostras))


class TestAudioQA(unittest.TestCase):
    def test_mix_a_menos_6db(self):
        with tempfile.TemporaryDirectory() as tmp:
            voz = os.path.join(tmp, "narracao.wav")
            _voz(voz)
            plano = {"duracao_s": 8.0, "beats": [
                {"indice": 0, "inicio_s": 0.2, "fim_s": 4.0,
                 "frase": "O oceano sumiu de repente.", "acao": "onda recua"},
                {"indice": 1, "inicio_s": 4.0, "fim_s": 7.8,
                 "frase": "E tudo despenca no chão.", "acao": "navio cai"}]}
            niveis = gerar_trilha(plano, tmp, voz)
            self.assertAlmostEqual(niveis["musica_vs_voz_db"], -6.0, delta=0.6)
            self.assertLessEqual(niveis["sfx_vs_voz_db"], -5.4)
            self.assertLessEqual(niveis["sfx_pico_vs_voz"], 0.71)
            self.assertTrue(os.path.getsize(
                os.path.join(tmp, "audio-final.wav")) > 10000)
            tipos = [e["tipo"] for e in niveis["eventos"]]
            self.assertIn("sting-virada", tipos)

    def test_qa_detecta_preto_e_congelado(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = os.path.join(tmp, "preto.mp4")
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                 "-i", "color=black:s=360x640:r=30:d=2",
                 "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
                 "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", video], check=True, timeout=120)
            qa = _qa_ffmpeg(video)
            self.assertGreaterEqual(qa["tela_preta_max_s"], 0.4)
            self.assertGreaterEqual(qa["congelado_max_s"], 0.5)
            self.assertIsNotNone(qa["loudness_lufs"])

    def test_prompt_tem_movimento_e_armadilhas(self):
        self.assertIn("MOVIMENTO VIVO", REGRAS_VISUAIS)
        self.assertIn("ARMADILHAS DO QUADRO VERTICAL", REGRAS_VISUAIS)
        self.assertIn("kit.antecipa", API_KIT)
        self.assertIn("kit.particulas", API_KIT)


if __name__ == "__main__":
    unittest.main()
