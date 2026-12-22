"""Fila de pedidos do agente: claim um por vez, status, resultado, token."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("RENDER_MODO", "local-exemplo")

from sistema.fila_agente import (FilaAgente, token_ok, validar_folha,
                                 validar_video)

MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 64


class TestFilaAgente(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fila = FilaAgente(os.path.join(self.tmp.name, "sistema.db"),
                               self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_criar_exige_ideia_e_padrao_ativo(self):
        with self.assertRaises(ValueError):
            self.fila.criar("  ")
        p = self.fila.criar("E se a Lua caísse?", estilo="inventado")
        self.assertEqual(p["estilo"], "roblox-e-se")
        self.assertEqual(p["status"], "na_fila")
        self.assertIsNone(p["arquivo_url"])

    def test_claim_um_por_vez_na_ordem(self):
        a = self.fila.criar("primeiro pedido")
        b = self.fila.criar("segundo pedido")
        claim = self.fila.claim_proximo()
        self.assertEqual(claim["id"], a["id"])
        self.assertEqual(claim["status"], "gerando")
        self.assertIsNone(self.fila.claim_proximo())  # um ativo por vez
        self.fila.atualizar(a["id"], status="conferindo")
        self.assertIsNone(self.fila.claim_proximo())
        self.fila.salvar_resultado(a["id"], MP4, JPG, ".jpg",
                                   {"custo_ia": 0, "custo_gpu": 0.03,
                                    "custo_bolso": 0})
        claim2 = self.fila.claim_proximo()
        self.assertEqual(claim2["id"], b["id"])

    def test_resultado_e_arquivos(self):
        p = self.fila.criar("pedido com resultado")
        self.fila.claim_proximo()
        pronto = self.fila.salvar_resultado(
            p["id"], MP4, JPG, ".jpg",
            {"custo_ia": 0.0, "custo_gpu": 0.05, "custo_bolso": 0.0},
            mensagem="teste")
        self.assertEqual(pronto["status"], "pronto")
        self.assertEqual(pronto["custo_gpu"], 0.05)
        self.assertTrue(os.path.exists(
            self.fila.caminho_arquivo(p["id"], "video")))
        self.assertTrue(os.path.exists(
            self.fila.caminho_arquivo(p["id"], "folha")))

    def test_cancelar_so_na_fila_e_resumo(self):
        p = self.fila.criar("pedido para cancelar")
        self.assertEqual(self.fila.resumo(), {
            "na_fila": 1, "ativos": 0, "agentes_gerando": 0, "aguardando": 0,
            "precisa_atencao": 0,
            "recados_nao_lidos": {"muse-rafael": 0, "muse-matheus": 0,
                                  "rafael": 0, "matheus": 0},
            "recados_atrasados": []})
        self.assertEqual(self.fila.cancelar(p["id"])["status"], "cancelado")
        q = self.fila.criar("pedido ativo")
        self.fila.claim_proximo()
        with self.assertRaises(ValueError):
            self.fila.cancelar(q["id"])

    def test_roblox_extras_padrao_e_validacao(self):
        # Sem escolha, nada é injetado: a skill decide.
        p = self.fila.criar("E se a vida tivesse lag?",
                            "regra absurda, piora e virada",
                            estilo="roblox-e-se", extras={})
        self.assertEqual(p["estilo"], "roblox-e-se")
        for chave in ("duracao_alvo_s", "cor_primaria", "cor_secundaria",
                      "ritmo", "elenco", "voz_provedor", "voz_elenco"):
            self.assertNotIn(chave, p["extras"])
        with self.assertRaises(ValueError):
            self.fila.criar("E se?", estilo="roblox-e-se",
                            extras={"duracao_alvo_s": 90})
        # Campo antigo nosso é ignorado, não viaja no claim.
        antigo = self.fila.criar("E se?", estilo="roblox-e-se",
                                 extras={"cor_primaria": "roxo",
                                         "ritmo": "rapido",
                                         "observacoes": "x"})
        for chave in ("cor_primaria", "ritmo", "observacoes"):
            self.assertNotIn(chave, antigo["extras"])

    def test_roblox_aprovacao_previa_e_final(self):
        p = self.fila.criar("E se a vida tivesse lag?",
                            estilo="roblox-e-se", extras={})
        outro = self.fila.criar("pedido rick seguinte")
        claim = self.fila.claim_proximo()
        self.assertEqual(claim["id"], p["id"])
        self.fila.atualizar(p["id"], status="aguardando_roteiro",
                            mensagem="roteiro na caixa")
        # Aguardando aprovação não trava a fila.
        self.assertEqual(self.fila.resumo()["aguardando"], 1)
        self.assertEqual(self.fila.claim_proximo()["id"], outro["id"])
        self.fila.atualizar(outro["id"], status="erro", mensagem="x")
        previa = self.fila.salvar_resultado(
            p["id"], MP4, JPG, ".jpg",
            {"custo_ia": 0, "custo_gpu": 0, "custo_bolso": 0},
            etapa="previa", capa=JPG, capa_ext=".jpg")
        self.assertEqual(previa["status"], "aguardando_previa")
        self.assertTrue(previa["previa_url"].endswith("/previa"))
        self.assertTrue(previa["capa_url"].endswith("/capa"))
        self.assertTrue(os.path.exists(
            self.fila.caminho_arquivo(p["id"], "previa")))
        self.fila.atualizar(p["id"], status="renderizando_final")
        final = self.fila.salvar_resultado(
            p["id"], MP4, JPG, ".jpg",
            {"custo_ia": 0, "custo_gpu": 0, "custo_bolso": 0},
            titulo="E se a vida tivesse lag?",
            descricao="Animação de fã, sem ligação com a Roblox Corporation.")
        self.assertEqual(final["status"], "pronto")
        self.assertEqual(final["extras"]["titulo_entrega"],
                         "E se a vida tivesse lag?")
        self.assertIn("Roblox Corporation",
                      final["extras"]["descricao_entrega"])

    def test_perfis_modelo_fixo_por_conta(self):
        perfis = self.fila.listar_perfis()
        self.assertEqual(perfis[0]["id"], "roblox-conta-1")
        self.assertTrue(perfis[0]["padrao"])
        p = self.fila.criar("E se a vida tivesse lag?",
                            perfil_id="roblox-conta-1")
        self.assertEqual(p["estilo"], "roblox-e-se")
        self.assertEqual(p["perfil_nome"], "Roblox conta 1")
        self.assertEqual(p["perfil"]["modelo"], {})
        conta2 = self.fila.criar_perfil(
            "Roblox conta 2", "roblox-e-se",
            {"cor_primaria": "#ff0000", "elenco": "elenco da conta dois",
             "regras": "modelo próprio da conta dois"})
        q = self.fila.criar("E se o Wi-Fi caísse?",
                            perfil_id=conta2["id"])
        self.assertEqual(q["perfil_nome"], "Roblox conta 2")
        # Perfil é só roteamento: modelo não entra no pedido.
        self.assertNotIn("cor_primaria", q["extras"])
        self.assertNotIn("elenco", q["extras"])
        self.assertEqual(q["perfil"]["modelo"], {})
        with self.assertRaises(ValueError):
            self.fila.criar("E se?", perfil_id="nao-existe")

    def test_rick_pausado_recusa_novo_e_fila_nao_entrega(self):
        with self.assertRaisesRegex(ValueError, "pausado"):
            self.fila.criar("E se o Wi-Fi caísse?",
                            estilo="rick-bean-head")
        with self.assertRaisesRegex(ValueError, "pausado"):
            self.fila.criar_perfil("Rick conta 9", "rick-bean-head")
        # Pedido Rick antigo continua visível, mas não é entregue.
        import sqlite3
        with sqlite3.connect(os.path.join(self.tmp.name, "sistema.db")) as c:
            c.execute(
                "INSERT INTO pedidos_agente (id,criado_em,atualizado_em,"
                "estilo,ideia,status,mensagem,usuario_id) VALUES "
                "('rickantigo','2026-12-17','2026-12-17','rick-bean-head',"
                "'Wi-Fi antigo','na_fila','pausado','admin')")
            c.commit()
        self.assertEqual(self.fila.resumo()["na_fila"], 0)
        self.assertIsNone(self.fila.claim_proximo())
        self.assertEqual(self.fila.listar()[0]["id"], "rickantigo")
        ativo = self.fila.criar("E se a vida tivesse lag?",
                                estilo="roblox-e-se")
        self.assertEqual(self.fila.claim_proximo()["id"], ativo["id"])

    def test_validacao_de_arquivos_e_token(self):
        validar_video(MP4)
        with self.assertRaises(ValueError):
            validar_video(b"nao e mp4 de verdade....")
        self.assertEqual(validar_folha(JPG), ".jpg")
        with self.assertRaises(ValueError):
            validar_folha(b"texto disfarcado de imagem")
        os.environ["AGENTE_WORKER_TOKEN"] = "token-de-teste"
        try:
            self.assertTrue(token_ok("token-de-teste"))
            self.assertFalse(token_ok("errado"))
            self.assertFalse(token_ok(None))
        finally:
            del os.environ["AGENTE_WORKER_TOKEN"]
        self.assertFalse(token_ok("token-de-teste"))


if __name__ == "__main__":
    unittest.main()


class TestMultiUsuarioAgentePorPerfil(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fila = FilaAgente(os.path.join(self.tmp.name, "sistema.db"),
                               self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_usuario_login_e_senha_hasheada(self):
        u = self.fila.criar_usuario("Conta Um", "conta1", "senha-teste-1")
        self.assertEqual(u["login"], "conta1")
        self.assertFalse(u["admin"])
        self.assertNotIn("senha_hash", u)
        self.assertEqual(
            self.fila.conferir_usuario("conta1", "senha-teste-1")["nome"],
            "Conta Um")
        self.assertIsNone(self.fila.conferir_usuario("conta1", "errada"))
        with self.assertRaises(ValueError):
            self.fila.criar_usuario("Outra", "conta1", "senha-teste-2")
        with self.assertRaises(ValueError):
            self.fila.criar_usuario("Curta", "conta2", "123")

    def test_agente_dedicado_e_isolamento(self):
        self.fila.criar_usuario("Conta Um", "conta1", "senha-teste-1")
        self.fila.criar_usuario("Conta Dois", "conta2", "senha-teste-2")
        p1 = self.fila.criar_perfil(
            "Roblox conta 1 do usuário", "roblox-e-se",
            {"regras": "modelo da conta um"}, usuario_id="conta1")
        p2 = self.fila.criar_perfil(
            "Outro modelo conta 2", "sen-yapardin-25d",
            {"regras": "modelo da conta dois"}, usuario_id="conta2",
            agente_nome="Agente Sen conta 2")
        self.assertEqual(p1["agente_nome"],
                         "Agente Roblox conta 1 do usuário")
        self.assertIn("nunca misture", p1["agente_instrucoes"])
        self.assertEqual(p2["agente_nome"], "Agente Sen conta 2")
        # Cada usuário vê só os perfis dele; admin vê todos.
        self.assertEqual([p["id"] for p in
                          self.fila.listar_perfis("conta1")], [p1["id"]])
        self.assertEqual(len(self.fila.listar_perfis("admin", True)), 3)
        # Pedido vai para o agente do perfil e do dono.
        pedido = self.fila.criar("E se a vida tivesse lag?",
                                 perfil_id=p1["id"], usuario_id="conta1")
        self.assertEqual(pedido["usuario_id"], "conta1")
        self.assertEqual(pedido["agente_nome"], p1["agente_nome"])
        self.assertIn("Roblox conta 1 do usuário", pedido["agente_instrucoes"])
        claim = self.fila.claim_proximo()
        self.assertEqual(claim["agente_nome"], p1["agente_nome"])
        self.assertEqual(claim["perfil"]["agente_nome"], p1["agente_nome"])
        # Outro usuário não vê, não usa o perfil e não cancela o pedido.
        self.assertEqual(self.fila.listar(usuario_id="conta2"), [])
        self.assertEqual(len(self.fila.listar(usuario_id="admin",
                                              admin=True)), 1)
        with self.assertRaises(ValueError):
            self.fila.criar("E se?", perfil_id=p1["id"],
                            usuario_id="conta2")
        outro = self.fila.criar("E se o Wi-Fi caísse?",
                                perfil_id=p2["id"], usuario_id="conta2")
        self.assertIsNone(self.fila.cancelar(outro["id"], "conta1"))
        self.assertEqual(
            self.fila.cancelar(outro["id"], "conta2")["status"],
            "cancelado")

    def test_perfil_padrao_tem_agente_proprio(self):
        padrao = self.fila.listar_perfis()[0]
        self.assertEqual(padrao["id"], "roblox-conta-1")
        self.assertEqual(padrao["agente_nome"], "Agente Roblox conta 1")
        self.assertEqual(padrao["usuario_id"], "admin")


class TestAutorizacaoFrontEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fila = FilaAgente(os.path.join(self.tmp.name, "sistema.db"),
                               self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_pergunta_para_sem_travar_e_resposta_avisa(self):
        self.fila.criar_usuario("Conta Um", "conta1", "senha-teste-1")
        perfil = self.fila.criar_perfil("Roblox conta 1 do usuário",
                                        "roblox-e-se", {},
                                        usuario_id="conta1")
        p = self.fila.criar("E se a escola tivesse respawn?",
                            perfil_id=perfil["id"], usuario_id="conta1")
        outro = self.fila.criar("pedido seguinte")
        self.fila.claim_proximo()
        parado = self.fila.pedir_autorizacao(
            p["id"], "Quer que eu siga mesmo assim, ciente do aviso?")
        self.assertEqual(parado["status"], "aguardando_autorizacao")
        self.assertEqual(parado["status_rotulo"], "Aguardando autorização")
        self.assertIn("siga mesmo assim", parado["autorizacao_pergunta"])
        self.assertEqual(self.fila.resumo()["aguardando"], 1)
        # Sem resposta não trava a fila.
        self.assertEqual(self.fila.claim_proximo()["id"], outro["id"])
        self.fila.atualizar(outro["id"], status="erro", mensagem="x")
        # Outro usuário não responde; dono responde e gera recado.
        self.assertIsNone(self.fila.responder_autorizacao(
            p["id"], True, "conta2"))
        aprovado = self.fila.responder_autorizacao(p["id"], True, "conta1")
        self.assertEqual(aprovado["status"], "na_fila")
        self.assertEqual(aprovado["autorizacao_resposta"], "aprovado")
        self.assertEqual(aprovado["autorizacao_respondido_por"], "conta1")
        self.assertTrue(aprovado["autorizacao_respondido_em"])
        recados = self.fila.listar_recados("muse-matheus", nao_lidos=True)
        self.assertEqual(len(recados), 1)
        self.assertIn(p["id"], recados[0]["assunto"])
        self.assertIn("eu autorizo", recados[0]["texto"])
        with self.assertRaises(ValueError):
            self.fila.responder_autorizacao(p["id"], True, "conta1")

    def test_nao_aprovar_para_sem_gasto(self):
        p = self.fila.criar("E se todo mundo fosse NPC?")
        self.fila.pedir_autorizacao(p["id"], "Segue mesmo assim?")
        negado = self.fila.responder_autorizacao(p["id"], False, "admin",
                                                 admin=True)
        self.assertEqual(negado["status"], "cancelado")
        self.assertEqual(negado["autorizacao_resposta"], "nao_aprovado")
        with self.assertRaises(ValueError):
            self.fila.pedir_autorizacao(p["id"], "  ")


class TestResponderEtapa(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fila = FilaAgente(os.path.join(self.tmp.name, "sistema.db"),
                               self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_roteiro_texto_e_ajuste(self):
        p = self.fila.criar("E se a escola tivesse respawn?",
                            estilo="roblox-e-se", extras={})
        parado = self.fila.pedir_espera(
            p["id"], "aguardando_roteiro", "Roteiro completo aqui.")
        self.assertEqual(parado["espera_texto"], "Roteiro completo aqui.")
        with self.assertRaises(ValueError):
            self.fila.responder_etapa(p["id"], "pedir_ajuste", "",
                                      "admin", admin=True)
        ajustado = self.fila.responder_etapa(
            p["id"], "pedir_ajuste", "Trocar o final.", "admin", admin=True)
        self.assertEqual(ajustado["status"], "na_fila")
        self.assertEqual(ajustado["resposta_etapa"],
                         "roteiro:pedir_ajuste")
        recado = self.fila.listar_recados("muse-matheus", nao_lidos=True)[0]
        self.assertIn("Trocar o final", recado["texto"])


class TestAdministracaoUsuarios(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fila = FilaAgente(os.path.join(self.tmp.name, "sistema.db"),
                               self.tmp.name)
        self.fila.criar_usuario("Conta Um", "conta1", "senha-teste-1")
        self.fila.criar_usuario("Conta Dois", "conta2", "senha-teste-2")

    def tearDown(self):
        self.tmp.cleanup()

    def _pedido(self, dono):
        perfil = self.fila.criar_perfil(
            f"Roblox {dono}", "roblox-e-se", {}, usuario_id=dono)
        return self.fila.criar("E se teste?", perfil_id=perfil["id"],
                               usuario_id=dono)

    def test_listar_com_contagens_e_filtro_dono(self):
        self._pedido("conta1")
        usuarios = {u["login"]: u for u in self.fila.listar_usuarios()}
        self.assertEqual(usuarios["conta1"]["pedidos"], 1)
        self.assertEqual(usuarios["conta1"]["perfis"], 1)
        self.assertEqual(usuarios["conta2"]["pedidos"], 0)
        # Admin filtra por dono; comum só vê o dele mesmo pedindo outro.
        self.assertEqual(len(self.fila.listar(
            usuario_id="admin", admin=True, dono="conta1")), 1)
        self.assertEqual(self.fila.listar(
            usuario_id="admin", admin=True, dono="conta2"), [])
        self.assertEqual(self.fila.listar(
            usuario_id="conta2", dono="conta1"), [])

    def test_editar_ativar_desativar_e_senha_sem_log_de_segredo(self):
        editado = self.fila.editar_usuario(
            "conta1", nome="Conta Um Nova", admin=True, quem="admin")
        self.assertEqual(editado["nome"], "Conta Um Nova")
        self.assertTrue(editado["admin"])
        self.fila.redefinir_senha_usuario("conta1", "outra-senha-9",
                                          quem="admin")
        self.assertIsNone(self.fila.conferir_usuario("conta1",
                                                     "senha-teste-1"))
        self.assertIsNotNone(self.fila.conferir_usuario("conta1",
                                                        "outra-senha-9"))
        log = str(self.fila.listar_log_admin())
        self.assertNotIn("outra-senha-9", log)
        self.assertIn("redefinir_senha", log)

    def test_desativado_nao_entra_nem_vai_para_fila(self):
        pedido = self._pedido("conta1")
        self.fila.definir_ativo_usuario("conta1", False, quem="admin")
        self.assertIsNone(self.fila.conferir_usuario("conta1",
                                                     "senha-teste-1"))
        self.assertEqual(self.fila.resumo()["na_fila"], 0)
        self.assertIsNone(self.fila.claim_proximo())
        # Nada apagado: pedido continua visível para o admin.
        self.assertEqual(self.fila.obter(pedido["id"])["status"], "na_fila")
        with self.assertRaises(ValueError):
            self.fila.criar("E se novo?", usuario_id="conta1")
        self.fila.definir_ativo_usuario("conta1", True, quem="admin")
        self.assertEqual(self.fila.claim_proximo()["id"], pedido["id"])

    def test_protecoes_si_mesmo_principal_e_confirmacao(self):
        with self.assertRaises(ValueError):
            self.fila.definir_ativo_usuario("conta1", False, quem="conta1")
        with self.assertRaises(ValueError):
            self.fila.remover_usuario("conta1", quem="conta1",
                                      confirmacao="conta1")
        with self.assertRaises(ValueError):
            self.fila.remover_usuario("admin", quem="conta1",
                                      confirmacao="admin")
        with self.assertRaises(ValueError):
            self.fila.remover_usuario("conta1", quem="admin",
                                      confirmacao="errado")

    def test_remover_transferindo_e_apagando(self):
        pedido = self._pedido("conta1")
        resultado = self.fila.remover_usuario(
            "conta1", quem="admin", confirmacao="conta1",
            destino="transferir")
        self.assertEqual(resultado["pedidos"], 1)
        self.assertIsNone(self.fila.obter_usuario("conta1"))
        self.assertEqual(self.fila.obter(pedido["id"])["usuario_id"],
                         "admin")
        pedido2 = self._pedido("conta2")
        self.fila.remover_usuario("conta2", quem="admin",
                                  confirmacao="conta2", destino="apagar")
        self.assertIsNone(self.fila.obter(pedido2["id"]))
        self.assertEqual(self.fila.listar_perfis("conta2"), [])
        acoes = [l["acao"] for l in self.fila.listar_log_admin()]
        self.assertEqual(acoes.count("remover_usuario"), 2)


class TestPrioridadeFila(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fila = FilaAgente(os.path.join(self.tmp.name, "sistema.db"),
                               self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _pronto(self, pedido):
        self.fila.salvar_resultado(pedido["id"], MP4, JPG, ".jpg",
                                   {"custo_ia": 0, "custo_gpu": 0,
                                    "custo_bolso": 0})

    def test_ajuste_volta_na_frente_de_dez_novos(self):
        gerando = self.fila.criar("gerando agora")
        moeda = self.fila.criar("MOEDA ajuste")
        self.assertEqual(self.fila.claim_proximo()["id"], gerando["id"])
        self._pronto(gerando)
        self.assertEqual(self.fila.claim_proximo()["id"], moeda["id"])
        self.fila.pedir_espera(moeda["id"], "aguardando_previa", "previa")
        novos = [self.fila.criar(f"novo {i}") for i in range(10)]
        volta = self.fila.responder_etapa(
            moeda["id"], "pedir_ajuste", "variar insert", "admin", True)
        self.assertEqual(volta["posicao_fila"], 1)
        self.assertEqual(volta["prioridade_rotulo"],
                         "Ajuste com prioridade")
        listados = {p["id"]: p for p in self.fila.listar(admin=True)}
        self.assertEqual(listados[novos[0]["id"]]["posicao_fila"], 2)
        self.assertEqual(self.fila.claim_proximo()["id"], moeda["id"])

    def test_aprovacao_e_autorizacao_tambem_tem_prioridade(self):
        roteiro = self.fila.criar("roteiro aprovado")
        self.fila.claim_proximo()
        self.fila.pedir_espera(roteiro["id"], "aguardando_roteiro", "r")
        novo = self.fila.criar("pedido novo")
        volta = self.fila.responder_etapa(
            roteiro["id"], "aprovar", "", "admin", True)
        self.assertEqual(volta["posicao_fila"], 1)
        self.assertEqual(self.fila.claim_proximo()["id"], roteiro["id"])
        self.fila.pedir_autorizacao(roteiro["id"], "pode seguir?")
        volta = self.fila.responder_autorizacao(
            roteiro["id"], True, "admin", True)
        self.assertEqual(volta["posicao_fila"], 1)
        self.assertEqual(self.fila.claim_proximo()["id"], roteiro["id"])
        self._pronto(roteiro)
        self.assertEqual(self.fila.claim_proximo()["id"], novo["id"])

    def test_prioridade_nao_interrompe_quem_gera_e_admin_ajusta(self):
        ativo = self.fila.criar("ativo")
        a = self.fila.criar("fila a")
        b = self.fila.criar("fila b")
        self.assertEqual(self.fila.claim_proximo()["id"], ativo["id"])
        subido = self.fila.ajustar_prioridade(b["id"], "subir",
                                              quem="admin")
        self.assertEqual(subido["posicao_fila"], 1)
        # Quem gera não é interrompido nem trocado.
        self.assertIsNone(self.fila.claim_proximo())
        self.assertEqual(self.fila.obter(ativo["id"])["status"], "gerando")
        descido = self.fila.ajustar_prioridade(b["id"], "descer",
                                               quem="admin")
        self.assertEqual(descido["posicao_fila"], 2)
        with self.assertRaises(ValueError):
            self.fila.ajustar_prioridade(ativo["id"], "subir")
        self._pronto(ativo)
        self.assertEqual(self.fila.claim_proximo()["id"], a["id"])
