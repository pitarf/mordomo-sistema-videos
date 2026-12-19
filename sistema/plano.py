"""Plano de cenas estruturado por beat: o contrato entre direção e render.

No MVP a direção é determinística (sem IA paga): quebra o roteiro em frases,
ou inventa beats a partir da ideia, sempre respeitando as regras duras.
Na Fase 4 o agente de código entra aqui para imaginar encenação de verdade;
o contrato JSON continua o mesmo.
"""
import re

from .estilos import normalizar_estilo, obter_estilo
from .regras import CAMERAS, EXPRESSOES, TRANSICOES


def _frases(roteiro: str) -> list[tuple[str, str | None]]:
    """Quebra roteiro em (frase, marcação). Marcação é [assim] numa linha própria."""
    resultado: list[tuple[str, str | None]] = []
    marcacao_pendente = None
    for linha in roteiro.strip().splitlines():
        linha = linha.strip()
        if not linha:
            continue
        m = re.fullmatch(r"\[(.+)\]", linha)
        if m:
            marcacao_pendente = m.group(1).strip()
            continue
        for frase in re.split(r"(?<=[.!?])\s+", linha):
            frase = frase.strip()
            if frase:
                resultado.append((frase, marcacao_pendente))
                marcacao_pendente = None
    return resultado


def gerar_plano(video: dict) -> dict:
    duracao = float(video.get("duracao_s") or 60)
    ideia = (video.get("ideia") or "").strip()
    roteiro = (video.get("roteiro") or "").strip()
    titulo = (video.get("titulo") or ideia[:60] or "Sem título").strip()

    if roteiro:
        frases = _frases(roteiro)
    else:
        # Sem roteiro: estrutura gancho -> desenvolvimento -> virada -> fecho.
        base = ideia.rstrip(".!?")
        frases = [
            (f"{base}. E quase ninguém percebe o detalhe mais estranho.", None),
            ("No começo, tudo parecia normal para todo mundo.", None),
            ("Mas um sinal pequeno começou a aparecer de novo e de novo.", None),
            ("Quem prestou atenção viu o padrão antes dos outros.", None),
            ("E aí veio a parte que muda tudo o que você pensava.", None),
            ("Não era sorte, nem acaso: era o sistema funcionando do avesso.", None),
            ("Quando tentaram corrigir, o efeito ficou ainda maior.", None),
            ("No fim, o detalhe que ninguém viu virou a explicação inteira.", None),
        ]

    n = max(len(frases), 1)
    passo = duracao / n
    beats = []
    for i, (frase, marcacao) in enumerate(frases):
        beats.append({
            "indice": i,
            "inicio_s": round(i * passo, 2),
            "fim_s": round((i + 1) * passo, 2),
            "frase": frase,
            "marcacao_usuario": marcacao,
            "cenario": "cenário dirigido da frase, em camadas com profundidade",
            "objeto_heroi": marcacao or "objeto herói da frase, gigante em primeiro plano",
            "acao": "boneco interage com o objeto herói, mão no objeto, olhar apontando para ele",
            "expressao": EXPRESSOES[i % len(EXPRESSOES)],
            "camera": CAMERAS[i % len(CAMERAS)],
            "transicao": TRANSICOES[i % len(TRANSICOES)],
            "seres_vivos": [{"nome": "protagonista", "tipo": "2d-cartoon"}],
            "objetos": [{"nome": "cenario-e-objeto-heroi", "tipo": "3d-pronto",
                         "licenca": "biblioteca global, ver catalogo.json"}],
            "placa_ou_documento": "arte própria legível em pt-BR quando a frase pedir",
            "profundidade": "fundo em camadas, objeto herói na frente, boneco no meio, sombra de contato",
        })
    return {
        "versao_contrato": 1,
        "titulo": titulo,
        "ideia": ideia,
        "duracao_s": duracao,
        "formato": "vertical 9:16",
        "idioma": "pt-BR",
        "estilo": normalizar_estilo(video.get("estilo")),
        "estilo_nome": obter_estilo(video.get("estilo"))["nome"],
        "nao_pode_faltar": video.get("nao_pode_faltar") or "",
        "evitar": video.get("evitar") or "",
        "beats": beats,
    }


def beats_no_trecho(plano: dict, inicio_s: float, fim_s: float) -> list[dict]:
    return [b for b in plano.get("beats", [])
            if b["fim_s"] > inicio_s and b["inicio_s"] < fim_s]


def custo_estimado_credito(duracao_s: float) -> float:
    """Estimativa de crédito Modal T4 por vídeo, pela medição das rodadas V5-V7.

    Render puro de 60s custou US$ 0,07-0,12; com stills e conferência, a
    rodada inteira ficou entre US$ 0,08 e US$ 0,55 por vídeo.
    """
    return round(0.10 + 0.004 * float(duracao_s), 2)
