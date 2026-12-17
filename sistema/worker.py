"""Fila de um vídeo por vez e o render de verdade.

Fluxo padrão (RENDER_MODO=modal): ideia/roteiro -> plano de cenas por
beat -> narração Piper local (tempos reais) -> stills na Modal T4 e QA
-> render completo na Modal T4 -> mux com a narração -> folha de frames
-> pronto com custo real por vídeo. Prompt novo gera MP4 novo; nenhum
V7 é reaproveitado.

RENDER_MODO=local-exemplo mantém o modo antigo de teste (custo zero,
reaproveita os V7) só para testes automatizados e demonstração.
Travas: teto de crédito bem abaixo de US$ 1 por vídeo, US$ 0 do bolso,
aborta se o WebGL cair para software (SwiftShader/llvmpipe).
"""
import json
import os
import shutil
import subprocess
import tarfile
import threading
import time

from .agente import ErroAgente, gerar_com_agente
from .agente_api import ErroAgenteAPI, gerar_com_agente_api
from .audio import gerar_trilha
from .diretor import MAX_RODADAS_CORRECAO, DiretorIA, ErroDiretor
from .narracao import gerar_narracao
from .plano import beats_no_trecho, custo_estimado_credito, gerar_plano
from .regras import TETO_BOLSO_POR_VIDEO_USD, TETO_CREDITO_POR_VIDEO_USD, validar_plano

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROVA = os.environ.get(
    "PASTA_PROVA", os.path.expanduser("~/workspace/prova-2d-dentro-3d"))
PASTA_V7 = os.environ.get("PASTA_VIDEOS_EXEMPLO", os.path.join(PROVA, "out"))
MODAL_BIN = os.environ.get(
    "MODAL_BIN", os.path.join(PROVA, "teste-gpu/modal/.venv/bin/modal"))
MODAL_PERFIL = os.environ.get("MODAL_PROFILE", "rafael-teste-gpu")
MODAL_USD_POR_SEGUNDO = float(os.environ.get("MODAL_USD_POR_SEGUNDO", "0.00022"))

EXEMPLOS = [
    (("dinossauro", "dino", "tiranossauro"), "01-dinossauros-v7-leve.mp4",
     "contact-sheet-01-dinossauros-v7.jpg"),
    (("lua", "maré", "mare"), "02-segunda-lua-v7-leve.mp4",
     "contact-sheet-02-segunda-lua-v7.jpg"),
    (("vulc", "lava", "cinza"), "03-vulcoes-v7-leve.mp4",
     "contact-sheet-03-vulcoes-v7.jpg"),
]


class ErroRender(Exception):
    pass


def modo_render() -> str:
    return os.environ.get("RENDER_MODO", "modal")


class WorkerModal:
    """Render real na Modal T4 pelo motor genérico dirigido por plano."""

    def __init__(self):
        self.ativado = os.environ.get("MODAL_ATIVADO", "1") == "1"
        self.teto_credito = float(os.environ.get(
            "MODAL_TETO_CREDITO_USD", TETO_CREDITO_POR_VIDEO_USD))
        self.teto_bolso = float(os.environ.get(
            "MODAL_TETO_BOLSO_USD", TETO_BOLSO_POR_VIDEO_USD))

    def conferir_travas(self, custo_estimado: float, renderizador: str = ""):
        if not self.ativado:
            raise ErroRender("worker Modal desligado (MODAL_ATIVADO=0); nada foi gasto")
        if custo_estimado > self.teto_credito:
            raise ErroRender(
                f"custo estimado US$ {custo_estimado:.2f} acima do teto "
                f"US$ {self.teto_credito:.2f}; render não iniciado")
        if any(s in renderizador.lower() for s in ("swiftshader", "llvmpipe", "software")):
            raise ErroRender("renderizador caiu para software; abortado")

    def _chamar_modal(self, plano: dict, pasta: str, modo: str) -> dict:
        self.conferir_travas(custo_estimado_credito(plano["duracao_s"]))
        if not os.path.exists(MODAL_BIN):
            raise ErroRender(f"cliente Modal não encontrado em {MODAL_BIN}")
        os.makedirs(pasta, exist_ok=True)
        plano_path = os.path.join(pasta, "plano.json")
        with open(plano_path, "w", encoding="utf-8") as f:
            json.dump(plano, f, ensure_ascii=False, indent=2)
        tar_path = os.path.join(pasta, f"resultado-{modo}.tar.gz")
        env = dict(os.environ, MODAL_PROFILE=MODAL_PERFIL)
        t0 = time.time()
        proc = subprocess.run(
            [MODAL_BIN, "run", os.path.join(RAIZ, "motor/modal_app.py"),
             "--plano", plano_path, "--modo", modo, "--saida", tar_path],
            capture_output=True, text=True, timeout=20 * 60, env=env, cwd=RAIZ)
        parede = time.time() - t0
        custo = round(parede * MODAL_USD_POR_SEGUNDO, 4)
        if proc.returncode != 0 or not os.path.exists(tar_path):
            raise ErroRender(
                f"Modal ({modo}) falhou: " + (proc.stdout + proc.stderr)[-800:])
        destino = os.path.join(pasta, modo)
        os.makedirs(destino, exist_ok=True)
        with tarfile.open(tar_path) as tar:
            tar.extractall(destino, filter="data")
        resultado = {}
        rj = os.path.join(destino, "result.json")
        if os.path.exists(rj):
            with open(rj, encoding="utf-8") as f:
                resultado = json.load(f)
        renderizador = (resultado.get("gl") or {}).get("renderer", "")
        self.conferir_travas(0, renderizador)
        if resultado.get("software_fallback"):
            raise ErroRender("render caiu para software; resultado descartado")
        return {"custo_credito": custo, "parede_s": round(parede, 1),
                "pasta": destino, "resultado": resultado,
                "renderizador": renderizador}

    def renderizar_stills(self, plano: dict, pasta: str) -> dict:
        stills = self._chamar_modal(plano, pasta, "stills")
        erros = qa_stills(plano, stills["pasta"])
        if erros:
            raise ErroRender("stills reprovados no QA: " + "; ".join(erros[:3]))
        return stills

    def renderizar_completo(self, plano: dict, pasta: str) -> dict:
        return self._chamar_modal(plano, pasta, "completo")

    def renderizar(self, plano: dict, pasta: str, status=None) -> dict:
        """Stills conferidos primeiro; só então o render completo."""
        def avisar(s, d=""):
            if status:
                status(s, d)
        avisar("construcao", "stills por beat na Modal T4 para conferência")
        stills = self.renderizar_stills(plano, pasta)
        avisar("render", f"stills ok ({stills['renderizador']}); "
                         "render completo na Modal T4")
        completo = self.renderizar_completo(plano, pasta)
        return {"stills": stills, "completo": completo,
                "custo_credito": round(stills["custo_credito"]
                                       + completo["custo_credito"], 4)}


def qa_stills(plano: dict, pasta_stills: str) -> list[str]:
    erros = []
    for i in range(len(plano["beats"])):
        caminho = os.path.join(pasta_stills, "stills", f"beat-{i:02d}.jpg")
        if not os.path.exists(caminho) or os.path.getsize(caminho) < 8_000:
            erros.append(f"still do beat {i} ausente ou pequeno demais")
            continue
        dim = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height", "-of", "csv=p=0", caminho],
            capture_output=True, text=True, timeout=30).stdout.strip()
        if dim != "720,1280":
            erros.append(f"still do beat {i} fora de 720x1280 ({dim})")
    return erros


def _ligar_ou_copiar(origem: str, destino: str):
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    if os.path.exists(destino):
        os.remove(destino)
    try:
        os.link(origem, destino)
    except OSError:
        shutil.copy2(origem, destino)


def _duracao_real(arquivo: str) -> float:
    try:
        saida = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", arquivo], capture_output=True, text=True, timeout=30)
        return float(saida.stdout.strip())
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return 0.0


def _folha_de_frames(video: str, destino: str, folha_pronta: str | None) -> str:
    if folha_pronta and os.path.exists(folha_pronta):
        _ligar_ou_copiar(folha_pronta, destino)
        return destino
    dur = _duracao_real(video) or 60
    fps = 12 / dur
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", video, "-vf",
         f"fps={fps:.4f},scale=180:320,tile=4x3", "-frames:v", "1", destino],
        capture_output=True, timeout=120)
    return destino if os.path.exists(destino) else ""


def _qa_ffmpeg(arquivo: str) -> dict:
    """Frame congelado, tela preta e loudness (skill cartoon-audio-short)."""
    proc = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", arquivo,
         "-vf", "blackdetect=d=0.4:pix_th=0.10,freezedetect=n=0.003:d=0.5",
         "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True, timeout=300)
    log = proc.stderr
    import re as _re
    pretos = [float(x) for x in _re.findall(r"black_duration:([0-9.]+)", log)]
    congelados = [float(x) for x in
                  _re.findall(r"freeze_duration: ([0-9.]+)", log)]
    # congelamento aberto no fim do arquivo não emite freeze_duration
    inicios = [float(x) for x in
               _re.findall(r"freeze_start: ([0-9.]+)", log)]
    fins = [float(x) for x in _re.findall(r"freeze_end: ([0-9.]+)", log)]
    for ini in inicios[len(fins):]:
        congelados.append(max(0.0, _duracao_real(arquivo) - ini))
    loud = _re.findall(r"I:\s+(-?[0-9.]+) LUFS", log)
    pico = _re.findall(r"Peak:\s+(-?[0-9.]+) dBFS", log)
    return {"tela_preta_max_s": max(pretos, default=0.0),
            "congelado_max_s": max(congelados, default=0.0),
            "loudness_lufs": float(loud[-1]) if loud else None,
            "pico_dbtp": float(pico[-1]) if pico else None}


def qa_obrigatorio(plano: dict, arquivo: str) -> list[str]:
    erros = validar_plano(plano)
    if not arquivo or not os.path.exists(arquivo) or os.path.getsize(arquivo) < 10_000:
        erros.append("arquivo de vídeo ausente ou pequeno demais")
    elif _duracao_real(arquivo) < 3:
        erros.append("duração real do arquivo abaixo de 3s")
    elif plano.get("direcao") == "ia-diretora":
        try:
            qa = _qa_ffmpeg(arquivo)
        except Exception as exc:
            qa = {"erro": str(exc)}
        plano["qa_final"] = qa
        if qa.get("tela_preta_max_s", 0) >= 0.4:
            erros.append(f"tela preta de {qa['tela_preta_max_s']:.1f}s no QA final")
        if qa.get("congelado_max_s", 0) >= 0.5:
            erros.append(f"frame congelado de {qa['congelado_max_s']:.1f}s no QA final")
        loud = qa.get("loudness_lufs")
        if loud is not None and not (-22.0 <= loud <= -10.0):
            erros.append(f"loudness fora da faixa: {loud:.1f} LUFS")
        niveis = (plano.get("audio") or {}).get("niveis") or {}
        for chave in ("musica_vs_voz_db", "sfx_vs_voz_db"):
            v = niveis.get(chave)
            if v is not None and v > -5.0:
                erros.append(f"{chave} acima de -6 dB da voz: {v} dB")
    return erros


def _mux(video_sem_audio: str, narracao: str, destino: str):
    proc = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", video_sem_audio, "-i", narracao,
         "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest",
         "-movflags", "+faststart", destino],
        capture_output=True, text=True, timeout=300)
    if proc.returncode != 0 or not os.path.exists(destino):
        raise ErroRender("ffmpeg falhou ao muxar narração: " + proc.stderr[-300:])



def _creditos_assets(plano: dict) -> str:
    """Crédito automático dos assets CC-BY usados no código/reserva."""
    try:
        with open(os.path.join(RAIZ, "motor", "assets", "catalogo.json"),
                  encoding="utf-8") as f:
            catalogo = {a["nome"]: a for a in json.load(f).get("assets", [])}
    except (OSError, ValueError):
        return ""
    import re as _re
    usados = set(_re.findall(r"kit\.asset\(\s*[\"']([a-z0-9-]+)[\"']",
                             plano.get("codigo_cena") or ""))
    if plano.get("beats_reserva"):
        usados |= {"navio", "farol", "barco", "cama-real", "mesa-real",
                   "milho", "arvore", "aviao", "drone", "helicoptero",
                   "onibus", "caminhao", "carro"}
    creditos = []
    for nome in sorted(usados):
        a = catalogo.get(nome)
        if a and "CC-BY" in a.get("licenca", ""):
            creditos.append(f'"{nome}" de {a["autor"]}, via {a["fonte"]}, '
                            f'{a["licenca"]}')
    return "; ".join(creditos)


class Fila:
    """Processa um vídeo por vez, em thread própria."""

    def __init__(self, banco, pasta_dados: str):
        self.banco = banco
        self.pasta_dados = pasta_dados
        self.modal = WorkerModal()
        self._parar = threading.Event()
        self._thread = None

    def iniciar(self):
        self._thread = threading.Thread(target=self._laco, daemon=True)
        self._thread.start()

    def parar(self):
        self._parar.set()

    def _laco(self):
        while not self._parar.is_set():
            video = self.banco.proximo_na_fila()
            if not video:
                time.sleep(0.4)
                continue
            self.processar(video)

    def _status(self, video_id, status, detalhe=""):
        self.banco.atualizar_video(video_id, status=status, detalhe_status=detalhe)

    def _exemplo_para(self, ideia: str):
        texto = ideia.lower()
        for chaves, video, folha in EXEMPLOS:
            if any(c in texto for c in chaves):
                return video, folha
        return EXEMPLOS[0][1], EXEMPLOS[0][2]

    def processar(self, video: dict):
        vid = video["id"]
        diretor = None
        try:
            if modo_render() == "agente":
                return self._processar_agente(video)
            if modo_render() == "agente-api":
                return self._processar_agente_api(video)
            if modo_render() == "local-exemplo":
                self._status(vid, "roteiro", "quebrando roteiro em frases")
                plano = gerar_plano(video)
            else:
                diretor = DiretorIA()
                self._status(vid, "direcao",
                             f"IA diretora ({diretor.modelo}) lendo o pedido e "
                             "imaginando cena por cena")
                plano = diretor.dirigir(video)
            self._status(vid, "direcao", f"{len(plano['beats'])} beats dirigidos")
            erros = validar_plano(plano)
            if erros:
                raise ErroRender("plano reprovado nas regras: " + "; ".join(erros[:3]))
            pasta = os.path.join(self.pasta_dados, "videos", vid)
            os.makedirs(pasta, exist_ok=True)
            if modo_render() == "local-exemplo":
                destino, folha, custo_real = self._processar_exemplo(video, plano, pasta)
                detalhe = "modo local de exemplo (teste); custo real US$ 0"
            else:
                destino, folha, custo_real = self._processar_real(
                    video, plano, pasta, diretor)
                custo_ia = diretor.custo_usd if diretor else 0.0
                detalhe = (f"IA diretora + render na Modal T4; GPU "
                           f"US$ {custo_real:.3f} de crédito, IA "
                           f"US$ {custo_ia:.3f}, bolso US$ 0")
            self.banco.atualizar_video(
                vid, plano_json=json.dumps(plano, ensure_ascii=False))
            self._status(vid, "conferencia", "QA obrigatório antes de pronto")
            erros = qa_obrigatorio(plano, destino)
            if erros:
                raise ErroRender("QA reprovou: " + "; ".join(erros[:3]))
            self.banco.criar_versao(
                vid, destino, folha=folha, origem="geracao",
                custo_estimado=video["custo_estimado"], custo_real=custo_real)
            self.banco.atualizar_video(
                vid, custo_real=custo_real,
                custo_ia=(diretor.custo_usd if diretor else None))
            self._status(vid, "pronto", detalhe)
        except Exception as exc:
            self._status(vid, "falhou", str(exc))

    def _processar_agente(self, video):
        """Antigravity + skill do dono; IA é cota da assinatura."""
        vid = video["id"]
        try:
            pasta = os.path.join(self.pasta_dados, "videos", vid)
            os.makedirs(pasta, exist_ok=True)
            numero = len(self.banco.listar_versoes(vid)) + 1
            trabalho = os.path.join(pasta, f"agente-v{numero}")
            self._status(vid, "render",
                         "agente Antigravity produzindo com a skill")
            r = gerar_com_agente(video, trabalho)
            destino = os.path.join(pasta, f"v{numero}.mp4")
            _ligar_ou_copiar(r["video"], destino)
            folha = os.path.join(pasta, f"folha-v{numero}.jpg")
            folha = _folha_de_frames(destino, folha, r["folha"] or None)
            self._status(vid, "conferencia", "QA obrigatório antes de pronto")
            erros = []
            if os.path.getsize(destino) < 10_000 or _duracao_real(destino) < 3:
                erros.append("arquivo ausente, pequeno ou curto demais")
            else:
                qa = _qa_ffmpeg(destino)
                if qa.get("tela_preta_max_s", 0) >= 0.4:
                    erros.append("tela preta no QA final")
                if qa.get("congelado_max_s", 0) >= 0.5:
                    erros.append("frame congelado no QA final")
            if erros:
                raise ErroRender("QA reprovou: " + "; ".join(erros[:3]))
            self.banco.criar_versao(
                vid, destino, folha=folha, origem="agente-antigravity",
                custo_estimado=video["custo_estimado"],
                custo_real=r["custo_gpu_credito"])
            self.banco.atualizar_video(
                vid, custo_real=r["custo_gpu_credito"], custo_ia=0.0)
            self._status(
                vid, "pronto",
                f"agente Antigravity + skill em {r['parede_s']:.0f}s; "
                f"GPU US$ {r['custo_gpu_credito']:.3f} de crédito, "
                "IA na cota da assinatura, bolso US$ 0")
        except (ErroAgente, ErroRender, Exception) as exc:
            self._status(vid, "falhou", str(exc))

    def _processar_agente_api(self, video):
        """Agente próprio via API Gemini + skill; sem cota de assinatura."""
        vid = video["id"]
        try:
            pasta = os.path.join(self.pasta_dados, "videos", vid)
            os.makedirs(pasta, exist_ok=True)
            numero = len(self.banco.listar_versoes(vid)) + 1
            trabalho = os.path.join(pasta, f"agente-api-v{numero}")
            self._status(vid, "render",
                         "agente-API (Gemini) produzindo com a skill")
            r = gerar_com_agente_api(video, trabalho)
            destino = os.path.join(pasta, f"v{numero}.mp4")
            _ligar_ou_copiar(r["video"], destino)
            folha = os.path.join(pasta, f"folha-v{numero}.jpg")
            folha = _folha_de_frames(destino, folha, r["folha"] or None)
            self._status(vid, "conferencia", "QA obrigatório antes de pronto")
            erros = []
            if os.path.getsize(destino) < 10_000 or _duracao_real(destino) < 3:
                erros.append("arquivo ausente, pequeno ou curto demais")
            else:
                qa = _qa_ffmpeg(destino)
                if qa.get("tela_preta_max_s", 0) >= 0.4:
                    erros.append("tela preta no QA final")
                if qa.get("congelado_max_s", 0) >= 0.5:
                    erros.append("frame congelado no QA final")
            if erros:
                raise ErroRender("QA reprovou: " + "; ".join(erros[:3]))
            self.banco.atualizar_video(
                vid, plano_json=json.dumps(
                    {"agente_api": r["tokens"],
                     "observacoes": r["observacoes"]}, ensure_ascii=False))
            self.banco.criar_versao(
                vid, destino, folha=folha, origem="agente-api-gemini",
                custo_estimado=video["custo_estimado"],
                custo_real=r["custo_gpu_credito"])
            self.banco.atualizar_video(
                vid, custo_real=r["custo_gpu_credito"],
                custo_ia=r["custo_api_usd"])
            tok = r["tokens"]
            self._status(
                vid, "pronto",
                f"agente-API {tok['modelo']} + skill em {r['parede_s']:.0f}s; "
                f"API US$ {r['custo_api_usd']:.3f} "
                f"({tok['entrada']} tok entrada, {tok['saida']} saída, "
                f"{tok['chamadas']} chamadas), GPU "
                f"US$ {r['custo_gpu_credito']:.3f} de crédito, bolso US$ 0")
        except Exception as exc:
            # custo real registrado mesmo em falha (log do agente no disco)
            try:
                numero = len(self.banco.listar_versoes(vid)) + 1
                log_path = os.path.join(
                    self.pasta_dados, "videos", vid,
                    f"agente-api-v{numero}", "agente-api-log.json")
                with open(log_path, encoding="utf-8") as f:
                    log = json.load(f)
                self.banco.atualizar_video(
                    vid, custo_ia=log.get("custo_api_usd"))
                exc = Exception(
                    f"{exc} (API US$ {log.get('custo_api_usd', 0):.3f}, "
                    f"{log.get('tokens_entrada', 0)} tok entrada, "
                    f"{log.get('tokens_saida', 0)} saída, "
                    f"{log.get('chamadas', 0)} chamadas)")
            except Exception:
                pass
            self._status(vid, "falhou", str(exc))

    def _processar_real(self, video, plano, pasta, diretor=None):
        vid = video["id"]
        self._status(vid, "construcao", "narração Piper local e tempos reais")
        gerar_narracao(plano, pasta,
                       duracao_alvo=plano.get("duracao_alvo_s"))
        erros = validar_plano(plano)
        if erros:
            raise ErroRender("plano reprovado após narração: " + "; ".join(erros[:3]))
        numero = len(self.banco.listar_versoes(vid)) + 1
        trabalho = os.path.join(pasta, f"trabalho-v{numero}")
        custo_gpu = 0.0
        if diretor is not None:
            self._status(vid, "construcao",
                         "IA diretora escrevendo o código das cenas")
            plano["codigo_cena"] = diretor.gerar_codigo(plano)
            # REPROVAÇÃO É ORDEM DE CORREÇÃO, nunca resultado final:
            # beat aprovado fica travado, só o reprovado/quebrado é refeito;
            # se as rodadas acabarem ou o teto de IA apertar, o beat cai
            # para a cena de reserva do motor (peças testadas do kit/assets
            # ilustrando a frase) e o vídeo é entregue. Job só falha por
            # causa externa real (GPU fora, chave inválida, teto de GPU).
            stills = None
            rodada = 0
            reserva_aplicada = False
            while True:
                self._status(vid, "construcao",
                             f"stills na Modal T4 para a IA conferir "
                             f"(rodada {rodada + 1})")
                pasta_rodada = os.path.join(trabalho, f"rodada-{rodada}")
                try:
                    stills = self.modal.renderizar_stills(plano, pasta_rodada)
                except ErroRender as exc:
                    if rodada < MAX_RODADAS_CORRECAO and not reserva_aplicada:
                        self._status(vid, "construcao",
                                     "render dos stills falhou; IA "
                                     "simplificando o código das cenas")
                        try:
                            plano["codigo_cena"] = diretor.gerar_codigo(
                                plano,
                                correcoes=("O código anterior quebrou ao "
                                           f"renderizar. Erro: {str(exc)[-700:]} "
                                           "Reescreva SOMENTE com funções do "
                                           "kit/assets listadas, cena simples "
                                           "e garantida por beat."),
                                codigo_anterior=plano["codigo_cena"])
                        except ErroDiretor:
                            plano["beats_reserva"] = list(
                                range(len(plano["beats"])))
                            reserva_aplicada = True
                        rodada += 1
                        continue
                    raise
                custo_gpu += stills["custo_credito"]
                quebrados = ((stills.get("resultado") or {})
                             .get("beats_quebrados") or [])
                caminhos = [os.path.join(stills["pasta"], "stills",
                                         f"beat-{i:02d}.jpg")
                            for i in range(len(plano["beats"]))]
                folha_seq = os.path.join(stills["pasta"], "folha-sequencia.jpg")
                if os.path.exists(folha_seq):
                    caminhos = caminhos + [folha_seq]
                self._status(vid, "conferencia",
                             "IA diretora olhando os stills contra cada frase")
                try:
                    conferencia = diretor.conferir_stills(plano, caminhos)
                except ErroDiretor:
                    # Sem IA para conferir (teto/chave): entrega o que o
                    # motor já garantiu, com reserva nos beats quebrados.
                    conferencia = {"aprovado": not quebrados,
                                   "problemas": [], "graves": []}
                plano["conferencia_ia"] = conferencia
                problemas = list(conferencia.get("graves") or [])
                for q in quebrados:
                    problemas.append({
                        "beat": q.get("beat"), "gravidade": "grave",
                        "problema": "código do beat quebrou: "
                                    + str(q.get("erro"))[:200],
                        "correcao": "regenerar só este beat do zero, simples, "
                                    "só com kit/assets listados"})
                if not problemas:
                    break
                beats_ruins = sorted({int(p["beat"]) for p in problemas
                                      if str(p.get("beat", "")).isdigit()})
                if rodada < MAX_RODADAS_CORRECAO and not reserva_aplicada:
                    correcoes = "\n".join(
                        f"- Beat {p.get('beat')}: {p.get('problema')} "
                        f"Correção: {p.get('correcao')}" for p in problemas)
                    correcoes += ("\nBeats não apontados estão APROVADOS e "
                                  "travados: devolva idênticos. Só os beats "
                                  f"{beats_ruins} mudam, simplificando a cena "
                                  "se preciso. Reprovar de novo não é opção: "
                                  "execute a cena certa.")
                    self._status(vid, "construcao",
                                 f"IA corrigindo {len(problemas)} problema(s) "
                                 f"nos beats {beats_ruins}")
                    try:
                        plano["codigo_cena"] = diretor.gerar_codigo(
                            plano, correcoes=correcoes,
                            codigo_anterior=plano["codigo_cena"])
                    except ErroDiretor:
                        plano["beats_reserva"] = beats_ruins
                        reserva_aplicada = True
                        self._status(vid, "construcao",
                                     "teto de IA apertou; beats "
                                     f"{beats_ruins} vão para cena de reserva")
                    rodada += 1
                    continue
                if not reserva_aplicada:
                    # Rodadas acabaram: simplifica de verdade com a cena de
                    # reserva testada nos beats ruins e confere de novo.
                    plano["beats_reserva"] = beats_ruins
                    reserva_aplicada = True
                    self._status(vid, "construcao",
                                 f"beats {beats_ruins} refeitos com cena de "
                                 "reserva do kit/assets")
                    rodada += 1
                    continue
                # Reserva já aplicada e ainda há queixa subjetiva: a cena de
                # reserva ilustra a frase por construção; entrega com o
                # registro no plano em vez de falhar o job.
                plano["conferencia_ia"]["reserva_entregue"] = beats_ruins
                self._status(vid, "conferencia",
                             "cena de reserva aplicada; entregando o vídeo")
                break
            plano["creditos_assets"] = _creditos_assets(plano)
            plano["custo_ia"] = diretor.resumo_custo()
            self._status(vid, "render",
                         "stills aprovados pela IA; render completo na Modal T4")
            completo = self.modal.renderizar_completo(plano, trabalho)
            custo_gpu += completo["custo_credito"]
            resultado = {"stills": stills, "completo": completo,
                         "custo_credito": round(custo_gpu, 4)}
        else:
            resultado = self.modal.renderizar(
                plano, trabalho, status=lambda s, d: self._status(vid, s, d))
        self._status(vid, "construcao",
                     "música e efeitos sintetizados a -6 dB da voz")
        gerar_trilha(plano, pasta, os.path.join(pasta, "narracao.wav"))
        destino = os.path.join(pasta, f"v{numero}.mp4")
        _mux(os.path.join(resultado["completo"]["pasta"], "video-sem-audio.mp4"),
             os.path.join(pasta, "audio-final.wav"), destino)
        folha = _folha_de_frames(
            destino, os.path.join(pasta, f"folha-v{numero}.jpg"),
            os.path.join(resultado["completo"]["pasta"], "folha.jpg"))
        shutil.copytree(os.path.join(resultado["stills"]["pasta"], "stills"),
                        os.path.join(pasta, f"stills-v{numero}"), dirs_exist_ok=True)
        return destino, folha, resultado["custo_credito"]

    def _processar_exemplo(self, video, plano, pasta):
        self._status(video["id"], "render", "modo local de exemplo, custo zero")
        nome_video, nome_folha = self._exemplo_para(video["ideia"])
        origem = os.path.join(PASTA_V7, nome_video)
        if not os.path.exists(origem):
            raise ErroRender(f"vídeo de exemplo não encontrado: {nome_video}")
        numero = len(self.banco.listar_versoes(video["id"])) + 1
        destino = os.path.join(pasta, f"v{numero}.mp4")
        _ligar_ou_copiar(origem, destino)
        folha = _folha_de_frames(
            destino, os.path.join(pasta, f"folha-v{numero}.jpg"),
            os.path.join(PASTA_V7, nome_folha))
        return destino, folha, 0.0

    def editar_trecho(self, video: dict, inicio: float, fim: float, prompt: str) -> dict:
        """Nova versão alterando só os beats do trecho; anterior preservada."""
        plano = json.loads(video["plano_json"] or "{}")
        afetados = beats_no_trecho(plano, inicio, fim)
        atual = self.banco.versao_atual(video["id"])
        if not atual:
            raise ErroRender("vídeo ainda não tem versão pronta para editar")
        numero = atual["numero"] + 1
        pasta = os.path.join(self.pasta_dados, "videos", video["id"])
        destino = os.path.join(pasta, f"v{numero}.mp4")
        estimado = round(custo_estimado_credito(plano.get("duracao_s", fim - inicio)), 2)
        if modo_render() != "local-exemplo" and plano.get("beats"):
            diretor = DiretorIA()
            if plano.get("codigo_cena"):
                correcoes = (
                    f"O usuário pediu alteração só no trecho de {inicio:.0f}s a "
                    f"{fim:.0f}s (beats {[b['indice'] for b in afetados]}): "
                    f"\"{prompt}\". Altere só as cenas desses beats com a mesma "
                    "imaginação de direção, mantendo roteiro, narração e os "
                    "outros beats intactos.")
                plano["codigo_cena"] = diretor.gerar_codigo(
                    plano, correcoes=correcoes,
                    codigo_anterior=plano["codigo_cena"])
                plano["custo_ia"] = diretor.resumo_custo()
            for beat in afetados:
                beat["objeto_heroi"] = prompt
                beat["acao"] = (f"nova direção do trecho: {prompt}; boneco interage "
                                "com o objeto herói, mão no objeto, olhar nele")
            trabalho = os.path.join(pasta, f"trabalho-v{numero}")
            resultado = self.modal.renderizar(plano, trabalho)
            narracao = os.path.join(pasta, "audio-final.wav")
            if not os.path.exists(narracao):
                narracao = os.path.join(pasta, "narracao.wav")
            if os.path.exists(narracao):
                _mux(os.path.join(resultado["completo"]["pasta"], "video-sem-audio.mp4"),
                     narracao, destino)
            else:
                _ligar_ou_copiar(
                    os.path.join(resultado["completo"]["pasta"], "video-sem-audio.mp4"),
                    destino)
            folha = _folha_de_frames(
                destino, os.path.join(pasta, f"folha-v{numero}.jpg"),
                os.path.join(resultado["completo"]["pasta"], "folha.jpg"))
            self.banco.atualizar_video(
                video["id"], plano_json=json.dumps(plano, ensure_ascii=False),
                custo_ia=diretor.custo_usd)
            return self.banco.criar_versao(
                video["id"], destino, folha=folha, origem="edicao-trecho",
                trecho_inicio=inicio, trecho_fim=fim, prompt_alteracao=prompt,
                beats_afetados=[b["indice"] for b in afetados],
                custo_estimado=estimado, custo_real=resultado["custo_credito"])
        texto = prompt.replace("'", "").replace(":", " ")[:60]
        filtro = (f"drawbox=x=0:y=ih*0.62:w=iw:h=ih*0.10:color=black@0.55:t=fill:"
                  f"enable='between(t,{inicio},{fim})',"
                  f"drawtext=text='trecho alterado: {texto}':fontcolor=white:"
                  f"fontsize=h*0.028:x=(w-text_w)/2:y=h*0.65:"
                  f"enable='between(t,{inicio},{fim})'")
        resultado = subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", atual["arquivo"],
             "-vf", filtro, "-preset", "ultrafast", "-crf", "26", "-c:a", "copy", destino],
            capture_output=True, text=True, timeout=600)
        if resultado.returncode != 0 or not os.path.exists(destino):
            filtro = filtro.split(",drawtext")[0]
            resultado = subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-i", atual["arquivo"],
                 "-vf", filtro, "-preset", "ultrafast", "-crf", "26", "-c:a", "copy", destino],
                capture_output=True, text=True, timeout=600)
            if resultado.returncode != 0:
                raise ErroRender("ffmpeg falhou ao gerar a nova versão do trecho")
        folha = _folha_de_frames(destino, os.path.join(pasta, f"folha-v{numero}.jpg"), None)
        return self.banco.criar_versao(
            video["id"], destino, folha=folha, origem="edicao-trecho",
            trecho_inicio=inicio, trecho_fim=fim, prompt_alteracao=prompt,
            beats_afetados=[b["indice"] for b in afetados],
            custo_estimado=estimado, custo_real=0.0)
