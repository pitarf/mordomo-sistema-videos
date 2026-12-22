#!/usr/bin/env python3
"""Worker local do agente: fala com a fila de pedidos do mordomo.digital.

Uso (o Muse roda isto; o token nunca é impresso):
  worker.py resumo                 # só contagens, sem token
  worker.py claim --perfil <id>    # pega o próximo pedido deste agente
  worker.py claim                  # próximo livre, trava por agente
  worker.py status <id> conferindo "mensagem"
  worker.py status <id> aguardando_roteiro "roteiro na caixa de recados"
  worker.py autorizacao <id> "pergunta exata para o usuário responder no painel"
  worker.py previa <id> previa-720p.mp4 folha.jpg --capa capa.jpg
  worker.py status <id> renderizando_final "prévia aprovada, render final"
  worker.py resultado <id> video.mp4 folha.jpg --ia 0 --gpu 0.05 --bolso 0
  worker.py resultado <id> final.mp4 folha.jpg --capa capa.jpg --titulo "..." --descricao "..."
  worker.py erro <id> "o que falhou"
  worker.py vozes                  # vozes ElevenLabs da conta (sem custo)
  worker.py vozes-papeis <id> --papeis-arquivo papeis.json --roteiro-arquivo roteiro.txt
      # ElevenLabs em duas etapas: roteiro da skill pronto, registra
      # papel/falas/caracteres e para aguardando o usuário escolher
      # uma voz brasileira por papel no painel, antes de gerar áudio
  worker.py voz <id> --papel Maria --texto-arquivo fala.txt --saida maria.mp3
      # narração ElevenLabs da voz congelada no pedido para esse papel;
      # o servidor usa a chave do env e registra o custo real
  worker.py solicitacao <id> recebida|lida|iniciar|concluir|falhar ["motivo"]
      # retorno visível no painel da solicitação do usuário:
      # recebida ao ler a caixa, lida ao abrir, iniciar ao começar,
      # concluir ao entregar a etapa, falhar com motivo simples
  worker.py atualizar              # baixa o kit novo do mordomo com o
                                   # token, confere hash, troca só os
                                   # arquivos do kit e prova com --help
  worker.py versao                 # versão local do kit
  worker.py recado enviar muse-matheus "Assunto" "texto" --tipo treino
  worker.py recados listar --nao-lidos
  worker.py recado ler <id>
  worker.py recado responder <id> "texto da resposta"
  worker.py aguardar [--espera 25]  # long polling: fila+recados+autorizações
  worker.py caixa listar|enviar     # caixa de saída persistente de recados
  worker.py comando status|logs|backup|rollback|restart
  worker.py comando deploy <commit-aprovado-40-hex>
  worker.py comandos listar         # comandos administrativos e conector
  worker.py caixa-emergencia comando status|logs|backup|rollback|restart
  worker.py caixa-emergencia comando deploy <commit>
  worker.py caixa-emergencia recado <destinatario> "assunto" "texto"
      # gera mensagem assinada para postar na caixa GitHub (emergência)

Token: variável AGENTE_WORKER_TOKEN ou arquivo
~/.config/mordomo/worker-token (permissão 600, fora do git).
Agente dedicado: MORDOMO_PERFIL_ID ou MORDOMO_AGENTE_ID no ambiente
do chat daquele agente, ou claim --perfil/--agente. Cada agente gera
1 por vez; agentes diferentes geram em paralelo.
Identidade nos recados: variável MORDOMO_IDENTIDADE ou arquivo
~/.config/mordomo/identidade contendo muse-rafael ou muse-matheus.
Base: variável MORDOMO_URL (padrão https://mordomo.digital).

Rede: a saída daqui para o mordomo falha na maioria das tentativas com
reset no túnel do proxy, cerca de 10s, antes de chegar ao servidor, e
passa de vez em quando. Por isso erro de rede/túnel/timeout e HTTP 5xx
tentam de novo com espera crescente. HTTP 4xx, incluindo 401 de token,
não repete. Configuração: MORDOMO_TENTATIVAS (padrão 8, máximo 30),
MORDOMO_ESPERA_INICIAL em segundos (padrão 2, dobra até 30) e
MORDOMO_TIMEOUT por tentativa (padrão 120; resumo usa 20).
Enviar/responder recado repete no máximo 3 vezes e, antes de repetir,
confere se um recado idêntico já entrou, para não duplicar se o servidor
processou e a resposta se perdeu. Risco residual: se essa conferência
também falhar na rede, a repetição pode duplicar o recado.
"""
import argparse
import hashlib
import http.client
import io
import json
import mimetypes
import os
import random
import shutil
import ssl
import subprocess
import sys
import time
import zipfile
import urllib.error
import urllib.parse
import urllib.request
import uuid

BASE = os.environ.get("MORDOMO_URL", "https://mordomo.digital").rstrip("/")

# Versão do kit. Sobe junto com KIT_VERSAO em sistema/kit_backend.py no
# servidor. O painel admin mostra publicada x reportada e avisa atraso.
VERSAO_KIT = "2026-12-22.5"


def token() -> str:
    valor = os.environ.get("AGENTE_WORKER_TOKEN", "")
    if valor:
        return valor
    caminho = os.path.expanduser("~/.config/mordomo/worker-token")
    try:
        with open(caminho) as f:
            return f.read().strip()
    except OSError:
        sys.exit("Sem token: defina AGENTE_WORKER_TOKEN ou crie "
                 "~/.config/mordomo/worker-token (600).")


def identidade() -> str:
    valor = os.environ.get("MORDOMO_IDENTIDADE", "").strip()
    if not valor:
        caminho = os.path.expanduser("~/.config/mordomo/identidade")
        try:
            with open(caminho) as f:
                valor = f.read().strip()
        except OSError:
            valor = ""
    if valor not in ("muse-rafael", "muse-matheus"):
        sys.exit("Identidade ausente: crie ~/.config/mordomo/identidade "
                 "com muse-rafael ou muse-matheus, ou defina "
                 "MORDOMO_IDENTIDADE.")
    return valor


def identidade_opcional() -> str:
    valor = os.environ.get("MORDOMO_IDENTIDADE", "").strip()
    if not valor:
        try:
            with open(os.path.expanduser(
                    "~/.config/mordomo/identidade")) as f:
                valor = f.read().strip()
        except OSError:
            valor = ""
    return valor if valor in ("muse-rafael", "muse-matheus") else ""


def _config_int(nome, padrao, minimo, maximo):
    try:
        valor = int(os.environ.get(nome, "") or padrao)
    except ValueError:
        valor = padrao
    return max(minimo, min(maximo, valor))


def _config_float(nome, padrao, minimo, maximo):
    try:
        valor = float(os.environ.get(nome, "") or padrao)
    except ValueError:
        valor = padrao
    return max(minimo, min(maximo, valor))


def _motivo_erro(e):
    motivo = getattr(e, "reason", None) or e
    texto = str(motivo).strip() or motivo.__class__.__name__
    return texto[:200]


def _arquivo_estado(nome, env):
    return os.environ.get(env) or os.path.expanduser(
        f"~/.config/mordomo/{nome}")


def _ler_json(caminho, padrao):
    try:
        with open(caminho) as f:
            return json.load(f)
    except (OSError, ValueError):
        return padrao


def _gravar_json(caminho, dados):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    temporario = caminho + ".novo"
    with open(temporario, "w") as f:
        json.dump(dados, f, ensure_ascii=False)
    os.chmod(temporario, 0o600)
    os.replace(temporario, caminho)


def espera_com_jitter(espera):
    """Jitter na espera crescente: retry não sincroniza nem martela."""
    return espera * random.uniform(0.5, 1.5) if espera else 0


def _circuito():
    return _ler_json(_arquivo_estado(
        "circuito.json", "MORDOMO_CIRCUITO_ARQUIVO"), {})


def _circuito_registrar(sucesso):
    estado = _circuito()
    if sucesso:
        estado = {"falhas": 0, "aberto_ate": 0, "espera": 30}
    else:
        falhas = int(estado.get("falhas") or 0) + 1
        espera = float(estado.get("espera") or 30)
        aberto_ate = estado.get("aberto_ate") or 0
        if falhas >= 5:
            aberto_ate = time.time() + espera
            espera = min(300, espera * 2)
        estado = {"falhas": falhas, "aberto_ate": aberto_ate,
                  "espera": espera}
    try:
        _gravar_json(_arquivo_estado(
            "circuito.json", "MORDOMO_CIRCUITO_ARQUIVO"), estado)
    except OSError:
        pass
    return estado


def _circuito_bloqueia():
    """Segundos restantes com o circuito aberto, ou 0 se pode sondar."""
    if os.environ.get("MORDOMO_SEM_CIRCUITO") == "1":
        return 0
    aberto_ate = float(_circuito().get("aberto_ate") or 0)
    return max(0, aberto_ate - time.time())


def caixa_saida():
    return _ler_json(_arquivo_estado(
        "caixa-saida.json", "MORDOMO_CAIXA_SAIDA"), [])


def caixa_enfileirar(entrada):
    """Fila persistente: recado gravado antes de tentar entregar."""
    caixa = caixa_saida()
    if not any(e.get("chave_idempotencia")
               == entrada["chave_idempotencia"] for e in caixa):
        caixa.append(entrada)
        _gravar_json(_arquivo_estado(
            "caixa-saida.json", "MORDOMO_CAIXA_SAIDA"), caixa)
    return caixa


def caixa_enviar():
    """Entrega o que está na caixa; o que falhar fica para a próxima.

    Confirmação de entrega remove da caixa. Chave de idempotência igual
    na repetição: servidor devolve o recado existente, sem duplicar.
    Um recado travado não bloqueia os próximos da caixa.
    """
    caixa = caixa_saida()
    entregues, restantes = [], []
    for entrada in caixa:
        try:
            saida = chamar(entrada["caminho"], dados=entrada["dados"],
                           tentativas=3, timeout=20)
            entregues.append({"chave_idempotencia":
                              entrada["chave_idempotencia"],
                              "recado": saida.get("recado")})
        except SystemExit as e:
            entrada["ultimo_erro"] = str(e)[:300]
            restantes.append(entrada)
    _gravar_json(_arquivo_estado(
        "caixa-saida.json", "MORDOMO_CAIXA_SAIDA"), restantes)
    return {"entregues": entregues, "pendentes": len(restantes),
            "explicacao": (
                "Tudo entregue e confirmado." if not restantes else
                "Conexão caiu: o que falta ficou guardado na caixa de "
                "saída persistente e entrega sozinho na próxima "
                "chamada, sem duplicar.")}


RELAY_PADRAO = "https://mordomo-relay-pitarfs-projects.vercel.app/api/relay"


def _via_relay(caminho, dados, arquivos):
    """Caminho 2: relay próprio em função Vercel (rede independente do
    túnel das contas Muse, alcança a VPS por fora). Sem Modal.

    Só rotas permitidas no relay; token vai no cabeçalho e quem valida é
    o painel, o relay não guarda nem loga segredo. Upload com arquivo não
    passa pelo relay: espera o direto, sem travar os outros itens.
    Custo: plano gratuito da Vercel, meta US$ 0. Desliga com
    MORDOMO_RELAY=0; troca a URL com MORDOMO_RELAY_URL.
    """
    if os.environ.get("MORDOMO_RELAY") == "0" or arquivos:
        return None
    url = os.environ.get("MORDOMO_RELAY_URL") or RELAY_PADRAO
    metodo = "GET" if caminho in ("/api/fila-agente/resumo",
                                  "/api/worker/kit/manifest") else "POST"
    corpo = json.dumps({"caminho": caminho, "dados": dados,
                        "metodo": metodo}).encode()
    # Relay também atravessa o túnel da conta: uma tentativa só cai na
    # mesma janela TLS. Retry espaçado com jitter, sem duplicar (mesma
    # chave de idempotência nos dados). Erro de rede/5xx devolve None
    # para o chamador seguir no direto; 4xx é erro limpo e sobe.
    espera = 2
    for tentativa in range(1, 4):
        try:
            pedido = urllib.request.Request(url, data=corpo, headers={
                "Content-Type": "application/json",
                "X-Worker-Token": token(),
                "X-Mordomo-Identidade": identidade_opcional(),
            })
            with urllib.request.urlopen(pedido, timeout=45) as resp:
                return json.loads(resp.read().decode() or "{}")
        except urllib.error.HTTPError as erro:
            detalhe = erro.read().decode(errors="replace")[:300]
            if erro.code < 500:
                raise SystemExit(f"Relay respondeu {erro.code}: {detalhe}")
        except (urllib.error.URLError, TimeoutError, ConnectionError,
                http.client.HTTPException, ssl.SSLError, OSError):
            pass
        if tentativa < 3:
            time.sleep(espera_com_jitter(espera))
            espera = min(30, espera * 2)
    return None


def assinar_caixa_emergencia(mensagem):
    """Assina mensagem da caixa GitHub com o token do worker (HMAC).

    O segredo nunca vai na mensagem; a VPS confere com o mesmo token
    que já tem no env. Mesma chave de idempotência dos outros caminhos.
    """
    import hashlib as _hashlib
    import hmac as _hmac
    canonico = json.dumps(
        {k: mensagem.get(k) for k in
         ("tipo_mensagem", "quem", "chave_idempotencia", "criado_em",
          "expira_em", "comando", "recado")},
        sort_keys=True, ensure_ascii=False,
        separators=(",", ":")).encode()
    mensagem["assinatura"] = _hmac.new(
        token().encode(), canonico, _hashlib.sha256).hexdigest()
    return mensagem


def chamar(caminho, dados=None, arquivos=None, com_token=True,
           tentativas=None, timeout=None, antes_de_repetir=None):
    restante = _circuito_bloqueia()
    if restante:
        # Circuito aberto era o furo: despacho desistia sem nem tentar o
        # relay, e a fila ficava sem leitura na janela TLS. Relay primeiro.
        via = _via_relay(caminho, dados, arquivos)
        if via is not None:
            _circuito_registrar(True)
            return via
        sys.exit(
            f"Circuito aberto: a saída para o mordomo caiu várias vezes "
            f"seguidas. Esperando {restante:.0f}s antes de sondar de "
            "novo, sem martelar. Pedidos e recados ficam nas filas "
            "persistentes e retomam sozinhos quando voltar.")
    url = BASE + caminho
    headers = {}
    if com_token:
        headers["X-Worker-Token"] = token()
    eu = identidade_opcional()
    if eu:
        headers["X-Mordomo-Identidade"] = eu
    headers["X-Mordomo-Kit-Versao"] = VERSAO_KIT
    if os.environ.get("MORDOMO_AGENTE_ID"):
        headers["X-Mordomo-Agente"] = os.environ["MORDOMO_AGENTE_ID"]
    if os.environ.get("MORDOMO_PERFIL_ID"):
        headers["X-Mordomo-Perfil"] = os.environ["MORDOMO_PERFIL_ID"]
    if os.environ.get("MORDOMO_AGENTE_NOME"):
        headers["X-Mordomo-Agente-Nome"] = os.environ["MORDOMO_AGENTE_NOME"]
    corpo = None
    if arquivos is not None:
        limite = uuid.uuid4().hex
        partes = []
        for nome, valor in (dados or {}).items():
            partes.append(f"--{limite}\r\nContent-Disposition: form-data; "
                          f'name="{nome}"\r\n\r\n{valor}\r\n'.encode())
        for nome, caminho_arq in arquivos.items():
            if not caminho_arq:
                continue
            tipo = mimetypes.guess_type(caminho_arq)[0] or \
                "application/octet-stream"
            with open(caminho_arq, "rb") as f:
                conteudo = f.read()
            partes.append(
                f"--{limite}\r\nContent-Disposition: form-data; "
                f'name="{nome}"; filename="{os.path.basename(caminho_arq)}"'
                f"\r\nContent-Type: {tipo}\r\n\r\n".encode()
                + conteudo + b"\r\n")
        partes.append(f"--{limite}--\r\n".encode())
        corpo = b"".join(partes)
        headers["Content-Type"] = f"multipart/form-data; boundary={limite}"
    elif dados is not None:
        corpo = urllib.parse.urlencode(dados).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    if tentativas is None:
        tentativas = _config_int("MORDOMO_TENTATIVAS", 8, 1, 30)
    tentativas = max(1, min(30, int(tentativas)))
    if timeout is None:
        timeout = _config_float("MORDOMO_TIMEOUT", 30, 1, 600)
    espera = _config_float("MORDOMO_ESPERA_INICIAL", 2, 0, 30)
    ultimo_motivo = ""
    for tentativa in range(1, tentativas + 1):
        req = urllib.request.Request(
            url, data=corpo, headers=headers,
            method="POST" if corpo is not None else "GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                saida = json.loads(resp.read().decode())
                _circuito_registrar(True)
                return saida
        except urllib.error.HTTPError as e:
            detalhe = e.read().decode(errors="replace")[:300]
            if e.code < 500:
                # 401/400/404 etc.: repetir não resolve, falha limpa.
                sys.exit(f"HTTP {e.code} em {caminho}: {detalhe}")
            ultimo_motivo = f"HTTP {e.code}: {detalhe}"
        except (urllib.error.URLError, TimeoutError, ConnectionError,
                http.client.HTTPException, ssl.SSLError, OSError) as e:
            ultimo_motivo = _motivo_erro(e)
        if tentativa == 2 and tentativas > 2:
            # Direto caindo em janela TLS: não espera esgotar 8 tentativas
            # para trocar de caminho. Relay cedo, mesma idempotência.
            via = _via_relay(caminho, dados, arquivos)
            if via is not None:
                _circuito_registrar(True)
                return via
        if tentativa >= tentativas:
            break
        if antes_de_repetir is not None:
            ja_entrou = antes_de_repetir()
            if ja_entrou is not None:
                return ja_entrou
        espera_real = espera_com_jitter(espera)
        print(f"tentativa {tentativa}/{tentativas} falhou em {caminho} "
              f"({ultimo_motivo}); tentando de novo em {espera_real:g}s",
              file=sys.stderr)
        if espera_real:
            time.sleep(espera_real)
        espera = min(30, espera * 2)
    _circuito_registrar(False)
    # Troca automática de caminho: direto caiu, tenta o relay uma vez
    # com a mesma chave de idempotência dos dados, sem duplicar.
    try:
        via_relay = _via_relay(caminho, dados, arquivos)
    except SystemExit:
        raise
    except Exception:
        via_relay = None
    if via_relay is not None:
        _circuito_registrar(True)
        return via_relay
    sys.exit(f"Rede falhou em {caminho} após {tentativas} tentativa(s): "
             f"{ultimo_motivo}. O servidor pode estar no ar; a falha "
             "observada é no túnel de saída daqui, antes de chegar lá. "
             "Tente de novo mais tarde ou aumente MORDOMO_TENTATIVAS.")


def _recado_ja_entrou(destinatario, remetente, assunto, texto, tipo,
                      referencia):
    """Antes de repetir um envio, vê se ele já entrou e a resposta se
    perdeu. Devolve a resposta no formato da API ou None."""
    try:
        saida = chamar("/api/worker/recados/listar",
                       dados={"destinatario": destinatario,
                              "nao_lidos": ""},
                       tentativas=3, timeout=20)
    except SystemExit:
        return None
    for r in saida.get("recados", []):
        if (r.get("remetente") == remetente
                and r.get("assunto") == assunto
                and r.get("texto") == texto
                and r.get("tipo") == tipo
                and (r.get("referencia") or "") == referencia):
            return {"recado": r, "duplicado_evitado": True}
    return None


def baixar(caminho):
    """GET binário com token e o mesmo retry de rede do chamar()."""
    headers = {"X-Worker-Token": token(),
               "X-Mordomo-Kit-Versao": VERSAO_KIT}
    eu = identidade_opcional()
    if eu:
        headers["X-Mordomo-Identidade"] = eu
    tentativas = _config_int("MORDOMO_TENTATIVAS", 8, 1, 30)
    timeout = _config_float("MORDOMO_TIMEOUT", 120, 1, 600)
    espera = _config_float("MORDOMO_ESPERA_INICIAL", 2, 0, 30)
    ultimo_motivo = ""
    for tentativa in range(1, tentativas + 1):
        req = urllib.request.Request(BASE + caminho, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            detalhe = e.read().decode(errors="replace")[:300]
            if e.code < 500:
                sys.exit(f"HTTP {e.code} em {caminho}: {detalhe}")
            ultimo_motivo = f"HTTP {e.code}: {detalhe}"
        except (urllib.error.URLError, TimeoutError, ConnectionError,
                http.client.HTTPException, ssl.SSLError, OSError) as e:
            ultimo_motivo = _motivo_erro(e)
        if tentativa >= tentativas:
            break
        espera_real = espera_com_jitter(espera)
        print(f"tentativa {tentativa}/{tentativas} falhou em {caminho} "
              f"({ultimo_motivo}); tentando de novo em {espera_real:g}s",
              file=sys.stderr)
        if espera_real:
            time.sleep(espera_real)
        espera = min(30, espera * 2)
    _circuito_registrar(False)
    sys.exit(f"Rede falhou em {caminho} após {tentativas} tentativa(s): "
             f"{ultimo_motivo}.")


def atualizar_kit():
    """Atualiza o kit pelo mordomo, sem zip na mão e sem git público.

    Baixa o manifesto e o pacote com o token que já existe, confere o
    sha256 do pacote e de cada arquivo, troca só os arquivos da lista do
    manifesto com backup ao lado, prova o worker novo com --help e volta
    atrás se a prova falhar. Identidade, token, skill licenciada e
    pedidos não são tocados.
    """
    manifesto = chamar("/api/worker/kit/manifest")
    nova = manifesto.get("versao", "")
    if nova == VERSAO_KIT:
        chamar("/api/worker/kit/versao",
               dados={"versao": VERSAO_KIT,
                      "identidade": identidade_opcional()})
        return {"kit": "já está na versão publicada",
                "versao": VERSAO_KIT}
    pacote = baixar("/api/worker/kit/pacote")
    if hashlib.sha256(pacote).hexdigest() != \
            manifesto.get("pacote_sha256"):
        sys.exit("Pacote do kit com hash diferente do manifesto. "
                 "Nada foi trocado.")
    esperados = {a["caminho"]: a["sha256"]
                 for a in manifesto.get("arquivos", [])}
    aqui = os.path.dirname(os.path.abspath(__file__))
    raiz_kit = (os.path.dirname(aqui)
                if os.path.basename(aqui) == "agente-worker" else aqui)
    with zipfile.ZipFile(io.BytesIO(pacote)) as z:
        nomes = z.namelist()
        if sorted(nomes) != sorted(esperados):
            sys.exit("Pacote do kit com arquivos fora do manifesto. "
                     "Nada foi trocado.")
        conteudos = {}
        for nome in nomes:
            if nome.startswith("/") or ".." in nome.split("/"):
                sys.exit(f"Caminho inseguro no kit: {nome}")
            dados = z.read(nome)
            if hashlib.sha256(dados).hexdigest() != esperados[nome]:
                sys.exit(f"Arquivo do kit com hash errado: {nome}. "
                         "Nada foi trocado.")
            conteudos[nome] = dados
    backups = {}
    try:
        for nome, dados in conteudos.items():
            destino = os.path.join(raiz_kit, nome)
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            if os.path.exists(destino):
                backup = destino + f".bak-{VERSAO_KIT}"
                shutil.copy2(destino, backup)
                backups[destino] = backup
            temporario = destino + ".novo"
            with open(temporario, "wb") as f:
                f.write(dados)
            os.replace(temporario, destino)
        worker_novo = os.path.join(raiz_kit, "agente-worker", "worker.py")
        prova = subprocess.run(
            [sys.executable, worker_novo, "--help"],
            capture_output=True, text=True, timeout=60)
        ajuda = prova.stdout + prova.stderr
        # --help lista os subcomandos; a prova completa é o cabeçalho do
        # arquivo novo, que documenta claim --perfil e solicitacao.
        with open(worker_novo, encoding="utf-8") as f:
            cabecalho = f.read(4000)
        if prova.returncode != 0 or "solicitacao" not in ajuda or \
                "claim --perfil" not in cabecalho:
            raise RuntimeError("worker novo não passou na prova --help")
    except Exception as e:
        for destino, backup in backups.items():
            shutil.copy2(backup, destino)
        sys.exit(f"Atualização do kit falhou e voltou atrás: {e}")
    chamar("/api/worker/kit/versao",
           dados={"versao": nova,
                  "identidade": identidade_opcional()})
    return {"kit": "atualizado", "de": VERSAO_KIT, "para": nova,
            "arquivos": sorted(conteudos),
            "prova": "worker.py --help ok, solicitacao e claim --perfil "
                     "presentes",
            "backup": f"arquivos .bak-{VERSAO_KIT} ao lado dos trocados"}


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("resumo")
    sub.add_parser("atualizar", help="atualiza o kit pelo mordomo, "
                                      "com hash conferido")
    sub.add_parser("versao", help="versão local do kit")
    sub.add_parser("grade", help="contagens da grade e do preservado")
    p = sub.add_parser("reset-videos",
                       help="zera pedidos e vídeos, preserva perfis, "
                            "usuários, recados, lote e galeria; "
                            "exige backup validado antes")
    p.add_argument("--confirmacao", required=True,
                   help="confirmação literal: RESETAR VIDEOS")
    p = sub.add_parser("criar-pedido",
                       help="cria pedido pela mesma função do painel, "
                            "como usuário simulado do dono")
    p.add_argument("--estilo", required=True)
    p.add_argument("--ideia", required=True)
    p.add_argument("--roteiro", default="")
    p.add_argument("--extras", default="{}",
                   help="JSON de campos extras do pedido")
    p.add_argument("--perfil-id", default="")
    p.add_argument("--usuario-id", default="admin")
    p = sub.add_parser("claim")
    p.add_argument("--perfil", default="")
    p.add_argument("--agente", default="",
                   help="chave do agente, ex.: perfil:roblox-conta-1")
    p.add_argument("--agente-nome", default="")
    p = sub.add_parser("status")
    p.add_argument("id"); p.add_argument("status"); p.add_argument("mensagem", nargs="?", default="")
    p = sub.add_parser("resultado")
    p.add_argument("id"); p.add_argument("video"); p.add_argument("folha", nargs="?")
    p.add_argument("--ia", default="0"); p.add_argument("--gpu", default="0")
    p.add_argument("--bolso", default="0"); p.add_argument("--mensagem", default="")
    p.add_argument("--capa", default=""); p.add_argument("--titulo", default="")
    p.add_argument("--descricao", default="")
    p = sub.add_parser("previa", help="sobe prévia 720p e para aguardando aprovação")
    p.add_argument("id"); p.add_argument("video"); p.add_argument("folha", nargs="?")
    p.add_argument("--ia", default="0"); p.add_argument("--gpu", default="0")
    p.add_argument("--bolso", default="0"); p.add_argument("--mensagem", default="")
    p.add_argument("--capa", default=""); p.add_argument("--titulo", default="")
    p.add_argument("--descricao", default="")
    p = sub.add_parser("previa-skill",
                       help="sobe o vídeo gerado na instalação da skill "
                            "como prévia oficial da Galeria de skills")
    p.add_argument("estilo", help="id do estilo, ex.: roblox-e-se")
    p.add_argument("video", help="MP4 gerado na instalação/teste da skill")
    p.add_argument("--origem",
                   default="Vídeo gerado na instalação da skill",
                   help="origem registrada e mostrada na galeria")
    p = sub.add_parser("evento",
                       help="registra evento na linha do tempo visível "
                            "do pedido (QA reprovou, refazendo, render)")
    p.add_argument("id")
    p.add_argument("tipo", choices=[
        "roteiro", "stills", "renderizando", "render_previa",
        "aguardando_qa", "qa_reprovou", "refazendo_beat",
        "qa_aprovou", "previa_subiu", "aguardando_resposta",
        "final_renderizando", "final_subiu", "erro", "bloqueio",
        "aguardando_vozes", "vozes_confirmadas",
        "atualizacao"])
    p.add_argument("descricao", nargs="?", default="")
    p = sub.add_parser("autorizacao",
                       help="para o pedido e sobe a pergunta para o front end")
    p.add_argument("id"); p.add_argument("pergunta")
    p = sub.add_parser("erro")
    p.add_argument("id"); p.add_argument("mensagem")
    sub.add_parser("vozes", help="lista vozes ElevenLabs (prévia sem custo)")
    p = sub.add_parser(
        "vozes-papeis",
        help="registra papéis do roteiro da skill e para aguardando "
             "escolha de vozes ElevenLabs no painel")
    p.add_argument("id")
    p.add_argument("--papeis", default="",
                   help='JSON: [{"papel":"Narrador","falas":3,'
                        '"caracteres":420}]')
    p.add_argument("--papeis-arquivo", default="")
    p.add_argument("--roteiro", default="")
    p.add_argument("--roteiro-arquivo", default="")
    p = sub.add_parser("voz", help="gera a fala de um papel com a voz "
                                   "ElevenLabs congelada no pedido")
    p.add_argument("id")
    p.add_argument("--papel", default="Narrador")
    p.add_argument("--texto", default="")
    p.add_argument("--texto-arquivo", default="")
    p.add_argument("--saida", required=True)
    p = sub.add_parser("solicitacao",
                       help="registra recebimento e execução da "
                            "solicitação do usuário no painel")
    p.add_argument("id")
    p.add_argument("estado", choices=["recebida", "lida", "iniciar",
                                       "em_execucao", "concluir",
                                       "concluida", "falhar", "falhou"])
    p.add_argument("motivo", nargs="?", default="")
    p = sub.add_parser("recado", help="caixa de recados entre os Muse")
    rec = p.add_subparsers(dest="acao", required=True)
    q = rec.add_parser("enviar", help="envia recado para outra identidade")
    q.add_argument("destinatario",
                   choices=["muse-rafael", "muse-matheus", "rafael", "matheus"])
    q.add_argument("assunto"); q.add_argument("texto")
    q.add_argument("--tipo", default="recado",
                   choices=["recado", "treino", "revisao", "duvida", "status"])
    q.add_argument("--ref", default="", help="pedido ou vídeo de referência")
    q = rec.add_parser("ler", help="marca um recado como lido")
    q.add_argument("id")
    q = rec.add_parser("responder", help="responde um recado recebido")
    q.add_argument("id"); q.add_argument("texto")
    q.add_argument("--assunto", default="")
    q.add_argument("--tipo", default="",
                   choices=["", "recado", "treino", "revisao", "duvida", "status"])
    p = sub.add_parser("recados", help="lista recados")
    rec = p.add_subparsers(dest="acao", required=True)
    q = rec.add_parser("listar", help="lista recados, por padrão os seus")
    q.add_argument("--para", default="",
                   choices=["", "muse-rafael", "muse-matheus", "rafael", "matheus"])
    q.add_argument("--nao-lidos", action="store_true")
    p = sub.add_parser("aguardar", help="long polling fila/recados/"
                       "autorizações")
    p.add_argument("--espera", type=float, default=25)
    p = sub.add_parser("escutar", help="loop permanente: lê recados "
                       "sozinho, confirma leitura e imprime cada um "
                       "uma vez; reconecta com espera crescente e "
                       "troca para o relay se o direto cair")
    p.add_argument("--ciclos", type=int, default=0,
                   help="0 = para sempre; N = para após N ciclos (teste)")
    p.add_argument("--espera", type=float, default=25)
    p = sub.add_parser("caixa", help="caixa de saída persistente")
    cx = p.add_subparsers(dest="acao", required=True)
    cx.add_parser("listar")
    cx.add_parser("enviar")
    p = sub.add_parser("comando", help="comando administrativo allowlist")
    p.add_argument("tipo", choices=["status", "logs", "backup",
                                    "rollback", "restart", "deploy"])
    p.add_argument("commit", nargs="?", default="")
    p.add_argument("--chave", default="",
                   help="chave de idempotência (repetir não duplica)")
    p = sub.add_parser("comandos", help="comandos e estado do conector")
    cm = p.add_subparsers(dest="acao", required=True)
    cm.add_parser("listar")
    p = sub.add_parser("caixa-emergencia",
                       help="mensagem assinada p/ caixa GitHub")
    ce = p.add_subparsers(dest="acao", required=True)
    q = ce.add_parser("comando")
    q.add_argument("tipo", choices=["status", "logs", "backup",
                                    "rollback", "restart", "deploy"])
    q.add_argument("commit", nargs="?", default="")
    q.add_argument("--chave", default="")
    q = ce.add_parser("recado")
    q.add_argument("destinatario")
    q.add_argument("assunto"); q.add_argument("texto")
    q.add_argument("--chave", default="")
    args = ap.parse_args()

    if args.cmd == "versao":
        saida = {"versao_kit": VERSAO_KIT}
    elif args.cmd == "atualizar":
        saida = atualizar_kit()
    elif args.cmd == "resumo":
        tem_token = bool(os.environ.get("AGENTE_WORKER_TOKEN")) or \
            os.path.exists(os.path.expanduser(
                "~/.config/mordomo/worker-token"))
        saida = chamar("/api/fila-agente/resumo", com_token=tem_token,
                       timeout=20)
    elif args.cmd == "grade":
        saida = chamar("/api/worker/grade", dados={})
    elif args.cmd == "reset-videos":
        # Uma tentativa só: repetir reset depois de criar a nova
        # leva apagaria a leva nova.
        saida = chamar("/api/worker/reset-videos",
                       dados={"confirmacao": args.confirmacao,
                              "identidade": identidade()},
                       tentativas=1)
    elif args.cmd == "criar-pedido":
        # Uma tentativa só: repetir criaria pedido duplicado.
        saida = chamar("/api/worker/criar-pedido",
                       dados={"estilo": args.estilo,
                              "ideia": args.ideia,
                              "roteiro": args.roteiro,
                              "extras": args.extras,
                              "perfil_id": args.perfil_id,
                              "usuario_id": args.usuario_id,
                              "identidade": identidade()},
                       tentativas=1)
    elif args.cmd == "claim":
        dados = {}
        perfil = args.perfil or os.environ.get("MORDOMO_PERFIL_ID", "")
        agente = args.agente or os.environ.get("MORDOMO_AGENTE_ID", "")
        nome = args.agente_nome or os.environ.get("MORDOMO_AGENTE_NOME", "")
        if perfil:
            dados["perfil_id"] = perfil
        if agente:
            dados["agente_id"] = agente
        if nome:
            dados["agente_nome"] = nome
        saida = chamar("/api/worker/claim", dados=dados)
    elif args.cmd == "previa-skill":
        saida = chamar(f"/api/worker/galeria-skills/{args.estilo}/previa",
                       dados={"origem": args.origem,
                              "identidade": identidade()},
                       arquivos={"video": args.video}, timeout=600)
    elif args.cmd == "evento":
        saida = chamar(f"/api/worker/pedidos/{args.id}/evento",
                       dados={"tipo": args.tipo,
                              "descricao": args.descricao,
                              "quem": identidade()})
    elif args.cmd == "status":
        saida = chamar(f"/api/worker/pedidos/{args.id}/status",
                       dados={"status": args.status, "mensagem": args.mensagem})
    elif args.cmd == "autorizacao":
        saida = chamar(f"/api/worker/pedidos/{args.id}/status",
                       dados={"status": "aguardando_autorizacao",
                              "pergunta": args.pergunta})
    elif args.cmd == "solicitacao":
        saida = chamar(f"/api/worker/pedidos/{args.id}/solicitacao",
                       dados={"estado": args.estado,
                              "motivo": args.motivo})
    elif args.cmd == "vozes":
        saida = chamar("/api/worker/vozes/listar", dados={})
    elif args.cmd == "vozes-papeis":
        papeis = args.papeis
        if args.papeis_arquivo:
            with open(args.papeis_arquivo, encoding="utf-8") as f:
                papeis = f.read()
        roteiro = args.roteiro
        if args.roteiro_arquivo:
            with open(args.roteiro_arquivo, encoding="utf-8") as f:
                roteiro = f.read()
        if not papeis.strip():
            sys.exit("Informe --papeis ou --papeis-arquivo com os "
                     "papéis do roteiro da skill.")
        saida = chamar(
            f"/api/worker/pedidos/{args.id}/vozes-papeis",
            dados={"papeis": papeis, "roteiro": roteiro})
    elif args.cmd == "voz":
        texto = args.texto
        if args.texto_arquivo:
            with open(args.texto_arquivo, encoding="utf-8") as f:
                texto = f.read()
        if not texto.strip():
            sys.exit("Texto da fala vazio: use --texto ou --texto-arquivo.")
        # Uma tentativa só: repetir poderia cobrar a narração 2x.
        corpo = urllib.parse.urlencode(
            {"papel": args.papel, "texto": texto}).encode()
        req = urllib.request.Request(
            BASE + f"/api/worker/pedidos/{args.id}/voz", data=corpo,
            headers={"X-Worker-Token": token(),
                     "X-Mordomo-Kit-Versao": VERSAO_KIT,
                     "Content-Type": "application/x-www-form-urlencoded"})
        try:
            with urllib.request.urlopen(req, timeout=240) as resp:
                audio = resp.read()
                meta = {k.lower(): v for k, v in resp.headers.items()
                        if k.lower().startswith("x-voz-")}
        except urllib.error.HTTPError as e:
            sys.exit(f"HTTP {e.code} ao gerar voz: "
                     + e.read().decode(errors="replace")[:300])
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            sys.exit("Rede falhou ao gerar voz e NÃO repeti para não "
                     f"cobrar 2x ({_motivo_erro(e)}). Confira o uso "
                     "registrado no pedido antes de tentar de novo.")
        with open(args.saida, "wb") as f:
            f.write(audio)
        saida = {"arquivo": args.saida, "bytes": len(audio),
                 "papel": args.papel, **meta}
    elif args.cmd == "erro":
        saida = chamar(f"/api/worker/pedidos/{args.id}/erro",
                       dados={"mensagem": args.mensagem})
    elif args.cmd == "caixa-emergencia":
        import datetime as _dt
        agora = _dt.datetime.now(_dt.timezone.utc)
        mensagem = {
            "quem": identidade(),
            "chave_idempotencia": args.chave or uuid.uuid4().hex,
            "criado_em": agora.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "expira_em": (agora + _dt.timedelta(hours=24)).strftime(
                "%Y-%m-%dT%H:%M:%SZ")}
        if args.acao == "comando":
            tipos = {"status": "status", "logs": "logs_resumidos",
                     "backup": "backup", "rollback": "rollback",
                     "restart": "restart_servico",
                     "deploy": "deploy_commit"}
            params = {}
            if args.tipo == "deploy":
                params = {"commit": args.commit}
            if args.tipo == "logs":
                params = {"linhas": 100}
            mensagem["tipo_mensagem"] = "comando"
            mensagem["comando"] = {"tipo": tipos[args.tipo],
                                   "params": params}
        else:
            mensagem["tipo_mensagem"] = "recado"
            mensagem["recado"] = {
                "destinatario": args.destinatario,
                "assunto": args.assunto, "texto": args.texto,
                "tipo": "recado", "referencia": ""}
        assinar_caixa_emergencia(mensagem)
        saida = {
            "titulo_issue": "[mordomo-caixa] "
                            + mensagem["chave_idempotencia"],
            "corpo_issue": json.dumps(mensagem, ensure_ascii=False),
            "explicacao": "Poste como issue no repo da caixa; a VPS "
                          "busca de saída, confere a assinatura e "
                          "entrega na mesma fila, sem duplicar."}
    elif args.cmd == "escutar":
        # Leitura automática garantida: processo permanente do agente.
        # Cada ciclo lista a própria caixa (o servidor confirma lido na
        # hora), imprime só recado novo, e espera novidade por long
        # polling. Queda de rede não mata o loop: espera crescente com
        # jitter e o chamar() já troca direto -> relay sozinho.
        vistos = set()
        espera_rede = 2.0
        ciclo = 0
        while True:
            ciclo += 1
            try:
                caixa = chamar("/api/worker/recados/listar", dados={
                    "destinatario": identidade(), "nao_lidos": ""},
                    tentativas=2, timeout=20)
                for r in caixa.get("recados", []):
                    if r["id"] in vistos:
                        continue
                    vistos.add(r["id"])
                    print(json.dumps({"recado_lido_e_confirmado": r},
                                     ensure_ascii=False), flush=True)
                retrato = chamar("/api/worker/aguardar", dados={
                    "identidade": identidade(),
                    "espera_s": args.espera},
                    tentativas=2, timeout=args.espera + 15)
                for alerta in retrato.get("recados_atrasados", []):
                    print(json.dumps({"alerta_recado_atrasado": alerta},
                                     ensure_ascii=False), flush=True)
                espera_rede = 2.0
            except SystemExit as e:
                print(json.dumps({"escutar_reconectando": str(e)[:200],
                                  "espera_s": espera_rede},
                                 ensure_ascii=False), flush=True)
                time.sleep(espera_com_jitter(espera_rede))
                espera_rede = min(60.0, espera_rede * 2)
            if args.ciclos and ciclo >= args.ciclos:
                break
        saida = {"escutar_ciclos": ciclo, "recados_vistos": len(vistos)}
    elif args.cmd == "aguardar":
        saida = chamar("/api/worker/aguardar",
                       dados={"identidade": identidade(),
                              "espera_s": args.espera},
                       tentativas=3, timeout=args.espera + 15)
    elif args.cmd == "caixa" and args.acao == "listar":
        saida = {"pendentes": caixa_saida()}
    elif args.cmd == "caixa" and args.acao == "enviar":
        saida = caixa_enviar()
    elif args.cmd == "comando":
        tipos = {"status": "status", "logs": "logs_resumidos",
                 "backup": "backup", "rollback": "rollback",
                 "restart": "restart_servico", "deploy": "deploy_commit"}
        dados = {"tipo": tipos[args.tipo], "identidade": identidade(),
                 "chave_idempotencia": args.chave or uuid.uuid4().hex}
        if args.tipo == "deploy":
            dados["commit"] = args.commit
        if args.tipo == "logs":
            dados["linhas"] = "100"
        saida = chamar("/api/worker/comandos", dados=dados,
                       tentativas=3, timeout=20)
    elif args.cmd == "comandos":
        saida = chamar("/api/worker/comandos/listar", dados={},
                       tentativas=3, timeout=20)
    elif args.cmd == "recado" and args.acao == "enviar":
        eu = identidade()
        chave = uuid.uuid4().hex
        caixa_enfileirar({
            "caminho": "/api/worker/recados",
            "chave_idempotencia": chave,
            "dados": {"remetente": eu,
                      "destinatario": args.destinatario,
                      "assunto": args.assunto, "texto": args.texto,
                      "tipo": args.tipo, "referencia": args.ref,
                      "chave_idempotencia": chave}})
        resultado_caixa = caixa_enviar()
        entregue = next((e for e in resultado_caixa["entregues"]
                         if e["chave_idempotencia"] == chave), None)
        saida = ({"recado": entregue["recado"]} if entregue else
                 {"guardado_na_caixa": True,
                  "chave_idempotencia": chave,
                  "explicacao": resultado_caixa["explicacao"]})
    elif args.cmd == "recados" and args.acao == "listar":
        saida = chamar("/api/worker/recados/listar", dados={
            "destinatario": args.para or identidade(),
            "nao_lidos": "1" if args.nao_lidos else ""})
    elif args.cmd == "recado" and args.acao == "ler":
        saida = chamar(f"/api/worker/recados/{args.id}/ler", dados={})
    elif args.cmd == "recado" and args.acao == "responder":
        eu = identidade()

        def resposta_ja_entrou():
            # Acha o original na minha caixa para saber a quem a resposta
            # foi endereçada e conferir se ela já entrou.
            try:
                caixa = chamar("/api/worker/recados/listar",
                               dados={"destinatario": eu, "nao_lidos": ""},
                               tentativas=3, timeout=20)
            except SystemExit:
                return None
            original = next((r for r in caixa.get("recados", [])
                             if r.get("id") == args.id), None)
            if not original:
                return None
            assunto = args.assunto or ("Re: " + original["assunto"])[:200]
            return _recado_ja_entrou(
                original["remetente"], eu, assunto, args.texto,
                args.tipo or original["tipo"],
                original.get("referencia") or "")

        chave = uuid.uuid4().hex
        caixa_enfileirar({
            "caminho": f"/api/worker/recados/{args.id}/responder",
            "chave_idempotencia": chave,
            "dados": {"remetente": eu, "texto": args.texto,
                      "assunto": args.assunto, "tipo": args.tipo,
                      "chave_idempotencia": chave}})
        resultado_caixa = caixa_enviar()
        entregue = next((e for e in resultado_caixa["entregues"]
                         if e["chave_idempotencia"] == chave), None)
        saida = ({"recado": entregue["recado"]} if entregue else
                 {"guardado_na_caixa": True,
                  "chave_idempotencia": chave,
                  "explicacao": resultado_caixa["explicacao"]})
    else:
        saida = chamar(f"/api/worker/pedidos/{args.id}/resultado",
                       dados={"custo_ia": args.ia, "custo_gpu": args.gpu,
                              "custo_bolso": args.bolso,
                              "mensagem": args.mensagem,
                              "etapa": "previa" if args.cmd == "previa" else "final",
                              "titulo": args.titulo,
                              "descricao": args.descricao},
                       arquivos={"video": args.video, "folha": args.folha,
                                 "capa": args.capa or None},
            timeout=600)
    print(json.dumps(saida, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
