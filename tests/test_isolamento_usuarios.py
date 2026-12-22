"""Isolamento por usuário: comum só vê a própria criação.

Prova separada dos dois lados que o Rafael apontou:
1) vídeos animados (pedidos): lista, arquivo por link direto, ações;
2) Editor em lote: lista, detalhe, arquivo do item, ZIP, processar,
   presets. Admin vê todos; legado sem dono só admin.
HTTP real contra o Painel, sem rede externa e custo US$ 0.
"""
import http.client
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["PAINEL_USUARIO"] = "rafael"
os.environ["PAINEL_SENHA"] = "senha-de-teste"
os.environ.setdefault("RENDER_MODO", "local-exemplo")

from sistema.web import Painel  # noqa: E402


class TestIsolamentoUsuarios(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.painel = Painel(cls.tmp)
        cls.servidor = cls.painel.servir("127.0.0.1", 0)
        cls.porta = cls.servidor.server_address[1]
        cls.thread = threading.Thread(
            target=cls.servidor.serve_forever, daemon=True)
        cls.thread.start()
        fila = cls.painel.pedidos
        fila.criar_usuario("Ana", "ana", "senha-ana-123", admin=False)
        fila.criar_usuario("Beto", "beto", "senha-beto-123", admin=False)
        estilo = "animacao-pixel-art"
        cls.pedido_ana = fila.criar(
            "Ideia secreta da Ana", "", estilo, {}, "",
            usuario_id="ana", admin=False)
        cls.pedido_beto = fila.criar(
            "Ideia secreta do Beto", "", estilo, {}, "",
            usuario_id="beto", admin=False)
        cls.pedido_admin = fila.criar(
            "Ideia do admin", "", estilo, {}, "",
            usuario_id="admin", admin=True)
        # Arquivo final do pedido da Ana para o link direto.
        pasta_pedido = os.path.join(cls.tmp, "pedidos-agente", cls.pedido_ana["id"])
        os.makedirs(pasta_pedido)
        caminho = os.path.join(pasta_pedido, "video.mp4")
        with open(caminho, "wb") as f:
            f.write(b"video-da-ana")
        fila.atualizar(cls.pedido_ana["id"], arquivo=caminho,
                       status="pronto")
        # Lotes: Ana, Beto e legado sem dono, cada um com item pronto.
        banco = cls.painel.banco
        cls.lotes = {}
        for dono in ("ana", "beto", ""):
            lote = banco.criar_lote({}, usuario_id=dono)
            final = os.path.join(cls.tmp, f"final-{dono or 'legado'}.mp4")
            with open(final, "wb") as f:
                f.write(f"lote-{dono or 'legado'}".encode())
            item = banco.criar_lote_item(
                lote["id"], 1, f"segredo-{dono or 'legado'}.mp4", final)
            banco.atualizar_lote_item(
                item["id"], arquivo_final=final, status="pronto",
                descricao_post="legenda secreta")
            banco.atualizar_lote(lote["id"], status="pronto")
            cls.lotes[dono] = (lote["id"], item["id"])
        banco.salvar_preset_overlay("Preset Ana", {"nome_perfil": "Ana"},
                                    usuario_id="ana")
        banco.salvar_preset_overlay("Preset Beto", {"nome_perfil": "Beto"},
                                    usuario_id="beto")
        banco.salvar_preset_overlay("Preset legado", {"nome_perfil": "L"})

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()

    def _req(self, metodo, rota, cookie=None, form=None):
        corpo = urllib.parse.urlencode(form or {})
        cab = {"Content-Type": "application/x-www-form-urlencoded"}
        if cookie:
            cab["Cookie"] = cookie
        conn = http.client.HTTPConnection("127.0.0.1", self.porta,
                                          timeout=10)
        conn.request(metodo, rota, corpo if metodo == "POST" else None,
                     cab)
        resp = conn.getresponse()
        dados = resp.read()
        conn.close()
        return resp.status, resp.getheaders(), dados

    def _login(self, usuario, senha):
        status, cab, _ = self._req(
            "POST", "/api/login",
            form={"usuario": usuario, "senha": senha})
        self.assertEqual(status, 200)
        cookie = dict(cab)["Set-Cookie"].split(";")[0]
        return cookie

    def _json(self, rota, cookie):
        status, _cab, dados = self._req("GET", rota, cookie)
        return status, json.loads(dados or b"{}")

    def test_animados_comum_so_ve_os_dele(self):
        ana = self._login("ana", "senha-ana-123")
        status, dados = self._json("/api/pedidos", ana)
        self.assertEqual(status, 200)
        ids = [p["id"] for p in dados["pedidos"]]
        self.assertEqual(ids, [self.pedido_ana["id"]])
        texto = json.dumps(dados)
        self.assertNotIn("Ideia secreta do Beto", texto)
        self.assertNotIn("Ideia do admin", texto)
        self.assertEqual(dados["recados"], [])
        self.assertEqual(dados["usuarios"], [])
        # ?dono= de outro não vaza para comum.
        _s, dados2 = self._json("/api/pedidos?dono=beto", ana)
        self.assertEqual([p["id"] for p in dados2["pedidos"]],
                         [self.pedido_ana["id"]])
        # Arquivo por link direto: dono baixa, outro recebe 404 genérico.
        rota = f"/pedido-arquivo/{self.pedido_ana['id']}/video"
        status, _c, corpo = self._req("GET", rota, ana)
        self.assertEqual((status, corpo), (200, b"video-da-ana"))
        beto = self._login("beto", "senha-beto-123")
        status, _c, corpo = self._req("GET", rota, beto)
        self.assertEqual(status, 404)
        self.assertNotIn(b"video-da-ana", corpo)
        # Ação em pedido de outro: 404 sem vazar.
        status, _c, corpo = self._req(
            "POST", f"/api/pedidos/{self.pedido_ana['id']}/cancelar",
            beto, form={})
        self.assertEqual(status, 404)
        self.assertNotIn("Ana".encode(), corpo)
        # Admin vê todos.
        admin = self._login("rafael", "senha-de-teste")
        _s, dados3 = self._json("/api/pedidos", admin)
        self.assertEqual(
            {p["id"] for p in dados3["pedidos"]},
            {self.pedido_ana["id"], self.pedido_beto["id"],
             self.pedido_admin["id"]})

    def test_lotes_comum_so_ve_os_dele(self):
        ana = self._login("ana", "senha-ana-123")
        status, dados = self._json("/api/dashboard", ana)
        self.assertEqual(status, 200)
        self.assertEqual([l["id"] for l in dados["lotes"]],
                         [self.lotes["ana"][0]])
        self.assertEqual([p["nome"] for p in dados["presets"]],
                         ["Preset Ana"])
        lote_ana, item_ana = self.lotes["ana"]
        lote_beto, item_beto = self.lotes["beto"]
        lote_legado, item_legado = self.lotes[""]
        # Detalhe: dono ok, outro e legado 404 sem título/arquivo.
        status, detalhe = self._json(f"/api/lotes/{lote_ana}", ana)
        self.assertEqual(status, 200)
        self.assertEqual(detalhe["itens"][0]["nome_original"],
                         "segredo-ana.mp4")
        for lote_id in (lote_beto, lote_legado):
            status, _c, corpo = self._req(
                "GET", f"/api/lotes/{lote_id}", ana)
            self.assertEqual(status, 404)
            self.assertNotIn(b"segredo", corpo)
        # Arquivo do item e ZIP: dono ok, outro 404.
        status, _c, corpo = self._req(
            "GET", f"/lote-arquivo/{item_ana}/final", ana)
        self.assertEqual((status, corpo), (200, b"lote-ana"))
        for rota in (f"/lote-arquivo/{item_beto}/final",
                     f"/lote-arquivo/{item_legado}/final",
                     f"/lote-arquivo/{item_beto}/descricao",
                     f"/editor-lote/{lote_beto}/zip",
                     f"/editor-lote/{lote_legado}/zip"):
            status, _c, corpo = self._req("GET", rota, ana)
            self.assertEqual(status, 404, rota)
            self.assertNotIn(b"segredo", corpo)
            self.assertNotIn(b"lote-beto", corpo)
        status, _c, corpo = self._req(
            "GET", f"/editor-lote/{lote_ana}/zip", ana)
        self.assertEqual(status, 200)
        self.assertTrue(corpo.startswith(b"PK"))
        # Processar lote de outro: 404; preset de outro: 404.
        status, _c, _corpo = self._req(
            "POST", f"/api/lotes/{lote_beto}/processar", ana, form={})
        self.assertEqual(status, 404)
        presets_beto = self.painel.banco.listar_presets_overlay(
            usuario_id="beto", admin=False)
        status, _c, _corpo = self._req(
            "POST", f"/api/presets/{presets_beto[0]['id']}/apagar",
            ana, form={})
        self.assertEqual(status, 404)
        self.assertEqual(len(self.painel.banco.listar_presets_overlay(
            usuario_id="beto", admin=False)), 1)
        # Admin vê todos os lotes e presets, inclusive legado.
        admin = self._login("rafael", "senha-de-teste")
        _s, dados_admin = self._json("/api/dashboard", admin)
        self.assertEqual({l["id"] for l in dados_admin["lotes"]},
                         {v[0] for v in self.lotes.values()})
        self.assertEqual({p["nome"] for p in dados_admin["presets"]},
                         {"Preset Ana", "Preset Beto", "Preset legado"})
        status, _d = self._json(f"/api/lotes/{lote_beto}", admin)
        self.assertEqual(status, 200)


if __name__ == "__main__":
    unittest.main()
