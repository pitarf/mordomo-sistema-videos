"""Painel web server-rendered, só biblioteca padrão do Python.

Escolha de stack: Python stdlib (http.server + sqlite3) roda em qualquer
VPS Ubuntu com `python3 app.py`, sem pip, sem build, sem node_modules.
Para um usuário e fila de um vídeo por vez, isso é mais robusto que
FastAPI/Node: menos peça para quebrar, atualizar e pagar.
"""
import html
import hmac
import io
import json
import os
import re
import shutil
import threading
import time
import zipfile
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

from .auth import Auth
from .db import Banco, agora
from .garimpo import ErroGarimpo, GarimpoInstagram
from .lote import (EXTENSOES_FOTO, EXTENSOES_VIDEO, MAX_VIDEOS_LOTE,
                   canais_para_texto, interpretar_canais, nome_seguro,
                   normalizar_config, preparar_item, processar_lote)
from .plano import beats_no_trecho, custo_estimado_credito
from .worker import ErroRender, Fila

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def esc(x) -> str:
    return html.escape(str(x or ""), quote=True)


def dinheiro(v) -> str:
    return "—" if v is None else f"US$ {float(v):.2f}"

def indices_garimpo_validos(valores, itens):
    """Valida integralmente a seleção antes de criar qualquer lote."""
    valores = valores or []
    if not valores or any(not str(valor).isdigit() for valor in valores):
        raise ValueError("Selecione de 1 a 50 vídeos disponíveis.")
    indices = sorted(set(int(valor) for valor in valores))
    if (not indices or len(indices) > MAX_VIDEOS_LOTE
            or any(i < 0 or i >= len(itens) for i in indices)
            or any(not itens[i].get("disponivel") for i in indices)):
        raise ValueError("Selecione de 1 a 50 vídeos disponíveis.")
    return indices


def analisar_multipart(corpo: bytes, tipo_conteudo: str):
    """Multipart/form-data com stdlib: campos e arquivos (nome, bytes).

    Devolve (campos: dict, arquivos: dict[str, list[(nome, bytes)]]).
    """
    m = re.search(r"boundary=(.+)", tipo_conteudo or "")
    if not m:
        raise ValueError("upload sem boundary")
    limite = b"--" + m.group(1).strip().strip('"').encode()
    campos, arquivos = {}, {}
    for parte in corpo.split(limite):
        if b"\r\n\r\n" not in parte:
            continue
        cabecalho, dados = parte.split(b"\r\n\r\n", 1)
        if dados.endswith(b"\r\n"):
            dados = dados[:-2]
        texto_cab = cabecalho.decode("utf-8", "replace")
        nome = re.search(r'name="([^"]+)"', texto_cab)
        if not nome:
            continue
        arquivo = re.search(r'filename="([^"]*)"', texto_cab)
        if arquivo is not None:
            if arquivo.group(1):
                arquivos.setdefault(nome.group(1), []).append(
                    (os.path.basename(arquivo.group(1)), dados))
        else:
            campos[nome.group(1)] = dados.decode("utf-8", "replace")
    return campos, arquivos


def _slider_lote(nome, rotulo, minimo, maximo, valor):
    return (f'<label>{rotulo} <span class="valor-slider" '
            f'data-para="{nome}">{valor}</span></label>'
            f'<input type="range" name="{nome}" min="{minimo}" '
            f'max="{maximo}" value="{valor}">')


def _liga_lote(nome, rotulo, ligado=False):
    return (f'<label>{rotulo}</label><select name="{nome}">'
            f'<option value="1"{" selected" if ligado else ""}>Ligado</option>'
            f'<option value="0"{"" if ligado else " selected"}>Desligado</option>'
            f'</select>')


def _presets_pos_lote(prefixo):
    botoes = "".join(
        f'<button type="button" class="botao secundario preset-pos" '
        f'data-alvo="{prefixo}_pos_y" data-valor="{v}">{r}</button> '
        for r, v in (("Topo", 13), ("Topo Alto", 4), ("Centro", 48),
                     ("Rodapé", 88)))
    return f'<p>{botoes}</p>'


class Painel:
    def __init__(self, pasta_dados: str):
        self.pasta_dados = pasta_dados
        os.makedirs(pasta_dados, exist_ok=True)
        self.banco = Banco(os.path.join(pasta_dados, "sistema.db"))
        self.auth = Auth()
        self.fila = Fila(self.banco, pasta_dados)
        self.garimpo = GarimpoInstagram()
        self.garimpo_resultados = {}
        self.garimpo_lock = threading.Lock()

    def guardar_garimpo_resultados(self, token, itens, sessao):
        """Armazena resultados temporários vinculados à sessão autenticada."""
        agora_monotonico = time.monotonic()
        expira_em = agora_monotonico + 15 * 60
        with self.garimpo_lock:
            expirados = [
                chave for chave, valor in self.garimpo_resultados.items()
                if valor["expira_em"] <= agora_monotonico
            ]
            for chave in expirados:
                self.garimpo_resultados.pop(chave, None)
            while len(self.garimpo_resultados) >= 20:
                mais_antigo = min(
                    self.garimpo_resultados,
                    key=lambda chave: self.garimpo_resultados[chave]["criado_em"])
                self.garimpo_resultados.pop(mais_antigo, None)
            self.garimpo_resultados[token] = {
                "itens": itens, "sessao": sessao,
                "criado_em": agora_monotonico, "expira_em": expira_em,
            }

    def obter_garimpo_resultados(self, token, sessao, consumir=False):
        """Retorna somente resultados válidos da mesma sessão."""
        agora_monotonico = time.monotonic()
        with self.garimpo_lock:
            valor = self.garimpo_resultados.get(token)
            if not valor:
                return None
            if valor["expira_em"] <= agora_monotonico:
                self.garimpo_resultados.pop(token, None)
                return None
            if (not sessao
                    or not hmac.compare_digest(valor["sessao"], sessao)):
                return None
            if consumir:
                self.garimpo_resultados.pop(token, None)
            return valor["itens"]

    # -- seed de demonstração com os V7 existentes -------------------------
    def seed_demo(self):
        # Demo com V7 só no modo de exemplo; no render real ela dispararia
        # três renders na Modal sem pedido, então não semeia.
        if os.environ.get("RENDER_MODO", "modal") != "local-exemplo":
            return
        if self.banco.listar_levas():
            return
        leva = self.banco.criar_leva("Projeto Neblina 42")
        for ideia in ("E se os dinossauros voltassem nos dias de hoje?",
                      "E se a Terra ganhasse uma segunda Lua?",
                      "E se todos os vulcões entrassem em erupção simultaneamente?"):
            self.banco.criar_video(leva["id"], {"ideia": ideia, "duracao_s": 60},
                                   custo_estimado_credito(60))

    def handler(self):
        painel = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            # -- utilidades -------------------------------------------------
            def _enviar(self, corpo, tipo="text/html; charset=utf-8", codigo=200,
                        extras=None):
                dados = corpo if isinstance(corpo, bytes) else corpo.encode()
                self.send_response(codigo)
                self.send_header("Content-Type", tipo)
                self.send_header("Content-Length", str(len(dados)))
                for k, v in (extras or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(dados)

            def _redir(self, destino, extras=None):
                self._enviar("", codigo=303, extras={"Location": destino, **(extras or {})})

            def _form(self):
                tamanho = int(self.headers.get("Content-Length") or 0)
                bruto = self.rfile.read(tamanho)
                if "multipart/form-data" in (self.headers.get("Content-Type") or ""):
                    campos, _arquivos = analisar_multipart(
                        bruto, self.headers.get("Content-Type", ""))
                    self._form_todos = {k: [v] for k, v in campos.items()}
                    return campos
                self._form_todos = parse_qs(bruto.decode())
                return {k: v[0] for k, v in self._form_todos.items()}

            def _logado(self):
                jar = cookies.SimpleCookie(self.headers.get("Cookie", ""))
                pedaco = jar.get("sessao")
                return painel.auth.sessao_ok(pedaco.value if pedaco else None)

            def _json(self, dados, codigo=200, extras=None):
                return self._enviar(json.dumps(dados, ensure_ascii=False),
                                    "application/json; charset=utf-8",
                                    codigo=codigo, extras=extras)

            def _premium(self, rota):
                dist = os.path.join(RAIZ, "premium", "web", "dist")
                if rota.startswith("/assets/"):
                    nome = os.path.basename(rota)
                    caminho = os.path.join(dist, "assets", nome)
                    if os.path.exists(caminho):
                        tipo = ("text/css" if nome.endswith(".css") else
                                "text/javascript")
                        with open(caminho, "rb") as f:
                            return self._enviar(f.read(), tipo)
                    return self._enviar("não encontrado", codigo=404)
                indice = os.path.join(dist, "index.html")
                if os.path.exists(indice):
                    with open(indice, "rb") as f:
                        return self._enviar(f.read())
                return None

            def _api_dashboard(self):
                levas = painel.banco.listar_levas()
                videos = []
                for leva in levas:
                    for v in painel.banco.listar_videos(leva["id"]):
                        versoes = painel.banco.listar_versoes(v["id"])
                        atual = versoes[-1] if versoes else None
                        videos.append({
                            **{k: v.get(k) for k in (
                                "id","leva_id","ideia","roteiro","duracao_s",
                                "titulo","status","detalhe_status",
                                "custo_estimado","custo_real","custo_ia",
                                "criado_em","descricao_post")},
                            "leva_nome": leva["nome"],
                            "versao": atual["numero"] if atual else 0,
                            "arquivo_url": (f"/arquivo/{v['id']}/{atual['numero']}"
                                            if atual else None),
                            "folha_url": (f"/folha/{v['id']}/{atual['numero']}"
                                          if atual and atual["folha"] else None),
                        })
                lotes = []
                for lt in painel.banco.listar_lotes():
                    itens = painel.banco.listar_lote_itens(lt["id"])
                    lotes.append({**{k: lt.get(k) for k in (
                        "id","status","detalhe_status","criado_em")},
                        "config": json.loads(lt["config_json"] or "{}"),
                        "total": len(itens),
                        "prontos": sum(1 for i in itens if i["status"]=="pronto")})
                presets = [{**{k: x.get(k) for k in ("id","nome","criado_em")},
                            "config": json.loads(x["config_json"] or "{}")}
                           for x in painel.banco.listar_presets_overlay()]
                return self._json({"usuario": os.environ.get("PAINEL_USUARIO","admin"),
                                   "levas": levas, "videos": videos,
                                   "lotes": lotes, "presets": presets})

            def _api_lote(self, lote_id):
                lote = painel.banco.obter_lote(lote_id)
                if not lote:
                    return self._json({"erro":"lote não encontrado"}, 404)
                itens=[]
                for i in painel.banco.listar_lote_itens(lote_id):
                    try: variantes=json.loads(i.get("variantes_json") or "[]")
                    except ValueError: variantes=[]
                    itens.append({**{k:i.get(k) for k in (
                        "id","ordem","nome_original","headline","transcricao",
                        "descricao_post","crop_manual","status","detalhe_status")},
                        "antes_url": f"/lote-arquivo/{i['id']}/antes" if i["antes"] else None,
                        "depois_url": f"/lote-arquivo/{i['id']}/depois" if i["depois"] else None,
                        "final_url": f"/lote-arquivo/{i['id']}/final" if i["arquivo_final"] else None,
                        "variantes":[{"canal":v.get("canal"),"arroba":v.get("arroba"),
                                      "descricao":v.get("descricao"),
                                      "url":f"/lote-arquivo/{i['id']}/variante-{n}"}
                                     for n,v in enumerate(variantes)]})
                return self._json({"lote":{**{k:lote.get(k) for k in (
                    "id","status","detalhe_status","criado_em")},
                    "config":json.loads(lote["config_json"] or "{}")},
                    "itens":itens})

            def _pagina(self, titulo, conteudo):
                return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(titulo)} · Sistema de vídeos</title>
<link rel="stylesheet" href="/static/style.css"></head><body>
<header class="topo"><b>🎬 Sistema de vídeos</b>
<nav><a href="/">Levas</a><a href="/garimpo">Garimpo</a><a href="/editor-lote">Editor em lote</a><a href="/biblioteca">Biblioteca</a>
<a href="/sair">Sair</a></nav></header>
<main>{conteudo}</main><script src="/static/app.js"></script></body></html>"""

            # -- rotas ------------------------------------------------------
            def do_GET(self):
                rota = urlparse(self.path).path
                if rota == "/static/style.css" or rota == "/static/app.js":
                    caminho = os.path.join(RAIZ, rota.lstrip("/"))
                    tipo = "text/css" if rota.endswith(".css") else "text/javascript"
                    with open(caminho, "rb") as f:
                        return self._enviar(f.read(), tipo)
                if rota.startswith("/assets/") or rota in ("/", "/login"):
                    premium = self._premium(rota)
                    if premium is not None:
                        return premium
                if rota == "/login":
                    return self._enviar(self._pagina("Entrar", """
<div class="cartao" style="max-width:420px;margin:60px auto">
<h2>Entrar</h2><form method="post" action="/login">
<label>Usuário</label><input name="usuario" autocomplete="username">
<label>Senha</label><input name="senha" type="password" autocomplete="current-password">
<button>Entrar</button></form></div>"""))
                if rota == "/sair":
                    return self._redir("/login", {
                        "Set-Cookie": "sessao=; Path=/; Max-Age=0; HttpOnly"})
                if rota.startswith("/api/"):
                    if not self._logado():
                        return self._json({"erro":"não autenticado"}, 401)
                    if rota in ("/api/me", "/api/dashboard"):
                        return self._api_dashboard()
                    m = re.fullmatch(r"/api/lotes/([\w-]+)", rota)
                    if m:
                        return self._api_lote(m.group(1))
                    return self._json({"erro":"não encontrado"}, 404)
                if not self._logado():
                    return self._redir("/login")
                if rota in ("/", "/classico"):
                    return self._levas()
                if rota == "/biblioteca":
                    return self._biblioteca()
                m = re.fullmatch(r"/leva/([\w-]+)", rota)
                if m:
                    return self._leva(m.group(1))
                m = re.fullmatch(r"/leva/([\w-]+)/zip", rota)
                if m:
                    return self._zip_leva(m.group(1))
                if rota == "/editor-lote":
                    return self._editor_lote()
                if rota == "/garimpo":
                    return self._garimpo()
                m = re.fullmatch(r"/editor-lote/([\w-]+)", rota)
                if m:
                    return self._lote(m.group(1))
                m = re.fullmatch(r"/editor-lote/([\w-]+)/zip", rota)
                if m:
                    return self._zip_lote(m.group(1))
                m = re.fullmatch(r"/lote-arquivo/([\w-]+)/(antes|depois|final|descricao|variante-\d+)", rota)
                if m:
                    return self._arquivo_lote(m.group(1), m.group(2))
                m = re.fullmatch(r"/video/([\w-]+)", rota)
                if m:
                    return self._video(m.group(1))
                m = re.fullmatch(r"/arquivo/([\w-]+)/(\d+)", rota)
                if m:
                    return self._arquivo(m.group(1), int(m.group(2)))
                m = re.fullmatch(r"/folha/([\w-]+)/(\d+)", rota)
                if m:
                    return self._folha(m.group(1), int(m.group(2)))
                return self._enviar("não encontrado", codigo=404)

            def do_POST(self):
                rota = urlparse(self.path).path
                if rota == "/api/lotes/novo":
                    if not self._logado():
                        return self._json({"erro":"não autenticado"}, 401)
                    self._api_json = True
                    return self._novo_lote()
                if rota == "/editor-lote/novo":
                    if not self._logado():
                        return self._redir("/login")
                    return self._novo_lote()
                form = self._form()
                if rota == "/api/login":
                    if painel.auth.login_ok(form.get("usuario",""), form.get("senha","")):
                        return self._json({"ok":True}, extras={"Set-Cookie":
                            f"sessao={painel.auth.cookie_sessao()}; Path=/; HttpOnly; SameSite=Lax"})
                    return self._json({"erro":"Usuário ou senha errados."}, 401)
                if rota.startswith("/api/"):
                    if not self._logado():
                        return self._json({"erro":"não autenticado"}, 401)
                    if rota == "/api/logout":
                        return self._json({"ok":True}, extras={
                            "Set-Cookie":"sessao=; Path=/; Max-Age=0; HttpOnly"})
                    if rota == "/api/levas/nova":
                        return self._json({"leva": painel.banco.criar_leva()})
                    m = re.fullmatch(r"/api/levas/([\w-]+)/video", rota)
                    if m:
                        if not form.get("ideia","").strip():
                            return self._json({"erro":"A ideia é obrigatória."},400)
                        form["legenda"] = form.get("legenda") == "1"
                        duracao = float(form.get("duracao_s") or 60)
                        video = painel.banco.criar_video(
                            m.group(1), form, custo_estimado_credito(duracao))
                        return self._json({"video": video})
                    m = re.fullmatch(r"/api/video/([\w-]+)/reprocessar", rota)
                    if m:
                        v = painel.banco.obter_video(m.group(1))
                        if not v:
                            return self._json({"erro":"vídeo não encontrado"},404)
                        if v["status"] not in ("falhou","pronto"):
                            return self._json({"erro":"já está na fila ou gerando"},400)
                        painel.banco.atualizar_video(m.group(1), status="na-fila",
                            detalhe_status="reprocessando a pedido",
                            custo_real=None, custo_ia=None)
                        return self._json({"ok":True})
                    m = re.fullmatch(r"/api/lotes/([\w-]+)/processar", rota)
                    if m:
                        lote = painel.banco.obter_lote(m.group(1))
                        if not lote:
                            return self._json({"erro":"lote não encontrado"},404)
                        if lote["status"] != "processando":
                            for item in painel.banco.listar_lote_itens(m.group(1)):
                                painel.banco.atualizar_lote_item(item["id"],
                                    headline=form.get(f"headline_{item['id']}", item["headline"]),
                                    transcricao=form.get(f"transcricao_{item['id']}", item.get("transcricao") or ""),
                                    crop_manual=form.get(f"crop_{item['id']}", ""))
                            threading.Thread(target=processar_lote,
                                args=(painel.banco, m.group(1)), daemon=True).start()
                        return self._json({"ok":True})
                    if rota == "/api/presets":
                        return self._salvar_preset(form)
                    m = re.fullmatch(r"/api/presets/([\w-]+)/apagar", rota)
                    if m:
                        painel.banco.apagar_preset_overlay(m.group(1))
                        return self._json({"ok":True})
                    return self._json({"erro":"não encontrado"},404)
                if rota == "/login":
                    if painel.auth.login_ok(form.get("usuario", ""), form.get("senha", "")):
                        return self._redir("/", {"Set-Cookie":
                            f"sessao={painel.auth.cookie_sessao()}; Path=/; HttpOnly; SameSite=Lax"})
                    return self._enviar(self._pagina("Entrar",
                        '<div class="erro-msg">Usuário ou senha errados.</div>'
                        '<p><a href="/login">Tentar de novo</a></p>'), codigo=401)
                if not self._logado():
                    return self._redir("/login")
                if rota == "/leva/nova":
                    leva = painel.banco.criar_leva()
                    return self._redir(f"/leva/{leva['id']}")
                m = re.fullmatch(r"/leva/([\w-]+)/renomear", rota)
                if m and form.get("nome", "").strip():
                    painel.banco.renomear_leva(m.group(1), form["nome"])
                    return self._redir(f"/leva/{m.group(1)}")
                m = re.fullmatch(r"/editor-lote/([\w-]+)/processar", rota)
                if m:
                    return self._processar_lote(m.group(1), form)
                if rota == "/garimpo/inspecionar":
                    return self._garimpo_inspecionar(form)
                if rota == "/garimpo/importar":
                    return self._garimpo_importar(form)
                if rota == "/editor-lote/presets":
                    return self._salvar_preset(form)
                m = re.fullmatch(r"/editor-lote/presets/([\w-]+)/apagar", rota)
                if m:
                    painel.banco.apagar_preset_overlay(m.group(1))
                    return self._redir("/editor-lote")
                m = re.fullmatch(r"/editor-lote/([\w-]+)/limpar", rota)
                if m:
                    return self._limpar_lote(m.group(1))
                m = re.fullmatch(r"/leva/([\w-]+)/video", rota)
                if m:
                    return self._novo_video(m.group(1), form)
                m = re.fullmatch(r"/video/([\w-]+)/reprocessar", rota)
                if m:
                    return self._reprocessar(m.group(1))
                m = re.fullmatch(r"/video/([\w-]+)/editar-trecho", rota)
                if m:
                    return self._editar_trecho(m.group(1), form)
                return self._enviar("não encontrado", codigo=404)

            # -- páginas ----------------------------------------------------
            def _levas(self):
                cartoes = ""
                for leva in painel.banco.listar_levas():
                    cartoes += f"""<div class="cartao"><h3>
<a href="/leva/{leva['id']}">{esc(leva['nome'])}</a></h3>
<p class="suave">{leva['total_videos']} vídeo(s) · criada em {esc(leva['criado_em'][:10])}</p></div>"""
                self._enviar(self._pagina("Levas", f"""
<h1>Levas de vídeos</h1>
<p class="suave">Uma pasta por leva. Nome aleatório, renomeável, sem prender tema.</p>
<form method="post" action="/leva/nova"><button>+ Nova leva</button></form>
<div class="grade">{cartoes or '<p class="suave">Nenhuma leva ainda.</p>'}</div>"""))

            def _leva(self, leva_id):
                leva = painel.banco.obter_leva(leva_id)
                if not leva:
                    return self._enviar("leva não encontrada", codigo=404)
                linhas = ""
                for v in painel.banco.listar_videos(leva_id):
                    linhas += f"""<tr><td><a href="/video/{v['id']}">{esc(v['titulo'] or v['ideia'])}</a>
<div class="suave">{esc(v['detalhe_status'])}</div></td>
<td><span class="status {esc(v['status'])}">{esc(v['status'])}</span></td>
<td class="custo">estimado {dinheiro(v['custo_estimado'])}<br>real {dinheiro(v['custo_real'])}</td></tr>"""
                self._enviar(self._pagina(leva["nome"], f"""
<h1>{esc(leva['nome'])}</h1>
<form method="post" action="/leva/{leva_id}/renomear" style="display:flex;gap:8px;max-width:640px">
<input name="nome" value="{esc(leva['nome'])}" aria-label="Novo nome da leva">
<button class="botao secundario">Salvar</button></form>
<p><a class="botao secundario" href="/leva/{leva_id}/zip">Baixar leva em ZIP</a></p>
<div class="cartao"><h2>Vídeos da leva</h2>
<table><tr><th>Vídeo</th><th>Status</th><th>Custo de GPU</th></tr>
{linhas or '<tr><td colspan="3" class="suave">Nenhum vídeo ainda. Mande a primeira ideia abaixo.</td></tr>'}
</table></div>
<div class="cartao"><h2>Novo vídeo</h2>
<p class="suave">Só a ideia é obrigatória. O sistema imagina o resto; campo preenchido vira regra.</p>
<form method="post" action="/leva/{leva_id}/video">
<label>Ideia do vídeo *</label><input name="ideia" required placeholder="Por que o segundo saque sempre vence no duelo">
<label>Roteiro pronto (opcional, texto corrido ou com [marcações])</label>
<textarea name="roteiro" rows="5"></textarea>
<div class="duas"><div><label>Duração (segundos)</label>
<select name="duracao_s"><option>30</option><option>45</option>
<option selected>60</option><option>90</option></select></div>
<div><label>Título na tela (opcional)</label><input name="titulo"></div></div>
<div class="duas"><div><label>Personagens (opcional)</label><input name="personagens"></div>
<div><label>Cenário e época (opcional)</label><input name="cenario"></div></div>
<div class="duas"><div><label>Tom (opcional)</label><input name="tom" placeholder="curioso e exagerado"></div>
<div><label>Legenda palavra por palavra</label>
<select name="legenda"><option value="1">Ligada</option><option value="0">Desligada</option></select></div></div>
<div class="duas"><div><label>Não pode faltar</label><input name="nao_pode_faltar"></div>
<div><label>Evitar</label><input name="evitar"></div></div>
<button>Enviar para a fila</button>
<span class="suave">Custo estimado aparece no vídeo antes de qualquer gasto.</span>
</form></div>
"""))

            def _novo_video(self, leva_id, form):
                if not form.get("ideia", "").strip():
                    return self._enviar(self._pagina("Erro",
                        '<div class="erro-msg">A ideia é o único campo obrigatório.</div>'),
                        codigo=400)
                form["legenda"] = form.get("legenda") == "1"
                duracao = float(form.get("duracao_s") or 60)
                video = painel.banco.criar_video(leva_id, form, custo_estimado_credito(duracao))
                return self._redir(f"/video/{video['id']}")

            def _video(self, video_id):
                v = painel.banco.obter_video(video_id)
                if not v:
                    return self._enviar("vídeo não encontrado", codigo=404)
                versoes = painel.banco.listar_versoes(video_id)
                atual = versoes[-1] if versoes else None
                plano = json.loads(v["plano_json"] or "{}")
                beats = plano.get("beats", [])
                duracao = plano.get("duracao_s") or v["duracao_s"]

                player = folha = comparacao = ""
                if atual:
                    player = f"""<video id="player" controls preload="metadata"
src="/arquivo/{video_id}/{atual['numero']}"></video>
<p><a class="botao secundario" href="/arquivo/{video_id}/{atual['numero']}">
Baixar vídeo (v{atual['numero']})</a></p>"""
                    if atual["folha"]:
                        folha = f"""<h3>Folha de frames</h3>
<img class="folha" src="/folha/{video_id}/{atual['numero']}" alt="Folha de frames">"""
                if len(versoes) >= 2:
                    antes, depois = versoes[-2], versoes[-1]
                    comparacao = f"""<div class="cartao"><h2>Antes / depois</h2>
<p class="suave">v{antes['numero']} → v{depois['numero']}
{('· trecho ' + str(depois['trecho_inicio']) + 's a ' + str(depois['trecho_fim']) + 's') if depois['trecho_inicio'] is not None else ''}
{('· “' + esc(depois['prompt_alteracao']) + '”') if depois['prompt_alteracao'] else ''}</p>
<div class="duas"><div><h3>Antes (v{antes['numero']})</h3>
<video controls preload="metadata" src="/arquivo/{video_id}/{antes['numero']}"></video></div>
<div><h3>Depois (v{depois['numero']})</h3>
<video controls preload="metadata" src="/arquivo/{video_id}/{depois['numero']}"></video></div></div></div>"""

                marcas = "".join(
                    f'<div class="beat" style="left:{b["inicio_s"]/duracao*100:.1f}%"></div>'
                    for b in beats)
                linhas_beats = "".join(
                    f"""<tr><td>#{b['indice']}</td><td>{b['inicio_s']:.0f}s–{b['fim_s']:.0f}s</td>
<td>{esc(b['frase'])}</td><td>{esc(b['expressao'])}</td><td>{esc(b['transicao'])}</td></tr>"""
                    for b in beats)
                historico = "".join(
                    f"""<tr><td>v{x['numero']}</td><td>{esc(x['origem'])}</td>
<td>{esc(x['prompt_alteracao'])}</td>
<td class="custo">{dinheiro(x['custo_estimado'])} → {dinheiro(x['custo_real'])}</td></tr>"""
                    for x in versoes)
                form_reprocessar = ""
                if v["status"] in ("falhou", "pronto"):
                    form_reprocessar = (
                        '<form method="post" action="/video/' + video_id + '/reprocessar" '
                        'onsubmit="return confirm(\\'Reprocessar este vídeo do zero? '
                        'A versão atual fica preservada.\\')">'
                        '<button>↻ Reprocessar</button></form>')

                self._enviar(self._pagina(v["titulo"] or v["ideia"], f"""
<p><a href="/leva/{v['leva_id']}">← voltar para a leva</a></p>
<h1>{esc(v['titulo'] or v['ideia'])}</h1>
<p><span class="status {esc(v['status'])}">{esc(v['status'])}</span>
<span class="suave">{esc(v['detalhe_status'])}</span></p>
<p class="custo">Custo por vídeo: GPU estimado <b>{dinheiro(v['custo_estimado'])}</b>
de crédito · GPU real <b>{dinheiro(v['custo_real'])}</b> ·
IA diretora <b>{dinheiro(v.get('custo_ia'))}</b> · bolso US$ 0.00</p>
{form_reprocessar}
<div class="duas"><div class="cartao"><h2>Vídeo</h2>{player or '<p class="suave">Ainda na fila ou gerando. Atualize a página.</p>'}</div>
<div class="cartao">{folha or '<h2>Folha de frames</h2><p class="suave">Aparece quando o vídeo ficar pronto.</p>'}</div></div>
{comparacao}
<div class="cartao"><h2>Editar por trecho</h2>
<p class="suave">Selecione início e fim, escreva a alteração. Só os beats do trecho mudam;
a versão anterior fica preservada.</p>
<div class="linha-tempo">{marcas}<div class="trecho" id="trecho-visual"></div></div>
<form method="post" action="/video/{video_id}/editar-trecho">
<label>Início</label><input type="range" id="trecho-inicio" name="inicio"
min="0" max="{duracao}" step="0.5" value="{duracao*0.2:.1f}">
<label>Fim</label><input type="range" id="trecho-fim" name="fim"
min="0" max="{duracao}" step="0.5" value="{duracao*0.35:.1f}">
<p><b id="trecho-rotulo"></b> · <span id="beats-afetados" class="suave"></span></p>
<label>O que mudar nesse trecho</label>
<input name="prompt" required placeholder="a bala cruza a rua em câmera lenta, bem grande">
<button>Gerar nova versão do trecho</button></form>
<script type="application/json" id="beats-json">{json.dumps(beats)}</script></div>
<div class="cartao"><h2>Plano de cenas por beat</h2>
<table><tr><th>Beat</th><th>Tempo</th><th>Frase</th><th>Expressão</th><th>Transição</th></tr>
{linhas_beats or '<tr><td colspan="5" class="suave">Plano aparece na direção.</td></tr>'}</table></div>
<div class="cartao"><h2>Versões</h2>
<table><tr><th>Versão</th><th>Origem</th><th>Alteração</th><th>Custo estimado → real</th></tr>
{historico or '<tr><td colspan="4" class="suave">Nenhuma versão ainda.</td></tr>'}</table></div>"""))

            def _reprocessar(self, video_id):
                v = painel.banco.obter_video(video_id)
                if not v:
                    return self._enviar("vídeo não encontrado", codigo=404)
                if v["status"] not in ("falhou", "pronto"):
                    return self._enviar(self._pagina("Erro",
                        '<div class="erro-msg">Esse vídeo já está na fila ou gerando.</div>'
                        f'<p><a href="/video/{video_id}">Voltar</a></p>'), codigo=400)
                painel.banco.atualizar_video(
                    video_id, status="na-fila",
                    detalhe_status="reprocessando a pedido", custo_real=None, custo_ia=None)
                return self._redir(f"/video/{video_id}")

            def _editar_trecho(self, video_id, form):
                v = painel.banco.obter_video(video_id)
                if not v:
                    return self._enviar("vídeo não encontrado", codigo=404)
                try:
                    inicio, fim = float(form["inicio"]), float(form["fim"])
                    if fim <= inicio:
                        raise ErroRender("fim do trecho precisa ser depois do início")
                    painel.fila.editar_trecho(v, inicio, fim, form.get("prompt", ""))
                except (KeyError, ValueError, ErroRender) as exc:
                    return self._enviar(self._pagina("Erro",
                        f'<div class="erro-msg">{esc(exc)}</div>'
                        f'<p><a href="/video/{video_id}">Voltar</a></p>'), codigo=400)
                return self._redir(f"/video/{video_id}")

            # -- editor em lote (parte 2, área própria) ----------------------
            # Funcionalidade separada do gerador cartoon: sem leva, sem
            # prompt, sem geração. Upload de vídeos do usuário, edição
            # em lote e ZIP. O @ e a descrição vivem aqui dentro.
            def _cfg_do_form(self, campos):
                """Campos das abas do editor em lote -> config normalizada."""
                def num(nome, padrao):
                    try:
                        return float(campos.get(nome) or padrao)
                    except ValueError:
                        return padrao
                return normalizar_config({
                    "fundo": campos.get("fundo", "cor"),
                    "cor_fundo": campos.get("cor_fundo") or "white",
                    "cor_texto": campos.get("cor_texto") or "black",
                    "remover_bordas": campos.get("remover_bordas", "1") == "1",
                    "zoom": num("zoom", 100), "pos_x": num("pos_x", 50),
                    "pos_y": num("pos_y", 50),
                    "headline": campos.get("headline", "1") == "1",
                    "titulo_tamanho": num("titulo_tamanho", 35),
                    "titulo_pos_x": num("titulo_pos_x", 50),
                    "titulo_pos_y": num("titulo_pos_y", 13),
                    "titulo_contorno": campos.get("titulo_contorno") == "1",
                    "titulo_fundo": campos.get("titulo_fundo") == "1",
                    "rodape": campos.get("rodape", "link na bio!"),
                    "inferior_tamanho": num("inferior_tamanho", 35),
                    "inferior_pos_x": num("inferior_pos_x", 50),
                    "inferior_pos_y": num("inferior_pos_y", 0),
                    "inferior_contorno": campos.get("inferior_contorno", "1") == "1",
                    "inferior_fundo": campos.get("inferior_fundo") == "1",
                    "inferior_cor": campos.get("inferior_cor") or "white",
                    "perfil": campos.get("perfil", "1") == "1",
                    "nome_perfil": campos.get("nome_perfil", ""),
                    "arroba": campos.get("arroba") or "",
                    "cor_nome": campos.get("cor_nome") or "",
                    "cor_arroba": campos.get("cor_arroba") or "#707070",
                    "alinhamento": campos.get("alinhamento", "esquerda"),
                    "fonte": campos.get("fonte", "padrao"),
                    "selo": campos.get("selo") == "1",
                    "marca_dagua": campos.get("marca_dagua") == "1",
                    "marca_pos_x": num("marca_pos_x", 6),
                    "marca_pos_y": num("marca_pos_y", 88),
                    "marca_tamanho": num("marca_tamanho", 34),
                    "logo_pos_x": num("logo_pos_x", 84),
                    "logo_pos_y": num("logo_pos_y", 8),
                    "logo_tamanho": num("logo_tamanho", 16),
                    "canais": interpretar_canais(
                        campos.get("canais_destino", "")),
                    "legendas": campos.get("legendas") == "1",
                    "legenda_tamanho": num("legenda_tamanho", 30),
                    "legenda_pos_y": num("legenda_pos_y", 78),
                    "anti_duplicidade": campos.get("anti_duplicidade", "1") == "1",
                    "velocidade": num("velocidade", 1.02),
                    "espelhar": campos.get("espelhar") == "1",
                    "limpar_metadados": campos.get("limpar_metadados", "1") == "1",
                })

            def _salvar_preset(self, form):
                cfg = self._cfg_do_form(form)
                # preset guarda só o overlay/canvas, sem caminho de arquivo
                cfg.pop("imagem_fundo", None)
                cfg.pop("logo", None)
                try:
                    preset = painel.banco.salvar_preset_overlay(
                        form.get("preset_nome", ""), cfg)
                except ValueError as exc:
                    return self._enviar(json.dumps({"erro": str(exc)}),
                                        "application/json", codigo=400)
                return self._enviar(json.dumps(
                    {"ok": True, "id": preset["id"], "nome": preset["nome"]}),
                    "application/json")

            def _limpar_lote(self, lote_id):
                lote = painel.banco.obter_lote(lote_id)
                if lote and lote["status"] != "processando":
                    pasta = os.path.join(painel.pasta_dados, "lotes", lote_id)
                    shutil.rmtree(pasta, ignore_errors=True)
                    painel.banco.apagar_lote(lote_id)
                return self._redir("/editor-lote")

            def _editor_lote(self):
                lotes = ""
                for lt in painel.banco.listar_lotes():
                    itens = painel.banco.listar_lote_itens(lt["id"])
                    prontos = sum(1 for i in itens if i["status"] == "pronto")
                    lotes += (
                        f'<p><a href="/editor-lote/{lt["id"]}">Lote de '
                        f'{esc(lt["criado_em"][:16].replace("T", " "))}</a> '
                        f'<span class="status {esc(lt["status"])}">'
                        f'{esc(lt["status"])}</span> '
                        f'<span class="suave">{len(itens)} vídeos · '
                        f'{prontos} prontos</span></p>')
                presets = painel.banco.listar_presets_overlay()
                presets_html = "".join(
                    f'<p><button type="button" class="botao secundario '
                    f'aplicar-preset" data-config="{esc(p["config_json"])}">'
                    f'{esc(p["nome"])}</button> '
                    f'<button type="button" class="botao secundario '
                    f'apagar-preset" data-id="{p["id"]}">Apagar</button>'
                    f'</p>' for p in presets)
                self._enviar(self._pagina("Editor em lote", f"""
<h1>Editor em lote</h1>
<p class="suave">Área separada do gerador de vídeos: repost dos
<b>vídeos próprios</b> nos outros canais dele. Sobe os arquivos, escolhe
na grade quais entram, e o sistema monta o <b>canvas novo</b> por canal
de destino: perfil, headline, vídeo sem bordas, @ arrastável, logo e
descrição pronta. Até 50 por vez e ZIP. Custo US$ 0. Sem baixar vídeo
de terceiros: importação é por upload ou pela exportação oficial
(ZIP) que ele mesmo fornecer.</p>
<div class="cartao"><h2>Lotes</h2>{lotes or '<p class="suave">Nenhum lote ainda.</p>'}</div>
<div class="cartao"><h2>Garimpo de conteúdo</h2>
<p>Pesquise perfis públicos ou cole links individuais para identificar publicações.</p>
<p><a class="botao" href="/garimpo">Abrir Garimpo</a></p>
<p class="suave">Sem API da Meta, login ou contorno de bloqueios. Se não houver mídia pública acessível,
importe seus próprios arquivos ou ZIP autorizado.</p></div>
<div class="cartao"><h2>Novo lote</h2>
<form id="form-lote" method="post" action="/editor-lote/novo" enctype="multipart/form-data">
<label>Arraste vídeos ou clique (até 50 · MP4, MOV, WebM)</label>
<div id="zona-arrastar">
<input type="file" name="videos" id="videos-lote" accept="video/*" multiple>
<p class="suave">Solte os arquivos aqui ou clique para escolher. Depois
marque na grade quais entram no lote.</p>
<p><button type="button" class="botao secundario" id="sel-todos">Selecionar todos</button>
<button type="button" class="botao secundario" id="sel-nenhum">Selecionar nenhum</button>
<span class="suave" id="sel-contagem"></span></p>
<div id="grade-selecao" class="grade-selecao"></div></div>
<input type="hidden" name="selecionados_indices" id="selecionados-indices" value="">
<label>Ou exportação oficial dele em ZIP (vídeos + .txt/.srt de transcrição)</label>
<input type="file" name="exportacao_zip" accept=".zip,application/zip">
<div class="editor-lote-grade">
<div>
<nav class="abas-lote">
<button type="button" class="aba ativa" data-aba="bordas">Bordas</button>
<button type="button" class="aba" data-aba="titulo">Título</button>
<button type="button" class="aba" data-aba="inferior">Inferior</button>
<button type="button" class="aba" data-aba="overlay">Overlay</button>
<button type="button" class="aba" data-aba="legendas">Legendas</button>
<button type="button" class="aba" data-aba="extras">Extras</button>
</nav>
<section class="painel-aba" data-painel="bordas">
<p class="suave">Arraste o vídeo no preview para posicionar; scroll do
mouse dá zoom. Bordas pretas/brancas são detectadas em todos.</p>
{_slider_lote("zoom", "Zoom %", 50, 300, 100)}
{_slider_lote("pos_x", "Posição horizontal %", 0, 100, 50)}
{_slider_lote("pos_y", "Posição vertical %", 0, 100, 50)}
{_liga_lote("remover_bordas", "Detectar e remover bordas em todos", True)}
<label>Cor das bordas / fundo do canvas</label>
<select name="fundo"><option value="cor">Cor sólida</option>
<option value="imagem">Imagem de fundo enviada</option>
<option value="desfocado">Desfocado do vídeo</option>
<option value="preencher">Preencher (corta)</option></select>
<div class="duas"><div><label>Cor do fundo</label>
<input type="color" name="cor_fundo" value="#ffffff"></div>
<div><label>Cor do texto</label>
<input type="color" name="cor_texto" value="#000000"></div></div>
</section>
<section class="painel-aba oculto" data-painel="titulo">
{_liga_lote("headline", "Título no vídeo", True)}
<label>Legendas em lote (1 linha por vídeo, na mesma ordem)</label>
<textarea name="headlines" rows="4" placeholder="Não sei como vivia sem isso&#10;Segundo vídeo, outra headline"></textarea>
<div class="duas"><div><label>Fonte</label><select name="fonte_titulo">
<option value="padrao">Inter (Padrão)</option></select></div>
<div>{_slider_lote("titulo_tamanho", "Tamanho", 16, 72, 35)}</div></div>
<p class="suave">Posicionamento (X e Y). Também pode mover com o mouse no preview.</p>
{_slider_lote("titulo_pos_x", "Posição horizontal (X) %", 0, 100, 50)}
{_slider_lote("titulo_pos_y", "Posição vertical (Y) %", 0, 96, 13)}
{_presets_pos_lote("titulo")}
<div class="duas"><div>{_liga_lote("titulo_contorno", "Aparência: contorno")}</div>
<div>{_liga_lote("titulo_fundo", "Aparência: exibir fundo")}</div></div>
</section>
<section class="painel-aba oculto" data-painel="inferior">
<label>Texto padrão (aplicado em todos)</label>
<input name="rodape" value="link na bio!">
<div class="duas"><div>{_slider_lote("inferior_tamanho", "Tamanho", 16, 72, 35)}</div>
<div><label>Cor do texto inferior</label>
<input type="color" name="inferior_cor" value="#ffffff"></div></div>
{_slider_lote("inferior_pos_x", "Posição horizontal (X) %", 0, 100, 50)}
{_slider_lote("inferior_pos_y", "Posição vertical (Y) % (0 = sobre o vídeo)", 0, 96, 0)}
{_presets_pos_lote("inferior")}
<div class="duas"><div>{_liga_lote("inferior_contorno", "Aparência: contorno", True)}</div>
<div>{_liga_lote("inferior_fundo", "Aparência: exibir fundo")}</div></div>
</section>
<section class="painel-aba oculto" data-painel="overlay">
<h3>Criador de Overlay</h3>
<p class="suave">Personalize e salve até 7 pré-definições. Arraste para
mover ou use o scroll do mouse para redimensionar no preview.</p>
{_liga_lote("perfil", "Overlay de perfil no topo", True)}
<label>Foto de perfil</label>
<input type="file" name="foto_perfil" id="foto-perfil" accept="image/*">
<div class="duas"><div><label>Nome</label>
<input name="nome_perfil" placeholder="Acabei de achar"></div>
<div><label>Usuário (@)</label>
<input name="arroba" placeholder="@acabeideachar"></div></div>
<div class="duas"><div><label>Cor do nome</label>
<input type="color" name="cor_nome" value="#000000"></div>
<div><label>Cor do @</label>
<input type="color" name="cor_arroba" value="#707070"></div></div>
<label>Alinhamento do texto</label>
<select name="alinhamento"><option value="esquerda">Esquerda</option>
<option value="centro">Centro</option>
<option value="direita">Direita</option></select>
<div class="duas"><div><label>Fonte do nome</label>
<select name="fonte"><option value="padrao">Inter (Padrão)</option>
<option value="leve">Leve</option><option value="serifada">Serifada</option>
<option value="mono">Mono</option></select></div>
<div>{_liga_lote("selo", "Mostrar selo azul ao lado do nome", True)}</div></div>
<label>Imagem de fundo (opcional, aba Bordas: imagem de fundo)</label>
<input type="file" name="imagem_fundo" accept="image/*">
{_liga_lote("marca_dagua", "@ marca d'água sobre o vídeo (arraste no preview)")}
<input type="hidden" name="marca_pos_x" value="6">
<input type="hidden" name="marca_pos_y" value="88">
{_slider_lote("marca_tamanho", "Tamanho do @", 18, 72, 34)}
<label>Logo própria (PNG com transparência funciona melhor)</label>
<input type="file" name="logo" id="logo-lote" accept="image/*">
{_slider_lote("logo_tamanho", "Tamanho da logo % da largura", 4, 60, 16)}
{_slider_lote("logo_pos_x", "Logo posição X %", 0, 100, 84)}
{_slider_lote("logo_pos_y", "Logo posição Y %", 0, 100, 8)}
<h4>Pré-definições salvas ({len(presets)}/7)</h4>
{presets_html or '<p class="suave">Nenhuma ainda.</p>'}
<p><input id="preset-nome" placeholder="Nome da pré-definição" style="max-width:280px">
<button type="button" id="salvar-preset" class="botao secundario">Salvar pré-definição</button>
<span class="suave" id="preset-status"></span></p>
</section>
<section class="painel-aba oculto" data-painel="legendas">
{_liga_lote("legendas", "Legenda queimada (headline como legenda)")}
<p class="suave">A headline vira legenda queimada. A descrição do post
usa o título + a transcrição que você fornecer abaixo (ou o .txt/.srt
de mesmo nome dentro da exportação ZIP). Sem IA, custo zero.</p>
<label>Transcrições (1 bloco por vídeo, separados por linha ---)</label>
<textarea name="transcricoes" rows="5" placeholder="Transcrição do primeiro vídeo...&#10;---&#10;Transcrição do segundo..."></textarea>
{_slider_lote("legenda_tamanho", "Tamanho", 16, 64, 30)}
{_slider_lote("legenda_pos_y", "Posição vertical %", 0, 96, 78)}
</section>
<section class="painel-aba oculto" data-painel="extras">
<h3>Canais de destino</h3>
<p class="suave">Repost legítimo nos canais dele: cada linha gera uma
versão com canvas, @, cor de borda/fundo, rodapé e descrição do canal.
Formato: Nome | @arroba | #cor-fundo | rodapé | nome do perfil.
Vazio = só o canal da tela.</p>
<textarea name="canais_destino" rows="3" placeholder="Canal principal | @principal | #ffffff | link na bio! | Nome&#10;Segundo canal | @segundo | #111827 | segue lá | Outro nome"></textarea>
{_liga_lote("anti_duplicidade", "Variações de arquivo (velocidade/espelhar)", False)}
<p class="suave">Transformações opcionais no arquivo dele, sem promessa
de alcance ou de detecção de plataforma.</p>
<label>Velocidade</label><select name="velocidade">
<option value="1.0" selected>Normal</option>
<option value="1.02">1.02x</option>
<option value="1.05">1.05x</option></select>
{_liga_lote("espelhar", "Espelhar vídeos")}
{_liga_lote("limpar_metadados", "Limpador de metadados", True)}
</section>
</div>
<div>
<p class="suave">Preview em tempo real (9:16)</p>
<div id="previa-lote">
<div id="previa-perfil"><span id="previa-foto"></span>
<span><b id="previa-nome">Acabei de achar</b> <span id="previa-selo">✔</span><br>
<span id="previa-arroba">@acabeideachar</span></span></div>
<div id="previa-headline">Não sei como vivia sem isso</div>
<div id="previa-video">vídeo enviado<br><small>arraste · scroll = zoom</small></div>
<div id="previa-rodape">link na bio!</div>
<div id="previa-marca" title="Arraste para posicionar o @">@acabeideachar</div>
<img id="previa-logo" alt="" style="display:none">
</div>
</div>
</div>
<button>Enviar lote e detectar bordas</button></form></div>"""))

            # -- importação oficial dos canais dele -------------------------

            def _garimpo(self, resultados=None, erro=""):
                aviso = f'<div class="erro-msg">{esc(erro)}</div>' if erro else ""
                grade = ""
                if resultados:
                    cards = []
                    for idx, item in enumerate(resultados["itens"]):
                        imagem = (f'<img class="folha" loading="lazy" src="{esc(item["miniatura"])}" alt="">'
                                  if item.get("miniatura", "").startswith("https://") else "")
                        acao = (f'<label><input type="checkbox" name="indices" value="{idx}" checked> Selecionar para importar</label>'
                                if item.get("disponivel") else '<span class="suave">Sem arquivo direto disponível</span>')
                        cards.append(f'<article class="cartao">{imagem}<p><b>{esc(item.get("titulo") or item["tipo"].title())}</b></p><p class="suave">{esc(item.get("descricao", "")[:500])}</p><p><a target="_blank" rel="noopener noreferrer" href="{esc(item["url"])}">Abrir publicação</a></p><p>{esc(item["observacao"])}</p>{acao}</article>')
                    grade = f'<div class="cartao"><h2>Resultados ({len(cards)})</h2><form method="post" action="/garimpo/importar"><input type="hidden" name="token" value="{esc(resultados["token"])}">{"".join(cards)}<label><input type="checkbox" name="autorizo" value="1" required> Confirmo que tenho autorização para baixar e reutilizar os vídeos selecionados.</label><p><button>Importar selecionados para o Editor em lote</button></p></form></div>'
                self._enviar(self._pagina("Garimpo", f"""
<h1>Garimpo de conteúdo</h1>
<p class="suave">Pesquise publicações expostas pela própria página pública, incluindo dados JSON incorporados. Sem API da Meta, login,
cookies, CAPTCHA ou tentativa de contornar bloqueios.</p>
{aviso}
<div class="cartao"><form method="post" action="/garimpo/inspecionar">
<label>Perfil ou @ (uma linha)</label>
<input name="perfil" placeholder="@perfil ou https://www.instagram.com/perfil/">
<p class="suave">No perfil, o sistema também procura vídeos nos dados JSON já incorporados à página pública. Só aparecem os itens que o Instagram entregar no HTML.</p>
<label>Ou cole links individuais, um por linha (até 5)</label>
<textarea name="links" rows="6" placeholder="https://www.instagram.com/reel/..."></textarea>
<button>Pesquisar conteúdo público</button>
</form></div>
{grade}
<div class="cartao"><p><b>Quando não houver arquivo disponível:</b> use upload de vídeos próprios/autorizados
ou ZIP no <a href="/editor-lote">Editor em lote</a>.</p></div>
"""))

            def _garimpo_inspecionar(self, form):
                perfil = (form.get("perfil") or "").strip()
                links = [x.strip() for x in (form.get("links") or "").splitlines() if x.strip()]
                entradas = links if links else ([perfil] if perfil else [])
                if not entradas:
                    return self._garimpo(erro="Informe um perfil ou pelo menos um link.")
                # A consulta é síncrona no handler HTTP. Um teto baixo evita
                # manter a thread ocupada por vários timeouts sequenciais.
                if len(entradas) > 5:
                    return self._garimpo(erro="O limite é de 5 links por pesquisa.")
                resultados, erros = [], []
                for entrada in entradas:
                    try:
                        resultados.extend(painel.garimpo.inspecionar_varios(entrada))
                    except ErroGarimpo as exc:
                        erros.append(f"{entrada}: {exc}")
                if not resultados:
                    return self._garimpo(erro=" | ".join(erros) or "Nenhum resultado.")
                token = os.urandom(16).hex()
                jar = cookies.SimpleCookie(self.headers.get("Cookie", ""))
                sessao = jar["sessao"].value if jar.get("sessao") else ""
                painel.guardar_garimpo_resultados(token, resultados, sessao)
                return self._garimpo({"token": token, "itens": resultados},
                                     erro=" | ".join(erros))

            def _garimpo_importar(self, form):
                if form.get("autorizo") != "1":
                    return self._garimpo(erro="Confirme a autorização de uso dos vídeos.")
                token = form.get("token", "")
                jar = cookies.SimpleCookie(self.headers.get("Cookie", ""))
                sessao = jar["sessao"].value if jar.get("sessao") else ""
                itens = painel.obter_garimpo_resultados(
                    token, sessao, consumir=True)
                if not itens:
                    return self._garimpo(erro="Pesquisa expirada. Faça uma nova consulta.")
                try:
                    indices = indices_garimpo_validos(
                        getattr(self, "_form_todos", {}).get("indices", []), itens)
                except ValueError as exc:
                    return self._garimpo(erro=str(exc))
                cfg = normalizar_config({})
                lote = painel.banco.criar_lote(cfg)
                pasta_lote = os.path.join(painel.pasta_dados, "lotes", lote["id"])
                os.makedirs(pasta_lote, exist_ok=True)
                importados, falhas = [], []
                for idx in indices:
                    item = itens[idx]
                    if not item.get("disponivel"):
                        continue
                    pasta_item = os.path.join(pasta_lote, f"item-{len(importados)+1:02d}")
                    os.makedirs(pasta_item, exist_ok=True)
                    destino = os.path.join(pasta_item, f"garimpo-{idx+1}.mp4")
                    try:
                        painel.garimpo.baixar_video(item, destino)
                        registro = painel.banco.criar_lote_item(
                            lote["id"], len(importados)+1, os.path.basename(destino),
                            destino, headline=(item.get("titulo") or "")[:180],
                            transcricao=item.get("descricao") or "")
                        preparar_item(painel.banco, registro, cfg)
                        importados.append(destino)
                    except Exception as exc:
                        falhas.append(str(exc))
                        shutil.rmtree(pasta_item, ignore_errors=True)
                if not importados:
                    painel.banco.apagar_lote(lote["id"])
                    shutil.rmtree(pasta_lote, ignore_errors=True)
                    return self._garimpo(erro="Nenhum vídeo importado. " +
                                         (" | ".join(falhas) or "A página não expôs mídia direta."))
                return self._redir(f"/editor-lote/{lote['id']}")

            def _novo_lote(self):
                tamanho = int(self.headers.get("Content-Length") or 0)
                limite = int(os.environ.get("LOTE_MAX_BYTES", 2_000_000_000))
                if tamanho > limite:
                    return self._enviar(self._pagina("Erro",
                        '<div class="erro-msg">Upload grande demais.</div>'),
                        codigo=413)
                try:
                    campos, arquivos = analisar_multipart(
                        self.rfile.read(tamanho),
                        self.headers.get("Content-Type", ""))
                except ValueError as exc:
                    return self._enviar(self._pagina("Erro",
                        f'<div class="erro-msg">{esc(exc)}</div>'), codigo=400)
                videos = [(n, d) for n, d in arquivos.get("videos", [])
                          if n.lower().endswith(EXTENSOES_VIDEO)]
                # grade de seleção: índices marcados entram; vazio = todos
                # (compatível com envio sem JS). "nenhum" é bloqueado na tela.
                indices = campos.get("selecionados_indices", "").strip()
                if indices:
                    escolhidos = {int(i) for i in indices.split(",")
                                  if i.strip().isdigit()}
                    videos = [v for i, v in enumerate(videos)
                              if i in escolhidos]
                # exportação oficial dele: ZIP com vídeos e transcrições
                transcricoes_zip = {}
                for nome_zip, dados_zip in arquivos.get("exportacao_zip", []):
                    if not nome_zip.lower().endswith(".zip"):
                        continue
                    try:
                        with zipfile.ZipFile(io.BytesIO(dados_zip)) as z:
                            for info_zip in z.infolist():
                                nome = os.path.basename(info_zip.filename)
                                if not nome or info_zip.is_dir():
                                    continue
                                if info_zip.file_size > limite:
                                    continue
                                if nome.lower().endswith(EXTENSOES_VIDEO):
                                    videos.append((nome, z.read(info_zip)))
                                elif nome.lower().endswith((".txt", ".srt")):
                                    texto = z.read(info_zip).decode(
                                        "utf-8", "replace")
                                    texto = re.sub(
                                        r"^\d+\s*$|^\d{2}:\d{2}:\d{2}.*$",
                                        "", texto, flags=re.M)
                                    transcricoes_zip[
                                        os.path.splitext(nome)[0].lower()] = \
                                        re.sub(r"\n{3,}", "\n\n", texto).strip()
                    except zipfile.BadZipFile:
                        return self._enviar(self._pagina("Erro",
                            '<div class="erro-msg">ZIP de exportação '
                            'inválido.</div>'), codigo=400)
                if not videos:
                    return self._enviar(self._pagina("Erro",
                        '<div class="erro-msg">Envie e selecione pelo '
                        'menos um vídeo (mp4, mov, mkv ou webm), ou a '
                        'exportação oficial em ZIP.</div>'), codigo=400)
                if len(videos) > MAX_VIDEOS_LOTE:
                    return self._enviar(self._pagina("Erro",
                        f'<div class="erro-msg">Máximo de {MAX_VIDEOS_LOTE} '
                        'vídeos por lote.</div>'), codigo=400)
                if "tema" in campos and "cor_fundo" not in campos:
                    campos["cor_fundo"], campos["cor_texto"] = (
                        campos["tema"].split(":") + ["black"])[:2]
                if campos.get("anti") == "ambos":
                    campos["espelhar"] = "1"
                if campos.get("anti") == "nenhum":
                    campos["limpar_metadados"] = "0"
                    campos["anti_duplicidade"] = "0"
                cfg = self._cfg_do_form(campos)
                lote = painel.banco.criar_lote(cfg)
                pasta_lote = os.path.join(painel.pasta_dados, "lotes", lote["id"])
                os.makedirs(pasta_lote, exist_ok=True)
                foto = arquivos.get("foto_perfil") or []
                if foto and foto[0][0].lower().endswith(EXTENSOES_FOTO):
                    caminho_foto = os.path.join(
                        pasta_lote, "perfil" + os.path.splitext(foto[0][0])[1].lower())
                    with open(caminho_foto, "wb") as f:
                        f.write(foto[0][1])
                    painel.banco.atualizar_lote(lote["id"], foto_perfil=caminho_foto)
                fundo_img = arquivos.get("imagem_fundo") or []
                if fundo_img and fundo_img[0][0].lower().endswith(EXTENSOES_FOTO):
                    caminho_fundo = os.path.join(
                        pasta_lote,
                        "fundo" + os.path.splitext(fundo_img[0][0])[1].lower())
                    with open(caminho_fundo, "wb") as f:
                        f.write(fundo_img[0][1])
                    cfg["imagem_fundo"] = caminho_fundo
                    cfg["fundo"] = "imagem"
                    painel.banco.atualizar_lote(
                        lote["id"],
                        config_json=json.dumps(cfg, ensure_ascii=False))
                logo_arq = arquivos.get("logo") or []
                if logo_arq and logo_arq[0][0].lower().endswith(EXTENSOES_FOTO):
                    caminho_logo = os.path.join(
                        pasta_lote,
                        "logo" + os.path.splitext(logo_arq[0][0])[1].lower())
                    with open(caminho_logo, "wb") as f:
                        f.write(logo_arq[0][1])
                    cfg["logo"] = caminho_logo
                    painel.banco.atualizar_lote(
                        lote["id"],
                        config_json=json.dumps(cfg, ensure_ascii=False))
                headlines = (campos.get("headlines") or "").splitlines()
                blocos = re.split(r"(?m)^---\s*$",
                                  campos.get("transcricoes") or "")
                for i, (nome, dados) in enumerate(videos):
                    pasta_item = os.path.join(pasta_lote, f"item-{i+1:02d}")
                    os.makedirs(pasta_item, exist_ok=True)
                    caminho = os.path.join(
                        pasta_item, nome_seguro(nome) +
                        os.path.splitext(nome)[1].lower())
                    with open(caminho, "wb") as f:
                        f.write(dados)
                    transcricao = ""
                    if i < len(blocos) and blocos[i].strip():
                        transcricao = blocos[i].strip()
                    transcricao = transcricao or transcricoes_zip.get(
                        os.path.splitext(nome)[0].lower(), "")
                    item = painel.banco.criar_lote_item(
                        lote["id"], i + 1, nome, caminho,
                        headline=(headlines[i].strip()
                                  if i < len(headlines) else ""),
                        transcricao=transcricao)
                    preparar_item(painel.banco, item, cfg)
                if getattr(self, "_api_json", False):
                    return self._json({"lote_id": lote["id"]})
                return self._redir(f"/editor-lote/{lote['id']}")

            def _lote(self, lote_id):
                lote = painel.banco.obter_lote(lote_id)
                if not lote:
                    return self._enviar("lote não encontrado", codigo=404)
                cfg = json.loads(lote["config_json"] or "{}")
                itens_lote = painel.banco.listar_lote_itens(lote_id)
                prontos = sum(1 for i in itens_lote if i["status"] == "pronto")
                cartoes = ""
                for item in itens_lote:
                    antes = (f'<img class="folha" src="/lote-arquivo/{item["id"]}/antes" '
                             'alt="Antes, com retângulo do corte">'
                             if item["antes"] else '<p class="suave">sem prévia</p>')
                    depois = (f'<img class="folha" src="/lote-arquivo/{item["id"]}/depois" '
                              'alt="Depois de editado">'
                              if item["depois"] else
                              '<p class="suave">aparece depois de processar</p>')
                    baixar = (f'<p><a class="botao secundario" '
                              f'href="/lote-arquivo/{item["id"]}/final">Baixar editado</a></p>'
                              if item["arquivo_final"] else "")
                    variantes = []
                    try:
                        variantes = json.loads(item.get("variantes_json")
                                               or "[]")
                    except ValueError:
                        variantes = []
                    descricao = ""
                    for vi, var in enumerate(variantes):
                        descricao += f"""<label>Descrição · {esc(var.get('canal'))}
{esc(var.get('arroba'))}</label>
<textarea rows="6" readonly id="desc-{item['id']}-{vi}"
style="width:100%">{esc(var.get('descricao'))}</textarea>
<p><button type="button" class="botao secundario copiar-descricao"
data-alvo="desc-{item['id']}-{vi}">Copiar descrição</button>
<a class="botao secundario" href="/lote-arquivo/{item['id']}/variante-{vi}">
Baixar {esc(var.get('canal'))}</a></p>"""
                    if not variantes and item["descricao_post"]:
                        descricao = f"""<label>Descrição do post</label>
<textarea rows="6" readonly id="desc-{item['id']}-0"
style="width:100%">{esc(item['descricao_post'])}</textarea>
<p><button type="button" class="botao secundario copiar-descricao"
data-alvo="desc-{item['id']}-0">Copiar descrição</button></p>"""
                    cartoes += f"""<div class="cartao">
<h3>{item['ordem']}. {esc(item['nome_original'])}</h3>
<p><span class="status {esc(item['status'])}">{esc(item['status'])}</span>
<span class="suave">{esc(item['detalhe_status'])}</span></p>
<div class="duas"><div><h4>Antes (retângulo = corte)</h4>{antes}</div>
<div><h4>Depois</h4>{depois}</div></div>
<label>Headline deste vídeo</label>
<input name="headline_{item['id']}" value="{esc(item['headline'])}">
<label>Transcrição deste vídeo (para a descrição do post)</label>
<textarea name="transcricao_{item['id']}" rows="3">{esc(item.get('transcricao'))}</textarea>
<label>Ajuste manual do corte x,y,largura,altura (vazio = automático)</label>
<input name="crop_{item['id']}" value="{esc(item['crop_manual'])}"
placeholder="ex.: 0,160,640,640">
{baixar}{descricao}</div>"""
                processando = lote["status"] == "processando"
                self._enviar(self._pagina("Editor em lote", f"""
<p><a href="/editor-lote">← voltar para o editor em lote</a></p>
<h1>Lote de edição</h1>
<p><span class="status {esc(lote['status'])}">{esc(lote['status'])}</span>
<span class="suave">{len(itens_lote)} vídeos · {prontos} prontos ·
{esc(lote['detalhe_status'])} · fundo {esc(cfg.get('fundo'))} ·
velocidade {esc(cfg.get('velocidade'))}x · custo US$ 0</span></p>
<form method="post" action="/editor-lote/{lote_id}/limpar"
onsubmit="return confirm('Limpar a fila? Apaga este lote e os arquivos dele.')">
<button class="botao secundario">Limpar fila</button></form>
{'<p class="suave">Processando… atualize a página para acompanhar.</p>' if processando else ''}
<p><a class="botao secundario" href="/editor-lote/{lote_id}/zip">
Baixar lote em ZIP (vídeos + descrições)</a></p>
<form method="post" action="/editor-lote/{lote_id}/processar">
{cartoes}
<button {'disabled' if processando else ''}>Processar todos ({len(itens_lote)} vídeos)</button>
<span class="suave">Headline e ajuste de corte acima valem nesta rodada.</span>
</form>"""))

            def _processar_lote(self, lote_id, form):
                lote = painel.banco.obter_lote(lote_id)
                if not lote:
                    return self._enviar("lote não encontrado", codigo=404)
                if lote["status"] == "processando":
                    return self._redir(f"/editor-lote/{lote_id}")
                for item in painel.banco.listar_lote_itens(lote_id):
                    painel.banco.atualizar_lote_item(
                        item["id"],
                        headline=form.get(f"headline_{item['id']}", item["headline"]),
                        transcricao=form.get(
                            f"transcricao_{item['id']}",
                            item.get("transcricao") or ""),
                        crop_manual=form.get(f"crop_{item['id']}", ""))
                threading.Thread(target=processar_lote,
                                 args=(painel.banco, lote_id),
                                 daemon=True).start()
                return self._redir(f"/editor-lote/{lote_id}")

            def _arquivo_lote(self, item_id, tipo):
                item = painel.banco.obter_lote_item(item_id)
                if not item:
                    return self._enviar("item não encontrado", codigo=404)
                if tipo == "descricao":
                    return self._enviar(item["descricao_post"] or "",
                                        "text/plain; charset=utf-8", extras={
                        "Content-Disposition":
                            'attachment; filename="descricao.txt"'})
                if tipo.startswith("variante-"):
                    try:
                        variantes = json.loads(item.get("variantes_json")
                                               or "[]")
                        var = variantes[int(tipo.split("-")[1])]
                    except (ValueError, IndexError):
                        return self._enviar("variante não encontrada",
                                            codigo=404)
                    caminho = var.get("arquivo") or ""
                    if not caminho or not os.path.exists(caminho):
                        return self._enviar("arquivo não encontrado",
                                            codigo=404)
                    return self._servir_arquivo(
                        caminho, "video/mp4",
                        nome_seguro(item["nome_original"]) + "-" +
                        nome_seguro(var.get("canal"), "canal") + ".mp4")
                caminho = {"antes": item["antes"], "depois": item["depois"],
                           "final": item["arquivo_final"]}[tipo]
                if not caminho or not os.path.exists(caminho):
                    return self._enviar("arquivo não encontrado", codigo=404)
                if tipo == "final":
                    self._servir_arquivo(
                        caminho, "video/mp4",
                        nome_seguro(item["nome_original"]) + "-editado.mp4")
                else:
                    self._servir_arquivo(caminho, "image/jpeg", None)

            def _zip_lote(self, lote_id):
                lote = painel.banco.obter_lote(lote_id)
                if not lote:
                    return self._enviar("lote não encontrado", codigo=404)
                buffer = io.BytesIO()
                with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
                    for item in painel.banco.listar_lote_itens(lote_id):
                        base = f"{item['ordem']:02d}-{nome_seguro(item['nome_original'])}"
                        try:
                            variantes = json.loads(
                                item.get("variantes_json") or "[]")
                        except ValueError:
                            variantes = []
                        if variantes:
                            for var in variantes:
                                pasta_zip = nome_seguro(
                                    var.get("canal"), "principal")
                                if var.get("arquivo") and os.path.exists(
                                        var["arquivo"]):
                                    z.write(var["arquivo"],
                                            f"{pasta_zip}/{base}-editado.mp4")
                                if var.get("descricao"):
                                    z.writestr(
                                        f"{pasta_zip}/{base}-descricao.txt",
                                        var["descricao"])
                            continue
                        if item["arquivo_final"] and os.path.exists(item["arquivo_final"]):
                            z.write(item["arquivo_final"], base + "-editado.mp4")
                        if item["descricao_post"]:
                            z.writestr(base + "-descricao.txt",
                                       item["descricao_post"])
                self._enviar(buffer.getvalue(), "application/zip", extras={
                    "Content-Disposition":
                        'attachment; filename="lote-editado.zip"'})

            def _biblioteca(self):
                caminho = os.path.join(RAIZ, "biblioteca", "catalogo.json")
                with open(caminho, encoding="utf-8") as f:
                    catalogo = json.load(f)
                secoes = ""
                for categoria, itens in catalogo.items():
                    if categoria == "descricao":
                        continue
                    linhas = "".join(
                        f"""<tr><td>{esc(i.get('nome'))}</td><td>{esc(i.get('tipo',''))}</td>
<td>{esc(i.get('origem',''))}</td><td>{esc(i.get('licenca',''))}</td></tr>"""
                        for i in itens)
                    secoes += f"""<div class="cartao"><h2>{esc(categoria)}</h2>
<table><tr><th>Item</th><th>Tipo</th><th>Origem</th><th>Licença</th></tr>{linhas}</table></div>"""
                self._enviar(self._pagina("Biblioteca", f"""
<h1>Biblioteca global</h1><p class="suave">{esc(catalogo['descricao'])}</p>{secoes}"""))

            # -- arquivos ---------------------------------------------------
            def _versao(self, video_id, numero):
                for x in painel.banco.listar_versoes(video_id):
                    if x["numero"] == numero:
                        return x
                return None

            def _arquivo(self, video_id, numero):
                versao = self._versao(video_id, numero)
                if not versao or not os.path.exists(versao["arquivo"]):
                    return self._enviar("arquivo não encontrado", codigo=404)
                self._servir_arquivo(versao["arquivo"], "video/mp4",
                                     f"video-{video_id}-v{numero}.mp4")

            def _folha(self, video_id, numero):
                versao = self._versao(video_id, numero)
                if not versao or not versao["folha"] or not os.path.exists(versao["folha"]):
                    return self._enviar("folha não encontrada", codigo=404)
                self._servir_arquivo(versao["folha"], "image/jpeg", None)

            def _servir_arquivo(self, caminho, tipo, download):
                tamanho = os.path.getsize(caminho)
                inicio, fim = 0, tamanho - 1
                faixa = self.headers.get("Range", "")
                m = re.match(r"bytes=(\d+)-(\d*)", faixa)
                codigo = 200
                if m:
                    inicio = int(m.group(1))
                    fim = int(m.group(2)) if m.group(2) else fim
                    codigo = 206
                self.send_response(codigo)
                self.send_header("Content-Type", tipo)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(fim - inicio + 1))
                if codigo == 206:
                    self.send_header("Content-Range", f"bytes {inicio}-{fim}/{tamanho}")
                if download:
                    self.send_header("Content-Disposition",
                                     f'attachment; filename="{quote(download)}"')
                self.end_headers()
                with open(caminho, "rb") as f:
                    f.seek(inicio)
                    restante = fim - inicio + 1
                    while restante > 0:
                        pedaco = f.read(min(1 << 20, restante))
                        if not pedaco:
                            break
                        self.wfile.write(pedaco)
                        restante -= len(pedaco)

            def _zip_leva(self, leva_id):
                leva = painel.banco.obter_leva(leva_id)
                if not leva:
                    return self._enviar("leva não encontrada", codigo=404)
                buffer = io.BytesIO()
                with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
                    for v in painel.banco.listar_videos(leva_id):
                        atual = painel.banco.versao_atual(v["id"])
                        if atual and os.path.exists(atual["arquivo"]):
                            nome = re.sub(r"[^\w-]+", "-", (v["titulo"] or v["ideia"])[:50])
                            z.write(atual["arquivo"], f"{nome}-v{atual['numero']}.mp4")
                        if v["plano_json"]:
                            z.writestr(f"plano-{v['id']}.json", v["plano_json"])
                self._enviar(buffer.getvalue(), "application/zip", extras={
                    "Content-Disposition":
                        f'attachment; filename="leva-{quote(leva["nome"])}.zip"'})

        return Handler

    def servir(self, host="127.0.0.1", porta=8765):
        servidor = ThreadingHTTPServer((host, porta), self.handler())
        self.fila.iniciar()
        return servidor
