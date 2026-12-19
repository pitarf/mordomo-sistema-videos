"""Paralelo por agente: trava por perfil, agentes diferentes juntos."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("RENDER_MODO", "local-exemplo")
from sistema.fila_agente import FilaAgente

class TestParalelo(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.fila=FilaAgente(os.path.join(self.tmp.name,"sistema.db"),self.tmp.name)
        self.conta2=self.fila.criar_perfil("Roblox conta 2","roblox-e-se",{"regras":"conta dois"})
    def tearDown(self): self.tmp.cleanup()
    def test_agentes_diferentes_em_paralelo_mesmo_agente_trava(self):
        a=self.fila.criar("conta1 primeiro",perfil_id="roblox-conta-1")
        b=self.fila.criar("conta1 segundo",perfil_id="roblox-conta-1")
        c=self.fila.criar("conta2 primeiro",perfil_id=self.conta2["id"])
        self.assertEqual(self.fila.claim_proximo(perfil_id="roblox-conta-1")["id"],a["id"])
        # Mesmo agente ocupado: não pega o segundo dele.
        self.assertIsNone(self.fila.claim_proximo(perfil_id="roblox-conta-1"))
        # Outro agente gera em paralelo, sem esperar o primeiro.
        self.assertEqual(self.fila.claim_proximo(perfil_id=self.conta2["id"])["id"],c["id"])
        resumo=self.fila.resumo()
        self.assertEqual(resumo["ativos"],2)
        self.assertEqual(resumo["agentes_gerando"],2)
        mon=self.fila.monitoramento(admin=True)
        self.assertEqual(mon["gerando_agora"],2)
        self.assertEqual({x["perfil_nome"] for x in mon["agentes_gerando"]},{"Roblox conta 1","Roblox conta 2"})
        # Claim geral não fura trava de nenhum dos dois.
        self.assertIsNone(self.fila.claim_proximo())
        # Liberou conta1, o segundo dele anda.
        self.fila.atualizar(a["id"],status="aguardando_previa")
        self.assertEqual(self.fila.claim_proximo()["id"],b["id"])
    def test_claim_so_do_agente_e_prioridade_dentro_dele(self):
        normal=self.fila.criar("conta2 normal",perfil_id=self.conta2["id"])
        ajuste=self.fila.criar("conta2 ajuste",perfil_id=self.conta2["id"])
        self.fila.atualizar(ajuste["id"],prioridade=10,prioridade_motivo="ajuste")
        outro=self.fila.criar("conta1",perfil_id="roblox-conta-1")
        claim=self.fila.claim_proximo(agente_id=f"perfil:{self.conta2['id']}")
        self.assertEqual(claim["id"],ajuste["id"])
        publico=self.fila.publico(self.fila.obter(normal["id"]))
        self.assertEqual(publico["posicao_agente"],1)
        self.assertTrue(publico["agente_chave"].startswith("perfil:"))
    def test_monitoramento_usuario_so_ve_os_dele(self):
        self.fila.criar_usuario("Outra","outra","senha123")
        perfil=self.fila.criar_perfil("Roblox outra","roblox-e-se",{},usuario_id="outra")
        meu=self.fila.criar("meu",perfil_id="roblox-conta-1")
        dela=self.fila.criar("dela",perfil_id=perfil["id"],usuario_id="outra")
        self.fila.claim_proximo(perfil_id="roblox-conta-1")
        self.fila.claim_proximo(perfil_id=perfil["id"])
        mon=self.fila.monitoramento(admin=False,usuario_id="outra")
        self.assertEqual([x["pedido_id"] for x in mon["agentes_gerando"]],[dela["id"]])
        self.assertEqual(self.fila.monitoramento(admin=True)["gerando_agora"],2)
if __name__=="__main__": unittest.main()
