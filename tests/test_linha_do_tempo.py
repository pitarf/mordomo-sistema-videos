"""Linha do tempo visível do pedido: evento com hora no front.

Pedido do Rafael em 2026-12-21: QA reprovou e está refazendo tem que
aparecer no painel com horário, não parecer pedido parado.
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("RENDER_MODO", "local-exemplo")

from sistema.fila_agente import FilaAgente, TIPOS_EVENTO

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ler(*partes):
    with open(os.path.join(RAIZ, *partes), encoding="utf-8") as f:
        return f.read()


class TestLinhaDoTempo(unittest.TestCase):
    def _fila(self, dados):
        return FilaAgente(os.path.join(dados, "sistema.db"), dados)

    def test_criar_claim_e_status_viram_evento(self):
        with tempfile.TemporaryDirectory() as dados:
            fila = self._fila(dados)
            pedido = fila.criar("Ideia de teste da linha do tempo",
                                estilo="roblox-e-se")
            tipos = [e["tipo"] for e in pedido["linha_do_tempo"]]
            self.assertEqual(tipos, ["pedido_criado"])
            self.assertEqual(pedido["ultimo_evento"]["tipo"],
                             "pedido_criado")
            assumido = fila.claim_proximo()
            self.assertEqual(assumido["id"], pedido["id"])
            tipos = [e["tipo"] for e in assumido["linha_do_tempo"]]
            self.assertIn("agente_assumiu", tipos)
            # Status repetido com a mesma mensagem não duplica evento.
            fila.atualizar(pedido["id"], status="gerando",
                           mensagem="O agente deste perfil pegou o "
                                    "pedido e está gerando.")
            fila.atualizar(pedido["id"], status="conferindo",
                           mensagem="Conferindo frame a frame.")
            publico = fila.publico(fila.obter(pedido["id"]))
            tipos = [e["tipo"] for e in publico["linha_do_tempo"]]
            self.assertEqual(tipos.count("aguardando_qa"), 1)
            self.assertEqual(publico["ultimo_evento"]["tipo"],
                             "aguardando_qa")
            self.assertTrue(publico["ultimo_sinal_em"])

    def test_qa_reprovou_e_refazendo_aparecem_com_hora(self):
        with tempfile.TemporaryDirectory() as dados:
            fila = self._fila(dados)
            pedido = fila.criar("Outra ideia de teste",
                                estilo="roblox-e-se")
            fila.claim_proximo()
            evento = fila.registrar_evento(
                pedido["id"], "qa_reprovou",
                "QA reprovou: objeto citado fora de cena aos 12s.",
                quem="muse-matheus")
            self.assertEqual(evento["rotulo"], "QA reprovou")
            fila.registrar_evento(
                pedido["id"], "refazendo_beat",
                "Refazendo só o beat dos 12s e voltando ao QA.",
                quem="muse-matheus")
            publico = fila.publico(fila.obter(pedido["id"]))
            tipos = [e["tipo"] for e in publico["linha_do_tempo"]]
            self.assertIn("qa_reprovou", tipos)
            self.assertEqual(publico["ultimo_evento"]["tipo"],
                             "refazendo_beat")
            # Último sinal renova e o card mostra o que acontece agora.
            self.assertIn("Refazendo só o beat",
                          publico["mensagem"])
            for e in publico["linha_do_tempo"]:
                self.assertTrue(e["criado_em"], e)
                self.assertTrue(e["rotulo"], e)

    def test_tipo_invalido_e_pedido_inexistente(self):
        with tempfile.TemporaryDirectory() as dados:
            fila = self._fila(dados)
            pedido = fila.criar("Ideia válida de teste",
                                estilo="roblox-e-se")
            with self.assertRaises(ValueError):
                fila.registrar_evento(pedido["id"], "inventado", "x")
            self.assertIsNone(fila.registrar_evento(
                "naoexiste123", "qa_reprovou", "x"))
            for tipo in ("qa_reprovou", "refazendo_beat",
                         "render_previa", "qa_aprovou",
                         "final_renderizando", "bloqueio"):
                self.assertIn(tipo, TIPOS_EVENTO)

    def test_pedido_antigo_sem_evento_mostra_marcos_reais(self):
        with tempfile.TemporaryDirectory() as dados:
            fila = self._fila(dados)
            pedido = fila.criar("Pedido antigo de teste",
                                estilo="roblox-e-se")
            # Simula pedido de antes da tabela: apaga os eventos e
            # deixa só criado_em/atualizado_em/mensagem reais.
            with fila._conn() as c:
                c.execute("DELETE FROM eventos_pedido")
                c.execute(
                    "UPDATE pedidos_agente SET mensagem=?, "
                    "criado_em=?, atualizado_em=? WHERE id=?",
                    ("Gerando a prévia.", "2026-12-21T17:44:00+00:00",
                     "2026-12-21T18:20:00+00:00", pedido["id"]))
                c.commit()
            publico = fila.publico(fila.obter(pedido["id"]))
            tipos = [e["tipo"] for e in publico["linha_do_tempo"]]
            self.assertIn("pedido_criado", tipos)
            self.assertIn("atualizacao", tipos)
            self.assertNotIn("qa_reprovou", tipos)

    def test_front_worker_e_kit(self):
        pedidos = ler("premium", "web", "src", "pages", "Pedidos.tsx")
        self.assertIn("linha_do_tempo", pedidos)
        self.assertIn("Atualizações", pedidos)
        self.assertIn("Último sinal", pedidos)
        self.assertIn("America/Sao_Paulo", pedidos)
        web = ler("sistema", "web.py")
        self.assertIn("linha-do-tempo", web)
        self.assertIn("evento", web)
        worker = ler("agente-worker", "worker.py")
        self.assertIn('"evento"', worker)
        self.assertIn("qa_reprovou", worker)
        self.assertIn("2026-12-22.2", worker)
        self.assertIn("2026-12-22.2",
                      ler("sistema", "kit_backend.py"))

    def test_descricao_sem_hora_a_mao_e_corte_limpo(self):
        with tempfile.TemporaryDirectory() as dados:
            fila = self._fila(dados)
            pedido = fila.criar("Ideia do corte limpo",
                                estilo="roblox-e-se")
            fila.claim_proximo()
            longa = "15:54 BRT · " + " ".join(
                ["renderizando"] * 60)
            evento = fila.registrar_evento(
                pedido["id"], "render_previa", longa,
                quem="muse-matheus")
            # Hora escrita à mão sai; carimbo é o registro.
            self.assertFalse(
                evento["descricao"].startswith("15:54"))
            # Corte em fronteira de palavra com reticências.
            self.assertTrue(evento["descricao"].endswith("…"))
            self.assertNotIn("renderizand…", evento["descricao"])
            self.assertLessEqual(len(evento["descricao"]), 500)
            publico = fila.publico(fila.obter(pedido["id"]))
            ultimo = publico["ultimo_evento"]
            self.assertFalse(ultimo["descricao"].startswith("15:54"))
            self.assertFalse(publico["mensagem"].startswith("15:54"))

    def test_mesma_descricao_em_sequencia_nao_duplica(self):
        # Caso A4: o mesmo texto longo como Atualização e logo
        # depois Renderizando aparecia duas vezes nas Atualizações.
        with tempfile.TemporaryDirectory() as dados:
            fila = self._fila(dados)
            pedido = fila.criar("Ideia do A4 duplicado",
                                estilo="palito-a4-acolhedor")
            fila.claim_proximo()
            texto = ("Renderizando a prévia do palito com a luminária "
                     "e o gato trazendo o parafuso que faltava, "
                     "conferindo cada beat contra a narração.")
            fila.registrar_evento(pedido["id"], "atualizacao", texto)
            fila.registrar_evento(pedido["id"], "renderizando", texto)
            fila.registrar_evento(
                pedido["id"], "atualizacao",
                "Outra coisa de verdade aconteceu depois.")
            # Repetida fora de sequência é histórico real: fica.
            fila.registrar_evento(pedido["id"], "renderizando", texto)
            publico = fila.publico(fila.obter(pedido["id"]))
            descricoes = [e["descricao"]
                          for e in publico["linha_do_tempo"]]
            self.assertEqual(descricoes.count(texto), 2)
            tipos_texto = [e["tipo"] for e in publico["linha_do_tempo"]
                           if e["descricao"] == texto]
            # O par em sequência virou um só, no tipo específico.
            self.assertEqual(tipos_texto,
                             ["renderizando", "renderizando"])
            self.assertIn("Outra coisa de verdade aconteceu depois.",
                          descricoes)

    def test_front_resumo_banner_e_brt(self):
        pedidos = ler("premium", "web", "src", "pages", "Pedidos.tsx")
        self.assertIn("quandoBRT", pedidos)
        self.assertIn("resumoEvento", pedidos)
        self.assertIn("mensagemBanner", pedidos)
        self.assertIn("video-ultimo-descricao", pedidos)
        web = ler("sistema", "web.py")
        self.assertIn("%H:%M BRT", web)
        self.assertIn("mensagem_banner", web)
        # Card corta em palavra inteira no JS, sem line-clamp
        # fatiando a palavra na tela ("skil...", "dizi...").
        self.assertIn("tituloCard", pedidos)
        self.assertIn("resumoEvento(tituloCurto(ideia),52)", pedidos)
        self.assertIn("limite=66", pedidos)
        css = ler("premium", "web", "src", "styles.css")
        for classe in (".video-titulo{", ".video-ultimo-descricao{",
                       ".video-estado>span:first-of-type{"):
            trecho = css.split(classe, 1)[1].split("}", 1)[0]
            self.assertNotIn("line-clamp", trecho, classe)


if __name__ == "__main__":
    unittest.main()
