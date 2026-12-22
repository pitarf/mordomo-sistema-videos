"""Voz da narração: Piper local gratuito ou ElevenLabs com voz escolhida.

A chave da ElevenLabs vive só no env do servidor
(ELEVENLABS_API_KEY, arquivo 600). Nunca vai para código, git, painel,
claim ou chat: o painel só lista vozes e o worker pede a síntese ao
servidor, que chama a ElevenLabs e devolve o áudio pronto.

Preço de referência da API (nov/2026): US$ 0,08 por 1.000 caracteres
nos modelos Multilingual v2/v3/v4 e US$ 0,04 nos Flash/Turbo.
Ajustável por ELEVENLABS_USD_POR_1K no env, sem mexer em código.
"""
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

API = "https://api.elevenlabs.io"
MODELO_PADRAO = "eleven_multilingual_v2"
# Fala pt-BR de Short: cerca de 15 caracteres por segundo narrado.
CARACTERES_POR_SEGUNDO = 15

_cache = {"em": 0.0, "dados": None}
_cache_lock = threading.Lock()


_pasta_dados = ""
_fonte_chave = ""


def configurar_pasta(pasta: str) -> None:
    """Onde o painel grava a chave colada pelo admin (write-only)."""
    global _pasta_dados
    _pasta_dados = pasta or ""


def _caminho_segredo() -> str:
    pasta = _pasta_dados or os.environ.get("PASTA_DADOS", "")
    if not pasta:
        return ""
    return os.path.join(pasta, "segredos", "elevenlabs.env")


def _chave_do_arquivo() -> str:
    caminho = _caminho_segredo()
    if not caminho or not os.path.exists(caminho):
        return ""
    try:
        with open(caminho, encoding="utf-8") as f:
            for linha in f:
                if linha.startswith("ELEVENLABS_API_KEY="):
                    return linha.split("=", 1)[1].strip()
    except OSError:
        return ""
    return ""


def chave() -> str:
    """ELEVENLABS_API_KEY do ambiente ou do arquivo protegido do painel.

    O serviço roda com ProtectSystem=strict e só escreve em
    /var/lib/novo-sistema-videos, então a chave colada no painel fica
    em segredos/elevenlabs.env (600, dono do serviço) e entra no
    processo como variável de ambiente. Nunca volta para a tela.
    """
    global _fonte_chave
    do_ambiente = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if do_ambiente and _fonte_chave != "painel":
        _fonte_chave = "ambiente"
        return do_ambiente
    do_arquivo = _chave_do_arquivo()
    if do_arquivo:
        os.environ["ELEVENLABS_API_KEY"] = do_arquivo
        _fonte_chave = "painel"
        return do_arquivo
    return do_ambiente


def chave_configurada() -> bool:
    return bool(chave())


def status_chave() -> dict:
    valor = chave()
    return {
        "configurado": bool(valor),
        "fonte": _fonte_chave if valor else "",
        # Só os 4 últimos caracteres, para reconhecer qual chave é.
        "mascara": ("••••" + valor[-4:]) if len(valor) >= 8 else "",
    }


def gravar_chave(valor: str) -> dict:
    valor = (valor or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{20,200}", valor):
        raise ValueError(
            "Chave da ElevenLabs em formato inesperado. Cole a chave "
            "inteira, sem espaços. Nada foi gravado.")
    caminho = _caminho_segredo()
    if not caminho:
        raise ValueError("Pasta de dados do servidor não configurada.")
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    temporario = caminho + ".novo"
    fd = os.open(temporario, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(f"ELEVENLABS_API_KEY={valor}\n")
    os.chmod(temporario, 0o600)
    os.replace(temporario, caminho)
    os.chmod(caminho, 0o600)
    global _fonte_chave
    os.environ["ELEVENLABS_API_KEY"] = valor
    _fonte_chave = "painel"
    with _cache_lock:
        _cache.update(em=0.0, dados=None)
    return status_chave()


def remover_chave() -> dict:
    global _fonte_chave
    if _fonte_chave == "ambiente" and not _chave_do_arquivo():
        raise ValueError(
            "A chave atual veio do ambiente do servidor "
            "(/etc/novo-sistema-videos.env), não do painel. Para "
            "remover ou trocar, edite esse arquivo no servidor ou "
            "cole uma chave nova aqui, que passa a valer.")
    caminho = _caminho_segredo()
    if caminho and os.path.exists(caminho):
        os.remove(caminho)
    os.environ.pop("ELEVENLABS_API_KEY", None)
    _fonte_chave = ""
    with _cache_lock:
        _cache.update(em=0.0, dados=None)
    return status_chave()


def modelo_padrao() -> str:
    return (os.environ.get("ELEVENLABS_MODEL_ID", "").strip()
            or MODELO_PADRAO)


def usd_por_1k(modelo: str = "") -> float:
    bruto = os.environ.get("ELEVENLABS_USD_POR_1K", "").strip()
    if bruto:
        try:
            return max(0.0, float(bruto.replace(",", ".")))
        except ValueError:
            pass
    modelo = (modelo or modelo_padrao()).lower()
    if "flash" in modelo or "turbo" in modelo or "conversational" in modelo:
        return 0.04
    return 0.08


def teto_usd_por_video() -> float:
    bruto = os.environ.get("ELEVENLABS_TETO_USD_POR_VIDEO", "").strip()
    try:
        return max(0.0, float(bruto.replace(",", "."))) if bruto else 1.00
    except ValueError:
        return 1.00


def creditos_por_caractere(modelo: str = "") -> float:
    modelo = (modelo or modelo_padrao()).lower()
    if "flash" in modelo or "turbo" in modelo or "conversational" in modelo:
        return 0.5
    return 1.0


def estimativa(caracteres: int, modelo: str = "") -> dict:
    caracteres = max(0, int(caracteres or 0))
    modelo = modelo or modelo_padrao()
    return {
        "caracteres": caracteres,
        "creditos": round(caracteres * creditos_por_caractere(modelo), 1),
        "custo_usd": round(caracteres / 1000 * usd_por_1k(modelo), 4),
        "modelo": modelo,
        "usd_por_1k": usd_por_1k(modelo),
    }


def caracteres_estimados(roteiro: str = "", duracao_s=0) -> int:
    texto = (roteiro or "").strip()
    if texto:
        return len(texto)
    try:
        duracao = int(duracao_s or 0)
    except (TypeError, ValueError):
        duracao = 0
    return max(0, duracao) * CARACTERES_POR_SEGUNDO


def normalizar_escolha(extras, permitir_sem_voz=False) -> dict:
    """Valida a escolha de voz vinda do formulário/perfil.

    Sem escolha, provedor vazio: vale a voz padrão da skill, sem o
    sistema injetar Piper nem outra voz. ElevenLabs exige voz
    escolhida (id + nome congelados no pedido). Fallback para Piper
    só entra se o usuário marcar.
    """
    extras = dict(extras or {})
    provedor = str(extras.get("voz_provedor") or "").strip().lower()
    if provedor in ("", "skill", "padrao", "padrão", "padrao-da-skill"):
        provedor = ""
    elif provedor in ("piper", "local", "gratuita", "gratuito"):
        provedor = "piper"
    elif provedor in ("elevenlabs", "eleven", "11labs"):
        provedor = "elevenlabs"
    else:
        raise ValueError("Voz: deixe vazio para a padrão da skill, ou escolha Piper ou ElevenLabs.")
    voz_id = str(extras.get("voz_id") or "").strip()
    voz_nome = str(extras.get("voz_nome") or "").strip()
    if voz_id and not re.fullmatch(r"[A-Za-z0-9_-]{4,80}", voz_id):
        raise ValueError("Voz da ElevenLabs: id inválido.")
    if len(voz_nome) > 120:
        raise ValueError("Nome da voz longo demais (máximo 120).")
    modelo = str(extras.get("voz_modelo") or "").strip() or modelo_padrao()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,60}", modelo):
        raise ValueError("Modelo de voz inválido.")
    fallback = str(extras.get("voz_fallback_piper") or "").strip().lower() \
        in ("1", "sim", "on", "true")
    if provedor == "elevenlabs" and not voz_id and not permitir_sem_voz:
        raise ValueError(
            "ElevenLabs: escolha uma voz da lista antes de pedir. "
            "Sem voz escolhida, deixe a voz padrão da skill.")
    return {
        "voz_provedor": provedor,
        "voz_id": voz_id if provedor == "elevenlabs" else "",
        "voz_nome": voz_nome if provedor == "elevenlabs" else "",
        "voz_modelo": modelo if provedor == "elevenlabs" else "",
        "voz_fallback_piper": "sim" if fallback else "nao",
    }


def estado() -> dict:
    """O que o painel pode saber: configurado ou não, sem a chave."""
    return {
        "elevenlabs_configurado": chave_configurada(),
        "modelo_padrao": modelo_padrao(),
        "usd_por_1k": usd_por_1k(),
        "teto_usd_por_video": teto_usd_por_video(),
        "caracteres_por_segundo": CARACTERES_POR_SEGUNDO,
        "piper": {"provedor": "piper", "rotulo": "Piper local (gratuito)",
                  "custo_usd": 0},
    }


def _pedir(caminho: str, corpo=None, timeout=30):
    chave_valor = chave()
    if not chave_valor:
        raise ValueError(
            "ElevenLabs não configurado no servidor: falta a chave no "
            "env (ELEVENLABS_API_KEY). Nenhuma voz foi trocada.")
    dados = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request(
        API + caminho, data=dados,
        headers={"xi-api-key": chave_valor,
                 "Content-Type": "application/json",
                 "Accept": "application/json"},
        method="POST" if dados is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.headers, resp.read()
    except urllib.error.HTTPError as e:
        detalhe = e.read().decode("utf-8", "replace")[:300]
        raise ValueError(
            f"ElevenLabs recusou ({e.code}): {detalhe}") from e
    except urllib.error.URLError as e:
        raise ValueError(f"ElevenLabs inacessível: {e.reason}") from e


def listar_vozes(forcar: bool = False) -> dict:
    """Vozes da conta, com preview_url para ouvir sem gastar crédito."""
    if not chave_configurada():
        # Catálogo validado da conta (leitura pelo conector, sem
        # custo): dá para escolher e ouvir a prévia antes de a chave
        # entrar no servidor. Gerar áudio continua exigindo a chave
        # no env do servidor, colada no campo seguro do painel.
        catalogo = []
        try:
            caminho = os.path.join(os.path.dirname(
                os.path.abspath(__file__)), "vozes_catalogo.json")
            with open(caminho, encoding="utf-8") as f:
                catalogo = json.load(f).get("vozes") or []
        except (OSError, ValueError):
            catalogo = []
        return {**estado(), "vozes": catalogo,
                "aviso": "Vozes reais da conta, com prévia. A chave "
                         "ainda não está no servidor: cole em "
                         "Configurações > ElevenLabs (admin) para gerar. "
                         "Até lá a escolha fica salva, sem gastar."}
    agora = time.time()
    with _cache_lock:
        if (not forcar and _cache["dados"]
                and agora - _cache["em"] < 600):
            return _cache["dados"]
    _, _, bruto = _pedir("/v2/voices?page_size=100")
    dados = json.loads(bruto.decode("utf-8", "replace"))
    vozes = []
    for v in dados.get("voices") or []:
        rotulos = v.get("labels") or {}
        vozes.append({
            "id": v.get("voice_id") or "",
            "nome": v.get("name") or "",
            "categoria": v.get("category") or "",
            "descricao": (v.get("description") or "")[:300],
            "preview_url": v.get("preview_url") or "",
            "idioma": rotulos.get("language") or "",
            "genero": rotulos.get("gender") or "",
            "idade": rotulos.get("age") or "",
            "uso": rotulos.get("use_case") or rotulos.get("use case") or "",
        })
    vozes = [v for v in vozes if v["id"]]
    vozes.sort(key=lambda v: v["nome"].lower())
    saida = {**estado(), "vozes": vozes, "aviso": ""}
    with _cache_lock:
        _cache.update(em=agora, dados=saida)
    return saida


def sintetizar(texto: str, voz_id: str, modelo: str = "") -> tuple:
    """Gera a narração. Devolve (mp3_bytes, meta com custo real).

    Só o servidor chama isto, com a chave do env. O custo real usa o
    header character-cost quando a ElevenLabs manda; sem ele, cai na
    estimativa por caractere, nomeada como estimativa.
    """
    texto = (texto or "").strip()
    if not texto:
        raise ValueError("Texto da narração vazio.")
    if len(texto) > 20000:
        raise ValueError("Texto da narração longo demais (máximo 20000).")
    escolha = normalizar_escolha({
        "voz_provedor": "elevenlabs", "voz_id": voz_id,
        "voz_modelo": modelo})
    est = estimativa(len(texto), escolha["voz_modelo"])
    teto = teto_usd_por_video()
    if teto and est["custo_usd"] > teto:
        raise ValueError(
            f"Narração estimada em US$ {est['custo_usd']:.2f} passa do "
            f"teto de US$ {teto:.2f} por vídeo. Nada foi gerado nem "
            "cobrado; encurte o texto ou suba o teto no env.")
    _, headers, audio = _pedir(
        f"/v1/text-to-speech/{escolha['voz_id']}"
        "?output_format=mp3_44100_128",
        {"text": texto, "model_id": escolha["voz_modelo"]},
        timeout=180)
    if not audio or len(audio) < 1000:
        raise ValueError("ElevenLabs devolveu áudio vazio ou inválido.")
    creditos = est["creditos"]
    custo = est["custo_usd"]
    fonte = "estimativa por caractere"
    bruto = headers.get("character-cost") or headers.get("Character-Cost")
    if bruto:
        try:
            creditos = float(bruto)
            # character-cost já é crédito consumido; US$ pela tabela.
            custo = round(creditos * (usd_por_1k(escolha["voz_modelo"])
                                      / 1000
                                      / creditos_por_caractere(
                                          escolha["voz_modelo"])), 4)
            fonte = "character-cost da ElevenLabs"
        except (TypeError, ValueError):
            pass
    return audio, {
        "provedor": "elevenlabs", "voz_id": escolha["voz_id"],
        "modelo": escolha["voz_modelo"], "caracteres": len(texto),
        "creditos": creditos, "custo_usd": custo, "fonte_custo": fonte,
    }


# --- Papéis de voz: narrador + cada personagem com fala ---

_RE_FALA = re.compile(
    r"^\s*(?:[-*]\s*)?([A-ZÀ-Ú][\wÀ-ú' -]{0,29}?)\s*:\s*(.+)$")
_RE_DISSE = re.compile(
    r"[\"“]([^\"”]{2,})[\"”]\s*[,—-]?\s*"
    r"(?:disse|falou|respondeu|perguntou|gritou|sussurrou)\s+"
    r"(?:o\s+|a\s+)?([A-ZÀ-Ú][\wÀ-ú]{1,29})")
# Fala natural em pt-BR: "o palito fala só uma frase no meio: "..."",
# "a vovó pergunta baixinho: "..."", "Maria diz: "..."". O nome é
# uma palavra (ou nome próprio composto) logo antes do verbo de fala;
# direção sem verbo de fala ("as velas acendem...") não vira papel.
_VERBOS_FALA = (r"(?:fala|falou|diz|disse|grita|gritou|responde|"
                r"respondeu|pergunta|perguntou|sussurra|sussurrou|"
                r"exclama|exclamou|comenta|comentou|pede|pediu|avisa|"
                r"avisou|reclama|reclamou|murmura|murmurou)")
_NOME_PERSONAGEM = (r"([A-Za-zÀ-ú][\wÀ-ú'-]{1,29}"
                    r"(?:\s+(?:de|da|do|das|dos)\s+[\wÀ-ú'-]{1,29}"
                    r"|\s+[A-ZÀ-Ú][\wÀ-ú'-]{1,29})?)")
_RE_FALA_NATURAL = re.compile(
    r"(?:(?i:\b(?:o|a|os|as)\s+)" + _NOME_PERSONAGEM +
    r"|(?<![\wÀ-ú])([A-ZÀ-Ú][\wÀ-ú'-]{1,29}"
    r"(?:\s+[A-ZÀ-Ú][\wÀ-ú'-]{1,29})?))"
    r"\s+" + _VERBOS_FALA + r"\b[^:\"“]{0,80}?\s*[:\-—]?\s*"
    r"[\"“]([^\"”]{2,})[\"”]")
# Continuação da mesma fala: '... e outra no fim: "..."',
# '... e depois responde: "..."' sem repetir o personagem.
_RE_FALA_CONTINUACAO = re.compile(
    r"\be\s+(?:outra|mais\s+uma|depois|em\s+seguida|no\s+fim|"
    r"no\s+final|ainda)\b[^:\"“]{0,60}?\s*[:\-—]\s*"
    r"[\"“]([^\"”]{2,})[\"”]", re.IGNORECASE)
_IGNORAR_PAPEL = {"ideia", "titulo", "título", "roteiro", "cena", "beat",
                  "legenda", "capa", "descricao", "descrição", "prompt",
                  "regra", "regras", "regra absurda", "onde piora",
                  "virada", "observacoes", "observações", "duracao",
                  "duração", "estilo", "voz", "elenco", "personagens",
                  "transicao", "transição", "camera", "câmera", "audio",
                  "áudio", "narracao", "narração", "ele", "ela", "isso",
                  "quem", "texto", "tela", "video", "vídeo", "skill"}
# Seções do prompt que não são fala de ninguém: nem personagem,
# nem texto do narrador (a ideia e as regras não são narradas).
_SECOES_SEM_FALA = {"ideia", "titulo", "título", "regra", "regras",
                    "prompt", "observacoes", "observações", "duracao",
                    "duração", "estilo"}


def analisar_roteiro(roteiro: str = "", ideia: str = "",
                     duracao_s=0) -> dict:
    """Quantas vozes o roteiro pede: narrador e quem tem fala.

    Heurística legível, sem IA e sem custo: linhas "NOME: fala",
    falas entre aspas com "disse Fulano" e fala natural em pt-BR
    ("o palito fala só uma frase no meio: "..." e outra no fim:
    "...""). Direção e regra não viram personagem. O resto do
    texto é do narrador. Sem roteiro, estima pelo tempo alvo, só
    narrador. O usuário pode corrigir a lista na tela antes de pedir.
    """
    texto = (roteiro or "").strip()
    papeis = {}
    ordem = []

    def garante(nome, tipo):
        chave = nome.strip().lower()
        if chave not in papeis:
            papeis[chave] = {"papel": nome.strip(), "tipo": tipo,
                             "falas": 0, "caracteres": 0}
            ordem.append(chave)
        return papeis[chave]

    if not texto:
        chars = caracteres_estimados("", duracao_s)
        narrador = garante("Narrador", "narrador")
        narrador["caracteres"] = chars
        narrador["falas"] = 1 if chars else 0
        return {"papeis": [papeis[k] for k in ordem],
                "total_caracteres": chars, "fonte": "duracao_alvo"}
    def registra(nome, fala):
        nome = " ".join(nome.split())
        if nome.lower() in _IGNORAR_PAPEL or len(nome) < 2:
            return False
        if nome.lower() in ("narrador", "narradora"):
            papel = garante("Narrador", "narrador")
        else:
            papel = garante(nome.title(), "personagem")
        papel["falas"] += 1
        papel["caracteres"] += len(fala.strip())
        return True

    resto = []
    for linha in texto.splitlines():
        m = _RE_FALA.match(linha)
        nome = (m.group(1).strip() if m else "")
        if m and nome.lower() in _SECOES_SEM_FALA:
            continue
        if m and nome.lower() == "roteiro":
            linha = m.group(2).strip()
            m = None
        # "Maria responde: "..."" é fala natural, não papel "Maria
        # Responde": nome com verbo de fala cai na heurística abaixo.
        if m and nome.lower() not in _IGNORAR_PAPEL and len(nome) >= 2 \
                and not nome.islower() \
                and not re.search(r"\b" + _VERBOS_FALA + r"\b",
                                  nome.lower()):
            registra(nome, m.group(2))
            continue
        achou = False
        ultimo_personagem = ""
        for natural in _RE_FALA_NATURAL.finditer(linha):
            quem = natural.group(1) or natural.group(2) or ""
            if registra(quem, natural.group(3)):
                achou = True
                ultimo_personagem = quem
                # "e outra no fim: "..."" é do mesmo personagem.
                cauda = linha[natural.end():]
                proxima = _RE_FALA_NATURAL.search(cauda)
                if proxima:
                    cauda = cauda[:proxima.start()]
                for continuacao in _RE_FALA_CONTINUACAO.finditer(cauda):
                    registra(ultimo_personagem, continuacao.group(1))
        for fala, quem in _RE_DISSE.findall(linha):
            if registra(quem, fala):
                achou = True
        if linha.strip():
            sobra = linha.strip()
            if achou:
                # Fala atribuída não conta de novo no narrador.
                sobra = _RE_FALA_NATURAL.sub(" ", sobra)
                sobra = _RE_FALA_CONTINUACAO.sub(" ", sobra)
                sobra = re.sub(r"[\"“][^\"”]{2,}[\"”]", " ", sobra)
                sobra = re.sub(r"\s+", " ", sobra).strip(" .;,-")
            if sobra:
                resto.append(sobra)
    texto_narrador = " ".join(resto)
    # Linha de direção não é fala: fora marcadores de cena/tempo.
    texto_narrador = re.sub(r"\[[^\]]{0,80}\]", " ", texto_narrador)
    texto_narrador = re.sub(r"\s+", " ", texto_narrador).strip()
    if texto_narrador or not papeis:
        narrador = garante("Narrador", "narrador")
        narrador["caracteres"] += len(texto_narrador)
        narrador["falas"] += 1 if texto_narrador else 0
    lista = [papeis[k] for k in ordem]
    lista.sort(key=lambda x: 0 if x["tipo"] == "narrador" else 1)
    return {"papeis": lista,
            "total_caracteres": sum(x["caracteres"] for x in lista),
            "fonte": "roteiro"}


def normalizar_papeis(bruto, padrao=None) -> list:
    """Valida a atribuição papel -> voz congelada no pedido.

    A mesma voz pode ser reaproveitada em vários papéis. Papel sem
    escolha própria só herda o campo geral deste pedido, se o usuário
    escolheu um; perfil não injeta voz.
    """
    if isinstance(bruto, str):
        try:
            bruto = json.loads(bruto) if bruto.strip() else []
        except ValueError:
            raise ValueError("Elenco de vozes precisa ser JSON válido.")
    padrao = normalizar_escolha(padrao or {})
    papeis = []
    vistos = set()
    for item in list(bruto or [])[:20]:
        if not isinstance(item, dict):
            raise ValueError("Elenco de vozes: cada papel é um objeto.")
        papel = str(item.get("papel") or "").strip()[:60]
        if len(papel) < 2:
            raise ValueError("Elenco de vozes: papel sem nome.")
        if papel.lower() in vistos:
            raise ValueError(f"Elenco de vozes: papel repetido ({papel}).")
        vistos.add(papel.lower())
        escolha = normalizar_escolha({
            "voz_provedor": item.get("voz_provedor")
            or padrao["voz_provedor"],
            "voz_id": item.get("voz_id") or padrao["voz_id"],
            "voz_nome": item.get("voz_nome") or padrao["voz_nome"],
            "voz_modelo": item.get("voz_modelo") or padrao["voz_modelo"],
            "voz_fallback_piper": item.get("voz_fallback_piper")
            or padrao["voz_fallback_piper"]})
        try:
            caracteres = max(0, int(item.get("caracteres") or 0))
            falas = max(0, int(item.get("falas") or 0))
        except (TypeError, ValueError):
            caracteres, falas = 0, 0
        papeis.append({
            "papel": papel,
            "tipo": "narrador" if papel.lower() == "narrador"
                    else str(item.get("tipo") or "personagem")[:20],
            **escolha, "caracteres": caracteres, "falas": falas})
    return papeis


def estimativa_papeis(papeis) -> dict:
    """Custo somando todas as falas; Piper entra zerado."""
    total_chars = 0
    total_usd = 0.0
    total_creditos = 0.0
    por_papel = []
    for item in papeis or []:
        chars = int(item.get("caracteres") or 0)
        if item.get("voz_provedor") == "elevenlabs":
            est = estimativa(chars, item.get("voz_modelo") or "")
        else:
            est = {"caracteres": chars, "creditos": 0, "custo_usd": 0}
        total_chars += chars
        total_usd += est["custo_usd"]
        total_creditos += est["creditos"]
        por_papel.append({"papel": item.get("papel"),
                          "provedor": item.get("voz_provedor"),
                          **est})
    return {"caracteres": total_chars,
            "creditos": round(total_creditos, 1),
            "custo_usd": round(total_usd, 4), "por_papel": por_papel}


def normalizar_papeis_detectados(bruto) -> list:
    """Papéis que a skill montou no roteiro, antes de escolher vozes.

    Só nome, tipo, falas e caracteres: nenhuma voz é escolhida aqui.
    É o que o agente registra para parar em aguardando_vozes.
    """
    if isinstance(bruto, str):
        try:
            bruto = json.loads(bruto) if bruto.strip() else []
        except ValueError:
            raise ValueError("Papéis de voz precisam ser JSON válido.")
    if not isinstance(bruto, list) or not bruto:
        raise ValueError(
            "Informe os papéis do roteiro da skill: lista com papel, "
            "falas e caracteres de cada um.")
    papeis = []
    vistos = set()
    for item in bruto[:20]:
        if not isinstance(item, dict):
            raise ValueError("Papéis de voz: cada papel é um objeto.")
        papel = " ".join(str(item.get("papel") or "").split())[:60]
        if len(papel) < 2:
            raise ValueError("Papéis de voz: papel sem nome.")
        if papel.lower() in vistos:
            raise ValueError(f"Papéis de voz: papel repetido ({papel}).")
        vistos.add(papel.lower())
        try:
            caracteres = int(item.get("caracteres") or 0)
            falas = int(item.get("falas") or 0)
        except (TypeError, ValueError):
            raise ValueError(
                f"Papéis de voz: falas/caracteres de {papel} "
                "precisam ser números.")
        if caracteres < 0 or falas < 0:
            raise ValueError(
                f"Papéis de voz: falas/caracteres de {papel} "
                "não podem ser negativos.")
        papeis.append({
            "papel": papel,
            "tipo": "narrador" if papel.lower() in ("narrador", "narradora")
                    else str(item.get("tipo") or "personagem")[:20],
            "falas": falas, "caracteres": caracteres})
    papeis.sort(key=lambda x: 0 if x["tipo"] == "narrador" else 1)
    return papeis
