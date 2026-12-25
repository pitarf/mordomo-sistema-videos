"""Painel web server-rendered, só biblioteca padrão do Python.

Escolha de stack: Python stdlib (http.server + sqlite3) roda em qualquer
VPS Ubuntu com `python3 app.py`, sem pip, sem build, sem node_modules.
Para um usuário e fila de um vídeo por vez, isso é mais robusto que
FastAPI/Node: menos peça para quebrar, atualizar e pagar.
"""
import html
import io
import json
import os
import re
import shutil
import threading
import zipfile
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

from .auth import Auth
from .conector import FilaComandos, token_conector_ok
from .db import Banco, agora
from .estilos import (listar_estilos, listar_estilos_info,
                      normalizar_estilo, obter_estilo)
from .fila_agente import (STATUS, FilaAgente, token_ok, validar_folha,
                          validar_video)
from .kit_backend import manifesto as kit_manifesto
from .kit_backend import pacote_zip as kit_pacote_zip
from .galeria_skills import (caminho_poster, caminho_previa, info_previa,
                             listar_galeria, salvar_previa)
from .garimpo import ErroGarimpo, GarimpoOficial
from .instagram_import import ErroInstagram, InstagramImport
from .lote import (EXTENSOES_FOTO, EXTENSOES_MIDIA, EXTENSOES_VIDEO,
                   MAX_VIDEOS_LOTE, canais_para_texto, interpretar_canais,
                   nome_seguro, normalizar_config, preparar_item,
                   processar_lote, texto_transcricao, tipo_midia, validar_midia)
from .transcricao import segmentos_para_srt
from .plano import beats_no_trecho, custo_estimado_credito
from . import vozes as vozes_mod
from .worker import ErroRender, Fila

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def esc(x) -> str:
    return html.escape(str(x or ""), quote=True)


def hora_brt(iso) -> str:
    """Carimbo ISO em UTC para dd/mm hh:mm no horário de Brasília."""
    import datetime as _dt
    try:
        instante = _dt.datetime.fromisoformat(
            str(iso or "").replace("Z", "+00:00"))
    except ValueError:
        return str(iso or "")
    if instante.tzinfo is None:
        instante = instante.replace(tzinfo=_dt.timezone.utc)
    brt = instante.astimezone(
        _dt.timezone(_dt.timedelta(hours=-3)))
    return brt.strftime("%d/%m %H:%M BRT")


CAMPOS_PEDIDO = ("duracao_alvo_s", "formato", "usar_gpu",
                 "voz_provedor", "voz_id", "voz_nome", "voz_modelo",
                 "voz_fallback_piper", "voz_papeis")


def extras_do_form(form) -> dict:
    return {n: form.get(n, "") for n in CAMPOS_PEDIDO
            if form.get(n, "") != ""}


def _params_comando(form) -> dict:
    """Parâmetros do comando administrativo vindos do formulário."""
    tipo = form.get("tipo", "")
    if tipo == "deploy_commit":
        return {"commit": form.get("commit", "")}
    if tipo == "logs_resumidos":
        return {"linhas": form.get("linhas", "100")}
    if tipo == "restart_servico":
        return {"servico": form.get(
            "servico", "novo-sistema-videos.service")}
    return {}


def dinheiro(v) -> str:
    return "—" if v is None else f"US$ {float(v):.2f}"


def botao_info_estilo(estilo_id) -> str:
    """Ícone de info que abre o modal de instruções daquele estilo."""
    estilo = obter_estilo(estilo_id)
    rotulo = esc(f"Como preparar um pedido no estilo {estilo['nome']}")
    return (f'<button type="button" class="info-estilo-btn" '
            f'data-info-estilo="{esc(estilo["id"])}" '
            f'aria-label="{rotulo}" title="{rotulo}">'
            '<span aria-hidden="true">i</span></button>')


def linha_info_estilos() -> str:
    """Um chip por estilo, com o ícone de info ao lado de cada um."""
    chips = "".join(
        f'<span class="estilo-info-chip{" pausado" if not e["ativo"] else ""}">'
        f'<span>{esc(e["nome"])}{" (pausado)" if not e["ativo"] else ""}</span>'
        f'{botao_info_estilo(e["id"])}</span>'
        for e in listar_estilos_info())
    return f'<div class="estilos-info-linha">{chips}</div>'


def modal_info_estilo() -> str:
    """Modal acessível com as instruções de cada estilo, em JSON."""
    dados = json.dumps(listar_estilos_info(), ensure_ascii=False)
    dados = dados.replace("</", "<\\/")
    return f"""
<script type="application/json" id="info-estilos-json">{dados}</script>
<div class="info-estilo-fundo" id="info-estilo-fundo" hidden>
<div class="info-estilo-modal" role="dialog" aria-modal="true"
 aria-labelledby="info-estilo-titulo">
<div class="info-estilo-topo"><div><h2 id="info-estilo-titulo"></h2>
<span class="status" id="info-estilo-pausado" hidden>estilo pausado</span></div>
<button type="button" class="info-estilo-fechar" id="info-estilo-fechar"
 aria-label="Fechar instruções">×</button></div>
<div class="info-estilo-corpo" id="info-estilo-corpo"></div>
</div></div>"""


_MARCADORES_IDEIA = (
    (re.compile(r"regra\s+absurda\s*:", re.I), "Regra absurda"),
    (re.compile(r"onde\s+piora\s*:", re.I), "Onde piora"),
    (re.compile(r"virada\s*:", re.I), "Virada"),
)


def separar_ideia(ideia: str, roteiro: str = ""):
    """Título curto + partes da ideia, para exibição.

    Pedidos antigos vieram com título e prompt juntos no campo ideia
    ("E se...? Regra absurda: ... Onde piora: ... Virada: ...").
    Devolve (titulo, [(rotulo, texto), ...]) sem mexer no pedido.
    """
    texto = (ideia or "").strip()
    fonte = texto
    if not any(rx.search(texto) for rx, _ in _MARCADORES_IDEIA) and \
            roteiro and any(rx.search(roteiro)
                            for rx, _ in _MARCADORES_IDEIA):
        fonte = texto + " " + roteiro.strip()
    achados = []
    for rx, rotulo in _MARCADORES_IDEIA:
        m = rx.search(fonte)
        if m:
            achados.append((m.start(), m.end(), rotulo))
    achados.sort()
    antes = fonte[:achados[0][0]].strip() if achados else fonte
    resto = ""
    if len(antes) > 140 or not achados:
        m = re.search(r"[?.!]\s", antes)
        if m and m.start() < 140:
            resto = antes[m.start() + 1:].strip()
            antes = antes[:m.start() + 1].strip()
    titulo = antes or texto[:120]
    partes = []
    if resto:
        partes.append(("Ideia", resto))
    for i, (_, fim, rotulo) in enumerate(achados):
        limite = achados[i + 1][0] if i + 1 < len(achados) else len(fonte)
        trecho = fonte[fim:limite].strip()
        if trecho:
            partes.append((rotulo, trecho))
    return titulo, partes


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


def _config_transcricao_do_form(banco, lote, form):
    """Ajustes do Preview do canvas enviados ao (re)processar o lote.

    O que o usuário vê no Preview do canvas é o que sai no arquivo:
    nome, @, cor, rodapé, marca, zoom/posição e legenda liga/desliga
    editados na tela do lote gravam na config antes de processar.
    Sem o campo no form, a config gravada continua valendo.
    """
    mudancas = {}
    for campo in ("legenda_sincronizada", "transcrever_audio",
                  "marca_dagua", "perfil", "headline", "selo"):
        if campo in form:
            mudancas[campo] = form.get(campo) == "1"
    for campo in ("nome_perfil", "arroba", "cor_fundo", "cor_texto",
                  "rodape", "marca_cor", "marca_fundo", "fundo", "fonte"):
        if campo in form:
            mudancas[campo] = form.get(campo) or ""
    for campo in ("zoom", "pos_x", "pos_y", "marca_pos_x", "marca_pos_y",
                  "marca_tamanho"):
        if campo in form:
            try:
                mudancas[campo] = int(float(form.get(campo)))
            except (TypeError, ValueError):
                pass
    if form.get("modelo_transcricao") in ("base", "small"):
        mudancas["modelo_transcricao"] = form["modelo_transcricao"]
    if not mudancas or not lote:
        return
    try:
        cfg = json.loads(lote.get("config_json") or "{}")
    except ValueError:
        cfg = {}
    cfg.update(mudancas)
    banco.atualizar_lote(lote["id"], config_json=json.dumps(cfg))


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


def _posicoes_marca_lote():
    posicoes = (
        ("Topo esquerda", "topo", "esquerda"),
        ("Topo centro", "topo", "centro"),
        ("Topo direita", "topo", "direita"),
        ("Meio esquerda", "meio", "esquerda"),
        ("Meio centro", "meio", "centro"),
        ("Meio direita", "meio", "direita"),
        ("Rodapé esquerda", "rodape", "esquerda"),
        ("Rodapé centro", "rodape", "centro"),
        ("Rodapé direita", "rodape", "direita"),
    )
    botoes = "".join(
        f'<button type="button" class="botao secundario posicao-marca" '
        f'data-vertical="{vertical}" data-horizontal="{horizontal}">'
        f'{rotulo}</button>' for rotulo, vertical, horizontal in posicoes)
    return f'<div class="posicoes-marca" aria-label="Posição rápida do @">{botoes}</div>'


class Painel:
    def __init__(self, pasta_dados: str):
        self.pasta_dados = pasta_dados
        os.makedirs(pasta_dados, exist_ok=True)
        self.banco = Banco(os.path.join(pasta_dados, "sistema.db"))
        self.auth = Auth()
        self.fila = Fila(self.banco, pasta_dados)
        self.pedidos = FilaAgente(self.banco.caminho, pasta_dados)
        self.comandos = FilaComandos(self.banco.caminho)
        self.auth.conferir_externo = self.pedidos.conferir_usuario
        self.auth.hash_principal = self.pedidos.hash_senha_principal
        self.auth.versao_sessao_principal = \
            self.pedidos.versao_sessao_principal
        self.instagram = InstagramImport(pasta_dados)
        vozes_mod.configurar_pasta(pasta_dados)
        self.garimpo = GarimpoOficial()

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
                    self._arquivos = _arquivos
                    self._form_todos = {k: [v] for k, v in campos.items()}
                    return campos
                self._arquivos = {}
                self._form_todos = parse_qs(bruto.decode())
                return {k: v[0] for k, v in self._form_todos.items()}

            def _usuario(self):
                jar = cookies.SimpleCookie(self.headers.get("Cookie", ""))
                pedaco = jar.get("sessao")
                login = painel.auth.sessao_usuario(
                    pedaco.value if pedaco else None)
                if not login:
                    return None
                if login == painel.auth.usuario:
                    return {"login": login, "nome": "Admin", "admin": True}
                usuario = painel.pedidos.obter_usuario(login)
                return usuario if usuario and usuario["ativo"] else None

            def _logado(self):
                return self._usuario() is not None

            def _admin(self):
                usuario = self._usuario()
                return bool(usuario and usuario["admin"])

            def _usuarios_admin(self):
                principal = {"login": painel.auth.usuario, "nome": "Admin",
                             "admin": True, "ativo": True, "principal": True,
                             **painel.pedidos.contagens_dono(
                                 painel.auth.usuario)}
                # Pedidos antigos do dono 'admin' contam para o principal.
                if painel.auth.usuario != "admin":
                    extra = painel.pedidos.contagens_dono("admin")
                    principal["perfis"] += extra["perfis"]
                    principal["pedidos"] += extra["pedidos"]
                return [principal] + painel.pedidos.listar_usuarios()

            def _json(self, dados, codigo=200, extras=None):
                return self._enviar(json.dumps(dados, ensure_ascii=False),
                                    "application/json; charset=utf-8",
                                    codigo=codigo, extras=extras)

            def _worker_ok(self):
                return token_ok(self.headers.get("X-Worker-Token"))

            def _sinal(self, acao, padrao="muse-matheus",
                       agente_id="", agente_nome="", perfil_id="",
                       registrar_versao=True):
                identidade = (self.headers.get("X-Mordomo-Identidade")
                              or padrao)
                versao_kit = self.headers.get("X-Mordomo-Kit-Versao", "")
                if versao_kit and registrar_versao:
                    painel.pedidos.registrar_versao_kit(
                        identidade, versao_kit)
                painel.pedidos.registrar_sinal(
                    identidade, acao,
                    agente_id=agente_id or self.headers.get(
                        "X-Mordomo-Agente", ""),
                    agente_nome=agente_nome or self.headers.get(
                        "X-Mordomo-Agente-Nome", ""),
                    perfil_id=perfil_id or self.headers.get(
                        "X-Mordomo-Perfil", ""))

            def _custo(self, form, nome):
                bruto = (form.get(nome) or "").strip()
                if not bruto:
                    return None
                valor = float(bruto.replace(",", "."))
                if valor < 0 or valor > 1000:
                    raise ValueError("custo fora do limite")
                return valor

            def _premium(self, rota):
                # Layout antigo não é fallback (Rafael, 2026-12-22):
                # dist ilegível é erro específico, nunca tela clássica.
                dist = os.path.join(RAIZ, "premium", "web", "dist")
                if rota.startswith("/assets/"):
                    nome = os.path.basename(rota)
                    caminho = os.path.join(dist, "assets", nome)
                    try:
                        with open(caminho, "rb") as f:
                            dados = f.read()
                    except FileNotFoundError:
                        return self._enviar(
                            "arquivo do painel novo não encontrado: "
                            + nome, codigo=404)
                    except OSError as e:
                        return self._enviar(
                            "painel novo ilegível para o serviço "
                            f"({nome}: {e.strerror or e}); confira a "
                            "permissão de premium/, premium/web/ e dist/",
                            codigo=503)
                    tipo = ("text/css" if nome.endswith(".css") else
                            "text/javascript")
                    return self._enviar(dados, tipo)
                indice = os.path.join(dist, "index.html")
                try:
                    with open(indice, "rb") as f:
                        return self._enviar(f.read())
                except OSError as e:
                    return self._enviar(
                        "painel novo indisponível: não consegui ler "
                        "premium/web/dist/index.html "
                        f"({e.strerror or e}); confira a permissão de "
                        "premium/, premium/web/ e dist/ para o usuário "
                        "do serviço.", codigo=503)

            def _api_dashboard(self):
                levas = painel.banco.listar_levas()
                videos = []
                for leva in levas:
                    for v in painel.banco.listar_videos(leva["id"]):
                        versoes = painel.banco.listar_versoes(v["id"])
                        atual = versoes[-1] if versoes else None
                        videos.append({
                            **{k: v.get(k) for k in (
                                "id","leva_id","ideia","roteiro","duracao_s","estilo",
                                "titulo","status","detalhe_status",
                                "custo_estimado","custo_real","custo_ia",
                                "criado_em","descricao_post")},
                            "estilo": normalizar_estilo(v.get("estilo")),
                            "estilo_nome": obter_estilo(v.get("estilo"))["nome"],
                            "leva_nome": leva["nome"],
                            "versao": atual["numero"] if atual else 0,
                            "arquivo_url": (f"/arquivo/{v['id']}/{atual['numero']}"
                                            if atual else None),
                            "folha_url": (f"/folha/{v['id']}/{atual['numero']}"
                                          if atual and atual["folha"] else None),
                        })
                lotes = []
                u_atual = self._usuario() or {}
                for lt in painel.banco.listar_lotes(
                        usuario_id=u_atual.get("login", ""),
                        admin=bool(u_atual.get("admin"))):
                    itens = painel.banco.listar_lote_itens(lt["id"])
                    lotes.append({**{k: lt.get(k) for k in (
                        "id","status","detalhe_status","criado_em")},
                        "config": json.loads(lt["config_json"] or "{}"),
                        "total": len(itens),
                        "prontos": sum(1 for i in itens if i["status"]=="pronto")})
                usuario = self._usuario() or {}
                presets = [{**{k: x.get(k) for k in ("id","nome","criado_em")},
                            "config": json.loads(x["config_json"] or "{}")}
                           for x in painel.banco.listar_presets_overlay(
                               usuario_id=usuario.get("login", ""),
                               admin=bool(usuario.get("admin")))]
                if not usuario.get("admin"):
                    # Comum: só os lotes e presets dele; gerador/levas
                    # seguem admin. Nada de criação de outro usuário.
                    return self._json({
                        "usuario": usuario.get("login", ""),
                        "nome": usuario.get("nome", ""), "admin": False,
                        "levas": [], "videos": [],
                        "estilos": listar_estilos(),
                        "estilos_info": listar_estilos_info(),
                        "lotes": lotes,
                        "presets": presets})
                return self._json({"usuario": usuario.get("login", "admin"),
                                   "nome": usuario.get("nome", "Admin"),
                                   "admin": True,
                                   "levas": levas, "videos": videos,
                                   "estilos": listar_estilos(),
                                   "estilos_info": listar_estilos_info(),
                                   "lotes": lotes, "presets": presets})

            def _lote_visivel(self, lote_id):
                """Lote só do dono; admin vê todos. Legado sem dono: admin."""
                lote = painel.banco.obter_lote(lote_id)
                if not lote:
                    return None
                usuario = self._usuario() or {}
                if usuario.get("admin"):
                    return lote
                dono = (lote.get("usuario_id") or "").strip()
                return lote if dono and dono == usuario.get("login") else None

            def _item_lote_visivel(self, item_id):
                item = painel.banco.obter_lote_item(item_id)
                if not item or not self._lote_visivel(item["lote_id"]):
                    return None
                return item

            def _api_lote(self, lote_id):
                lote = self._lote_visivel(lote_id)
                if not lote:
                    return self._json({"erro":"lote não encontrado"}, 404)
                itens=[]
                for i in painel.banco.listar_lote_itens(lote_id):
                    try: variantes=json.loads(i.get("variantes_json") or "[]")
                    except ValueError: variantes=[]
                    itens.append({**{k:i.get(k) for k in (
                        "id","ordem","nome_original","headline","transcricao",
                        "descricao_post","crop_manual","status","detalhe_status")},
                        "tipo_midia": tipo_midia(i.get("nome_original") or "", caminho=i.get("arquivo_original") or ""),
                        "antes_url": f"/lote-arquivo/{i['id']}/antes" if i["antes"] else None,
                        "depois_url": f"/lote-arquivo/{i['id']}/depois" if i["depois"] else None,
                        "final_url": f"/lote-arquivo/{i['id']}/final" if i["arquivo_final"] else None,
                        "variantes":[{"canal":v.get("canal"),"arroba":v.get("arroba"),
                                      "descricao":v.get("descricao"),
                                      "transcricao":v.get("transcricao"),
                                      "transcricao_status":v.get("transcricao_status"),
                                      "legenda_sincronizada":bool(v.get("legenda_sincronizada")),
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
<nav><a href="/">Levas</a><a href="/pedidos">Pedir vídeo</a><a href="/galeria-skills">Galeria de skills</a><a href="/recados">Recados</a><a href="/conector">Conector</a><a href="/editor-lote">Editor em lote</a><a href="/biblioteca">Biblioteca</a><a href="/usuarios">Usuários</a>
<a href="/sair">Sair</a></nav></header>
<main>{conteudo}</main><script src="/static/app.js"></script></body></html>"""

            def _recuperar_senha(self, token="", erro="", ok=False):
                extras = {"Cache-Control": "no-store",
                          "Referrer-Policy": "no-referrer",
                          "X-Robots-Tag": "noindex, nofollow"}
                if ok:
                    conteudo = """
<div class="cartao" style="max-width:420px;margin:60px auto">
<h2>Senha trocada</h2>
<p>Entre com o usuário admin e a senha nova que você acabou de
definir. Sessões antigas foram encerradas.</p>
<p><a href="/login">Ir para o login</a></p></div>"""
                elif token:
                    aviso = (f'<div class="erro-msg">{esc(erro)}</div>'
                             if erro else "")
                    conteudo = f"""
<div class="cartao" style="max-width:420px;margin:60px auto">
<h2>Definir senha nova</h2>{aviso}
<p>Link de uso único, válido por poucos minutos. Escolha uma senha
forte, com pelo menos 12 caracteres, letras e números. Não reuse
senha que já passou por chat.</p>
<form method="post" action="/recuperar-senha">
<input type="hidden" name="token" value="{esc(token)}">
<label>Senha nova</label>
<input name="senha" type="password" autocomplete="new-password"
 minlength="12" required>
<label>Repita a senha nova</label>
<input name="confirmacao" type="password" autocomplete="new-password"
 minlength="12" required>
<button>Salvar senha nova</button></form></div>"""
                else:
                    conteudo = """
<div class="cartao" style="max-width:420px;margin:60px auto">
<h2>Recuperar senha</h2>
<p>Por segurança, o link de troca não é gerado nesta tela pública.
Peça um link de uso único ao responsável pelo sistema; ele expira em
30 minutos e só funciona uma vez.</p>
<p><a href="/login">Voltar ao login</a></p></div>"""
                return self._enviar(
                    self._pagina("Recuperar senha", conteudo),
                    codigo=400 if erro else 200, extras=extras)

            # -- rotas ------------------------------------------------------
            def do_GET(self):
                rota = urlparse(self.path).path
                if rota == "/static/style.css" or rota == "/static/app.js":
                    caminho = os.path.join(RAIZ, rota.lstrip("/"))
                    tipo = "text/css" if rota.endswith(".css") else "text/javascript"
                    with open(caminho, "rb") as f:
                        return self._enviar(f.read(), tipo)
                # Caminho limpo do painel (Rafael, 2026-12-22): sem #,
                # o servidor entrega o app em qualquer rota de tela e
                # o front lê o caminho. API e arquivos seguem abaixo.
                telas = ("visao", "videos", "novo", "galeria", "perfis",
                         "usuarios", "configuracoes", "lote", "recados")
                if (rota.startswith("/assets/") or rota in ("/", "/login")
                        or rota.strip("/").split("/")[0] in telas):
                    return self._premium(rota)
                # Rotas do layout antigo redirecionam pro equivalente
                # novo (Rafael, 2026-12-22). Arquivo/API seguem abaixo.
                redireciona = {
                    "/classico": "/visao",
                    "/pedidos": "/novo/agente",
                    "/galeria-skills": "/galeria",
                    "/recados": "/recados",
                    "/conector": "/configuracoes",
                    "/editor-lote": "/lote",
                    "/biblioteca": "/videos",
                    "/usuarios": "/usuarios",
                }
                if rota in redireciona:
                    return self._redir(redireciona[rota])
                m = re.fullmatch(r"/leva/[\w-]+", rota)
                if m:
                    return self._redir("/videos")
                m = re.fullmatch(r"/video/([\w-]+)", rota)
                if m:
                    return self._redir(f"/videos/{m.group(1)}")
                m = re.fullmatch(r"/editor-lote/[\w-]+", rota)
                if m and rota not in ("/editor-lote/instagram",
                                      "/editor-lote/garimpo"):
                    return self._redir("/lote")
                if rota == "/recuperar-senha":
                    token = (parse_qs(urlparse(self.path).query)
                             .get("token") or [""])[0]
                    return self._recuperar_senha(token=token)
                if rota == "/sair":
                    return self._redir("/login", {
                        "Set-Cookie": "sessao=; Path=/; Max-Age=0; HttpOnly"})
                if rota in ("/api/worker/kit/manifest",
                            "/api/worker/kit/pacote"):
                    # Atualização do kit pelo próprio mordomo, só com o
                    # token do worker. Sem segredo no pacote, lista
                    # fechada de arquivos em sistema/kit_backend.py.
                    if not self._worker_ok():
                        return self._json({"erro": "token inválido"}, 401)
                    self._sinal("conferiu a versão do kit")
                    try:
                        if rota.endswith("/manifest"):
                            return self._json(kit_manifesto())
                        return self._enviar(
                            kit_pacote_zip(), "application/zip", extras={
                                "Content-Disposition":
                                'attachment; filename="kit-backend.zip"'})
                    except (OSError, ValueError) as e:
                        return self._json({"erro": str(e)}, 500)
                if rota == "/api/fila-agente/resumo":
                    # Só contagens, sem conteúdo: o hook do agente consulta
                    # isto para saber se há pedido esperando. Com token e
                    # identidade, a leitura vira sinal de vida no painel.
                    if self._worker_ok():
                        self._sinal("leu a fila")
                    return self._json(painel.pedidos.resumo())
                if rota.startswith("/api/"):
                    if not self._logado():
                        return self._json({"erro":"não autenticado"}, 401)
                    if rota == "/api/pedidos":
                        usuario = self._usuario()
                        dono = (parse_qs(urlparse(self.path).query)
                                .get("dono") or [""])[0]
                        return self._json({
                            "usuario": usuario,
                            "pedidos": painel.pedidos.listar(
                                usuario_id=usuario["login"],
                                admin=usuario["admin"],
                                dono=dono if usuario["admin"] else None),
                            "estilos": listar_estilos(),
                            "estilos_info": listar_estilos_info(),
                            "perfis": painel.pedidos.listar_perfis(
                                usuario["login"], False),
                            "usuarios": (self._usuarios_admin()
                                         if usuario["admin"] else []),
                            "log_admin": (painel.pedidos.listar_log_admin()
                                          if usuario["admin"] else []),
                            "recados": (painel.pedidos.listar_recados()
                                        if usuario["admin"] else []),
                            "monitoramento": painel.pedidos.monitoramento(
                                admin=usuario["admin"],
                                usuario_id=usuario["login"])})
                    if rota == "/api/galeria-skills":
                        usuario = self._usuario()
                        return self._json({
                            "usuario": usuario,
                            "admin": bool(usuario["admin"]),
                            "skills": listar_galeria(painel.pasta_dados),
                            "perfis": painel.pedidos.listar_perfis(
                                usuario["login"], usuario["admin"])})
                    if rota == "/api/admin/elevenlabs":
                        if not self._admin():
                            return self._json({"erro": "só o admin"}, 403)
                        return self._json(
                            {**vozes_mod.status_chave(),
                             **vozes_mod.estado()})
                    if rota == "/api/vozes":
                        try:
                            return self._json(vozes_mod.listar_vozes())
                        except ValueError as e:
                            return self._json(
                                {**vozes_mod.estado(), "vozes": [],
                                 "aviso": str(e)})
                    if rota == "/api/usuarios":
                        if not self._admin():
                            return self._json({"erro": "só o admin"}, 403)
                        return self._json(
                            {"usuarios": self._usuarios_admin(),
                             "log_admin": painel.pedidos.listar_log_admin()})
                    if rota == "/api/recados":
                        if not self._admin():
                            return self._json({"erro": "só o admin"}, 403)
                        return self._json(
                            {"recados": painel.pedidos.listar_recados()})
                    if rota == "/api/conector":
                        if not self._admin():
                            return self._json({"erro": "só o admin"}, 403)
                        return self._json({
                            "conector": painel.comandos.estado(),
                            "comandos": painel.comandos.listar()})
                    if rota in ("/api/me", "/api/dashboard"):
                        return self._api_dashboard()
                    m = re.fullmatch(r"/api/lotes/([\w-]+)", rota)
                    if m:
                        return self._api_lote(m.group(1))
                    return self._json({"erro":"não encontrado"}, 404)
                if not self._logado():
                    return self._redir("/login")
                if not self._admin() and not (
                        rota.startswith("/pedido-arquivo/") or
                        rota.startswith("/galeria-skill/") or
                        rota.startswith("/lote-arquivo/") or
                        re.fullmatch(r"/editor-lote/[\w-]+/zip", rota)):
                    return self._redir("/novo/agente")
                m = re.fullmatch(r"/galeria-skill/([\w-]+)/video", rota)
                if m:
                    return self._video_galeria(m.group(1))
                m = re.fullmatch(r"/galeria-skill/([\w-]+)/poster", rota)
                if m:
                    return self._poster_galeria(m.group(1))
                m = re.fullmatch(r"/pedido-arquivo/([\w-]+)/(video|folha|previa|capa)", rota)
                if m:
                    return self._arquivo_pedido(m.group(1), m.group(2))
                m = re.fullmatch(r"/leva/([\w-]+)/zip", rota)
                if m:
                    return self._zip_leva(m.group(1))
                if rota == "/editor-lote/instagram":
                    return self._instagram()
                if rota == "/editor-lote/garimpo":
                    return self._garimpo()
                m = re.fullmatch(r"/editor-lote/([\w-]+)/zip", rota)
                if m:
                    return self._zip_lote(m.group(1))
                m = re.fullmatch(r"/lote-arquivo/([\w-]+)/(antes|depois|final|descricao|variante-\d+)", rota)
                if m:
                    return self._arquivo_lote(m.group(1), m.group(2))
                m = re.fullmatch(r"/arquivo/([\w-]+)/(\d+)", rota)
                if m:
                    return self._arquivo(m.group(1), int(m.group(2)))
                m = re.fullmatch(r"/folha/([\w-]+)/(\d+)", rota)
                if m:
                    return self._folha(m.group(1), int(m.group(2)))
                return self._enviar("não encontrado", codigo=404)

            def do_POST(self):
                rota = urlparse(self.path).path
                if rota.startswith("/api/conector/"):
                    return self._conector_api(rota)
                if rota.startswith("/api/worker/"):
                    return self._worker(rota)
                if rota == "/api/lotes/novo":
                    if not self._logado():
                        return self._json({"erro":"não autenticado"}, 401)
                    self._api_json = True
                    return self._novo_lote()
                if rota == "/editor-lote/novo":
                    if not self._logado():
                        return self._redir("/login")
                    return self._novo_lote()
                m_galeria = re.fullmatch(
                    r"/api/admin/galeria-skills/([\w-]+)/previa", rota)
                if m_galeria:
                    if not self._logado():
                        return self._json({"erro": "não autenticado"}, 401)
                    if not self._admin():
                        return self._json({"erro": "só o admin"}, 403)
                    tamanho = int(self.headers.get("Content-Length") or 0)
                    if tamanho > 230 * 1024 * 1024:
                        return self._json({"erro": "envio grande demais"}, 413)
                    campos, arquivos = analisar_multipart(
                        self.rfile.read(tamanho),
                        self.headers.get("Content-Type", ""))
                    video = arquivos.get("video", [(None, b"")])[0][1]
                    try:
                        previa = salvar_previa(
                            painel.pasta_dados, m_galeria.group(1), video,
                            origem=campos.get("origem", ""),
                            enviado_por=(self._usuario() or {}).get(
                                "login", "admin"))
                    except ValueError as e:
                        return self._json({"erro": str(e)}, 400)
                    return self._json({"ok": True, "previa": previa})
                form = self._form()
                if rota == "/recuperar-senha":
                    token = form.get("token", "")
                    if form.get("senha", "") != \
                            form.get("confirmacao", ""):
                        return self._recuperar_senha(
                            token=token,
                            erro="As senhas não conferem. Tente de novo.")
                    try:
                        painel.pedidos.redefinir_senha_principal(
                            token, form.get("senha", ""))
                    except ValueError as e:
                        return self._recuperar_senha(
                            token=token, erro=str(e))
                    return self._recuperar_senha(ok=True)
                if rota == "/api/login":
                    autenticado = painel.auth.autenticar(
                        form.get("usuario", ""), form.get("senha", ""))
                    if autenticado:
                        return self._json(
                            {"ok": True, "usuario": autenticado},
                            extras={"Set-Cookie":
                            f"sessao={painel.auth.cookie_sessao(autenticado['login'])}; Path=/; HttpOnly; SameSite=Lax"})
                    return self._json({"erro":"Usuário ou senha errados."}, 401)
                if rota.startswith("/api/"):
                    if not self._logado():
                        return self._json({"erro":"não autenticado"}, 401)
                    if rota in ("/api/garimpo/buscar", "/api/garimpo/importar", "/api/garimpo/links"):
                        if not self._admin():
                            return self._json({"erro": "só o admin"}, 403)
                        return self._api_garimpo(rota, form)
                    if rota == "/api/logout":
                        return self._json({"ok":True}, extras={
                            "Set-Cookie":"sessao=; Path=/; Max-Age=0; HttpOnly"})
                    if not self._admin() and rota not in (
                            "/api/pedidos", "/api/perfis", "/api/dashboard",
                            "/api/me", "/api/vozes/analisar",
                            "/api/presets") and not re.fullmatch(
                            r"/api/pedidos/[\w-]+/(cancelar|autorizacao|responder|ajuste|vozes)", rota) and not re.fullmatch(
                            r"/api/(lotes/[\w-]+/processar|presets/[\w-]+/apagar)", rota):
                        return self._json({"erro": "só o admin"}, 403)
                    if rota == "/api/pedidos":
                        usuario = self._usuario()
                        try:
                            pedido = painel.pedidos.criar(
                                form.get("ideia", ""), form.get("roteiro", ""),
                                form.get("estilo", ""), extras_do_form(form),
                                form.get("perfil_id", ""),
                                usuario_id=usuario["login"],
                                admin=usuario["admin"])
                        except ValueError as e:
                            return self._json({"erro": str(e)}, 400)
                        return self._json({"pedido": pedido})
                    m_el = re.fullmatch(
                        r"/api/admin/elevenlabs/(salvar|testar|remover)",
                        rota)
                    if m_el:
                        if not self._admin():
                            return self._json({"erro": "só o admin"}, 403)
                        acao = m_el.group(1)
                        try:
                            if acao == "salvar":
                                status = vozes_mod.gravar_chave(
                                    form.get("chave", ""))
                                painel.pedidos.registrar_admin(
                                    self._usuario()["login"],
                                    "elevenlabs_chave_salvar", "elevenlabs",
                                    "write-only pelo painel")
                                return self._json(
                                    {"ok": True, **status})
                            if acao == "remover":
                                status = vozes_mod.remover_chave()
                                painel.pedidos.registrar_admin(
                                    self._usuario()["login"],
                                    "elevenlabs_chave_remover",
                                    "elevenlabs", "")
                                return self._json(
                                    {"ok": True, **status})
                            lista = vozes_mod.listar_vozes(forcar=True)
                            return self._json({
                                "ok": lista["elevenlabs_configurado"]
                                and bool(lista["vozes"]),
                                **vozes_mod.status_chave(),
                                "total_vozes": len(lista["vozes"]),
                                "vozes": [v["nome"]
                                          for v in lista["vozes"]],
                                "aviso": lista.get("aviso", "")})
                        except ValueError as e:
                            return self._json({"erro": str(e)}, 400)
                    if rota == "/api/vozes/analisar":
                        analise = vozes_mod.analisar_roteiro(
                            form.get("roteiro", ""), form.get("ideia", ""),
                            form.get("duracao_alvo_s", ""))
                        return self._json(
                            {**analise, **vozes_mod.estado()})
                    if rota == "/api/usuarios":
                        if not self._admin():
                            return self._json({"erro": "só o admin"}, 403)
                        try:
                            novo = painel.pedidos.criar_usuario(
                                form.get("nome", ""), form.get("login", ""),
                                form.get("senha", ""),
                                admin=form.get("admin") == "1")
                            painel.pedidos.registrar_admin(
                                self._usuario()["login"], "criar_usuario",
                                novo["login"],
                                "admin" if novo["admin"] else "comum")
                        except ValueError as e:
                            return self._json({"erro": str(e)}, 400)
                        return self._json({"usuario": novo,
                                           "usuarios": self._usuarios_admin()})
                    m = re.fullmatch(
                        r"/api/usuarios/([\w.-]+)/(editar|ativo|senha|remover)",
                        rota)
                    if m:
                        if not self._admin():
                            return self._json({"erro": "só o admin"}, 403)
                        quem = self._usuario()["login"]
                        alvo, acao = m.group(1), m.group(2)
                        try:
                            if acao == "editar":
                                resultado = painel.pedidos.editar_usuario(
                                    alvo, nome=form.get("nome"),
                                    admin=(form.get("admin") == "1"
                                           if "admin" in form else None),
                                    quem=quem)
                            elif acao == "ativo":
                                resultado = painel.pedidos.definir_ativo_usuario(
                                    alvo, form.get("ativo") == "1", quem=quem)
                            elif acao == "senha":
                                resultado = painel.pedidos.redefinir_senha_usuario(
                                    alvo, form.get("senha", ""), quem=quem)
                            else:
                                resultado = painel.pedidos.remover_usuario(
                                    alvo, quem=quem,
                                    confirmacao=form.get("confirmacao", ""),
                                    destino=form.get("destino", "transferir"))
                        except ValueError as e:
                            return self._json({"erro": str(e)}, 400)
                        return self._json({"usuario": resultado,
                                           "usuarios": self._usuarios_admin()})
                    if rota == "/api/conector/comandos":
                        if not self._admin():
                            return self._json({"erro": "só o admin"}, 403)
                        try:
                            comando = painel.comandos.criar(
                                form.get("tipo", ""),
                                _params_comando(form), "rafael",
                                form.get("chave_idempotencia", ""))
                        except ValueError as e:
                            return self._json({"erro": str(e)}, 400)
                        return self._json({"comando": comando})
                    if rota == "/api/recados":
                        if not self._admin():
                            return self._json({"erro": "só o admin"}, 403)
                        try:
                            recado = painel.pedidos.enviar_recado(
                                form.get("remetente", "rafael"),
                                form.get("destinatario", ""),
                                form.get("assunto", ""), form.get("texto", ""),
                                form.get("tipo", "recado"),
                                form.get("referencia", ""))
                        except ValueError as e:
                            return self._json({"erro": str(e)}, 400)
                        return self._json({"recado": recado})
                    if rota == "/api/perfis":
                        try:
                            usuario = self._usuario()
                            dono = (form.get("usuario_id", "")
                                    if usuario["admin"]
                                    else usuario["login"])
                            perfil = painel.pedidos.criar_perfil(
                                form.get("nome", ""), form.get("estilo", ""),
                                usuario_id=dono or usuario["login"],
                                agente_nome=form.get("agente_nome", ""))
                        except ValueError as e:
                            return self._json({"erro": str(e)}, 400)
                        return self._json({"perfil": perfil})
                    if rota == "/api/perfis/renomear":
                        usuario = self._usuario()
                        pid = (form.get("perfil_id") or "").strip()
                        novo_nome = (form.get("nome") or "").strip()[:60]
                        if not pid or not novo_nome:
                            return self._json({"erro": "Informe o perfil e o novo nome."}, 400)
                        with painel.pedidos._con() as con:
                            row = con.execute("SELECT usuario_id FROM perfis WHERE id=?", (pid,)).fetchone()
                            if not row:
                                return self._json({"erro": "Perfil não encontrado."}, 404)
                            if not usuario["admin"] and row[0] != usuario["login"]:
                                return self._json({"erro": "Sem permissão para editar este perfil."}, 403)
                            con.execute("UPDATE perfis SET nome=? WHERE id=?", (novo_nome, pid))
                        return self._json({"ok": True})
                    m = re.fullmatch(r"/api/pedidos/([\w-]+)/cancelar", rota)
                    if m:
                        usuario = self._usuario()
                        try:
                            pedido = painel.pedidos.cancelar(
                                m.group(1), usuario["login"],
                                usuario["admin"])
                        except ValueError as e:
                            return self._json({"erro": str(e)}, 400)
                        if not pedido:
                            return self._json({"erro": "pedido não encontrado"}, 404)
                        return self._json({"pedido": pedido})
                    m = re.fullmatch(r"/api/pedidos/([\w-]+)/autorizacao", rota)
                    if m:
                        usuario = self._usuario()
                        decisao = (form.get("decisao") or "").strip().lower()
                        if decisao not in ("aprovar", "nao_aprovar"):
                            return self._json(
                                {"erro": "decisão: aprovar ou nao_aprovar"}, 400)
                        try:
                            pedido = painel.pedidos.responder_autorizacao(
                                m.group(1), decisao == "aprovar",
                                usuario["login"], usuario["admin"])
                        except ValueError as e:
                            return self._json({"erro": str(e)}, 400)
                        if not pedido:
                            return self._json({"erro": "pedido não encontrado"}, 404)
                        return self._json({"pedido": pedido})
                    m = re.fullmatch(r"/api/pedidos/([\w-]+)/responder", rota)
                    if m:
                        usuario = self._usuario()
                        try:
                            pedido = painel.pedidos.responder_etapa(
                                m.group(1), form.get("decisao", ""),
                                form.get("texto", ""), usuario["login"],
                                usuario["admin"])
                        except ValueError as e:
                            return self._json({"erro": str(e)}, 400)
                        if not pedido:
                            return self._json({"erro": "pedido não encontrado"}, 404)
                        return self._json({"pedido": pedido})

                    m = re.fullmatch(r"/api/pedidos/([\w-]+)/ajuste", rota)
                    if m:
                        usuario = self._usuario()
                        try:
                            pedido = painel.pedidos.pedir_ajuste_video(
                                m.group(1), form.get("texto", ""),
                                usuario["login"], usuario["admin"])
                        except ValueError as e:
                            return self._json({"erro": str(e)}, 400)
                        if not pedido:
                            return self._json(
                                {"erro": "pedido não encontrado"}, 404)
                        return self._json({"pedido": pedido})
                    m = re.fullmatch(r"/api/pedidos/([\w-]+)/vozes", rota)
                    if m:
                        # ElevenLabs em duas etapas: usuário confirma
                        # uma voz por papel detectado no roteiro da
                        # skill; pedido volta à fila com prioridade.
                        usuario = self._usuario()
                        try:
                            pedido = painel.pedidos.confirmar_vozes(
                                m.group(1), form.get("papeis", ""),
                                fallback_piper=form.get(
                                    "voz_fallback_piper") in (
                                        "1", "sim", "on", "true"),
                                usuario_id=usuario["login"],
                                admin=usuario["admin"])
                        except ValueError as e:
                            return self._json({"erro": str(e)}, 400)
                        if not pedido:
                            return self._json(
                                {"erro": "pedido não encontrado"}, 404)
                        return self._json({"pedido": pedido})
                    m = re.fullmatch(r"/api/pedidos/([\w-]+)/prioridade",
                                     rota)
                    if m:
                        if not self._admin():
                            return self._json({"erro": "só o admin"}, 403)
                        try:
                            pedido = painel.pedidos.ajustar_prioridade(
                                m.group(1), form.get("direcao", ""),
                                quem=self._usuario()["login"])
                        except ValueError as e:
                            return self._json({"erro": str(e)}, 400)
                        if not pedido:
                            return self._json(
                                {"erro": "pedido não encontrado"}, 404)
                        return self._json({"pedido": pedido})
                    if rota == "/api/levas/nova":
                        return self._json({"leva": painel.banco.criar_leva()})
                    m = re.fullmatch(r"/api/levas/([\w-]+)/video", rota)
                    if m:
                        if not form.get("ideia","").strip():
                            return self._json({"erro":"A ideia é obrigatória."},400)
                        form["legenda"] = form.get("legenda") == "1"
                        duracao = float(form.get("duracao_s") or 60)
                        try:
                            video = painel.banco.criar_video(
                                m.group(1), form,
                                custo_estimado_credito(duracao))
                        except ValueError as e:
                            return self._json({"erro": str(e)}, 400)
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
                    m = re.fullmatch(r"/api/lotes/([\w-]+)/apagar", rota)
                    if m:
                        lote = painel.banco.obter_lote(m.group(1))
                        if not lote:
                            return self._json({"erro": "Lote não encontrado."}, 404)
                        u_atual = self._usuario() or {}
                        if not u_atual.get("admin") and lote.get("usuario_id") != u_atual.get("login"):
                            return self._json({"erro": "Sem permissão para apagar este lote."}, 403)
                        shutil.rmtree(os.path.join(painel.pasta_dados, "lotes", m.group(1)), ignore_errors=True)
                        painel.banco.apagar_lote(m.group(1))
                        return self._json({"ok": True})
                    m = re.fullmatch(r"/api/lotes/([\w-]+)/processar", rota)
                    if m:
                        lote = self._lote_visivel(m.group(1))
                        if not lote:
                            return self._json({"erro":"lote não encontrado"},404)
                        if lote["status"] != "processando":
                            painel.banco.atualizar_lote(
                                m.group(1), status="processando")
                            try:
                                _config_transcricao_do_form(painel.banco, lote, form)
                                arquivos = getattr(self, "_arquivos", {}) or {}
                                for item in painel.banco.listar_lote_itens(m.group(1)):
                                    foto = arquivos.get(f"foto_perfil_{item['id']}") or []
                                    if foto and foto[0][0].lower().endswith(EXTENSOES_FOTO):
                                        pasta_item = os.path.dirname(item["arquivo_original"])
                                        os.makedirs(pasta_item, exist_ok=True)
                                        caminho_foto = os.path.join(
                                            pasta_item,
                                            "perfil" + os.path.splitext(foto[0][0])[1].lower())
                                        with open(caminho_foto, "wb") as f:
                                            f.write(foto[0][1])
                                    painel.banco.atualizar_lote_item(item["id"],
                                        headline=form.get(f"headline_{item['id']}", item["headline"]),
                                        transcricao=form.get(f"transcricao_{item['id']}", item.get("transcricao") or ""),
                                        crop_manual=form.get(f"crop_{item['id']}", ""),
                                        config_json=form.get(f"config_{item['id']}", ""))
                                threading.Thread(target=processar_lote,
                                    args=(painel.banco, m.group(1)), daemon=True).start()
                            except Exception as exc:
                                painel.banco.atualizar_lote(
                                    m.group(1), status="falhou",
                                    detalhe_status=str(exc) or "falha ao iniciar processamento")
                                return self._json({"erro": str(exc) or "falha ao iniciar processamento"}, 500)
                        return self._json({"ok":True})
                    if rota == "/api/presets":
                        return self._salvar_preset(form)
                    m = re.fullmatch(r"/api/presets/([\w-]+)/apagar", rota)
                    if m:
                        usuario = self._usuario() or {}
                        apagou = painel.banco.apagar_preset_overlay(
                            m.group(1), usuario_id=usuario.get("login", ""),
                            admin=bool(usuario.get("admin")))
                        if not apagou:
                            return self._json(
                                {"erro": "pré-definição não encontrada"}, 404)
                        return self._json({"ok":True})
                    return self._json({"erro":"não encontrado"},404)
                if rota == "/login":
                    autenticado = painel.auth.autenticar(
                        form.get("usuario", ""), form.get("senha", ""))
                    if autenticado:
                        return self._redir(
                            "/" if autenticado["admin"] else "/pedidos",
                            {"Set-Cookie":
                            f"sessao={painel.auth.cookie_sessao(autenticado['login'])}; Path=/; HttpOnly; SameSite=Lax"})
                    return self._enviar(self._pagina("Entrar",
                        '<div class="erro-msg">Usuário ou senha errados.</div>'
                        '<p><a href="/login">Tentar de novo</a></p>'), codigo=401)
                if not self._logado():
                    return self._redir("/login")
                usuario = self._usuario()
                if not usuario["admin"] and rota not in (
                        "/pedidos/novo", "/perfis/novo",
                        "/editor-lote/presets") and not re.fullmatch(
                        r"/pedidos/[\w-]+/(cancelar|autorizacao|responder)", rota) and not re.fullmatch(
                        r"/editor-lote/([\w-]+/(processar|limpar)|presets/[\w-]+/apagar)", rota):
                    return self._redir("/pedidos")
                if rota == "/usuarios/novo":
                    try:
                        novo = painel.pedidos.criar_usuario(
                            form.get("nome", ""), form.get("login", ""),
                            form.get("senha", ""),
                            admin=form.get("admin") == "1")
                        painel.pedidos.registrar_admin(
                            usuario["login"], "criar_usuario", novo["login"],
                            "admin" if novo["admin"] else "comum")
                    except ValueError as e:
                        return self._enviar(self._pagina("Usuários",
                            f'<div class="erro-msg">{esc(e)}</div>'
                            '<p><a href="/usuarios">Voltar</a></p>'),
                            codigo=400)
                    return self._redir("/usuarios")
                m = re.fullmatch(
                    r"/usuarios/([\w.-]+)/(editar|ativo|senha|remover)", rota)
                if m:
                    alvo, acao = m.group(1), m.group(2)
                    try:
                        if acao == "editar":
                            painel.pedidos.editar_usuario(
                                alvo, nome=form.get("nome"),
                                admin=form.get("admin") == "1",
                                quem=usuario["login"])
                        elif acao == "ativo":
                            painel.pedidos.definir_ativo_usuario(
                                alvo, form.get("ativo") == "1",
                                quem=usuario["login"])
                        elif acao == "senha":
                            painel.pedidos.redefinir_senha_usuario(
                                alvo, form.get("senha", ""),
                                quem=usuario["login"])
                        else:
                            painel.pedidos.remover_usuario(
                                alvo, quem=usuario["login"],
                                confirmacao=form.get("confirmacao", ""),
                                destino=form.get("destino", "transferir"))
                    except ValueError as e:
                        return self._enviar(self._pagina("Usuários",
                            f'<div class="erro-msg">{esc(e)}</div>'
                            '<p><a href="/usuarios">Voltar</a></p>'),
                            codigo=400)
                    return self._redir("/usuarios")
                if rota == "/pedidos/novo":
                    try:
                        painel.pedidos.criar(form.get("ideia", ""),
                                             form.get("roteiro", ""),
                                             form.get("estilo", ""),
                                             extras_do_form(form),
                                             form.get("perfil_id", ""),
                                             usuario_id=usuario["login"],
                                             admin=usuario["admin"])
                    except ValueError as e:
                        return self._enviar(self._pagina("Pedir vídeo",
                            f'<div class="erro-msg">{esc(e)}</div>'
                            '<p><a href="/pedidos">Voltar</a></p>'), codigo=400)
                    return self._redir("/pedidos")
                m = re.fullmatch(r"/pedidos/([\w-]+)/cancelar", rota)
                if m:
                    try:
                        painel.pedidos.cancelar(m.group(1),
                                                usuario["login"],
                                                usuario["admin"])
                    except ValueError:
                        pass
                    return self._redir("/pedidos")
                m = re.fullmatch(r"/pedidos/([\w-]+)/autorizacao", rota)
                if m:
                    try:
                        painel.pedidos.responder_autorizacao(
                            m.group(1),
                            (form.get("decisao") or "") == "aprovar",
                            usuario["login"], usuario["admin"])
                    except ValueError:
                        pass
                    return self._redir("/pedidos")
                m = re.fullmatch(r"/pedidos/([\w-]+)/responder", rota)
                if m:
                    try:
                        painel.pedidos.responder_etapa(
                            m.group(1), form.get("decisao", ""),
                            form.get("texto", ""), usuario["login"],
                            usuario["admin"])
                    except ValueError:
                        pass
                    return self._redir("/pedidos")
                if rota == "/perfis/novo":
                    try:
                        dono = (form.get("usuario_id", "")
                                if usuario["admin"] else usuario["login"])
                        painel.pedidos.criar_perfil(
                            form.get("nome", ""), form.get("estilo", ""),
                            usuario_id=dono or usuario["login"],
                            agente_nome=form.get("agente_nome", ""))
                    except ValueError as e:
                        return self._enviar(self._pagina("Pedir vídeo",
                            f'<div class="erro-msg">{esc(e)}</div>'
                            '<p><a href="/pedidos">Voltar</a></p>'), codigo=400)
                    return self._redir("/pedidos")
                if rota == "/conector/novo":
                    if not self._admin():
                        return self._redir("/login")
                    try:
                        painel.comandos.criar(
                            form.get("tipo", ""), _params_comando(form),
                            "rafael", form.get("chave_idempotencia", ""))
                    except ValueError as e:
                        return self._enviar(self._pagina(
                            "Conector",
                            f'<div class="cartao"><h2>Não enfileirou</h2>'
                            f'<p>{esc(e)}</p>'
                            '<p><a href="/conector">Voltar</a></p></div>'),
                            codigo=400)
                    return self._redir("/conector")
                if rota == "/recados/novo":
                    try:
                        painel.pedidos.enviar_recado(
                            form.get("remetente", "rafael"),
                            form.get("destinatario", ""),
                            form.get("assunto", ""), form.get("texto", ""),
                            form.get("tipo", "recado"),
                            form.get("referencia", ""))
                    except ValueError as e:
                        return self._enviar(self._pagina("Recados",
                            f'<div class="erro-msg">{esc(e)}</div>'
                            '<p><a href="/recados">Voltar</a></p>'), codigo=400)
                    return self._redir("/recados")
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
                if rota == "/editor-lote/instagram/token":
                    return self._instagram_token(form)
                if rota == "/editor-lote/instagram/desconectar":
                    painel.instagram.desconectar()
                    return self._redir("/editor-lote/instagram")
                if rota == "/editor-lote/instagram/importar":
                    return self._instagram_importar()
                if rota == "/editor-lote/garimpo/buscar":
                    return self._garimpo_buscar(form)
                if rota == "/editor-lote/garimpo/importar":
                    return self._garimpo_importar(form)
                if rota == "/editor-lote/presets":
                    return self._salvar_preset(form)
                m = re.fullmatch(r"/editor-lote/presets/([\w-]+)/apagar", rota)
                if m:
                    painel.banco.apagar_preset_overlay(
                        m.group(1), usuario_id=usuario["login"],
                        admin=bool(usuario["admin"]))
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

            # -- worker do agente (token, sem sessão) -----------------------
            def _worker(self, rota):
                if not self._worker_ok():
                    return self._json({"erro": "token inválido"}, 401)
                tamanho = int(self.headers.get("Content-Length") or 0)
                if tamanho > 230 * 1024 * 1024:
                    return self._json({"erro": "envio grande demais"}, 413)
                if rota == "/api/worker/recuperacao-senha":
                    form = self._form() if tamanho else {}
                    identidade = (form.get("identidade")
                                  or self.headers.get(
                                      "X-Mordomo-Identidade", "")
                                  or "muse-rafael")
                    self._sinal("pediu link de recuperação de senha",
                                identidade)
                    resultado = painel.pedidos.gerar_recuperacao_principal(
                        quem_pediu=identidade)
                    return self._json({"recuperacao": resultado})
                if rota == "/api/worker/kit/versao":
                    form = self._form() if tamanho else {}
                    identidade = (form.get("identidade")
                                  or self.headers.get(
                                      "X-Mordomo-Identidade", "")
                                  or "muse-matheus")
                    registro = painel.pedidos.registrar_versao_kit(
                        identidade, form.get("versao", ""))
                    if not registro:
                        return self._json(
                            {"erro": "identidade ou versão inválida"}, 400)
                    self._sinal("atualizou o kit", registrar_versao=False)
                    return self._json({"kit": painel.pedidos.estado_kit()})
                if rota == "/api/worker/aguardar":
                    # Long polling das contas Muse: espera o retrato
                    # (fila + recados + autorizações) mudar ou o prazo,
                    # em vez de martelar resumo e caixa separados.
                    form = self._form() if tamanho else {}
                    identidade = (form.get("identidade")
                                  or self.headers.get(
                                      "X-Mordomo-Identidade", "")
                                  or "muse-matheus")
                    try:
                        espera = float(form.get("espera_s") or 25)
                    except ValueError:
                        espera = 25
                    espera = max(0, min(30, espera))
                    self._sinal("aguardando novidade (long polling)",
                                identidade)
                    painel.comandos.registrar_caminho(
                        self.headers.get("X-Mordomo-Caminho") or "direto",
                        "ok", f"{identidade} em long polling")
                    retrato = painel.pedidos.estado_aguardar(identidade)
                    assinatura = json.dumps(retrato, sort_keys=True,
                                            ensure_ascii=False)
                    import time as _time
                    prazo = _time.monotonic() + espera
                    mudou = bool(retrato["recados_nao_lidos"]
                                 or retrato["autorizacoes_pendentes"]
                                 or retrato["resumo"]["na_fila"])
                    while not mudou and _time.monotonic() < prazo:
                        _time.sleep(0.5)
                        novo = painel.pedidos.estado_aguardar(identidade)
                        if json.dumps(novo, sort_keys=True,
                                      ensure_ascii=False) != assinatura:
                            retrato, mudou = novo, True
                    return self._json({"mudou": mudou, **retrato})
                if rota == "/api/worker/recuperacao-senha":
                    # Gera link de uso único para o dono definir a senha
                    # do admin principal. Só canal autenticado do worker;
                    # token volta uma vez para quem pediu e nunca é
                    # gravado em log (no banco fica só o hash).
                    form = self._form() if tamanho else {}
                    identidade = (form.get("identidade")
                                  or self.headers.get(
                                      "X-Mordomo-Identidade", "")
                                  or "muse-rafael")
                    self._sinal("pediu link de recuperação de senha",
                                identidade)
                    resultado = painel.pedidos.gerar_recuperacao_principal(
                        quem_pediu=identidade)
                    return self._json({"recuperacao": resultado})
                if rota == "/api/worker/comandos":
                    # Comando administrativo pedido por uma conta Muse
                    # autenticada pelo token do worker. Allowlist fechada,
                    # assinado pelo servidor, registrado quem pediu.
                    form = self._form()
                    identidade = (form.get("identidade")
                                  or self.headers.get(
                                      "X-Mordomo-Identidade", ""))
                    self._sinal("pediu comando administrativo", identidade)
                    painel.comandos.registrar_caminho(
                        self.headers.get("X-Mordomo-Caminho") or "direto",
                        "ok", f"{identidade} pediu comando")
                    try:
                        comando = painel.comandos.criar(
                            form.get("tipo", ""), _params_comando(form),
                            identidade,
                            form.get("chave_idempotencia", ""))
                    except ValueError as e:
                        return self._json({"erro": str(e)}, 400)
                    return self._json({"comando": comando})
                if rota == "/api/worker/comandos/listar":
                    if tamanho:
                        self.rfile.read(tamanho)
                    return self._json({
                        "conector": painel.comandos.estado(),
                        "comandos": painel.comandos.listar()})
                if rota == "/api/worker/vozes/listar":
                    if tamanho:
                        self.rfile.read(tamanho)
                    try:
                        return self._json(vozes_mod.listar_vozes())
                    except ValueError as e:
                        return self._json(
                            {**vozes_mod.estado(), "vozes": [],
                             "aviso": str(e)})
                m_papeis = re.fullmatch(
                    r"/api/worker/pedidos/([\w-]+)/vozes-papeis", rota)
                if m_papeis:
                    # ElevenLabs em duas etapas: agente registra os
                    # papéis do roteiro da skill e para aguardando o
                    # usuário escolher as vozes no painel.
                    form = self._form()
                    try:
                        pedido = painel.pedidos.registrar_papeis_vozes(
                            m_papeis.group(1), form.get("papeis", ""),
                            roteiro=form.get("roteiro", ""))
                    except ValueError as e:
                        return self._json({"erro": str(e)}, 400)
                    if not pedido:
                        return self._json(
                            {"erro": "pedido não encontrado"}, 404)
                    self._sinal(
                        "registrou papéis de voz e parou aguardando "
                        f"escolha no pedido {m_papeis.group(1)}")
                    return self._json({"pedido": pedido})
                m_voz = re.fullmatch(
                    r"/api/worker/pedidos/([\w-]+)/voz", rota)
                if m_voz:
                    # Síntese ElevenLabs no servidor: a chave fica no
                    # env e nunca sai daqui. O worker manda papel e
                    # texto; a voz é a congelada no pedido.
                    form = self._form()
                    pedido = painel.pedidos.obter(m_voz.group(1))
                    if not pedido:
                        return self._json(
                            {"erro": "pedido não encontrado"}, 404)
                    publico = painel.pedidos.publico(pedido)
                    papel = (form.get("papel") or "Narrador").strip()
                    item = next(
                        (i for i in publico["voz"]["papeis"]
                         if i["papel"].lower() == papel.lower()), None)
                    if not item:
                        return self._json({"erro":
                            f"Papel {papel} não está nos papéis de "
                            "vozes deste pedido."}, 400)
                    if item["voz_provedor"] != "elevenlabs":
                        return self._json({"erro":
                            f"{papel} é Piper local neste pedido; "
                            "gere local, sem custo."}, 400)
                    try:
                        audio, meta = vozes_mod.sintetizar(
                            form.get("texto", ""), item["voz_id"],
                            item.get("voz_modelo", ""))
                    except ValueError as e:
                        return self._json({"erro": str(e)}, 400)
                    pasta = os.path.join(painel.pedidos.pasta,
                                         pedido["id"])
                    os.makedirs(pasta, exist_ok=True)
                    nome_arq = ("narracao-" + re.sub(
                        r"[^a-z0-9]+", "-", papel.lower()).strip("-")
                        + ".mp3")
                    with open(os.path.join(pasta, nome_arq), "wb") as f:
                        f.write(audio)
                    registro = painel.pedidos.registrar_uso_voz(
                        pedido["id"], papel, meta,
                        voz_nome=item.get("voz_nome", ""),
                        arquivo=nome_arq)
                    self._sinal(f"gerou narração ElevenLabs ({papel}) "
                                f"do pedido {pedido['id']}")
                    return self._enviar(audio, "audio/mpeg", extras={
                        "X-Voz-Papel": papel,
                        "X-Voz-Caracteres": str(meta["caracteres"]),
                        "X-Voz-Creditos": str(meta["creditos"]),
                        "X-Voz-Custo-USD": str(meta["custo_usd"]),
                        "X-Voz-Registro": registro["id"]})
                m_previa_skill = re.fullmatch(
                    r"/api/worker/galeria-skills/([\w-]+)/previa", rota)
                if m_previa_skill:
                    # Prévia oficial da skill: vídeo gerado na instalação,
                    # enviado pelo back end com o token do worker.
                    campos, arquivos = analisar_multipart(
                        self.rfile.read(tamanho),
                        self.headers.get("Content-Type", ""))
                    video = arquivos.get("video", [(None, b"")])[0][1]
                    identidade = (campos.get("identidade")
                                  or self.headers.get(
                                      "X-Mordomo-Identidade", "")
                                  or "muse-matheus")
                    try:
                        previa = salvar_previa(
                            painel.pasta_dados, m_previa_skill.group(1),
                            video, origem=campos.get("origem", ""),
                            enviado_por=identidade)
                    except ValueError as e:
                        return self._json({"erro": str(e)}, 400)
                    self._sinal(
                        "subiu a prévia de instalação da skill "
                        + m_previa_skill.group(1), identidade)
                    return self._json({"ok": True, "previa": previa})
                if rota == "/api/worker/grade":
                    # Contagens da grade e do preservado, sem conteúdo.
                    if tamanho:
                        self.rfile.read(tamanho)
                    return self._json({
                        "perfis": [{"id": x["id"], "nome": x["nome"],
                                    "estilo": x.get("estilo", ""),
                                    "usuario_id": x.get("usuario_id",
                                                        "admin"),
                                    "ativo": x.get("estilo_ativo", True)}
                                   for x in painel.pedidos
                                   .listar_perfis(admin=True)],
                        "grade": painel.pedidos.estado_grade(),
                        "levas": painel.banco.estado_levas(),
                        "resumo": painel.pedidos.resumo()})
                if rota == "/api/worker/reset-videos":
                    # Reset pedido pelo dono: zera pedidos e vídeos,
                    # preserva perfis, usuários, recados, Editor em
                    # lote e galeria. Backup validado antes é de quem
                    # chama; confirmação literal obrigatória.
                    form = self._form() if tamanho else {}
                    identidade = (form.get("identidade")
                                  or self.headers.get(
                                      "X-Mordomo-Identidade", "")
                                  or "muse-rafael")
                    try:
                        pedidos = painel.pedidos.resetar_pedidos(
                            identidade, form.get("confirmacao", ""))
                        levas = painel.banco.resetar_levas()
                    except ValueError as e:
                        return self._json({"erro": str(e)}, 400)
                    self._sinal("resetou os vídeos do sistema",
                                identidade)
                    return self._json({"ok": True, "pedidos": pedidos,
                                       "levas": levas,
                                       "grade": painel.pedidos
                                       .estado_grade(),
                                       "resumo": painel.pedidos
                                       .resumo()})
                if rota == "/api/worker/criar-pedido":
                    # Cria pedido pela mesma função do painel, como
                    # usuário simulado do dono. Repetir nenhum é o
                    # padrão; voz Piper quando marcada no extras.
                    form = self._form() if tamanho else {}
                    identidade = (form.get("identidade")
                                  or self.headers.get(
                                      "X-Mordomo-Identidade", "")
                                  or "muse-rafael")
                    try:
                        extras = json.loads(form.get("extras") or "{}")
                    except ValueError:
                        return self._json(
                            {"erro": "extras precisa ser JSON válido"},
                            400)
                    try:
                        pedido = painel.pedidos.criar(
                            form.get("ideia", ""),
                            form.get("roteiro", ""),
                            form.get("estilo", ""), extras,
                            form.get("perfil_id", ""),
                            usuario_id=form.get("usuario_id")
                            or "admin", admin=True)
                    except ValueError as e:
                        return self._json({"erro": str(e)}, 400)
                    painel.pedidos.registrar_admin(
                        identidade, "criar_pedido_worker",
                        pedido["id"],
                        f"estilo {pedido.get('estilo', '')}")
                    self._sinal("criou pedido como usuário simulado",
                                identidade)
                    return self._json({"pedido": pedido})
                if rota == "/api/worker/claim":
                    form = self._form() if tamanho else {}
                    agente_id = (form.get("agente_id") or
                                 self.headers.get("X-Mordomo-Agente", ""))
                    perfil_id = (form.get("perfil_id") or
                                 self.headers.get("X-Mordomo-Perfil", ""))
                    agente_nome = (form.get("agente_nome") or
                                   self.headers.get(
                                       "X-Mordomo-Agente-Nome", ""))
                    pedido = painel.pedidos.claim_proximo(
                        agente_id=agente_id, perfil_id=perfil_id,
                        agente_nome=agente_nome)
                    self._sinal(
                        "pegou pedido da fila" if pedido
                        else "leu a fila, nada livre para este agente",
                        agente_id=(pedido or {}).get("agente_chave", "")
                        or agente_id,
                        agente_nome=(pedido or {}).get("agente_nome", "")
                        or agente_nome,
                        perfil_id=(pedido or {}).get("perfil_id", "")
                        or perfil_id)
                    return self._json({"pedido": pedido})
                if rota == "/api/worker/recados":
                    form = self._form()
                    self._sinal("enviou recado",
                                form.get("remetente") or "muse-matheus")
                    try:
                        recado = painel.pedidos.enviar_recado(
                            form.get("remetente", ""),
                            form.get("destinatario", ""),
                            form.get("assunto", ""), form.get("texto", ""),
                            form.get("tipo", "recado"),
                            form.get("referencia", ""),
                            form.get("chave_idempotencia", ""))
                    except ValueError as e:
                        return self._json({"erro": str(e)}, 400)
                    return self._json({"recado": recado})
                if rota == "/api/worker/recados/listar":
                    form = self._form()
                    self._sinal("leu os recados",
                                form.get("destinatario") or "muse-matheus")
                    try:
                        destino = form.get("destinatario") or None
                        quem = (self.headers.get(
                            "X-Mordomo-Identidade", "") or "").strip()
                        recados = painel.pedidos.listar_recados(
                            destino,
                            nao_lidos=form.get("nao_lidos") == "1",
                            # Leitura automática confirmada: só o
                            # próprio destinatário marca como lido ao
                            # listar a caixa; consulta alheia não marca.
                            marcar_lidos=bool(destino and quem == destino))
                    except ValueError as e:
                        return self._json({"erro": str(e)}, 400)
                    return self._json({"recados": recados})
                m = re.fullmatch(
                    r"/api/worker/recados/([\w-]+)/(ler|responder)", rota)
                if m:
                    recado_id, acao = m.group(1), m.group(2)
                    if not painel.pedidos.obter_recado(recado_id):
                        if tamanho:
                            self.rfile.read(tamanho)
                        return self._json({"erro": "recado não encontrado"}, 404)
                    if acao == "ler":
                        if tamanho:
                            self.rfile.read(tamanho)
                        return self._json(
                            {"recado": painel.pedidos.marcar_recado_lido(recado_id)})
                    form = self._form()
                    try:
                        resposta = painel.pedidos.responder_recado(
                            recado_id, form.get("remetente", ""),
                            form.get("texto", ""), form.get("assunto", ""),
                            form.get("tipo", ""),
                            form.get("chave_idempotencia", ""))
                    except ValueError as e:
                        return self._json({"erro": str(e)}, 400)
                    return self._json({"recado": resposta})
                m = re.fullmatch(r"/api/worker/pedidos/([\w-]+)/(status|erro|resultado|solicitacao|evento)", rota)
                if not m:
                    return self._json({"erro": "não encontrado"}, 404)
                pedido_id, acao = m.group(1), m.group(2)
                if not painel.pedidos.obter(pedido_id):
                    return self._json({"erro": "pedido não encontrado"}, 404)
                self._sinal(f"atualizou o pedido {pedido_id}")
                if acao == "resultado":
                    corpo = self.rfile.read(tamanho)
                    try:
                        campos, arquivos = analisar_multipart(
                            corpo, self.headers.get("Content-Type", ""))
                        video = arquivos.get("video", [(None, b"")])[0][1]
                        validar_video(video)
                        folha = arquivos.get("folha", [(None, b"")])[0][1]
                        folha_ext = validar_folha(folha) if folha else ""
                        capa = arquivos.get("capa", [(None, b"")])[0][1]
                        capa_ext = validar_folha(capa) if capa else ""
                        custos = {n: self._custo(campos, n) for n in
                                  ("custo_ia", "custo_gpu", "custo_bolso")}
                    except ValueError as e:
                        return self._json({"erro": str(e)}, 400)
                    try:
                        pedido = painel.pedidos.salvar_resultado(
                            pedido_id, video, folha or None, folha_ext, custos,
                            (campos.get("mensagem") or "")[:500],
                            etapa=(campos.get("etapa") or "final").strip(),
                            capa=capa or None, capa_ext=capa_ext,
                            titulo=campos.get("titulo") or "",
                            descricao=campos.get("descricao") or "")
                    except ValueError as e:
                        return self._json({"erro": str(e)}, 400)
                    return self._json({"pedido": pedido})
                form = self._form()
                if acao == "evento":
                    # Linha do tempo visível: QA reprovou, refazendo
                    # beat, renderizando etc. aparecem no front com
                    # hora, em vez de o pedido parecer parado.
                    try:
                        evento = painel.pedidos.registrar_evento(
                            pedido_id, form.get("tipo", ""),
                            (form.get("descricao") or "")[:500],
                            quem=form.get("quem") or "muse-matheus")
                    except ValueError as e:
                        return self._json({"erro": str(e)}, 400)
                    if not evento:
                        return self._json(
                            {"erro": "pedido não encontrado"}, 404)
                    return self._json(
                        {"evento": evento,
                         "pedido": painel.pedidos.publico(
                             painel.pedidos.obter(pedido_id))})
                if acao == "solicitacao":
                    try:
                        solicitacao = painel.pedidos.atualizar_solicitacao(
                            pedido_id, form.get("estado", ""),
                            form.get("motivo", ""))
                    except ValueError as e:
                        return self._json({"erro": str(e)}, 400)
                    if not solicitacao:
                        return self._json(
                            {"erro": "nenhuma solicitação aberta "
                                     "neste pedido"}, 404)
                    return self._json({"solicitacao": solicitacao,
                                       "pedido": painel.pedidos.publico(
                                           painel.pedidos.obter(pedido_id))})
                if acao == "erro":
                    pedido = painel.pedidos.atualizar(
                        pedido_id, status="erro",
                        mensagem=(form.get("mensagem") or "Falhou ao gerar.")[:500])
                    return self._json({"pedido": pedido})
                status = form.get("status", "")
                if status not in ("aguardando_roteiro",
                                  "aguardando_autorizacao", "gerando",
                                  "conferindo", "aguardando_previa",
                                  "renderizando_final"):
                    return self._json(
                        {"erro": "status do worker inválido"}, 400)
                try:
                    custos = {n: self._custo(form, n) for n in
                              ("custo_ia", "custo_gpu", "custo_bolso")
                              if (form.get(n) or "").strip()}
                except ValueError as e:
                    return self._json({"erro": str(e)}, 400)
                if status in ("aguardando_roteiro", "aguardando_previa"):
                    try:
                        pedido = painel.pedidos.pedir_espera(
                            pedido_id, status,
                            (form.get("texto") or form.get("mensagem")
                             or "")[:20000])
                    except ValueError as e:
                        return self._json({"erro": str(e)}, 400)
                    return self._json({"pedido": pedido})
                if status == "aguardando_autorizacao":
                    try:
                        pedido = painel.pedidos.pedir_autorizacao(
                            pedido_id,
                            (form.get("pergunta")
                             or form.get("mensagem") or "")[:2000])
                    except ValueError as e:
                        return self._json({"erro": str(e)}, 400)
                    return self._json({"pedido": pedido})
                pedido = painel.pedidos.atualizar(
                    pedido_id, status=status,
                    mensagem=(form.get("mensagem") or "")[:500], **custos)
                return self._json({"pedido": pedido})

            def _arquivo_pedido(self, pedido_id, tipo):
                usuario = self._usuario() or {}
                pedido = painel.pedidos.obter(pedido_id)
                if not pedido or (not usuario.get("admin") and
                                  (pedido.get("usuario_id") or "admin")
                                  != usuario.get("login")):
                    return self._enviar("arquivo não encontrado", codigo=404)
                caminho = painel.pedidos.caminho_arquivo(pedido_id, tipo)
                if not caminho:
                    return self._enviar("arquivo não encontrado", codigo=404)
                if tipo in ("video", "previa"):
                    baixar = "baixar=1" in urlparse(self.path).query
                    return self._servir_arquivo(
                        caminho, "video/mp4",
                        f"pedido-{pedido_id}-{tipo}.mp4" if baixar else None)
                tipo_img = ("image/png" if caminho.endswith(".png")
                            else "image/jpeg")
                return self._servir_arquivo(caminho, tipo_img, None)

            def _video_galeria(self, estilo_id):
                try:
                    caminho = caminho_previa(painel.pasta_dados, estilo_id)
                except ValueError:
                    return self._enviar("arquivo não encontrado", codigo=404)
                if not os.path.isfile(caminho):
                    return self._enviar("arquivo não encontrado", codigo=404)
                return self._servir_arquivo(caminho, "video/mp4", None)

            def _poster_galeria(self, estilo_id):
                try:
                    caminho = caminho_poster(painel.pasta_dados,
                                             estilo_id)
                except ValueError:
                    return self._enviar("arquivo não encontrado", codigo=404)
                if not os.path.isfile(caminho):
                    return self._enviar("arquivo não encontrado", codigo=404)
                return self._servir_arquivo(caminho, "image/jpeg", None)

            def _galeria_skills(self):
                cartoes = []
                for s in listar_galeria(painel.pasta_dados):
                    ins = s.get("instrucoes") or {}
                    if s["tem_previa"]:
                        poster = (
                            f' poster="{esc(s["previa_poster_url"])}"'
                            if s.get("previa_poster_url") else "")
                        midia = (
                            f'<video controls preload="metadata" playsinline '
                            f'src="{esc(s["previa_url"])}"{poster} '
                            f'style="width:100%;aspect-ratio:9/16;'
                            f'object-fit:contain;background:#000;'
                            f'border-radius:12px"></video>'
                            f'<p class="suave">'
                            f'{"Prévia oficial de instalação" if s.get("previa_oficial") else "Prova/teste aguardando confirmação do vídeo oficial de instalação"}'
                            f': {esc(s.get("previa_origem_exibicao") or s["previa_origem"])}</p>')
                    else:
                        midia = ('<p class="suave"><b>Aguardando vídeo de '
                                 'instalação</b> desta skill.</p>')
                    gerar = (
                        f'<p><a class="botao" href="/pedidos?novo_estilo='
                        f'{esc(s["id"])}">Gerar nessa skill</a></p>'
                        if s["ativo"] else
                        '<p class="suave"><b>Estilo pausado</b>, sem gerar '
                        'por enquanto.</p>')
                    mandar = "".join(f"<li>{esc(x)}</li>"
                                     for x in ins.get("mandar") or [])
                    cartoes.append(f"""
<article class="cartao" id="skill-{esc(s['id'])}">
<h2>{esc(s['nome'])}{'' if s['ativo'] else ' (pausado)'}</h2>
<p>{esc(s['descricao'])}</p>
{midia}
{gerar}
<h3>O que é a skill</h3><p>{esc(ins.get('resumo') or s['descricao'])}</p>
<h3>Como pedir</h3><ol>{mandar}</ol>
<p class="suave">{esc(ins.get('aprovacao') or '')} {esc(ins.get('custo') or '')}</p>
</article>""")
                conteudo = f"""
<h1>Galeria de skills</h1>
<p class="suave">Cada skill com sua prévia em vídeo, o que ela é e como
pedir: ideia, duração e formato opcionais. A prévia oficial é o
vídeo gerado na instalação; enquanto não é confirmada, aparece a
prova/teste registrada, dizendo isso. Gerar nessa skill já abre o pedido
com o estilo escolhido.</p>
{''.join(cartoes)}
{modal_info_estilo()}"""
                return self._enviar(self._pagina("Galeria de skills",
                                                 conteudo))

            def _pedidos(self):
                _params = parse_qs(urlparse(self.path).query)
                novo_estilo = (_params.get("novo_estilo") or [""])[0]
                opcoes = "".join(
                    f'<option value="{esc(e["id"])}"'
                    f'{" selected" if e["id"] == novo_estilo else ""}>'
                    f'{esc(e["nome"])}'
                    f'{" (padrão)" if e["padrao"] else ""}</option>'
                    for e in listar_estilos())
                usuario = self._usuario()
                perfis = painel.pedidos.listar_perfis(
                    usuario["login"], usuario["admin"])
                _perfil_galeria = next(
                    (pf["id"] for pf in sorted(
                        perfis, key=lambda p: not p.get("padrao"))
                     if pf.get("estilo") == novo_estilo
                     and pf.get("estilo_ativo", True)), "")
                opcoes_perfil = '<option value="">Sem perfil, escolher estilo</option>' + "".join(
                    f'<option value="{esc(pf["id"])}"'
                    f'{" selected" if pf["id"] == _perfil_galeria else ""}>'
                    f'{esc(pf["nome"])}'
                    f' · {esc(pf["estilo_nome"])} · {esc(pf["agente_nome"])}'
                    f'{" (padrão)" if pf["padrao"] else ""}</option>'
                    for pf in perfis if pf.get("estilo_ativo", True))
                lista_perfis = "".join(
                    f'<li><b>{esc(pf["nome"])}</b> · usuário '
                    f'{esc(pf["usuario_id"])} · estilo '
                    f'{esc(pf["estilo_nome"])} · agente '
                    f'<b>{esc(pf["agente_nome"])}</b>'
                    f'{" · estilo pausado" if not pf.get("estilo_ativo", True) else ""} '
                    f'{botao_info_estilo(pf["estilo"])}</li>'
                    for pf in perfis)
                opcoes_dono = ""
                if usuario["admin"]:
                    donos = [{"login": painel.auth.usuario,
                              "nome": "Admin"}] + \
                        painel.pedidos.listar_usuarios()
                    opcoes_dono = ('<label>Usuário dono do perfil</label>'
                        '<select name="usuario_id">' + "".join(
                            f'<option value="{esc(d["login"])}">'
                            f'{esc(d["nome"])} ({esc(d["login"])})</option>'
                            for d in donos) + '</select>')
                params = parse_qs(urlparse(self.path).query)
                def _param(nome):
                    return (params.get(nome) or [""])[0].strip()
                dono_filtro = _param("dono") if usuario["admin"] else ""
                busca = _param("q")
                estilo_filtro = _param("estilo")
                perfil_filtro = _param("perfil")
                etapa_filtro = _param("etapa") or "todos"
                atencao_filtro = _param("atencao") or "todos"
                prioridade_filtro = _param("prioridade") or "todas"
                data_filtro = _param("data") or "todas"
                todos_pedidos = painel.pedidos.listar(
                    usuario_id=usuario["login"], admin=usuario["admin"],
                    dono=dono_filtro or None, limite=500)
                import datetime as _dt
                def _passa(p):
                    extras_txt = " ".join(
                        str(v) for v in (p.get("extras") or {}).values())
                    texto = " ".join(str(x or "") for x in (
                        p["ideia"], p.get("roteiro"), p["estilo_nome"],
                        p.get("perfil_nome"), p.get("agente_nome"),
                        p.get("usuario_id"), p["status_rotulo"],
                        extras_txt)).lower()
                    if busca and not all(
                            t in texto for t in busca.lower().split()):
                        return False
                    if estilo_filtro and p["estilo"] != estilo_filtro:
                        return False
                    chave_perfil = p.get("perfil_id") or "__sem_perfil__"
                    if perfil_filtro and chave_perfil != perfil_filtro:
                        return False
                    esperando = p["status"] in (
                        "aguardando_roteiro", "aguardando_previa",
                        "aguardando_autorizacao")
                    andamento = p["status"] in (
                        "na_fila", "gerando", "conferindo",
                        "renderizando_final")
                    if etapa_filtro == "esperando" and not esperando:
                        return False
                    if etapa_filtro == "andamento" and not andamento:
                        return False
                    if etapa_filtro not in ("todos", "esperando",
                                            "andamento") and \
                            p["status"] != etapa_filtro:
                        return False
                    if atencao_filtro == "atencao" and \
                            not p.get("precisa_atencao"):
                        return False
                    if atencao_filtro == "ok" and p.get("precisa_atencao"):
                        return False
                    if prioridade_filtro == "alta" and \
                            not p.get("prioridade_alta"):
                        return False
                    if prioridade_filtro == "normal" and \
                            p.get("prioridade_alta"):
                        return False
                    dias = {"hoje": 1, "7dias": 7, "30dias": 30}.get(
                        data_filtro, 0)
                    if dias:
                        try:
                            criado = _dt.datetime.fromisoformat(
                                str(p["criado_em"]).replace("Z", "+00:00"))
                            agora = _dt.datetime.now(_dt.timezone.utc)
                            if criado.tzinfo is None:
                                criado = criado.replace(
                                    tzinfo=_dt.timezone.utc)
                            if (agora - criado).total_seconds() > dias * 86400:
                                return False
                        except ValueError:
                            return False
                    return True
                pedidos_filtrados = [p for p in todos_pedidos if _passa(p)]
                # Pastas: estilo -> perfil, com contagem, só do que o
                # usuário pode ver (admin todos, comum só os dele).
                pastas = {}
                for p in todos_pedidos:
                    e = pastas.setdefault(p["estilo"], {
                        "nome": p["estilo_nome"], "total": 0,
                        "atencao": 0, "perfis": {}})
                    e["total"] += 1
                    e["atencao"] += 1 if p.get("precisa_atencao") else 0
                    chave = p.get("perfil_id") or "__sem_perfil__"
                    pf = e["perfis"].setdefault(chave, {
                        "nome": p.get("perfil_nome") or "Sem perfil",
                        "total": 0, "atencao": 0})
                    pf["total"] += 1
                    pf["atencao"] += 1 if p.get("precisa_atencao") else 0
                def _link(**kw):
                    base = {"q": busca, "dono": dono_filtro,
                            "estilo": estilo_filtro, "perfil": perfil_filtro,
                            "etapa": etapa_filtro, "atencao": atencao_filtro,
                            "prioridade": prioridade_filtro,
                            "data": data_filtro}
                    base.update(kw)
                    qs = "&".join(f"{k}={quote(str(v))}"
                                  for k, v in base.items() if v)
                    return "/pedidos" + (f"?{qs}" if qs else "")
                migalhas = (f'<a class="pasta-link'
                            f'{" atual" if not estilo_filtro else ""}" '
                            f'href="{esc(_link(estilo="", perfil=""))}">'
                            f'Todos os vídeos <b>{len(todos_pedidos)}</b></a>')
                if estilo_filtro and estilo_filtro in pastas:
                    migalhas += (
                        ' › <a class="pasta-link'
                        f'{" atual" if not perfil_filtro else ""}" '
                        f'href="{esc(_link(perfil=""))}">'
                        f'{esc(pastas[estilo_filtro]["nome"])} '
                        f'<b>{pastas[estilo_filtro]["total"]}</b></a>')
                    if perfil_filtro:
                        nome_pf = pastas[estilo_filtro]["perfis"].get(
                            perfil_filtro, {}).get("nome", "Perfil")
                        total_pf = pastas[estilo_filtro]["perfis"].get(
                            perfil_filtro, {}).get("total", 0)
                        migalhas += (f' › <span class="pasta-link atual">'
                                     f'{esc(nome_pf)} <b>{total_pf}</b></span>')
                if not estilo_filtro:
                    itens_pasta = "".join(
                        f'<a class="pasta" href="'
                        f'{esc(_link(estilo=eid, perfil=""))}">'
                        f'<span class="pasta-icone">▸</span><span>'
                        f'<b>{esc(e["nome"])}</b><small>{e["total"]} '
                        f'vídeo(s)'
                        + (f' · {e["atencao"]} precisa atenção'
                           if e["atencao"] else "")
                        + '</small></span></a>'
                        for eid, e in sorted(
                            pastas.items(), key=lambda kv: kv[1]["nome"]))
                elif estilo_filtro in pastas:
                    itens_pasta = "".join(
                        f'<a class="pasta'
                        f'{" selecionada" if perfil_filtro == pid else ""}" '
                        f'href="{esc(_link(perfil="" if perfil_filtro == pid else pid))}">'
                        f'<span class="pasta-icone">▸</span><span>'
                        f'<b>{esc(pf["nome"])}</b><small>{pf["total"]} '
                        f'vídeo(s)'
                        + (f' · {pf["atencao"]} precisa atenção'
                           if pf["atencao"] else "")
                        + '</small></span></a>'
                        for pid, pf in sorted(
                            pastas[estilo_filtro]["perfis"].items(),
                            key=lambda kv: kv[1]["nome"]))
                else:
                    itens_pasta = ""
                pastas_html = (
                    '<div class="cartao pastas"><nav class="migalhas">'
                    + migalhas + '</nav><div class="grade-pastas">'
                    + (itens_pasta or '<p class="suave">Nenhuma pasta '
                       'ainda.</p>') + '</div></div>')
                def _opcoes(valores, atual):
                    return "".join(
                        f'<option value="{esc(v)}"'
                        f'{" selected" if v == atual else ""}>{esc(r)}</option>'
                        for v, r in valores)
                opcoes_estilo_f = _opcoes(
                    [("", "Todos os estilos")] + [
                        (eid, f'{e["nome"]} · {e["total"]}')
                        for eid, e in sorted(
                            pastas.items(), key=lambda kv: kv[1]["nome"])],
                    estilo_filtro)
                perfis_f = {}
                for p in todos_pedidos:
                    if estilo_filtro and p["estilo"] != estilo_filtro:
                        continue
                    chave = p.get("perfil_id") or "__sem_perfil__"
                    pf = perfis_f.setdefault(chave, {
                        "nome": p.get("perfil_nome") or "Sem perfil",
                        "total": 0})
                    pf["total"] += 1
                opcoes_perfil_f = _opcoes(
                    [("", "Todos os perfis")] + [
                        (pid, f'{pf["nome"]} · {pf["total"]}')
                        for pid, pf in sorted(
                            perfis_f.items(), key=lambda kv: kv[1]["nome"])],
                    perfil_filtro)
                opcoes_etapa = _opcoes([
                    ("todos", "Todas as etapas"),
                    ("esperando", "Precisa de mim"),
                    ("andamento", "Andando agora"),
                    ("na_fila", "Na fila"),
                    ("aguardando_roteiro", "Aguardando roteiro"),
                    ("aguardando_vozes", "Aguardando vozes"),
                        ("aguardando_autorizacao", "Aguardando autorização"),
                    ("gerando", "Gerando"),
                    ("aguardando_previa", "Aguardando prévia"),
                    ("renderizando_final", "Renderizando final"),
                    ("pronto", "Prontos"), ("erro", "Com erro"),
                    ("cancelado", "Cancelados")], etapa_filtro)
                opcoes_atencao = _opcoes([
                    ("todos", "Atenção: todos"),
                    ("atencao", "Só precisa de atenção"),
                    ("ok", "Sem alerta de atenção")], atencao_filtro)
                opcoes_prioridade = _opcoes([
                    ("todas", "Prioridade: todas"),
                    ("alta", "Só prioridade alta"),
                    ("normal", "Prioridade normal")], prioridade_filtro)
                opcoes_data = _opcoes([
                    ("todas", "Data: todas"),
                    ("hoje", "Últimas 24 horas"),
                    ("7dias", "Últimos 7 dias"),
                    ("30dias", "Últimos 30 dias")], data_filtro)
                opcoes_dono_f = ""
                if usuario["admin"]:
                    opcoes_dono_f = (
                        '<label>Usuário dono</label><select name="dono">'
                        + _opcoes([("", "Todos os usuários")] + [
                            (d["login"], f'{d["nome"]} ({d["login"]})')
                            for d in self._usuarios_admin()], dono_filtro)
                        + '</select>')
                n_filtros = sum(bool(x) for x in (
                    busca, estilo_filtro, perfil_filtro,
                    etapa_filtro != "todos", atencao_filtro != "todos",
                    prioridade_filtro != "todas", data_filtro != "todas",
                    dono_filtro))
                filtros_html = f'''<div class="cartao filtros">
<form method="get" action="/pedidos">
<label>Buscar por título ou palavra</label>
<input name="q" value="{esc(busca)}" placeholder="Ex.: patinete, VOO">
<label>Estilo</label><select name="estilo">{opcoes_estilo_f}</select>
<label>Perfil</label><select name="perfil">{opcoes_perfil_f}</select>
<label>Etapa</label><select name="etapa">{opcoes_etapa}</select>
<label>Precisa de atenção</label><select name="atencao">{opcoes_atencao}</select>
<label>Prioridade</label><select name="prioridade">{opcoes_prioridade}</select>
<label>Data de criação</label><select name="data">{opcoes_data}</select>
{opcoes_dono_f}
<button>Filtrar</button>
{('<a class="botao secundario" href="/pedidos">Limpar filtros (' + str(n_filtros) + ')</a>') if n_filtros else ''}
</form>
<p class="suave" aria-live="polite"><b>{len(pedidos_filtrados)}</b> de {len(todos_pedidos)} vídeo(s){' · ' + str(n_filtros) + ' filtro(s) ativo(s)' if n_filtros else ''}</p>
</div>'''
                cartoes_por_grupo = {}
                for p in pedidos_filtrados:
                    player = (f'<video controls preload="metadata" '
                              f'src="{esc(p["arquivo_url"])}" '
                              f'style="width:100%;max-height:520px;background:#000">'
                              f'</video>') if p["arquivo_url"] else ""
                    folha = (f'<p><img src="{esc(p["folha_url"])}" '
                             f'style="width:100%"></p>') if p["folha_url"] else ""
                    previa = (f'<p><b>Prévia 720p</b></p><video controls '
                              f'preload="metadata" src="{esc(p["previa_url"])}" '
                              f'style="width:100%;max-height:520px;background:#000">'
                              f'</video>') if p.get("previa_url") else ""
                    capa = (f'<p><b>Capa</b></p><p><img src="{esc(p["capa_url"])}" '
                            f'style="width:100%"></p>') if p.get("capa_url") else ""
                    extras = p.get("extras") or {}
                    detalhes = ""
                    if extras:
                        rotulos = {"duracao_alvo_s": "Duração alvo (s)",
                                   "formato": "Formato",
                                   "usar_gpu": "Render (com ou sem GPU)",
                                   "titulo_entrega": "Título",
                                   "descricao_entrega": "Descrição"}
                        itens = "".join(
                            f"<li><b>{esc(rotulos.get(k, k.replace('_', ' ')))}</b>: {esc(v)}</li>"
                            for k, v in extras.items() if v not in ("", None))
                        detalhes = f"<ul>{itens}</ul>" if itens else ""
                    baixar = (f'<p><a href="{esc(p["arquivo_url"])}?baixar=1">Baixar MP4</a></p>'
                              if p["arquivo_url"] else "")
                    cancelar = (f'<form method="post" action="/pedidos/{p["id"]}/cancelar">'
                                f'<button>Cancelar pedido</button></form>'
                                if p["status"] in ("na_fila", "aguardando_roteiro",
                                                   "aguardando_previa",
                                                   "aguardando_autorizacao") else "")
                    autorizacao = ""
                    if p["status"] == "aguardando_autorizacao":
                        autorizacao = (
                            '<div class="cartao autorizacao-box">'
                            '<p><span class="selo-autorizacao">Autorização '
                            'esperando</span></p>'
                            '<h3>Autorização necessária</h3>'
                            f'<p>{esc(p.get("autorizacao_pergunta") or "")}</p>'
                            '<p class="suave">Um clique só: sua decisão fica '
                            'registrada com data e usuário, o pedido volta '
                            'para a fila e o agente recebe o recado '
                            '“eu autorizo”. Sem resposta, o pedido fica '
                            'parado, sem gasto e sem travar a fila.</p>'
                            '<p class="suave limite-autorizacao">Limite '
                            'honesto: se a conta do back end exigir '
                            'autorização direta no chat onde o agente roda, '
                            'a pergunta acima nomeia isso. Este botão '
                            'registra sua decisão no painel, sem fingir que '
                            'destravou lá.</p>'
                            f'<form method="post" action="/pedidos/{p["id"]}/autorizacao" class="acoes-autorizacao">'
                            '<button class="botao-autorizo" name="decisao" '
                            'value="aprovar">Eu autorizo</button> '
                            '<button class="botao-nao-autorizo" name="decisao" '
                            'value="nao_aprovar">Não autorizo</button>'
                            '</form></div>')
                    elif p["status"] in ("aguardando_roteiro",
                                         "aguardando_previa"):
                        etapa = ("Roteiro" if p["status"] == "aguardando_roteiro"
                                 else "Prévia")
                        texto_espera = (p.get("espera_texto") or p.get("roteiro")
                                        or p.get("mensagem") or "")
                        autorizacao = (
                            f'<div class="cartao"><h3>{etapa} aguardando resposta</h3>'
                            f'<p style="white-space:pre-wrap">{esc(texto_espera)}</p>'
                            f'<form method="post" action="/pedidos/{p["id"]}/responder">'
                            '<label>Ajuste pedido (se for pedir ajuste)</label>'
                            '<textarea name="texto" rows="3"></textarea>'
                            '<button name="decisao" value="aprovar">Aprovar</button> '
                            '<button name="decisao" value="pedir_ajuste">Pedir ajuste</button> '
                            '<button name="decisao" value="nao_aprovar">Não aprovar</button>'
                            '</form></div>')
                    elif p.get("autorizacao_resposta"):
                        autorizacao = (
                            '<p class="suave">'
                            f'{"Eu autorizo" if p["autorizacao_resposta"] == "aprovado" else "Não autorizo"}'
                            ' registrado por '
                            f'{esc(p.get("autorizacao_respondido_por") or "")} em '
                            f'{esc(p.get("autorizacao_respondido_em") or "")}</p>')
                    custos = ""
                    if p["status"] == "pronto":
                        custos = (f'<p>IA/API {dinheiro(p["custo_ia"])} · '
                                  f'GPU {dinheiro(p["custo_gpu"])} crédito · '
                                  f'bolso {dinheiro(p["custo_bolso"])}</p>')
                    fila_txt = ""
                    if p.get("posicao_rotulo"):
                        fila_txt = f' · <b>{esc(p["posicao_rotulo"])}</b>'
                        if p.get("prioridade_rotulo"):
                            fila_txt += f' · <b>{esc(p["prioridade_rotulo"])}</b>'
                    etapas_html = "<ol class=\"etapas\">" + "".join(
                        f'<li class="{"feita" if i in (p.get("etapas_concluidas") or []) else "atual" if i == p.get("etapa_indice", 0) else ""}">'
                        f'{"✓" if i in (p.get("etapas_concluidas") or []) else i + 1}. {esc(nome)}</li>'
                        for i, nome in enumerate(p.get("etapas") or [])) + "</ol>"
                    # Linha do tempo visível: última atualização em
                    # destaque e histórico com hora (BRT), para QA
                    # reprovou/refazendo não parecer pedido parado.
                    eventos = list(reversed(
                        p.get("linha_do_tempo") or []))
                    ultimo = p.get("ultimo_evento") or {}
                    tempo_txt = (
                        f"há {p['tempo_parado_min']} min"
                        if p.get("tempo_parado_min") is not None
                        else "")
                    linha_html = (
                        '<div class="cartao linha-do-tempo">'
                        '<h4>Atualizações</h4>'
                        f'<p><b>Último sinal {esc(hora_brt(p.get("ultimo_sinal_em") or p["atualizado_em"]))}'
                        f'{" · " + esc(tempo_txt) if tempo_txt else ""}:</b> '
                        f'{esc(ultimo.get("rotulo") or "")}</p>'
                        '<ol>' + "".join(
                            f'<li><b>{esc(hora_brt(e.get("criado_em")))}</b> '
                            f'{esc(e.get("rotulo") or e.get("tipo"))}'
                            f'{" · " + esc(e.get("descricao")) if e.get("descricao") else ""}</li>'
                            for e in eventos) + '</ol></div>'
                        if eventos else "")
                    mensagem_banner = (
                        ultimo.get("rotulo") or p["mensagem"]
                        if (p.get("mensagem") or "").strip()
                        == (ultimo.get("descricao") or "").strip()
                        and ultimo.get("descricao")
                        else p["mensagem"])
                    titulo_curto, partes_ideia = separar_ideia(
                        p["ideia"], p.get("roteiro") or "")
                    ideia_html = ""
                    if partes_ideia:
                        itens_ideia = "".join(
                            f"<p><b>{esc(r)}:</b> {esc(t)}</p>"
                            for r, t in partes_ideia)
                        ideia_html = (f'<div class="cartao"><h4>Ideia do '
                                      f'vídeo</h4>{itens_ideia}</div>')
                    cartao_html = f"""<div class="cartao"><p class="caminho-pasta"><a href="{esc(_link(estilo=p["estilo"], perfil=""))}">{esc(p["estilo_nome"])}</a>{' › <a href="' + esc(_link(estilo=p["estilo"], perfil=p.get("perfil_id") or "__sem_perfil__")) + '">' + esc(p["perfil_nome"]) + '</a>' if p.get("perfil_nome") else ""}</p><h3>{esc(titulo_curto)}</h3>
<p><b>{esc(p.get("status_exibicao") or p["status_rotulo"])}</b>{' <span class="selo-autorizacao">Autorização esperando</span>' if p["status"] == "aguardando_autorizacao" else ""}{fila_txt} · usuário {esc(p["usuario_id"])} · {esc(p["estilo_nome"])}{' · perfil ' + esc(p["perfil_nome"]) if p.get("perfil_nome") else ""}
                    + (f' · agente {esc(p["agente_nome"])}' if p.get("agente_nome") else "")
                    + f' · {esc(p["criado_em"])}</p>
{etapas_html}<p class="suave">{esc(mensagem_banner)} <b>Etapa atual: {esc(p.get("etapa_nome") or "")}.</b> {esc(p.get("proximo_passo") or "")} Última atualização {esc(hora_brt(p["atualizado_em"]))}.</p>{linha_html}{ideia_html}{autorizacao}{detalhes}{previa}{player}{capa}{folha}{custos}{baixar}{cancelar}</div>"""
                    grupo = (p["estilo_nome"],
                             p.get("perfil_nome") or "Sem perfil")
                    cartoes_por_grupo.setdefault(grupo, []).append(cartao_html)
                cartoes = "".join(
                    f'<section class="grupo-pasta"><h3>{esc(e)} › {esc(pf)} '
                    f'<span class="suave">{len(itens)} vídeo(s)</span></h3>'
                    + "".join(itens) + "</section>"
                    for (e, pf), itens in sorted(cartoes_por_grupo.items()))
                conteudo = f"""
<h1>Pedir vídeo</h1>
<p class="suave">Quem gera é o agente Muse, com as skills e conferência
frame a frame. Não é instantâneo: o agente pega o pedido em poucos minutos
e leva mais alguns para gerar e conferir. Um vídeo por vez, na ordem da fila.</p>
<div class="cartao"><form method="post" action="/pedidos/novo">
<label>Perfil da conta ou canal</label>
<select name="perfil_id">{opcoes_perfil}</select>
<p class="suave">O perfil só diz qual skill roda e qual agente pega o
pedido. Quem manda é a skill com a ideia deste pedido.</p>
<ul>{lista_perfis}</ul>
<label>Em qual estilo é para montar?</label>
<select name="estilo" id="estilo-pedido" onchange="document.getElementById('campos-estilo').style.display=(this.value==='roblox-e-se'||this.value==='animacao-pixel-art'||this.value==='sociedade-simulada'||this.value==='cidade-absurda'||this.value==='palito-a4-acolhedor'||this.value==='palito-b6-meme'||this.value==='conto-da-regra'||this.value==='palito-a1-preto-e-branco'||this.value==='palito-a2-pop-moderno'||this.value==='palito-b3-tv-retro'||this.value==='palito-b5-explicador')?'block':'none'">{opcoes}</select>
{linha_info_estilos()}
<label>Título ou ideia do vídeo (obrigatória)</label>
<textarea name="ideia" rows="3" maxlength="500" required
 placeholder="E se a vida tivesse lag?"></textarea>
<label>Prompt ou roteiro (no Roblox: regra absurda, onde piora e a virada)</label>
<textarea name="roteiro" rows="6" maxlength="20000"></textarea>
<label>Render do vídeo</label>
<select name="usar_gpu">
<option value="sem" selected>Sem GPU (local, custo zero)</option>
<option value="com">Com GPU (mais rápido, custo controlado por vídeo)</option>
</select>
<p class="suave">Com GPU: só o render pesado/final usa GPU de verdade, com teste curto medido antes e custo separado deste vídeo. Sem GPU: nada de GPU paga neste pedido.</p>
<fieldset><legend>Vozes do vídeo</legend>
<p class="suave">O servidor analisa o roteiro e separa narrador e cada
personagem com fala. No painel premium dá para escolher a voz de cada
papel com prévia; aqui vale a voz geral abaixo para todos os papéis.
Piper é local e gratuito. ElevenLabs cobra por caractere, com custo
estimado no pedido e custo real registrado por fala.</p>
<label>Provedor da voz</label><select name="voz_provedor">
<option value="" selected>A skill decide (voz padrão dela)</option>
<option value="piper">Piper local (gratuito)</option>
<option value="elevenlabs">ElevenLabs (pago por caractere)</option></select>
<label>Nome da voz ElevenLabs</label><input name="voz_nome" maxlength="120">
<label>ID da voz ElevenLabs</label><input name="voz_id" maxlength="80">
<label><input type="checkbox" name="voz_fallback_piper" value="1">
Se a ElevenLabs falhar, pode usar Piper declarando no status</label>
</fieldset>
<div id="campos-estilo">
<p class="suave">Só a ideia é obrigatória. Duração e formato são
opcionais: vazio, a skill decide.</p>
<label>Duração alvo em segundos (opcional)</label>
<input type="number" name="duracao_alvo_s" min="5" max="3600" placeholder="A skill decide">
<label>Formato (opcional, só onde a skill aceita)</label>
<select name="formato"><option value="" selected>A skill decide</option>
<option value="9:16">9:16</option><option value="16:9">16:9</option></select>
</div>
<button>Pedir vídeo</button></form></div>
<div class="cartao"><h2>Novo perfil com agente próprio</h2>
<p class="suave">Perfil é só nome, estilo e agente dedicado. Quem
decide o resto é a skill.</p>
<form method="post" action="/perfis/novo">
{opcoes_dono}
<label>Nome do perfil</label><input name="nome" maxlength="120" required
 placeholder="Roblox conta 2">
<label>Nome do agente deste perfil</label>
<input name="agente_nome" maxlength="120"
 placeholder="Agente Roblox conta 2">
<label>Estilo</label><select name="estilo">{opcoes}</select>
{linha_info_estilos()}
<button>Criar perfil e agente</button></form></div>
<h2>Pedidos por pasta</h2>
{pastas_html}
{filtros_html}
{cartoes or ('<p class="suave">Nenhum vídeo bate com essa combinação de pasta e filtros. <a href="/pedidos">Limpar filtros</a></p>' if todos_pedidos else '<p class="suave">Nenhum pedido ainda.</p>')}
{modal_info_estilo()}
<script>setInterval(function(){{var a=document.activeElement;if(!a||!['TEXTAREA','INPUT','SELECT'].includes(a.tagName))location.reload()}},15000)</script>"""
                return self._enviar(self._pagina("Pedir vídeo", conteudo))

            def _usuarios(self):
                cartoes = ""
                for u in self._usuarios_admin():
                    cabeca = (f'<h3>{esc(u["nome"])} · login '
                              f'{esc(u["login"])}'
                              f'{" · admin" if u["admin"] else ""}'
                              f'{" · ativo" if u["ativo"] else " · desativado"}'
                              f'</h3><p class="suave">{u["perfis"]} perfil(is) · '
                              f'{u["pedidos"]} pedido(s) · '
                              f'<a href="/pedidos?dono={esc(u["login"])}">'
                              f'ver gerações</a></p>')
                    if u.get("principal"):
                        cartoes += (f'<div class="cartao">{cabeca}'
                                    '<p class="suave">Admin principal: não é '
                                    'removido nem desativado por aqui.</p>'
                                    '</div>')
                        continue
                    cartoes += f"""<div class="cartao">{cabeca}
<form method="post" action="/usuarios/{esc(u["login"])}/editar">
<label>Nome</label><input name="nome" value="{esc(u["nome"])}" maxlength="120" required>
<label>Admin também?</label><select name="admin">
<option value="0"{" selected" if not u["admin"] else ""}>Não, usuário comum</option>
<option value="1"{" selected" if u["admin"] else ""}>Sim, admin</option></select>
<button>Salvar</button></form>
<form method="post" action="/usuarios/{esc(u["login"])}/ativo">
<button name="ativo" value="{0 if u["ativo"] else 1}">{"Desativar (não entra, pedidos param na fila)" if u["ativo"] else "Reativar"}</button></form>
<form method="post" action="/usuarios/{esc(u["login"])}/senha">
<label>Nova senha</label>
<input name="senha" type="password" required autocomplete="new-password">
<button>Redefinir senha</button></form>
<form method="post" action="/usuarios/{esc(u["login"])}/remover">
<label>Remover usuário: digite o login {esc(u["login"])} para confirmar</label>
<input name="confirmacao" required autocomplete="off">
<label>O que acontece com perfis e pedidos dele?</label>
<select name="destino">
<option value="transferir">Transferir para mim (admin)</option>
<option value="apagar">Apagar perfis, pedidos e arquivos dele</option></select>
<button>Remover usuário</button></form></div>"""
                log = "".join(
                    f'<li>{esc(l["criado_em"])} · {esc(l["quem"])} · '
                    f'{esc(l["acao"])} · {esc(l["alvo"])}'
                    f'{" · " + esc(l["detalhe"]) if l["detalhe"] else ""}</li>'
                    for l in painel.pedidos.listar_log_admin())
                conteudo = f"""
<h1>Usuários</h1>
<p class="suave">Cada usuário entra com o login dele e vê só as gerações,
perfis e agentes dele. O admin vê todos, cria, edita, ativa, desativa,
redefine senha e remove. Usuário desativado não entra e os pedidos dele
param de ir para a fila, sem apagar nada. Senha só nesta tela, nunca em
chat, recado ou log.</p>
<div class="cartao"><h2>Novo usuário</h2>
<form method="post" action="/usuarios/novo">
<label>Nome</label><input name="nome" maxlength="120" required>
<label>Login</label><input name="login" maxlength="40" required
 autocomplete="off">
<label>Senha inicial</label>
<input name="senha" type="password" required autocomplete="new-password">
<label>Admin também?</label><select name="admin">
<option value="0" selected>Não, usuário comum</option>
<option value="1">Sim, admin</option></select>
<button>Criar usuário</button></form></div>
<h2>Gerenciar usuários</h2>
{cartoes}
<h2>Registro de administração</h2>
<ul>{log or '<li>Nada registrado ainda.</li>'}</ul>"""
                return self._enviar(self._pagina("Usuários", conteudo))

            def _conector_api(self, rota):
                """Executor na VPS: polling de saída com token próprio."""
                if not token_conector_ok(
                        self.headers.get("X-Conector-Token")):
                    return self._json({"erro": "token inválido"}, 401)
                tamanho = int(self.headers.get("Content-Length") or 0)
                form = self._form() if tamanho else {}
                identidade = (form.get("identidade")
                              or self.headers.get(
                                  "X-Conector-Identidade", "")
                              or "conector-vps")
                if rota == "/api/conector/heartbeat":
                    try:
                        pendentes = int(form.get("pendentes_locais") or 0)
                    except ValueError:
                        pendentes = 0
                    painel.comandos.registrar_caminho(
                        form.get("caminho") or "direto", "ok",
                        form.get("detalhe", ""))
                    return self._json({"conector": painel.comandos.heartbeat(
                        identidade, form.get("estado_circuito", "fechado"),
                        form.get("ultimo_erro", ""), pendentes,
                        form.get("versao", ""))})
                if rota == "/api/conector/poll":
                    try:
                        espera = float(form.get("espera_s") or 25)
                    except ValueError:
                        espera = 25
                    painel.comandos.heartbeat(identidade)
                    painel.comandos.registrar_caminho(
                        form.get("caminho") or "direto", "ok",
                        "executor buscando comandos")
                    comando = painel.comandos.aguardar_comando(
                        identidade, espera)
                    return self._json({"comando": comando})
                m = re.fullmatch(
                    r"/api/conector/comandos/([\w-]+)/resultado", rota)
                if m:
                    try:
                        resultado = json.loads(
                            form.get("resultado") or "{}")
                    except ValueError:
                        return self._json(
                            {"erro": "resultado precisa ser JSON"}, 400)
                    try:
                        comando = painel.comandos.registrar_resultado(
                            m.group(1), form.get("ok") == "1", resultado,
                            form.get("erro", ""))
                    except ValueError as e:
                        return self._json({"erro": str(e)}, 404)
                    return self._json({"comando": comando})
                return self._json({"erro": "não encontrado"}, 404)

            def _conector(self):
                estado = painel.comandos.estado()
                sinais = ""
                for s in estado["sinais"]:
                    sinais += f"""<div class="cartao"><h3>{esc(s["identidade"])}</h3>
<p>Última comunicação: <b>{esc(s["ultimo_heartbeat_em"])}</b>
({esc(s["segundos_desde"])}s atrás) · {"online" if s["online"] else "sem sinal"}
· circuito {esc(s["estado_circuito"])} · versão {esc(s["versao"])}
· pendentes locais {esc(s["pendentes_locais"])}</p>
{f'<p class="suave">{esc(s["ultimo_erro"])}</p>' if s["ultimo_erro"] else ""}</div>"""
                if not sinais:
                    sinais = ('<div class="cartao"><p>Nenhum conector '
                              'comunicou ainda. Se o serviço estiver '
                              'instalado, ele aparece aqui sozinho no '
                              'primeiro heartbeat.</p></div>')
                caminhos_html = "".join(
                    f'<div class="cartao"><h3>Caminho {esc(c["caminho"])}'
                    f'{" · ativo" if estado["caminho_ativo"] == c["caminho"] else ""}</h3>'
                    f'<p>Última comunicação: <b>'
                    f'{esc(c["ultima_comunicacao_em"] or "nunca")}</b> · '
                    f'{"online" if c["online"] else "sem sinal recente"} · '
                    f'{esc(c["detalhe"])}</p></div>'
                    for c in estado["caminhos"])
                opcoes = "".join(
                    f'<option value="{esc(k)}">{esc(v)}</option>'
                    for k, v in estado["tipos"].items())
                cartoes = ""
                for c in painel.comandos.listar():
                    resultado = ""
                    if c.get("resultado"):
                        resultado = (f'<pre style="white-space:pre-wrap">'
                                     f'{esc(json.dumps(c["resultado"], ensure_ascii=False, indent=1)[:3000])}</pre>')
                    erro = (f'<p><b>Erro:</b> {esc(c["erro"])}</p>'
                            if c["erro"] else "")
                    cartoes += f"""<div class="cartao"><h3>{esc(c["rotulo"])}
· {esc(c["estado"])}</h3>
<p>Pedido por <b>{esc(c["quem"])}</b> em {esc(c["criado_em"])} ·
tentativas {esc(c["tentativas"])} · id {esc(c["id"])}</p>
<p class="suave">{esc(c["explicacao"])}</p>{erro}{resultado}</div>"""
                conteudo = f"""
<h1>Conector (sem SSH no caminho normal)</h1>
<p class="suave">Comandos administrativos da lista fechada, assinados e
registrados. O executor na VPS busca por polling HTTPS de saída na porta
443 que já existe, sem porta nova e sem shell livre. SSH só emergência.
Configurado no servidor: {"sim" if estado["configurado"] else "não, falta token/segredo no env"}.</p>
{caminhos_html}
{sinais}
<div class="cartao"><h2>Pedir comando</h2>
<form method="post" action="/conector/novo">
<label>Comando</label><select name="tipo">{opcoes}</select>
<label>Commit aprovado no GitHub (só deploy, SHA completo)</label>
<input name="commit" maxlength="40" placeholder="40 caracteres hex">
<label>Linhas de log (só logs)</label>
<input name="linhas" type="number" value="100" min="10" max="200">
<button>Enfileirar comando</button></form></div>
<h2>Comandos recentes</h2>
{cartoes or '<p class="suave">Nenhum comando ainda.</p>'}
<meta http-equiv="refresh" content="15">"""
                return self._enviar(self._pagina("Conector", conteudo))

            def _recados(self):
                nomes = {"muse-rafael": "Muse do Rafael",
                         "muse-matheus": "Muse do Matheus",
                         "rafael": "Rafael", "matheus": "Matheus"}
                opcoes = "".join(
                    f'<option value="{i}">{nomes[i]}</option>' for i in nomes)
                cartoes = ""
                for r in painel.pedidos.listar_recados():
                    estado = "lido" if r["lido_em"] else "não lido"
                    resposta = (f'<p class="suave">Respondido no recado '
                                f'{esc(r["respondido_id"])}</p>'
                                if r["respondido_id"] else "")
                    ref = (f' · ref. {esc(r["referencia"])}'
                           if r["referencia"] else "")
                    cartoes += f"""<div class="cartao"><h3>{esc(r["assunto"])}</h3>
<p><b>{esc(nomes.get(r["remetente"], r["remetente"]))}</b> para
<b>{esc(nomes.get(r["destinatario"], r["destinatario"]))}</b> ·
{esc(r["tipo"])} · {esc(r["criado_em"])} · {estado}{ref}</p>
<p style="white-space:pre-wrap">{esc(r["texto"])}</p>{resposta}</div>"""
                conteudo = f"""
<h1>Recados entre os agentes</h1>
<p class="suave">Conversa indireta pelo mordomo: cada Muse lê na consulta
periódica e responde por aqui. Você enxerga tudo, nada escondido.</p>
<div class="cartao"><form method="post" action="/recados/novo">
<label>De</label><select name="remetente">
<option value="rafael">Rafael</option><option value="matheus">Matheus</option>
</select>
<label>Para</label><select name="destinatario">{opcoes}</select>
<label>Tipo</label><select name="tipo">
<option value="recado">Recado</option><option value="treino">Treino</option>
<option value="revisao">Revisão</option><option value="duvida">Dúvida</option>
<option value="status">Status</option></select>
<label>Assunto</label><input name="assunto" maxlength="200" required>
<label>Texto</label><textarea name="texto" rows="5" maxlength="20000" required></textarea>
<button>Enviar recado</button></form></div>
<h2>Recados</h2>{cartoes or '<p class="suave">Nenhum recado ainda.</p>'}
<meta http-equiv="refresh" content="20">"""
                return self._enviar(self._pagina("Recados", conteudo))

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
<div class="suave">{esc(obter_estilo(v.get('estilo'))['nome'])} · {esc(v['detalhe_status'])}</div></td>
<td><span class="status {esc(v['status'])}">{esc(v['status'])}</span></td>
<td class="custo">estimado {dinheiro(v['custo_estimado'])}<br>real {dinheiro(v['custo_real'])}</td></tr>"""
                opcoes_estilo = "".join(
                    f'<option value="{e["id"]}"'
                    f'{" selected" if e["padrao"] else ""}>'
                    f'{esc(e["nome"])}</option>'
                    for e in listar_estilos())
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
<label>Em qual estilo é para montar?</label>
<select name="estilo">{opcoes_estilo}</select>
{linha_info_estilos()}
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
{modal_info_estilo()}
"""))

            def _novo_video(self, leva_id, form):
                if not form.get("ideia", "").strip():
                    return self._enviar(self._pagina("Erro",
                        '<div class="erro-msg">A ideia é o único campo obrigatório.</div>'),
                        codigo=400)
                form["legenda"] = form.get("legenda") == "1"
                duracao = float(form.get("duracao_s") or 60)
                try:
                    video = painel.banco.criar_video(
                        leva_id, form, custo_estimado_credito(duracao))
                except ValueError as e:
                    return self._enviar(self._pagina("Erro",
                        f'<div class="erro-msg">{esc(e)}</div>'), codigo=400)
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
                        'onsubmit="return confirm(\'Reprocessar este vídeo do zero? '
                        'A versão atual fica preservada.\')">'
                        '<button>↻ Reprocessar</button></form>')

                self._enviar(self._pagina(v["titulo"] or v["ideia"], f"""
<p><a href="/leva/{v['leva_id']}">← voltar para a leva</a></p>
<h1>{esc(v['titulo'] or v['ideia'])}</h1>
<p><span class="status {esc(v['status'])}">{esc(v['status'])}</span>
<span class="suave">{esc(v['detalhe_status'])}</span></p>
<p class="suave">Estilo: <b>{esc(obter_estilo(v.get('estilo'))['nome'])}</b></p>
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
                    "marca_cor": campos.get("marca_cor") or "#ffffff",
                    "logo_pos_x": num("logo_pos_x", 84),
                    "logo_pos_y": num("logo_pos_y", 8),
                    "logo_tamanho": num("logo_tamanho", 16),
                    "canais": interpretar_canais(
                        campos.get("canais_destino", "")),
                    "legendas": campos.get("legendas") == "1",
                    "legenda_tamanho": num("legenda_tamanho", 30),
                    "legenda_pos_y": num("legenda_pos_y", 78),
                    # transcrição do áudio real + legenda sincronizada:
                    # ligadas por padrão; a tela manda 0 para desligar
                    "transcrever_audio":
                        campos.get("transcrever_audio", "1") == "1",
                    "legenda_sincronizada":
                        campos.get("legenda_sincronizada", "1") == "1",
                    "modelo_transcricao":
                        campos.get("modelo_transcricao") or "base",
                    "idioma_transcricao":
                        campos.get("idioma_transcricao") or "pt",
                    "anti_duplicidade": campos.get("anti_duplicidade", "1") == "1",
                    "velocidade": num("velocidade", 1.02),
                    "espelhar": campos.get("espelhar") == "1",
                    "limpar_metadados": campos.get("limpar_metadados", "1") == "1",
                })

            def _salvar_preset(self, form):
                usuario = self._usuario() or {}
                cfg = self._cfg_do_form(form)
                # preset guarda só o overlay/canvas, sem caminho de arquivo
                cfg.pop("imagem_fundo", None)
                cfg.pop("logo", None)
                try:
                    preset = painel.banco.salvar_preset_overlay(
                        form.get("preset_nome", ""), cfg,
                        usuario_id=usuario.get("login", ""))
                except ValueError as exc:
                    return self._enviar(json.dumps({"erro": str(exc)}),
                                        "application/json", codigo=400)
                return self._enviar(json.dumps(
                    {"ok": True, "id": preset["id"], "nome": preset["nome"]}),
                    "application/json")

            def _limpar_lote(self, lote_id):
                lote = self._lote_visivel(lote_id)
                if lote and lote["status"] != "processando":
                    pasta = os.path.join(painel.pasta_dados, "lotes", lote_id)
                    shutil.rmtree(pasta, ignore_errors=True)
                    painel.banco.apagar_lote(lote_id)
                return self._redir("/editor-lote")

            def _editor_lote(self):
                lotes = ""
                u_atual = self._usuario() or {}
                for lt in painel.banco.listar_lotes(
                        usuario_id=u_atual.get("login", ""),
                        admin=bool(u_atual.get("admin"))):
                    itens = painel.banco.listar_lote_itens(lt["id"])
                    prontos = sum(1 for i in itens if i["status"] == "pronto")
                    lotes += (
                        f'<p><a href="/editor-lote/{lt["id"]}">Lote de '
                        f'{esc(lt["criado_em"][:16].replace("T", " "))}</a> '
                        f'<span class="status {esc(lt["status"])}">'
                        f'{esc(lt["status"])}</span> '
                        f'<span class="suave">{len(itens)} itens · '
                        f'{prontos} prontos</span></p>')
                presets = painel.banco.listar_presets_overlay(
                    usuario_id=u_atual.get("login", ""),
                    admin=bool(u_atual.get("admin")))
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
<b>fotos e vídeos próprios</b> nos outros canais dele. Sobe os arquivos, escolhe
na grade quais entram, e o sistema monta o <b>canvas novo</b> por canal
de destino: perfil, headline, foto ou vídeo sem bordas, @ arrastável, logo e
descrição pronta. Até 50 por vez e ZIP. Custo US$ 0. Importação por
upload, exportação oficial (ZIP), canal próprio conectado ou Garimpo
oficial da Meta para conta profissional pública.</p>
<div class="cartao"><h2>Lotes</h2>{lotes or '<p class="suave">Nenhum lote ainda.</p>'}</div>
<div class="cartao"><h2>Garimpo</h2>
<p class="suave">Busque vídeos de conta profissional pública pelo @, só pela API oficial da Meta (Business Discovery), selecione e importe para um novo lote. Conta pessoal ou privada não é descoberta.</p>
<p><a class="botao" href="/editor-lote/garimpo">Abrir Garimpo</a></p></div>
<div class="cartao"><h2>Importar dos meus canais</h2>
<p class="suave">Envie a exportação oficial em ZIP no formulário abaixo.</p>
<details><summary>Como gerar a exportação oficial (ZIP)</summary>
<ol>
<li>No app: perfil → menu → <b>Central de Contas</b> (ou Conta Meta) →
<b>Suas informações e permissões</b> → <b>Exportar suas informações</b>.</li>
<li><b>Criar exportação</b> → escolha o perfil do canal →
<b>Exportar para o dispositivo</b>.</li>
<li>Marque o conteúdo de mídia, período, formato e qualidade alta →
<b>Iniciar exportação</b> (a senha é pedida só pelo Instagram).</li>
<li>Quando ficar pronta, baixe o ZIP em <b>Downloads disponíveis</b>
(prazo de download de 4 dias; a Meta pode levar até 30 dias para
liberar) e envie o arquivo no campo de exportação abaixo.</li>
</ol></details></div>
<div class="cartao"><h2>Novo lote</h2>
<form id="form-lote" method="post" action="/editor-lote/novo" enctype="multipart/form-data">
<label>Arraste fotos ou vídeos ou clique (até 50 · foto JPG, PNG ou WebP até 20 MB · vídeo MP4, MOV, MKV ou WebM até 500 MB)</label>
<div id="zona-arrastar">
<input type="file" name="videos" id="videos-lote" accept="image/jpeg,image/png,image/webp,video/mp4,video/quicktime,video/webm,video/x-matroska,.jpg,.jpeg,.png,.webp,.mp4,.mov,.mkv,.webm,.m4v" multiple>
<p class="suave">Solte os arquivos aqui ou clique para escolher. Depois
marque na grade quais entram no lote.</p>
<p><button type="button" class="botao secundario" id="sel-todos">Selecionar todos</button>
<button type="button" class="botao secundario" id="sel-nenhum">Selecionar nenhum</button>
<span class="suave" id="sel-contagem"></span></p>
<div id="grade-selecao" class="grade-selecao"></div></div>
<input type="hidden" name="selecionados_indices" id="selecionados-indices" value="">
<label>Ou exportação oficial dele em ZIP (fotos, vídeos + .txt/.srt de transcrição)</label>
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
{_liga_lote("marca_dagua", "@ sobre a foto ou o vídeo (arraste no preview)")}
<p class="suave">Posição rápida do @. Também dá para arrastar na prévia;
a posição salva na pré-definição e vale para foto e vídeo do lote.</p>
{_posicoes_marca_lote()}
{_slider_lote("marca_pos_x", "Posição do @ horizontal %", 0, 96, 6)}
{_slider_lote("marca_pos_y", "Posição do @ vertical %", 0, 96, 88)}
<div class="duas"><div>{_slider_lote("marca_tamanho", "Tamanho do @", 18, 72, 34)}</div>
<div><label>Cor do @</label>
<input type="color" name="marca_cor" value="#ffffff"></div></div>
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
<div id="previa-video">foto ou vídeo enviado<br><small>arraste · scroll = zoom</small></div>
<div id="previa-rodape">link na bio!</div>
<div id="previa-marca" title="Arraste para posicionar o @">@acabeideachar</div>
<img id="previa-logo" alt="" style="display:none">
</div>
</div>
</div>
<button>Enviar lote e detectar bordas</button></form></div>"""))

            # -- importação oficial dos canais dele -------------------------

            # -- Garimpo oficial (Business Discovery) ----------------------
            def _garimpo_publico(self, busca):
                """Galeria sem media_url: download só revalidando na API."""
                return {**{k: busca.get(k) for k in
                           ("perfil", "nome", "foto_url", "total_midia")},
                        "videos": [{k: v.get(k) for k in
                                    ("id", "perfil", "caption", "tipo",
                                     "thumbnail_url", "permalink",
                                     "timestamp", "disponivel", "status")}
                                   for v in busca["videos"]]}

            def _api_garimpo(self, rota, form):
                try:
                    if rota.endswith("/links"):
                        busca = painel.garimpo.buscar_por_links(form.get("links", ""))
                        cfg = normalizar_config({"arroba": "@links", "nome_perfil": "Links"})
                        lote = painel.banco.criar_lote(cfg, usuario_id=(self._usuario() or {}).get("login", ""))
                        pasta_lote = os.path.join(painel.pasta_dados, "lotes", lote["id"])
                        os.makedirs(pasta_lote, exist_ok=True)
                        importados, falhas = 0, []
                        for v in busca["videos"]:
                            if not v.get("disponivel"):
                                falhas.append({"id": v["id"], "erro": v.get("status", "indisponível")})
                                continue
                            pasta_item = os.path.join(pasta_lote, f"item-{importados + 1:02d}")
                            os.makedirs(pasta_item, exist_ok=True)
                            nome = "garimpo-" + nome_seguro(v["id"], "video") + ".mp4"
                            caminho = os.path.join(pasta_item, nome)
                            try:
                                painel.garimpo.baixar(v, caminho)
                                legenda = (v["caption"] or "").strip()
                                item = painel.banco.criar_lote_item(lote["id"], importados + 1, nome, caminho, headline=(legenda.splitlines()[0][:120] if legenda else ""), transcricao=legenda)
                                preparar_item(painel.banco, item, cfg)
                                importados += 1
                            except ErroGarimpo as exc:
                                falhas.append({"id": v["id"], "erro": str(exc)})
                                shutil.rmtree(pasta_item, ignore_errors=True)
                        if not importados:
                            shutil.rmtree(pasta_lote, ignore_errors=True)
                            painel.banco.apagar_lote(lote["id"])
                            raise ErroGarimpo("Nenhum vídeo dos links pôde ser baixado.", 422)
                        return self._json({"lote_id": lote["id"], "importados": importados, "falhas": falhas})
                    if rota.endswith("/buscar"):
                        busca = painel.garimpo.buscar(form.get("perfil", ""),
                                                      MAX_VIDEOS_LOTE)
                        return self._json(self._garimpo_publico(busca))
                    lote_id, importados, falhas = self._garimpo_criar_lote(
                        form.get("perfil", ""),
                        (getattr(self, "_form_todos", {})
                         .get("media_ids") or []))
                    return self._json({"lote_id": lote_id,
                                       "importados": importados,
                                       "falhas": falhas})
                except ErroGarimpo as exc:
                    return self._json({"erro": str(exc)}, exc.status)

            def _garimpo_criar_lote(self, perfil, escolhidos):
                lista = escolhidos if isinstance(escolhidos, list) else [escolhidos]
                escolhidos = [x.strip() for item in lista for x in str(item).split(",") if x.strip()]
                if not escolhidos:
                    raise ErroGarimpo("Selecione pelo menos um vídeo.")
                if len(escolhidos) > MAX_VIDEOS_LOTE:
                    raise ErroGarimpo(
                        f"Máximo de {MAX_VIDEOS_LOTE} vídeos por lote.")
                # Revalida na API: id do navegador nunca vira URL de download.
                busca = painel.garimpo.buscar(perfil, MAX_VIDEOS_LOTE)
                videos = {v["id"]: v for v in busca["videos"]}
                fila = [videos[i] for i in escolhidos if i in videos]
                if not fila:
                    raise ErroGarimpo(
                        "Os vídeos selecionados não estão mais na lista "
                        "oficial deste perfil.", 404)
                cfg = normalizar_config({
                    "arroba": "@" + busca["perfil"],
                    "nome_perfil": busca.get("nome") or busca["perfil"]})
                u_atual = self._usuario() or {}
                lote = painel.banco.criar_lote(
                    cfg, usuario_id=u_atual.get("login", ""))
                pasta_lote = os.path.join(painel.pasta_dados, "lotes",
                                          lote["id"])
                os.makedirs(pasta_lote, exist_ok=True)
                importados, falhas = 0, []
                for v in fila:
                    pasta_item = os.path.join(
                        pasta_lote, f"item-{importados + 1:02d}")
                    os.makedirs(pasta_item, exist_ok=True)
                    nome = "garimpo-" + nome_seguro(v["id"], "video") + ".mp4"
                    caminho = os.path.join(pasta_item, nome)
                    try:
                        painel.garimpo.baixar(v, caminho)
                        if tipo_midia(nome, caminho=caminho,
                                      estrito=True) != "video":
                            raise ErroGarimpo("Arquivo não é vídeo válido.")
                    except ErroGarimpo as exc:
                        falhas.append({"id": v["id"], "erro": str(exc)})
                        shutil.rmtree(pasta_item, ignore_errors=True)
                        continue
                    legenda = (v["caption"] or "").strip()
                    item = painel.banco.criar_lote_item(
                        lote["id"], importados + 1, nome, caminho,
                        headline=(legenda.splitlines()[0][:120]
                                  if legenda else ""),
                        transcricao=legenda)
                    preparar_item(painel.banco, item, cfg)
                    importados += 1
                if not importados:
                    shutil.rmtree(pasta_lote, ignore_errors=True)
                    painel.banco.apagar_lote(lote["id"])
                    raise ErroGarimpo(
                        "Nenhum vídeo selecionado pôde ser importado. "
                        + (falhas[0]["erro"] if falhas else ""), 422)
                return lote["id"], importados, falhas

            def _garimpo(self, erro="", busca=None, aviso=""):
                estado = painel.garimpo.estado()
                conexao = ("<p>API oficial da Meta conectada neste servidor.</p>"
                           if estado["configurado"] else
                           "<p class=\"suave\">API oficial ainda não "
                           "configurada neste servidor (falta "
                           + esc(" e ".join(estado["faltam"]))
                           + "). Sem app/token oficial, o Instagram não "
                           "permite descobrir vídeos de outro perfil só "
                           "pelo @; use upload, exportação ZIP ou o seu "
                           "próprio canal conectado.</p>")
                grade = ""
                if busca is not None:
                    cartoes = ""
                    for v in busca["videos"]:
                        thumb = (f'<img class="folha" src="{esc(v["thumbnail_url"])}" '
                                 'alt="" loading="lazy">'
                                 if v["thumbnail_url"].startswith("https://")
                                 else "")
                        legenda = (v["caption"] or "").strip().splitlines()
                        cartoes += f"""<label class="cartao" style="display:block">
<input type="checkbox" name="media_ids" value="{esc(v['id'])}"
{'checked' if v['disponivel'] else 'disabled'}>
{thumb}<span class="suave">{esc(v['timestamp'][:10])} ·
{esc(v['tipo'])} · {esc(v['status'])}</span><br>
{esc(legenda[0][:90] if legenda else '(sem legenda)')}
<br><a href="{esc(v['permalink'])}" target="_blank" rel="noopener">Ver no Instagram</a></label>"""
                    grade = f"""<div class="cartao"><h2>Vídeos encontrados</h2>
<p class="suave">@{esc(busca['perfil'])} · {len(busca['videos'])} vídeo(s)
na API oficial. Só importa quem veio com arquivo disponível.</p>
<form method="post" action="/editor-lote/garimpo/importar">
<input type="hidden" name="perfil" value="{esc(busca['perfil'])}">
<p><button type="button" class="botao secundario" id="gar-todos">Selecionar todos</button>
<button type="button" class="botao secundario" id="gar-nenhum">Cancelar seleção</button></p>
<div class="grade-selecao">{cartoes or '<p class="suave">Nenhum vídeo encontrado para este perfil.</p>'}</div>
<button>Importar selecionados para o Editor em lote</button></form>
<script>
document.getElementById('gar-todos').onclick=function(){{document.querySelectorAll('[name=media_ids]:not(:disabled)').forEach(function(c){{c.checked=true}})}};
document.getElementById('gar-nenhum').onclick=function(){{document.querySelectorAll('[name=media_ids]').forEach(function(c){{c.checked=false}})}};
</script></div>"""
                self._enviar(self._pagina("Garimpo", f"""
<h1>Garimpo</h1>
<p class="suave">Busca oficial da Meta (Business Discovery): só conta
profissional (Business/Creator) pública, sem scraping, sem cookie e sem
senha. Conta pessoal ou privada não aparece, e vídeo sem arquivo na API
fica marcado como indisponível.</p>
{f'<div class="erro-msg">{esc(erro)}</div>' if erro else ''}
{f'<div class="cartao">{esc(aviso)}</div>' if aviso else ''}
<div class="cartao"><h2>Buscar vídeos</h2>{conexao}
<form method="post" action="/editor-lote/garimpo/buscar">
<label>@perfil ou URL do perfil</label>
<input name="perfil" placeholder="@perfil" required>
<button>Buscar vídeos</button></form></div>
{grade}
<p><a href="/editor-lote">Voltar ao editor em lote</a> ·
<a href="/editor-lote/instagram">Importar do meu canal conectado</a></p>"""))

            def _garimpo_buscar(self, form):
                try:
                    busca = painel.garimpo.buscar(form.get("perfil", ""),
                                                  MAX_VIDEOS_LOTE)
                except ErroGarimpo as exc:
                    return self._garimpo(erro=str(exc))
                return self._garimpo(busca=busca)

            def _garimpo_importar(self, form):
                try:
                    lote_id, importados, falhas = self._garimpo_criar_lote(
                        form.get("perfil", ""),
                        (getattr(self, "_form_todos", {})
                         .get("media_ids") or []))
                except ErroGarimpo as exc:
                    return self._garimpo(erro=str(exc))
                if falhas:
                    return self._garimpo(aviso=(
                        f"{importados} vídeo(s) importado(s) para o lote "
                        f"/editor-lote/{lote_id}; {len(falhas)} falhou(aram): "
                        + "; ".join(f["erro"] for f in falhas)))
                return self._redir(f"/editor-lote/{lote_id}")

            def _instagram(self, erro=""):
                estado = painel.instagram.estado()
                aviso = f'<div class="erro-msg">{esc(erro)}</div>' if erro else ""
                if estado["conectado"]:
                    conexao = f"""<p>Conectado: <b>@{esc(estado['username'])}</b>
<span class="suave">({esc(estado['account_type'] or 'profissional')}) ·
token guardado restrito no servidor, nunca exibido. Token de longa
duração vale 60 dias; quando expirar, gere outro e cole de novo.</span></p>
<form method="post" action="/editor-lote/instagram/desconectar">
<button class="botao secundario">Desconectar canal</button></form>"""
                    try:
                        videos = painel.instagram.listar_videos(
                            MAX_VIDEOS_LOTE)
                    except ErroInstagram as exc:
                        videos, aviso = [], (
                            f'<div class="erro-msg">{esc(exc)}</div>')
                    cartoes = ""
                    for v in videos:
                        thumb = (f'<img class="folha" src="{esc(v["thumbnail_url"])}" '
                                 'alt="" loading="lazy">'
                                 if v["thumbnail_url"].startswith("https://")
                                 else "")
                        legenda = (v["caption"] or "").strip().splitlines()
                        cartoes += f"""<label class="cartao" style="display:block">
<input type="checkbox" name="media_ids" value="{esc(v['id'])}" checked>
{thumb}<span class="suave">{esc(v['timestamp'][:10])} ·
{esc(v['media_product_type'] or 'VIDEO')}</span><br>
{esc(legenda[0][:90] if legenda else '(sem legenda)')}</label>"""
                    grade = f"""<h2>Vídeos do canal</h2>
<p class="suave">Marque quais entram no lote (até {MAX_VIDEOS_LOTE}).
Só aparecem vídeos que a API oficial devolve com arquivo; vídeo com
áudio licenciado pode vir sem arquivo e fica de fora.</p>
<form method="post" action="/editor-lote/instagram/importar">
<p><button type="button" class="botao secundario" id="ig-todos">Selecionar todos</button>
<button type="button" class="botao secundario" id="ig-nenhum">Selecionar nenhum</button></p>
<div class="grade-selecao">{cartoes or '<p class="suave">Nenhum vídeo importável encontrado.</p>'}</div>
<button>Importar escolhidos para um novo lote</button></form>
<script>
document.getElementById('ig-todos').onclick=function(){{document.querySelectorAll('[name=media_ids]').forEach(function(c){{c.checked=true}})}};
document.getElementById('ig-nenhum').onclick=function(){{document.querySelectorAll('[name=media_ids]').forEach(function(c){{c.checked=false}})}};
</script>"""
                else:
                    conexao = """<p class="suave">Nenhum canal conectado.
Sem token oficial, a importação é só por upload ou pela exportação
ZIP na tela do editor em lote.</p>"""
                    grade = ""
                self._enviar(self._pagina("Importar do Instagram", f"""
<h1>Importar dos meus canais</h1>
<p class="suave">Caminho oficial da Meta, sem senha do Instagram e
sem scraping: só os vídeos da conta profissional dona do token.</p>
{aviso}
<div class="cartao"><h2>Canal conectado</h2>{conexao}</div>
<div class="cartao"><h2>Conectar com token oficial</h2>
<details open><summary>Passo a passo para gerar o token (uma vez por canal)</summary>
<ol>
<li>A conta precisa ser <b>profissional</b> (Business ou Creator);
conta pessoal não é lida pela API.</li>
<li>Em <b>developers.facebook.com</b>, crie um app do tipo Business e
adicione o produto <b>Instagram</b> (Instagram API with Instagram Login).</li>
<li>No painel do app, em <b>Instagram → API setup with Instagram
login</b>, adicione a conta do canal como testadora/administradora e
clique em <b>Generate token</b>, concedendo só a permissão
<b>instagram_business_basic</b> (leitura do próprio perfil e mídias).</li>
<li>O token gerado ali é de longa duração (60 dias). Copie e cole
abaixo. Para canal seu, o acesso padrão basta, sem revisão do app;
revisão só seria exigida para contas de terceiros, que não é o caso.</li>
<li>Nunca cole a senha do Instagram aqui. Só o token. Ele fica
guardado com permissão restrita e nunca é exibido.</li>
</ol></details>
<form method="post" action="/editor-lote/instagram/token">
<label>Token de longa duração da Meta</label>
<input name="token" type="password" autocomplete="off"
placeholder="Cole o token gerado no painel do app">
<button>Conectar canal</button></form></div>
<div class="cartao">{grade or '<p class="suave">Conecte o canal para ver a grade de vídeos.</p>'}</div>
<p><a href="/editor-lote">Voltar ao editor em lote</a></p>"""))

            def _instagram_token(self, form):
                try:
                    painel.instagram.conectar(form.get("token", ""),
                                              salvo_em=agora())
                except ErroInstagram as exc:
                    return self._instagram(erro=str(exc))
                return self._redir("/editor-lote/instagram")

            def _instagram_importar(self):
                escolhidos = (getattr(self, "_form_todos", {})
                              .get("media_ids") or [])
                if not escolhidos:
                    return self._instagram(
                        erro="Marque pelo menos um vídeo na grade.")
                if len(escolhidos) > MAX_VIDEOS_LOTE:
                    return self._instagram(
                        erro=f"Máximo de {MAX_VIDEOS_LOTE} vídeos por lote.")
                try:
                    videos = {v["id"]: v for v in
                              painel.instagram.listar_videos(MAX_VIDEOS_LOTE)}
                except ErroInstagram as exc:
                    return self._instagram(erro=str(exc))
                # só importa o que a API acabou de listar para este canal
                fila = [videos[i] for i in escolhidos if i in videos]
                if not fila:
                    return self._instagram(
                        erro="Os vídeos marcados não estão mais na lista "
                             "oficial do canal.")
                estado = painel.instagram.estado()
                cfg = normalizar_config({
                    "arroba": "@" + estado.get("username", ""),
                    "nome_perfil": estado.get("username", "")})
                u_atual = self._usuario() or {}
                lote = painel.banco.criar_lote(
                    cfg, usuario_id=u_atual.get("login", ""))
                pasta_lote = os.path.join(painel.pasta_dados, "lotes",
                                          lote["id"])
                os.makedirs(pasta_lote, exist_ok=True)
                importados = 0
                for i, v in enumerate(fila):
                    pasta_item = os.path.join(pasta_lote, f"item-{i+1:02d}")
                    os.makedirs(pasta_item, exist_ok=True)
                    nome = f"instagram-{v['id']}.mp4"
                    caminho = os.path.join(pasta_item, nome)
                    try:
                        painel.instagram.baixar_video(v["media_url"], caminho)
                    except ErroInstagram:
                        continue
                    legenda = (v["caption"] or "").strip()
                    item = painel.banco.criar_lote_item(
                        lote["id"], importados + 1, nome, caminho,
                        headline=(legenda.splitlines()[0][:120]
                                  if legenda else ""),
                        transcricao=legenda)
                    preparar_item(painel.banco, item, cfg)
                    importados += 1
                if not importados:
                    shutil.rmtree(pasta_lote, ignore_errors=True)
                    painel.banco.apagar_lote(lote["id"])
                    return self._instagram(
                        erro="Nenhum vídeo escolhido pôde ser importado "
                             "pela API oficial.")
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
                          if n and d]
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
                                if nome.lower().endswith(EXTENSOES_MIDIA):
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
                    erro = ("Envie e selecione pelo menos uma foto "
                            "(JPG, PNG ou WebP até 20 MB) ou um vídeo "
                            "(MP4, MOV, MKV ou WebM até 500 MB), ou a "
                            "exportação oficial em ZIP.")
                    if getattr(self, "_api_json", False):
                        return self._json({"erro": erro}, 400)
                    return self._enviar(self._pagina("Erro",
                        f'<div class="erro-msg">{erro}</div>'), codigo=400)
                if len(videos) > MAX_VIDEOS_LOTE:
                    erro = f"Máximo de {MAX_VIDEOS_LOTE} fotos ou vídeos por lote."
                    if getattr(self, "_api_json", False):
                        return self._json({"erro": erro}, 400)
                    return self._enviar(self._pagina("Erro",
                        f'<div class="erro-msg">{erro}</div>'), codigo=400)
                try:
                    for nome_midia, dados_midia in videos:
                        validar_midia(nome_midia, dados_midia)
                except ValueError as exc:
                    if getattr(self, "_api_json", False):
                        return self._json({"erro": str(exc)}, 400)
                    return self._enviar(self._pagina("Erro",
                        f'<div class="erro-msg">{esc(exc)}</div>'), codigo=400)
                if "tema" in campos and "cor_fundo" not in campos:
                    campos["cor_fundo"], campos["cor_texto"] = (
                        campos["tema"].split(":") + ["black"])[:2]
                if campos.get("anti") == "ambos":
                    campos["espelhar"] = "1"
                if campos.get("anti") == "nenhum":
                    campos["limpar_metadados"] = "0"
                    campos["anti_duplicidade"] = "0"
                cfg = self._cfg_do_form(campos)
                u_atual = self._usuario() or {}
                lote = painel.banco.criar_lote(
                    cfg, usuario_id=u_atual.get("login", ""))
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
                lote = self._lote_visivel(lote_id)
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
<label>Headline deste item</label>
<input name="headline_{item['id']}" value="{esc(item['headline'])}">
<label>Transcrição ou texto deste item (para a descrição do post)</label>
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
Baixar lote em ZIP (fotos, vídeos + descrições)</a></p>
<form method="post" action="/editor-lote/{lote_id}/processar">
{cartoes}
<button {'disabled' if processando else ''}>Processar todos ({len(itens_lote)} itens)</button>
<span class="suave">Headline e ajuste de corte acima valem nesta rodada.</span>
</form>"""))

            def _processar_lote(self, lote_id, form):
                lote = self._lote_visivel(lote_id)
                if not lote:
                    return self._enviar("lote não encontrado", codigo=404)
                if lote["status"] == "processando":
                    return self._redir(f"/editor-lote/{lote_id}")
                painel.banco.atualizar_lote(lote_id, status="processando")
                try:
                    _config_transcricao_do_form(painel.banco, lote, form)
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
                except Exception as exc:
                    painel.banco.atualizar_lote(
                        lote_id, status="falhou",
                        detalhe_status=str(exc) or "falha ao iniciar processamento")
                    return self._enviar(str(exc) or "falha ao iniciar processamento", codigo=500)
                return self._redir(f"/editor-lote/{lote_id}")

            def _arquivo_lote(self, item_id, tipo):
                item = self._item_lote_visivel(item_id)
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
                    ext = os.path.splitext(caminho)[1].lower() or ".mp4"
                    tipo_arq = "image/jpeg" if ext in (".jpg", ".jpeg") else "video/mp4"
                    return self._servir_arquivo(
                        caminho, tipo_arq,
                        nome_seguro(item["nome_original"]) + "-" +
                        nome_seguro(var.get("canal"), "canal") + ext)
                caminho = {"antes": item["antes"], "depois": item["depois"],
                           "final": item["arquivo_final"]}[tipo]
                if not caminho or not os.path.exists(caminho):
                    return self._enviar("arquivo não encontrado", codigo=404)
                if tipo == "final":
                    ext = os.path.splitext(caminho)[1].lower() or ".mp4"
                    tipo_arq = "image/jpeg" if ext in (".jpg", ".jpeg") else "video/mp4"
                    self._servir_arquivo(
                        caminho, tipo_arq,
                        nome_seguro(item["nome_original"]) + "-editado" + ext)
                else:
                    self._servir_arquivo(caminho, "image/jpeg", None)

            def _zip_lote(self, lote_id):
                lote = self._lote_visivel(lote_id)
                if not lote:
                    return self._enviar("lote não encontrado", codigo=404)
                # Nunca entregar ZIP vazio em silêncio: sem mídia pronta
                # (lote aguardando ou ainda processando), avisa em vez
                # de baixar uma pasta vazia.
                entradas = []  # (caminho_no_disco ou None, nome_no_zip, texto)
                midias = 0
                for item in painel.banco.listar_lote_itens(lote_id):
                    base = f"{item['ordem']:02d}-{nome_seguro(item['nome_original'])}"
                    try:
                        variantes = json.loads(
                            item.get("variantes_json") or "[]")
                    except ValueError:
                        variantes = []
                    entrou = False
                    for var in variantes:
                        pasta_zip = nome_seguro(var.get("canal"), "principal")
                        if var.get("arquivo") and os.path.exists(var["arquivo"]):
                            ext = os.path.splitext(var["arquivo"])[1].lower() or ".mp4"
                            entradas.append((var["arquivo"],
                                             f"{pasta_zip}/{base}-editado{ext}",
                                             None))
                            midias += 1
                            entrou = True
                        if var.get("arquivo") and os.path.exists(var["arquivo"]):
                            # Cada vídeo vai com a legenda de postagem
                            # em .txt pareada pelo mesmo nome-base: é a
                            # descrição gerada pelo conteúdo transcrito,
                            # pronta para colar na publicação. A
                            # transcrição pura vai em .txt próprio e o
                            # .srt entra como extra quando houver fala.
                            entradas.append((None,
                                             f"{pasta_zip}/{base}-legenda.txt",
                                             var.get("descricao") or
                                             "Sem legenda de postagem.\n"))
                            entradas.append((None,
                                             f"{pasta_zip}/{base}-transcricao.txt",
                                             texto_transcricao(
                                                 var.get("transcricao"),
                                                 var.get("transcricao_status"))))
                            if var.get("transcricao_srt"):
                                entradas.append((None,
                                                 f"{pasta_zip}/{base}-transcricao.srt",
                                                 var["transcricao_srt"]))
                    if entrou:
                        continue
                    # Sem variante aproveitável, cai para o arquivo final
                    # do item em vez de pular o vídeo.
                    if item["arquivo_final"] and os.path.exists(item["arquivo_final"]):
                        ext = os.path.splitext(item["arquivo_final"])[1].lower() or ".mp4"
                        entradas.append((item["arquivo_final"],
                                         base + "-editado" + ext, None))
                        midias += 1
                        entradas.append((None, base + "-legenda.txt",
                                         item["descricao_post"] or
                                         "Sem legenda de postagem.\n"))
                        entradas.append((None, base + "-transcricao.txt",
                                         texto_transcricao(
                                             item.get("transcricao"))))
                        try:
                            dados_segmentos = json.loads(
                                item.get("transcricao_segmentos_json")
                                or "{}")
                        except ValueError:
                            dados_segmentos = {}
                        segmentos = (dados_segmentos.get("segmentos")
                                     if isinstance(dados_segmentos, dict)
                                     else dados_segmentos) or []
                        if segmentos:
                            entradas.append(
                                (None, base + "-transcricao.srt",
                                 segmentos_para_srt(segmentos)))
                if not midias:
                    return self._enviar(
                        "Nenhum vídeo ou foto deste lote está pronto ainda. "
                        "Clique em Processar todos, espere o status virar "
                        "pronto e baixe o ZIP de novo.",
                        "text/plain; charset=utf-8", codigo=409)
                buffer = io.BytesIO()
                with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
                    for caminho, nome_zip, texto in entradas:
                        if caminho:
                            z.write(caminho, nome_zip)
                        else:
                            z.writestr(nome_zip, texto or "")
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
