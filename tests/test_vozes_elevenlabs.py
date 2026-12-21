import json
import os
import tempfile
import unittest

from sistema import vozes
from sistema.fila_agente import FilaAgente


class TestVozes(unittest.TestCase):
    def setUp(self):
        os.environ.pop("ELEVENLABS_API_KEY", None)
        vozes._fonte_chave = ""
        vozes.configurar_pasta(tempfile.mkdtemp())

    def test_analise_papeis(self):
        a = vozes.analisar_roteiro(
            "O bairro acordou.\nMARIA: Cadê o Wi-Fi?\nJOAO: Sumiu!")
        papeis = {p["papel"]: p for p in a["papeis"]}
        self.assertEqual(set(papeis), {"Narrador", "Maria", "Joao"})
        self.assertGreater(papeis["Maria"]["caracteres"], 0)

    def test_elenco_mesma_voz_e_custo_somado(self):
        elenco = vozes.normalizar_elenco([
            {"papel": "Maria", "caracteres": 1000,
             "voz_provedor": "elevenlabs", "voz_id": "abc12345",
             "voz_nome": "Ana"},
            {"papel": "Joao", "caracteres": 1000,
             "voz_provedor": "elevenlabs", "voz_id": "abc12345",
             "voz_nome": "Ana"},
            {"papel": "Narrador", "caracteres": 500}])
        est = vozes.estimativa_elenco(elenco)
        self.assertEqual(est["caracteres"], 2500)
        self.assertAlmostEqual(est["custo_usd"], 0.16)

    def test_elevenlabs_sem_voz_recusa(self):
        with self.assertRaises(ValueError):
            vozes.normalizar_escolha({"voz_provedor": "elevenlabs"})

    def test_chave_write_only(self):
        self.assertFalse(vozes.status_chave()["configurado"])
        status = vozes.gravar_chave("sk_teste1234567890abcdWXYZ")
        self.assertTrue(status["configurado"])
        self.assertEqual(status["mascara"], "••••WXYZ")
        self.assertNotIn("sk_teste", json.dumps(status))
        modo = os.stat(vozes._caminho_segredo()).st_mode & 0o777
        self.assertEqual(modo, 0o600)
        self.assertFalse(vozes.remover_chave()["configurado"])

    def test_catalogo_sem_chave(self):
        lista = vozes.listar_vozes()
        self.assertFalse(lista["elevenlabs_configurado"])
        self.assertGreaterEqual(len(lista["vozes"]), 1)
        self.assertTrue(lista["vozes"][0]["preview_url"])

    def test_pedido_congela_elenco_e_herda_perfil(self):
        pasta = tempfile.mkdtemp()
        fila = FilaAgente(os.path.join(pasta, "db.sqlite"), pasta)
        perfil = fila.criar_perfil(
            "Conta voz", "palito-b6-meme",
            {"voz_provedor": "elevenlabs", "voz_id": "abc12345",
             "voz_nome": "Ana"})
        pedido = fila.criar(
            "E se caísse?", "MARIA: oi\nJOAO: olá", "palito-b6-meme",
            {}, perfil_id=perfil["id"])
        elenco = pedido["voz"]["elenco"]
        self.assertEqual([i["papel"] for i in elenco], ["Maria", "Joao"])
        self.assertTrue(all(i["voz_id"] == "abc12345" for i in elenco))
        self.assertIn("ElevenLabs", pedido["instrucao_voz"])

    def test_custo_real_soma_no_resultado(self):
        pasta = tempfile.mkdtemp()
        fila = FilaAgente(os.path.join(pasta, "db.sqlite"), pasta)
        pedido = fila.criar("Teste", "MARIA: oi", "palito-b6-meme", {})
        fila.registrar_uso_voz(pedido["id"], "Maria", {
            "provedor": "elevenlabs", "voz_id": "abc12345",
            "modelo": "eleven_multilingual_v2", "caracteres": 1000,
            "creditos": 1000, "custo_usd": 0.08,
            "fonte_custo": "teste"}, voz_nome="Ana")
        self.assertEqual(fila.uso_voz(pedido["id"])["custo_usd"], 0.08)


if __name__ == "__main__":
    unittest.main()
