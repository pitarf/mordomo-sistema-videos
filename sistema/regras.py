"""Regras duras do sistema, embutidas e conferidas no QA.

Vêm das correções do Rafael nas rodadas V1-V7:
- ser vivo (humano ou animal) é 2D cartoon detalhado integrado;
- objeto e cenário são 3D pronto com licença registrada;
- expressão é atuação por beat, nunca carimbo repetido;
- transição dirigida variada, sem repetir em sequência;
- QA obrigatório antes de marcar pronto;
- custo registrado por vídeo, estimado antes e real depois.
"""

EXPRESSOES = [
    "neutro", "curioso", "preocupado", "assustado", "aliviado", "pensando",
    "surpreso", "triste", "feliz", "determinado", "cansado", "desconfiado",
    "olho-fechado-dor", "boca-aberta-choque", "sorriso-torto", "sobrancelha-levantada",
]

TRANSICOES = [
    "zoom-no-olho", "objeto-jogado-revela-cena", "camera-atravessa-janela",
    "objeto-gigante-tampa-tela", "chicote-segue-objeto", "mergulho-ceu-chao",
    "subida-chao-ceu", "giro-ao-redor-do-boneco", "close-documento-empurrado",
    "camera-atravessa-porta",
]

CAMERAS = [
    "macro-objeto", "plano-aberto-baixo", "close-rosto", "orbita-lenta",
    "primeiro-plano-desfocado", "plano-medio-frontal", "camera-baixa-inclinada",
    "revelacao-subindo",
]

# Teto de custo: nenhum render pode passar disso sem aprovação explícita.
TETO_CREDITO_POR_VIDEO_USD = 1.00
TETO_BOLSO_POR_VIDEO_USD = 0.00


def validar_plano(plano: dict) -> list[str]:
    """Valida o contrato do plano de cenas e as regras duras. Retorna erros."""
    erros: list[str] = []
    if not isinstance(plano, dict):
        return ["plano não é um objeto JSON"]
    for campo in ("titulo", "duracao_s", "beats"):
        if campo not in plano:
            erros.append(f"campo obrigatório faltando: {campo}")
    beats = plano.get("beats") or []
    if not beats:
        erros.append("plano sem beats")
        return erros

    expressoes_usadas: dict[str, int] = {}
    alvo = plano.get("duracao_alvo_s")
    if alvo and plano.get("duracao_s"):
        desvio = abs(plano["duracao_s"] - alvo) / alvo
        if desvio > 0.18 and plano.get("direcao") == "ia-diretora" \
                and plano.get("narracao"):
            erros.append(f"duração {plano['duracao_s']:.0f}s longe do alvo "
                         f"{alvo:.0f}s (desvio {desvio:.0%})")
    anterior = None
    for i, beat in enumerate(beats):
        for campo in ("inicio_s", "fim_s", "frase", "objeto_heroi", "acao",
                      "expressao", "camera", "transicao", "seres_vivos", "objetos"):
            if campo not in beat:
                erros.append(f"beat {i}: campo faltando {campo}")
        if beat.get("fim_s", 0) <= beat.get("inicio_s", 0):
            erros.append(f"beat {i}: fim menor ou igual ao início")
        if plano.get("narracao") and \
                beat.get("fim_s", 0) - beat.get("inicio_s", 0) > 7.5:
            erros.append(f"beat {i}: longo demais sem composição nova "
                         "(máx 7,5s; câmera muda a cada ~2s dentro dele)")
        if not str(beat.get("acao") or "").strip():
            erros.append(f"beat {i}: sem ação/interação dirigida")
        if not str(beat.get("cenario") or "").strip():
            erros.append(f"beat {i}: sem cenário dirigido")
        if anterior is not None:
            if beat.get("expressao") == anterior.get("expressao"):
                erros.append(f"beat {i}: expressão repetida do beat anterior (carimbo)")
            if beat.get("transicao") == anterior.get("transicao"):
                erros.append(f"beat {i}: transição repetida em sequência")
            if abs(beat.get("inicio_s", 0) - anterior.get("fim_s", 0)) > 0.51:
                erros.append(f"beat {i}: buraco ou sobreposição de tempo com o anterior")
        for campo, lista in (("expressao", EXPRESSOES),
                             ("camera", CAMERAS), ("transicao", TRANSICOES)):
            if beat.get(campo) not in lista:
                erros.append(f"beat {i}: {campo} fora da lista: {beat.get(campo)}")
        exp = beat.get("expressao")
        expressoes_usadas[exp] = expressoes_usadas.get(exp, 0) + 1
        if expressoes_usadas[exp] > 2:
            erros.append(f"expressão '{exp}' usada mais de 2x no vídeo (carimbo)")
        for ser in beat.get("seres_vivos", []):
            if ser.get("tipo") != "2d-cartoon":
                erros.append(f"beat {i}: ser vivo '{ser.get('nome')}' não é 2d-cartoon")
        for obj in beat.get("objetos", []):
            if obj.get("tipo") != "3d-pronto":
                erros.append(f"beat {i}: objeto '{obj.get('nome')}' não é 3d-pronto")
            if not obj.get("licenca"):
                erros.append(f"beat {i}: objeto '{obj.get('nome')}' sem licença registrada")
        anterior = beat
    return erros
