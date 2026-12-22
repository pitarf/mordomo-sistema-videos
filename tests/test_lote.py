"""Testes do editor em lote (parte 2). Vídeos sintéticos, sem gasto/rede."""
import http.client
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
import io

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("PAINEL_USUARIO", "rafael")
os.environ.setdefault("PAINEL_SENHA", "senha-de-teste")
os.environ.setdefault("RENDER_MODO", "local-exemplo")

from sistema.db import Banco
from sistema.lote import (caixa_video, canais_para_texto, config_canal,
                          descricao_item, detectar_bordas,
                          interpretar_canais, interpretar_crop_manual,
                          normalizar_config, posicao_marca, preparar_item,
                          processar_item,
                          processar_lote, sondar)
from sistema.web import Painel, analisar_multipart


def _video(destino, filtro, audio=False, titulo=None):
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
           "-i", "testsrc2=s=480x480:r=15:d=2"]
    if audio:
        cmd += ["-f", "lavfi", "-i", "sine=f=440:d=2"]
    cmd += ["-vf", filtro, "-c:v", "libx264"]
    if audio:
        cmd += ["-c:a", "aac", "-shortest"]
    if titulo:
        cmd += ["-metadata", f"title={titulo}"]
    cmd.append(destino)
    subprocess.run(cmd, check=True)


def _foto(destino):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                    "-i", "color=c=orange:s=200x200", "-frames:v", "1",
                    destino], check=True)


class TestBordasEProcessamento(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.preto = os.path.join(cls.tmp, "preto.mp4")
        _video(cls.preto, "pad=480:720:0:120:black", audio=True, titulo="segredo")
        cls.branco = os.path.join(cls.tmp, "branco.mp4")
        _video(cls.branco, "pad=640:480:80:0:white")
        cls.sem_borda = os.path.join(cls.tmp, "sem.mp4")
        _video(cls.sem_borda, "null")
        cls.foto = os.path.join(cls.tmp, "perfil.jpg")
        _foto(cls.foto)

    def test_detecta_borda_preta_e_branca(self):
        corte = detectar_bordas(self.preto)
        self.assertTrue(corte["cortou"])
        self.assertAlmostEqual(corte["y"], 120, delta=4)
        self.assertAlmostEqual(corte["h"], 480, delta=4)
        corte = detectar_bordas(self.branco)
        self.assertTrue(corte["cortou"])
        self.assertAlmostEqual(corte["x"], 80, delta=4)
        self.assertAlmostEqual(corte["w"], 480, delta=4)
        self.assertFalse(detectar_bordas(self.sem_borda)["cortou"])

    def test_crop_manual(self):
        info = sondar(self.preto)
        self.assertEqual(interpretar_crop_manual("0,120,480,480", info)["y"], 120)
        self.assertIsNone(interpretar_crop_manual("lixo", info))
        self.assertIsNone(interpretar_crop_manual("0,0,10,10", info))
        # tela premium manda porcentagem: mesmo retângulo do preview
        pct = interpretar_crop_manual("pct:10,20,80,60", info)
        self.assertEqual((pct["x"], pct["y"]), (48, 144))
        self.assertEqual((pct["w"], pct["h"]), (384, 432))

    def test_processa_com_tudo(self):
        cfg = normalizar_config({
            "largura": 540, "altura": 960, "arroba": "@perfil.teste",
            "nome_perfil": "Perfil Teste", "selo": True, "marca_dagua": True,
            "velocidade": 1.02, "espelhar": True, "limpar_metadados": True})
        destino = os.path.join(self.tmp, "final.mp4")
        r = processar_item(self.preto, destino, cfg,
                           headline="A pessoa que pensou nisso é muito criativa",
                           foto_perfil=self.foto, pasta_tmp=self.tmp)
        self.assertTrue(r["crop"]["cortou"])
        info = sondar(destino)
        self.assertEqual((info["largura"], info["altura"]), (540, 960))
        self.assertTrue(info["audio"])
        self.assertLess(info["duracao_s"], 2.0)  # 1.02x encurta
        tags = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format_tags=title",
             "-of", "csv=p=0", destino],
            capture_output=True, text=True).stdout
        self.assertNotIn("segredo", tags)  # metadados limpos

    def test_fundos(self):
        for fundo in ("desfocado", "preencher"):
            cfg = normalizar_config({"largura": 360, "altura": 640,
                                     "fundo": fundo, "rodape": ""})
            destino = os.path.join(self.tmp, f"final-{fundo}.mp4")
            processar_item(self.branco, destino, cfg, headline="Oi",
                           pasta_tmp=self.tmp)
            info = sondar(destino)
            self.assertEqual((info["largura"], info["altura"]), (360, 640))

    def test_descricao_e_config(self):
        cfg = normalizar_config({"arroba": "Perfil.Teste", "velocidade": 9})
        self.assertEqual(cfg["arroba"], "@perfil.teste")
        self.assertEqual(cfg["velocidade"], 2.0)  # limitado
        texto = descricao_item("Pegadinha da mesa amarela", cfg, "video1.mp4")
        self.assertIn("Pegadinha da mesa amarela", texto)
        self.assertIn("@perfil.teste", texto)

    def test_canvas_novo_em_volta_do_video(self):
        # layout dos prints: perfil no topo, headline, vídeo sem bordas
        # no meio, rodapé sobre o vídeo, canvas claro em volta
        cfg = normalizar_config({
            "largura": 540, "altura": 960, "nome_perfil": "Acabei de achar",
            "arroba": "@acabeideachar", "selo": True})
        caixa = caixa_video(cfg, 480, 480)
        self.assertEqual(caixa["y"], int(960 * 0.225))  # topo reservado
        self.assertEqual(caixa["w"], 540)               # vídeo na largura
        destino = os.path.join(self.tmp, "canvas.mp4")
        resultado = processar_item(
            self.preto, destino, cfg,
            headline="Não sei como vivia sem isso",
            foto_perfil=self.foto, pasta_tmp=self.tmp)
        self.assertTrue(resultado["crop"]["cortou"])  # borda preta fora
        # pixel do canto superior e inferior: canvas branco, não preto
        for y in (4, 950):
            proc = subprocess.run(
                ["ffmpeg", "-v", "error", "-ss", "0.5", "-i", destino,
                 "-frames:v", "1", "-vf", f"crop=8:8:530:{y}",
                 "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                capture_output=True, check=True)
            self.assertGreater(proc.stdout[0], 235, f"canvas claro em y={y}")

    def test_config_das_abas_e_presets(self):
        cfg = normalizar_config({"zoom": 999, "pos_x": -5,
                                 "titulo_pos_y": 13, "fonte": "x",
                                 "anti_duplicidade": False,
                                 "velocidade": 1.02, "espelhar": True})
        self.assertEqual(cfg["zoom"], 300)
        self.assertEqual(cfg["pos_x"], 0)
        self.assertEqual(cfg["fonte"], "padrao")
        self.assertEqual(cfg["velocidade"], 1.0)  # anti desligado zera
        self.assertFalse(cfg["espelhar"])
        self.assertTrue(cfg["limpar_metadados"])  # metadado é independente
        with tempfile.TemporaryDirectory() as tmp:
            banco = Banco(os.path.join(tmp, "t.db"))
            for i in range(7):
                banco.salvar_preset_overlay(f"Overlay {i}", {"nome_perfil": "A"})
            with self.assertRaises(ValueError):
                banco.salvar_preset_overlay("Oitavo", {})
            banco.salvar_preset_overlay("Overlay 0", {"nome_perfil": "B"})
            self.assertEqual(len(banco.listar_presets_overlay()), 7)


class TestLoteCompleto(unittest.TestCase):
    def test_fluxo_banco_e_zip_via_painel(self):
        with tempfile.TemporaryDirectory() as tmp:
            painel = Painel(os.path.join(tmp, "dados"))
            servidor = painel.servir("127.0.0.1", 0)
            porta = servidor.server_address[1]
            threading.Thread(target=servidor.serve_forever, daemon=True).start()
            try:
                def req(metodo, rota, corpo=None, cab=None):
                    conn = http.client.HTTPConnection("127.0.0.1", porta, timeout=120)
                    conn.request(metodo, rota, corpo, cab or {})
                    resp = conn.getresponse()
                    dados = resp.read()
                    conn.close()
                    return resp.status, dict(resp.getheaders()), dados

                _, cab, _ = req("POST", "/login", "usuario=rafael&senha=senha-de-teste",
                                {"Content-Type": "application/x-www-form-urlencoded"})
                cookie = cab["Set-Cookie"].split(";")[0]

                # dois vídeos sintéticos com bordas
                arquivos = []
                for nome, filtro in (("um.mp4", "pad=480:720:0:120:black"),
                                     ("dois.mp4", "pad=640:480:80:0:white")):
                    caminho = os.path.join(tmp, nome)
                    _video(caminho, filtro)
                    with open(caminho, "rb") as f:
                        arquivos.append((nome, f.read()))
                foto = os.path.join(tmp, "perfil.jpg")
                _foto(foto)
                with open(foto, "rb") as f:
                    foto_bytes = f.read()

                limite = "----testeLote"
                partes = []
                def campo(nome, valor):
                    partes.append(f"--{limite}\r\nContent-Disposition: form-data; "
                                  f'name="{nome}"\r\n\r\n{valor}\r\n'.encode())
                def arquivo(nome, filename, dados, tipo):
                    partes.append(f"--{limite}\r\nContent-Disposition: form-data; "
                                  f'name="{nome}"; filename="{filename}"\r\n'
                                  f"Content-Type: {tipo}\r\n\r\n".encode()
                                  + dados + b"\r\n")
                for nome, dados in arquivos:
                    arquivo("videos", nome, dados, "video/mp4")
                arquivo("foto_perfil", "perfil.jpg", foto_bytes, "image/jpeg")
                campo("headlines", "Primeira headline\nSegunda headline")
                campo("nome_perfil", "Perfil Teste")
                campo("arroba", "@perfil.teste")
                campo("selo", "1")
                campo("velocidade", "1.02")
                campo("anti", "limpar")
                corpo = b"".join(partes) + f"--{limite}--\r\n".encode()

                status, cab, _ = req(
                    "POST", "/editor-lote/novo", corpo,
                    {"Cookie": cookie,
                     "Content-Type": f"multipart/form-data; boundary={limite}"})
                self.assertEqual(status, 303)
                lote_url = cab["Location"]
                lote_id = lote_url.rsplit("/", 1)[1]

                # Layout antigo saiu (a1b7e40): a URL velha do lote
                # redireciona pra tela premium e o detalhe vem da API.
                status, cab, _ = req("GET", lote_url, None, {"Cookie": cookie})
                self.assertEqual(status, 303)
                self.assertEqual(cab["Location"], "/#/lote")
                status, _, dados = req("GET", f"/api/lotes/{lote_id}", None,
                                       {"Cookie": cookie})
                self.assertEqual(status, 200)
                detalhe = json.loads(dados)
                self.assertEqual(detalhe["itens"][0]["headline"],
                                 "Primeira headline")
                self.assertTrue(all(i["antes_url"]
                                    for i in detalhe["itens"]))

                itens = painel.banco.listar_lote_itens(lote_id)
                self.assertEqual(len(itens), 2)
                self.assertTrue(all(i["antes"] and os.path.exists(i["antes"])
                                    for i in itens))

                # processa (síncrono no teste, via função do lote)
                prontos = processar_lote(painel.banco, lote_id)
                self.assertEqual(prontos, 2)
                itens = painel.banco.listar_lote_itens(lote_id)
                for item in itens:
                    self.assertEqual(item["status"], "pronto")
                    self.assertTrue(os.path.exists(item["arquivo_final"]))
                    self.assertTrue(os.path.exists(item["depois"]))
                    self.assertIn("@perfil.teste", item["descricao_post"])

                status, _, dados = req("GET", f"/api/lotes/{lote_id}", None,
                                       {"Cookie": cookie})
                self.assertEqual(status, 200)
                detalhe = json.loads(dados)
                self.assertTrue(all(i["depois_url"] and i["final_url"]
                                    for i in detalhe["itens"]))
                status, _, dados_zip = req(
                    "GET", f"/editor-lote/{lote_id}/zip", None,
                    {"Cookie": cookie})
                self.assertEqual(status, 200)
                nomes = zipfile.ZipFile(io.BytesIO(dados_zip)).namelist()
                self.assertEqual(len([n for n in nomes if n.endswith(".mp4")]), 2)
                self.assertEqual(len([n for n in nomes if n.endswith("-legenda.txt")]), 2)
                self.assertEqual(len([n for n in nomes if n.endswith("-transcricao.txt")]), 2)
            finally:
                painel.fila.parar()
                servidor.shutdown()

    def test_selecao_grade_e_exportacao_zip_oficial(self):
        with tempfile.TemporaryDirectory() as tmp:
            painel = Painel(os.path.join(tmp, "dados"))
            servidor = painel.servir("127.0.0.1", 0)
            porta = servidor.server_address[1]
            threading.Thread(target=servidor.serve_forever, daemon=True).start()
            try:
                def req(metodo, rota, corpo=None, cab=None):
                    conn = http.client.HTTPConnection("127.0.0.1", porta, timeout=120)
                    conn.request(metodo, rota, corpo, cab or {})
                    resp = conn.getresponse(); dados = resp.read(); conn.close()
                    return resp.status, dict(resp.getheaders()), dados
                _, cab, _ = req("POST", "/login",
                                "usuario=rafael&senha=senha-de-teste",
                                {"Content-Type": "application/x-www-form-urlencoded"})
                cookie = cab["Set-Cookie"].split(";")[0]
                # Layout antigo saiu (a1b7e40): /editor-lote redireciona
                # pra tela premium; os campos vivem no App.tsx dela.
                status, cab, _ = req("GET", "/editor-lote", None,
                                     {"Cookie": cookie})
                self.assertEqual(status, 303)
                self.assertEqual(cab["Location"], "/#/lote")
                raiz = os.path.dirname(os.path.dirname(
                    os.path.abspath(__file__)))
                with open(os.path.join(raiz, "premium", "web", "src",
                                       "App.tsx"), encoding="utf-8") as f:
                    texto = f.read()
                for trecho in ("Selecionar todos", "Subir do PC",
                               "canais_destino", "exportacao_zip",
                               "transcricoes", 'name="logo"',
                               "Posição rápida do @", "Topo esquerda",
                               "Meio centro", "Rodapé direita",
                               'name="marca_pos_x"', 'name="marca_cor"'):
                    self.assertIn(trecho, texto)
                arquivos = []
                for nome in ("a.mp4", "b.mp4", "c.mp4"):
                    caminho = os.path.join(tmp, nome)
                    _video(caminho, "null")
                    arquivos.append((nome, open(caminho, "rb").read()))
                # exportação oficial dele: vídeo + transcrição de mesmo nome
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, "w") as z:
                    z.writestr("exportado.mp4", arquivos[0][1])
                    z.writestr("exportado.srt",
                               "1\n00:00:00,000 --> 00:00:02,000\n"
                               "Fala do meu vídeo exportado.\n")
                limite = "----testeSel"
                partes = []
                def campo(nome, valor):
                    partes.append(f"--{limite}\r\nContent-Disposition: "
                                  f'form-data; name="{nome}"\r\n\r\n'
                                  f"{valor}\r\n".encode())
                def arquivo(nome, filename, dados, tipo):
                    partes.append(f"--{limite}\r\nContent-Disposition: "
                                  f'form-data; name="{nome}"; '
                                  f'filename="{filename}"\r\n'
                                  f"Content-Type: {tipo}\r\n\r\n".encode()
                                  + dados + b"\r\n")
                for nome, dados in arquivos:
                    arquivo("videos", nome, dados, "video/mp4")
                arquivo("exportacao_zip", "exportacao.zip",
                        buf.getvalue(), "application/zip")
                campo("selecionados_indices", "0,2")  # b.mp4 fora do lote
                campo("headlines", "Um\nTrês\nExportado")
                campo("transcricoes", "Fala um.\n---\nFala três.")
                campo("canais_destino",
                      "Principal | @principal | #ffffff | link na bio! | A\n"
                      "Segundo | @segundo | #111827 | segue lá | B")
                campo("marca_dagua", "1"); campo("marca_pos_x", "55")
                campo("marca_pos_y", "40"); campo("arroba", "@principal")
                corpo = b"".join(partes) + f"--{limite}--\r\n".encode()
                status, cab, _ = req(
                    "POST", "/editor-lote/novo", corpo,
                    {"Cookie": cookie, "Content-Type":
                     f"multipart/form-data; boundary={limite}"})
                self.assertEqual(status, 303)
                lote_id = cab["Location"].rsplit("/", 1)[1]
                itens = painel.banco.listar_lote_itens(lote_id)
                self.assertEqual([i["nome_original"] for i in itens],
                                 ["a.mp4", "c.mp4", "exportado.mp4"])
                self.assertEqual(itens[0]["transcricao"], "Fala um.")
                self.assertIn("Fala do meu vídeo exportado",
                              itens[2]["transcricao"])
                cfg = json.loads(painel.banco.obter_lote(lote_id)["config_json"])
                self.assertEqual(len(cfg["canais"]), 2)
                self.assertEqual(cfg["marca_pos_x"], 55)
            finally:
                painel.fila.parar(); servidor.shutdown()

    def test_multipart(self):
        corpo = (b"--abc\r\nContent-Disposition: form-data; name=\"x\"\r\n\r\n"
                 b"valor\r\n--abc\r\nContent-Disposition: form-data; "
                 b'name="videos"; filename="a.mp4"\r\n\r\n\x00\x01\r\n--abc--\r\n')
        campos, arquivos = analisar_multipart(
            corpo, "multipart/form-data; boundary=abc")
        self.assertEqual(campos["x"], "valor")
        self.assertEqual(arquivos["videos"][0][0], "a.mp4")


if __name__ == "__main__":
    unittest.main()


class TestRepostCanaisProprios(unittest.TestCase):
    def test_canais_parse_e_config(self):
        canais = interpretar_canais(
            "Principal | @principal | #ffffff | link na bio! | Nome A\n"
            "Segundo | @segundo | #111827 | segue lá | Nome B")
        self.assertEqual(len(canais), 2)
        self.assertIn("@segundo", canais_para_texto(canais))
        cfg = normalizar_config({"arroba": "@x", "canais": canais,
                                 "marca_pos_x": 150, "marca_pos_y": -3})
        self.assertEqual(cfg["marca_pos_x"], 96)
        self.assertEqual(cfg["marca_pos_y"], 0)
        self.assertEqual(config_canal(cfg, canais[1])["arroba"], "@segundo")
        self.assertEqual(config_canal(cfg, canais[1])["cor_fundo"], "#111827")

    def test_descricao_com_transcricao_e_canal(self):
        cfg = normalizar_config({"arroba": "@principal"})
        canal = interpretar_canais("Segundo | @segundo")[0]
        texto = descricao_item(
            "Meme da mesa", cfg, "mesa.mp4",
            transcricao="Ele colocou a mesa amarela no meio da sala.",
            canal=canal)
        self.assertIn("mesa amarela", texto)
        self.assertIn("@segundo", texto)
        self.assertNotIn("@principal", texto)

    def test_lote_gera_variante_por_canal_com_logo_e_arroba(self):
        with tempfile.TemporaryDirectory() as tmp:
            origem = os.path.join(tmp, "meu.mp4")
            _video(origem, "pad=480:720:0:120:black", titulo="original")
            logo = os.path.join(tmp, "logo.png")
            _foto(logo)
            banco = Banco(os.path.join(tmp, "t.db"))
            cfg = normalizar_config({
                "largura": 360, "altura": 640, "marca_dagua": True,
                "marca_pos_x": 55, "marca_pos_y": 40, "logo": logo,
                "canais": interpretar_canais(
                    "Principal | @principal | #ffffff | link na bio! | A\n"
                    "Segundo | @segundo | #111827 | segue lá | B")})
            lote = banco.criar_lote(cfg)
            pasta = os.path.join(tmp, "item-01"); os.makedirs(pasta)
            caminho = os.path.join(pasta, "meu.mp4")
            os.replace(origem, caminho)
            item = banco.criar_lote_item(
                lote["id"], 1, "meu.mp4", caminho, headline="Meu meme",
                transcricao="Transcrição que eu forneci do meu vídeo.")
            preparar_item(banco, item, cfg)
            self.assertEqual(processar_lote(banco, lote["id"]), 1)
            item = banco.obter_lote_item(item["id"])
            variantes = json.loads(item["variantes_json"])
            self.assertEqual([v["canal"] for v in variantes],
                             ["Principal", "Segundo"])
            for var in variantes:
                self.assertTrue(os.path.exists(var["arquivo"]))
                self.assertIn(var["arroba"], var["descricao"])
                self.assertIn("Transcrição que eu forneci", var["descricao"])
                tags = subprocess.run(
                    ["ffprobe", "-v", "error", "-show_entries",
                     "format_tags=title", "-of", "csv=p=0", var["arquivo"]],
                    capture_output=True, text=True).stdout
                self.assertNotIn("original", tags)


class TestPosicaoArroba(unittest.TestCase):
    def test_posicao_cor_e_texto_inteiro_no_canvas(self):
        cfg = normalizar_config({
            "largura": 540, "altura": 960, "arroba": "@acabeideachar",
            "marca_dagua": True, "marca_pos_x": 96, "marca_pos_y": 96,
            "marca_tamanho": 72, "marca_cor": "#ffcc00"})
        self.assertEqual(cfg["marca_cor"], "#ffcc00")
        x, y, tamanho = posicao_marca(cfg)
        largura_texto = int(len(cfg["arroba"]) * tamanho * 0.68)
        self.assertGreaterEqual(x, 8)
        self.assertLessEqual(x + largura_texto, cfg["largura"] - 8)
        self.assertLessEqual(y + tamanho, cfg["altura"] - 8)
        cfg["marca_cor"] = "cor-invalida!"
        self.assertEqual(normalizar_config(cfg)["marca_cor"], "#ffffff")


class TestFotoOuVideo(unittest.TestCase):
    def test_validacao_por_conteudo_e_limite(self):
        from sistema.lote import MAX_FOTO_BYTES, validar_midia
        self.assertEqual(validar_midia("foto.jpg", b"\xff\xd8\xffabc"), "foto")
        self.assertEqual(validar_midia("video.mp4", b"\x00\x00\x00\x18ftypmp42"), "video")
        with self.assertRaisesRegex(ValueError, "não reconheci como foto nem vídeo"):
            validar_midia("foto.jpg", b"texto disfarcado")
        with self.assertRaisesRegex(ValueError, "limite é 20 MB"):
            validar_midia("foto.jpg", b"\xff\xd8\xff" + b"0" * MAX_FOTO_BYTES)

    def test_foto_processa_no_canvas_e_vira_jpg(self):
        with tempfile.TemporaryDirectory() as tmp:
            origem = os.path.join(tmp, "foto.jpg"); _foto(origem)
            banco = Banco(os.path.join(tmp, "t.db"))
            cfg = normalizar_config({"largura": 360, "altura": 640,
                                     "nome_perfil": "Teste", "arroba": "@teste"})
            lote = banco.criar_lote(cfg)
            pasta = os.path.join(tmp, "item-01"); os.makedirs(pasta)
            caminho = os.path.join(pasta, "foto.jpg"); os.replace(origem, caminho)
            item = banco.criar_lote_item(lote["id"], 1, "foto.jpg", caminho,
                                         headline="Foto no canvas")
            preparar_item(banco, item, cfg)
            item = banco.obter_lote_item(item["id"])
            self.assertIn("foto pronta", item["detalhe_status"])
            self.assertTrue(os.path.exists(item["antes"]))
            self.assertEqual(processar_lote(banco, lote["id"]), 1)
            item = banco.obter_lote_item(item["id"])
            self.assertTrue(item["arquivo_final"].endswith("-editado.jpg"))
            info = sondar(item["arquivo_final"])
            self.assertEqual(info["tipo_midia"], "foto")
            self.assertEqual((info["largura"], info["altura"]), (360, 640))


class TestZipLoteNaoVazio(unittest.TestCase):
    """Regressão 21/12/2026: ZIP de lote não processado vinha vazio."""

    def test_zip_sem_item_pronto_avisa_em_vez_de_baixar_vazio(self):
        with tempfile.TemporaryDirectory() as tmp:
            painel = Painel(os.path.join(tmp, "dados"))
            servidor = painel.servir("127.0.0.1", 0)
            porta = servidor.server_address[1]
            threading.Thread(target=servidor.serve_forever, daemon=True).start()
            try:
                def req(metodo, rota, corpo=None, cab=None):
                    conn = http.client.HTTPConnection("127.0.0.1", porta, timeout=60)
                    conn.request(metodo, rota, corpo, cab or {})
                    resp = conn.getresponse(); dados = resp.read(); conn.close()
                    return resp.status, dict(resp.getheaders()), dados
                _, cab, _ = req("POST", "/login",
                                "usuario=rafael&senha=senha-de-teste",
                                {"Content-Type": "application/x-www-form-urlencoded"})
                cookie = cab["Set-Cookie"].split(";")[0]
                cfg = normalizar_config({"nome_perfil": "Teste",
                                         "arroba": "@teste"})
                lote = painel.banco.criar_lote(cfg)
                origem = os.path.join(tmp, "video.mp4")
                _video(origem, "null")
                item = painel.banco.criar_lote_item(
                    lote["id"], 1, "video.mp4", origem, headline="Teste")
                # aguardando, sem arquivo_final: nada de ZIP vazio
                status, _, corpo = req("GET", f"/editor-lote/{lote['id']}/zip",
                                       None, {"Cookie": cookie})
                self.assertEqual(status, 409)
                self.assertIn("Processar todos", corpo.decode())
                # processado: ZIP vem com vídeo editado + descrição
                self.assertEqual(processar_lote(painel.banco, lote["id"]), 1)
                status, _, dados_zip = req(
                    "GET", f"/editor-lote/{lote['id']}/zip", None,
                    {"Cookie": cookie})
                self.assertEqual(status, 200)
                infos = zipfile.ZipFile(io.BytesIO(dados_zip)).infolist()
                nomes = [i.filename for i in infos]
                self.assertEqual(len([n for n in nomes if n.endswith(".mp4")]), 1)
                self.assertEqual(len([n for n in nomes if n.endswith("-legenda.txt")]), 1)
                self.assertEqual(len([n for n in nomes if n.endswith("-transcricao.txt")]), 1)
                self.assertTrue(all(i.file_size > 0 for i in infos))
            finally:
                painel.fila.parar()
                servidor.shutdown()
