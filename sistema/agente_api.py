"""Agente próprio via API do Gemini rodando a skill do dono.

RENDER_MODO=agente-api: sem cota de assinatura. Um loop de agente com
ferramentas (listar/ler/escrever arquivo, executar comando na pasta
isolada do vídeo, ver imagem) chama a API do Gemini (chave já existente
na VPS, nunca exibida), segue as instruções da skill cartoon-3d-short
instalada na VPS (dono Matheus; conteúdo nunca copiado para fora, chave
600 e ilegível para as ferramentas) e entrega saida.mp4 + folha.jpg +
resultado.json na pasta de trabalho.

Teto duro de custo de API por vídeo (AGENTE_API_TETO_USD, padrão US$ 2):
o loop para antes de qualquer chamada que já estourou o teto e registra
tokens/custo reais por vídeo. Render na Modal T4 quando o pipeline da
skill permitir; custo de GPU vem do resultado.json do agente.
"""
import base64
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request

SKILL_DIR = os.environ.get(
    "SKILL_CARTOON_DIR",
    os.path.expanduser("~/.claude/skills/cartoon-3d-short"))
# Carbon por padrão: o Neon economizou, mas entregou cena própria simples
# abaixo do nível da ponte. Qualidade primeiro, teto duro continua US$ 2.
MODELO = os.environ.get("AGENTE_API_MODELO", "gemini-4-carbon")
# Preços públicos 2026-12 (US$/1M tokens): Neon 3/15, cache 0.15;
# Carbon 4/20, cache 0.20; flash 0.75/3.75. Configurável por ambiente.
PRECOS = {
    "gemini-4-neon": (3.0, 0.15, 15.0),
    "gemini-4-carbon": (4.0, 0.20, 20.0),
    "gemini-4-hydrogen": (1.5, 0.075, 7.5),
    "gemini-3.8-flash": (0.75, 0.075, 3.75),
}
TETO_USD = float(os.environ.get("AGENTE_API_TETO_USD", "2.00"))
MAX_PASSOS = int(os.environ.get("AGENTE_API_MAX_PASSOS", "140"))
TIMEOUT_S = int(os.environ.get("AGENTE_TIMEOUT_S", str(90 * 60)))

# Nunca deixar o agente ler segredo, mesmo que peça.
_BLOQUEIOS = ("chave.txt", "modal.toml", "/etc/novo-sistema-videos",
              "GEMINI_API_KEY", "PAINEL_SENHA", "printenv", ".env")


class ErroAgenteAPI(Exception):
    pass


def _precos(modelo):
    base = PRECOS.get(modelo, (3.0, 0.15, 15.0))
    return (
        float(os.environ.get("AGENTE_API_PRECO_ENTRADA_USD_M", base[0])),
        float(os.environ.get("AGENTE_API_PRECO_CACHE_USD_M", base[1])),
        float(os.environ.get("AGENTE_API_PRECO_SAIDA_USD_M", base[2])),
    )


FERRAMENTAS = [{
    "functionDeclarations": [
        {"name": "listar", "description": "Lista arquivos de uma pasta. "
         "Caminho começa com skill/ (skill instalada, só leitura) ou "
         "trabalho/ (pasta isolada deste vídeo).",
         "parameters": {"type": "OBJECT", "properties": {
             "caminho": {"type": "STRING"}}, "required": ["caminho"]}},
        {"name": "ler", "description": "Lê um arquivo de texto (skill/ ou "
         "trabalho/). Nunca lê a chave da skill nem segredos.",
         "parameters": {"type": "OBJECT", "properties": {
             "caminho": {"type": "STRING"},
             "inicio": {"type": "INTEGER"},
             "max_chars": {"type": "INTEGER"}},
             "required": ["caminho"]}},
        {"name": "escrever", "description": "Escreve/sobrescreve arquivo "
         "na pasta trabalho/ (cria pastas).",
         "parameters": {"type": "OBJECT", "properties": {
             "caminho": {"type": "STRING"},
             "conteudo": {"type": "STRING"}},
             "required": ["caminho", "conteudo"]}},
        {"name": "executar", "description": "Executa comando shell na "
         "pasta trabalho/ (node, npm, ffmpeg, piper, modal e python3 "
         "disponíveis; variáveis MODAL_BIN, MODAL_PROFILE, "
         "MODAL_CONFIG_PATH, PIPER_BIN e PIPER_MODELO no ambiente). "
         "Devolve código de saída e cauda da saída.",
         "parameters": {"type": "OBJECT", "properties": {
             "comando": {"type": "STRING"},
             "timeout_s": {"type": "INTEGER"}},
             "required": ["comando"]}},
        {"name": "ver_imagem", "description": "Mostra uma imagem "
         "(trabalho/...) para conferência visual em resolução cheia.",
         "parameters": {"type": "OBJECT", "properties": {
             "caminho": {"type": "STRING"}}, "required": ["caminho"]}},
        {"name": "concluir", "description": "Chame só quando "
         "trabalho/saida.mp4, trabalho/folha.jpg e "
         "trabalho/resultado.json existirem e estiverem conferidos.",
         "parameters": {"type": "OBJECT", "properties": {
             "resumo": {"type": "STRING"}}, "required": ["resumo"]}},
    ]
}]


class AgenteAPI:
    def __init__(self, pasta_trabalho, transporte=None):
        self.pasta = os.path.abspath(pasta_trabalho)
        self.skill = os.path.abspath(SKILL_DIR)
        self.modelo = MODELO
        self.chave = (os.environ.get("GEMINI_API_KEY")
                      or os.environ.get("DIRETOR_API_KEY") or "")
        self.teto = TETO_USD
        self.custo_usd = 0.0
        self.chamadas = 0
        self.tokens_entrada = 0
        self.tokens_cache = 0
        self.tokens_saida = 0
        self.transporte = transporte or self._http
        self.log = []

    # -- API ---------------------------------------------------------------
    def _http(self, corpo: dict) -> dict:
        url = ("https://generativelanguage.googleapis.com/v1beta/models/"
               f"{self.modelo}:generateContent")
        req = urllib.request.Request(
            url, data=json.dumps(corpo).encode(), method="POST",
            headers={"Content-Type": "application/json",
                     "x-goog-api-key": self.chave})
        try:
            with urllib.request.urlopen(req, timeout=600) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as exc:
            detalhe = exc.read().decode(errors="ignore")[:500]
            raise ErroAgenteAPI(
                f"API Gemini falhou (HTTP {exc.code}): {detalhe}")
        except OSError as exc:
            raise ErroAgenteAPI(f"API Gemini inacessível: {exc}")

    def _chamar(self, contents):
        if not self.chave:
            raise ErroAgenteAPI("GEMINI_API_KEY não configurada na VPS")
        if self.custo_usd >= self.teto:
            raise ErroAgenteAPI(
                f"teto de API atingido: US$ {self.custo_usd:.3f} de "
                f"US$ {self.teto:.2f} em {self.chamadas} chamadas "
                f"({self.tokens_entrada} tokens entrada, "
                f"{self.tokens_saida} saída); vídeo não entregue")
        corpo = {
            "contents": contents,
            "tools": FERRAMENTAS,
            "generationConfig": {
                "temperature": 0.6,
                "maxOutputTokens": 16384,
                "thinkingConfig": {"thinkingLevel": "medium"},
            },
        }
        dados = self.transporte(corpo)
        uso = dados.get("usageMetadata") or {}
        entrada = int(uso.get("promptTokenCount") or 0)
        cache = int(uso.get("cachedContentTokenCount") or 0)
        saida = (int(uso.get("candidatesTokenCount") or 0)
                 + int(uso.get("thoughtsTokenCount") or 0))
        p_in, p_cache, p_out = _precos(self.modelo)
        self.tokens_entrada += entrada
        self.tokens_cache += cache
        self.tokens_saida += saida
        self.custo_usd = round(
            (self.tokens_entrada - self.tokens_cache) / 1e6 * p_in
            + self.tokens_cache / 1e6 * p_cache
            + self.tokens_saida / 1e6 * p_out, 4)
        self.chamadas += 1
        self._gravar_log()
        try:
            return dados["candidates"][0]["content"]
        except (KeyError, IndexError, TypeError):
            raise ErroAgenteAPI("resposta da API sem candidato: "
                                + json.dumps(dados)[:400])

    def _gravar_log(self):
        """Tokens/custo persistidos a cada chamada: mesmo se o QA ou o
        teto derrubarem o job, o custo real fica registrado no disco."""
        try:
            os.makedirs(self.pasta, exist_ok=True)
            with open(os.path.join(self.pasta, "agente-api-log.json"),
                      "w", encoding="utf-8") as f:
                json.dump({"modelo": self.modelo, "chamadas": self.chamadas,
                           "tokens_entrada": self.tokens_entrada,
                           "tokens_cache": self.tokens_cache,
                           "tokens_saida": self.tokens_saida,
                           "custo_api_usd": self.custo_usd,
                           "teto_usd": self.teto, "passos": self.log}, f)
        except OSError:
            pass

    # -- ferramentas ---------------------------------------------------------
    def _resolver(self, caminho, escrita=False):
        caminho = str(caminho or "").strip()
        if any(b in caminho for b in _BLOQUEIOS):
            raise ErroAgenteAPI(f"caminho bloqueado: {caminho}")
        if caminho.startswith("skill/"):
            if escrita:
                raise ErroAgenteAPI("skill/ é só leitura")
            base, resto = self.skill, caminho[6:]
        elif caminho.startswith("trabalho/"):
            base, resto = self.pasta, caminho[9:]
        elif caminho in ("skill", "trabalho"):
            base, resto = (self.skill if caminho == "skill" else self.pasta), ""
        else:
            raise ErroAgenteAPI("caminho deve começar com skill/ ou trabalho/")
        alvo = os.path.normpath(os.path.join(base, resto))
        if alvo != base and not alvo.startswith(base + os.sep):
            raise ErroAgenteAPI("caminho fora da pasta permitida")
        if os.path.basename(alvo) == "chave.txt":
            raise ErroAgenteAPI("a chave da skill nunca é lida")
        return alvo

    def _listar(self, caminho):
        alvo = self._resolver(caminho)
        if not os.path.isdir(alvo):
            return {"erro": f"não é pasta: {caminho}"}
        itens = []
        for nome in sorted(os.listdir(alvo))[:200]:
            if nome in ("node_modules", "chave.txt"):
                itens.append(nome + "/ (omitido)" if nome == "node_modules"
                             else "(chave omitida)")
                continue
            p = os.path.join(alvo, nome)
            itens.append(nome + ("/" if os.path.isdir(p) else
                                 f" ({os.path.getsize(p)} bytes)"))
        return {"itens": itens}

    def _ler(self, caminho, inicio=0, max_chars=24000):
        alvo = self._resolver(caminho)
        if not os.path.isfile(alvo):
            return {"erro": f"arquivo não existe: {caminho}"}
        with open(alvo, encoding="utf-8", errors="ignore") as f:
            texto = f.read()
        inicio = max(0, int(inicio or 0))
        max_chars = min(60000, max(1000, int(max_chars or 24000)))
        trecho = texto[inicio:inicio + max_chars]
        return {"conteudo": trecho, "total_chars": len(texto),
                "proximo_inicio": inicio + len(trecho)
                if inicio + len(trecho) < len(texto) else None}

    def _escrever(self, caminho, conteudo):
        alvo = self._resolver(caminho, escrita=True)
        os.makedirs(os.path.dirname(alvo), exist_ok=True)
        with open(alvo, "w", encoding="utf-8") as f:
            f.write(str(conteudo))
        return {"ok": True, "bytes": os.path.getsize(alvo)}

    def _executar(self, comando, timeout_s=600):
        comando = str(comando or "")
        if any(b in comando for b in _BLOQUEIOS):
            return {"erro": "comando bloqueado por tentar ler segredo"}
        timeout_s = min(3600, max(10, int(timeout_s or 600)))
        env = {k: v for k, v in os.environ.items()
               if k not in ("GEMINI_API_KEY", "DIRETOR_API_KEY",
                            "PAINEL_SENHA", "PAINEL_SENHA_HASH",
                            "PAINEL_SEGREDO")}
        env["PATH"] = ("/opt/node/bin:" + env.get("PATH", ""))
        env.setdefault("HOME", os.path.expanduser("~"))
        try:
            proc = subprocess.run(
                comando, shell=True, cwd=self.pasta, env=env,
                capture_output=True, text=True, timeout=timeout_s)
            saida = (proc.stdout or "") + (proc.stderr or "")
            return {"codigo": proc.returncode, "saida": saida[-12000:]}
        except subprocess.TimeoutExpired as exc:
            saida = ((exc.stdout or b"") + (exc.stderr or b""))
            if isinstance(saida, bytes):
                saida = saida.decode(errors="ignore")
            return {"erro": f"timeout de {timeout_s}s", "saida": saida[-8000:]}

    def _ver_imagem(self, caminho):
        alvo = self._resolver(caminho)
        if not os.path.isfile(alvo):
            return {"erro": f"imagem não existe: {caminho}"}, None
        # reduz para economizar tokens sem perder leitura da cena
        reduzida = alvo + ".qa.jpg"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", alvo,
             "-vf", "scale='min(720,iw)':-2", "-q:v", "4", reduzida],
            capture_output=True, timeout=60)
        usar = reduzida if os.path.exists(reduzida) else alvo
        with open(usar, "rb") as f:
            dados = base64.b64encode(f.read()).decode()
        return {"ok": True, "imagem": caminho}, {
            "inline_data": {"mime_type": "image/jpeg", "data": dados}}

    def _ferramenta(self, nome, args):
        args = args or {}
        try:
            if nome == "listar":
                return self._listar(args.get("caminho")), None
            if nome == "ler":
                return self._ler(args.get("caminho"), args.get("inicio"),
                                 args.get("max_chars")), None
            if nome == "escrever":
                return self._escrever(args.get("caminho"),
                                      args.get("conteudo")), None
            if nome == "executar":
                return self._executar(args.get("comando"),
                                      args.get("timeout_s")), None
            if nome == "ver_imagem":
                return self._ver_imagem(args.get("caminho"))
            return {"erro": f"ferramenta desconhecida: {nome}"}, None
        except ErroAgenteAPI as exc:
            return {"erro": str(exc)}, None
        except Exception as exc:  # ferramenta nunca derruba o loop
            return {"erro": f"{type(exc).__name__}: {exc}"}, None

    def _gate_template(self):
        """Trava de nível (Rafael, 2026-12-16): concluir só com o
        template/engine Remotion da skill de verdade no projeto.
        Cena Three.js própria simplificada é rejeitada aqui, não no
        olho do usuário. Devolve lista de faltas (vazia = passou)."""
        faltas = []
        proj = os.path.join(self.pasta, "project")
        pkg = os.path.join(proj, "package.json")
        if not os.path.isfile(pkg):
            faltas.append("trabalho/project/package.json (projeto "
                          "Remotion a partir do template da skill)")
        else:
            try:
                with open(pkg, encoding="utf-8") as f:
                    deps = json.load(f)
                todas = {**(deps.get("dependencies") or {}),
                         **(deps.get("devDependencies") or {})}
                if not any("remotion" in k for k in todas):
                    faltas.append("dependência remotion no package.json")
                if "three" not in todas:
                    faltas.append("dependência three no package.json")
            except (OSError, ValueError):
                faltas.append("package.json ilegível")
        tem_tsx = False
        for raiz, pastas, arquivos in os.walk(proj):
            pastas[:] = [p for p in pastas if p != "node_modules"]
            if any(a.endswith((".tsx", ".ts")) for a in arquivos):
                tem_tsx = True
                break
        if not tem_tsx:
            faltas.append("código .ts/.tsx do template em trabalho/project")
        rj = os.path.join(self.pasta, "resultado.json")
        if os.path.isfile(rj):
            try:
                with open(rj, encoding="utf-8") as f:
                    res = json.load(f)
                if res.get("template_skill") is not True:
                    faltas.append('resultado.json com "template_skill": true')
                if "remotion" not in str(res.get("engine", "")).lower():
                    faltas.append('resultado.json com "engine" citando '
                                  "remotion")
            except (OSError, ValueError):
                faltas.append("resultado.json ilegível")
        saida = os.path.join(self.pasta, "saida.mp4")
        if os.path.isfile(saida) and os.path.getsize(saida) < 500_000:
            faltas.append("saida.mp4 pequeno demais para o padrão "
                          "(render completo, não placeholder)")
        return faltas

    # -- loop ----------------------------------------------------------------
    def rodar(self, video: dict) -> dict:
        if not os.path.isdir(self.skill):
            raise ErroAgenteAPI(f"skill não instalada em {self.skill}")
        if not os.path.isdir(os.path.join(self.skill, "templates")):
            raise ErroAgenteAPI(
                "skill sem templates/ baixados: rodar a abertura da "
                "skill antes de gerar (assinatura do dono)")
        os.makedirs(self.pasta, exist_ok=True)
        campos = [
            ("Ideia", video.get("ideia")), ("Roteiro", video.get("roteiro")),
            ("Título", video.get("titulo")),
            ("Duração alvo (s)", video.get("duracao_s")),
            ("Personagens", video.get("personagens")),
            ("Cenário", video.get("cenario")), ("Tom", video.get("tom")),
            ("Não pode faltar", video.get("nao_pode_faltar")),
            ("Evitar", video.get("evitar")),
        ]
        pedido = "\n".join(f"- {k}: {v}" for k, v in campos if v)
        sistema = (
            "Você é o agente de produção de vídeos do sistema do dono. "
            "A skill cartoon-3d-short do dono está em skill/ (só leitura; "
            "a chave dela nunca é lida nem exibida por você, os scripts da "
            "skill cuidam disso). Comece lendo skill/SKILL.md e siga o "
            "fluxo dela à risca, incluindo a abertura/conferência de "
            "assinatura que ela mandar. Trabalhe só em trabalho/.\n"
            "Regras fixas do dono: vídeo vertical em português brasileiro; "
            "narração local gratuita Piper (PIPER_BIN/PIPER_MODELO no "
            "ambiente), sem ElevenLabs; legenda palavra por palavra dentro "
            "da tela; conferir stills/frames em resolução cheia e em "
            "sequência com ver_imagem antes de entregar, corrigindo defeito "
            "em vez de entregar quebrado; render final na GPU Modal T4 "
            "(MODAL_BIN/MODAL_PROFILE/MODAL_CONFIG_PATH no ambiente) "
            "quando o pipeline permitir, nunca render por software lento "
            "se houver caminho GPU; objeto de verdade, ser vivo 2D, "
            "expressão variada, nada de objeto aleatório sem relação com a "
            "frase. OBRIGATÓRIO, sem exceção: monte o projeto em "
            "trabalho/project a partir do template/engine Remotion da "
            "skill (skill/templates e referências dela), adaptando "
            "elenco, mundo e história ao pedido. É proibido escrever "
            "motor/cena Three.js própria simplificada, HTML solto ou "
            "primitivas juntadas sugerindo objeto: isso já foi entregue "
            "abaixo do padrão e reprovado pelo dono. A conclusão é "
            "travada por código: sem project/package.json com remotion "
            "+ three, sem código .ts/.tsx do template e sem "
            "resultado.json declarando template_skill/engine, o sistema "
            "recusa concluir e manda refazer. Personagem no padrão da "
            "referência: cabeça oval branca enorme com contorno preto "
            "grosso, rosto mínimo, tronco pequeno com figurino detalhado "
            "e consistente, braços e pernas pretos finos e longos que "
            "dobram sem junta marcada; ser vivo sempre 2D integrado à "
            "luz e à sombra da cena. Cenário 3D denso e detalhado em "
            "camadas, objeto herói de verdade ocupando o quadro, câmera "
            "em movimento quase contínuo variando macro, plano aberto, "
            "close e órbita, nova composição a cada cerca de 2 segundos, "
            "transição dirigida ligada à frase. Antes do render "
            "completo, gere stills, veja com ver_imagem e compare com "
            "esse padrão: boneco pequeno perdido em cenário vazio, "
            "primitiva visível, legenda fora ou cortada, expressão "
            "repetida e câmera parada são defeito que você corrige, "
            "não entrega. Duração final perto da pedida (roteiro com "
            "palavras suficientes). Movimento vivo contínuo: câmera e "
            "personagem nunca parados por mais de 0,4s, senão o QA de "
            "frame congelado reprova; confira com freezedetect do ffmpeg "
            "antes de concluir e corrija se congelar.\n"
            f"Orçamento duro de API deste vídeo: US$ {self.teto:.2f}. "
            "Seja econômico: leia só o necessário, não releia arquivo "
            "inteiro sem motivo, saídas de comando são cortadas, corrija "
            "em poucas rodadas e conclua assim que estiver bom.\n"
            "Entrega obrigatória em trabalho/: saida.mp4, folha.jpg, "
            "project/ (template da skill adaptado) e resultado.json com "
            "{\"duracao_s\": numero, \"custo_gpu_credito_usd\": numero, "
            "\"template_skill\": true, \"engine\": \"remotion+three\", "
            "\"observacoes\": texto}. "
            "Só então chame concluir.")
        contents = [{"role": "user", "parts": [{"text":
                     sistema + "\n\nPEDIDO DO USUÁRIO:\n" + pedido}]}]
        t0 = time.time()
        for passo in range(MAX_PASSOS):
            if time.time() - t0 > TIMEOUT_S:
                raise ErroAgenteAPI(
                    f"agente-API passou de {TIMEOUT_S // 60} min "
                    f"(custo API US$ {self.custo_usd:.3f})")
            conteudo = self._chamar(contents)
            contents.append(conteudo)
            chamadas = [p["functionCall"] for p in conteudo.get("parts", [])
                        if p.get("functionCall")]
            if not chamadas:
                texto = "".join(p.get("text", "")
                                for p in conteudo.get("parts", []))
                contents.append({"role": "user", "parts": [{"text":
                    "Continue com as ferramentas até entregar "
                    "trabalho/saida.mp4, folha.jpg e resultado.json e "
                    "chamar concluir. Última mensagem sua: "
                    + texto[:500]}]})
                continue
            respostas, imagens = [], []
            concluiu = False
            for chamada in chamadas:
                nome = chamada.get("name", "")
                args = chamada.get("args") or {}
                self.log.append({"passo": passo, "ferramenta": nome,
                                 "custo_usd": self.custo_usd})
                if nome == "concluir":
                    faltando = [f for f in ("saida.mp4", "folha.jpg",
                                            "resultado.json")
                                if not os.path.exists(
                                    os.path.join(self.pasta, f))]
                    faltando += self._gate_template()
                    if faltando:
                        resultado = {"erro": "faltam arquivos: "
                                     + ", ".join(faltando)}
                    else:
                        resultado = {"ok": True}
                        concluiu = True
                    imagem = None
                else:
                    resultado, imagem = self._ferramenta(nome, args)
                respostas.append({"functionResponse": {
                    "name": nome, "response": resultado}})
                if imagem:
                    imagens.append(imagem)
            contents.append({"role": "user",
                             "parts": respostas + imagens})
            if concluiu:
                break
        else:
            raise ErroAgenteAPI(
                f"agente-API não concluiu em {MAX_PASSOS} passos "
                f"(custo API US$ {self.custo_usd:.3f})")
        parede = round(time.time() - t0, 1)
        resultado = {}
        rj = os.path.join(self.pasta, "resultado.json")
        if os.path.exists(rj):
            with open(rj, encoding="utf-8") as f:
                resultado = json.load(f)
        return {
            "video": os.path.join(self.pasta, "saida.mp4"),
            "folha": os.path.join(self.pasta, "folha.jpg"),
            "parede_s": parede,
            "custo_api_usd": self.custo_usd,
            "custo_gpu_credito": float(
                resultado.get("custo_gpu_credito_usd") or 0.0),
            "duracao_s": resultado.get("duracao_s"),
            "observacoes": resultado.get("observacoes", ""),
            "tokens": {"entrada": self.tokens_entrada,
                       "cache": self.tokens_cache,
                       "saida": self.tokens_saida,
                       "chamadas": self.chamadas, "modelo": self.modelo,
                       "teto_usd": self.teto},
        }


def gerar_com_agente_api(video: dict, pasta_trabalho: str,
                         transporte=None) -> dict:
    return AgenteAPI(pasta_trabalho, transporte=transporte).rodar(video)
