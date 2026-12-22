"""Registro de estilos/skills do painel.

Padrão simples (Rafael, 2026-12-22): o usuário passa ideia/tema,
duração e formato quando quiser, e a skill do estilo faz o resto.
O sistema não injeta direção, exemplo ou regra nossa por cima da
skill. Rick é a exceção intocada: mantém as regras dele como estão.
"""

ESTILO_PADRAO = "rick-bean-head"
# Pausado por decisão do Rafael em 2026-12-17: Rick desativado por
# enquanto. Para reativar, volte "ativo" para True na entrada do Rick.
ESTILO_PADRAO_ATIVO = "roblox-e-se"

ESTILOS = {
    "rick-bean-head": {
        "id": "rick-bean-head",
        "ativo": False,
        "nome": "Rick bean-head 2D no 3D",
        "descricao": "Boneco 2D de cabeça oval enorme atuando em cenário "
                     "3D detalhado, câmera em movimento e objeto herói.",
        "skill": "regras de direção do sistema (REGRAS-DIRECAO.md) + "
                 "QA de vídeo contra referência",
        "regra_direcao": (
            "ESTILO DO VÍDEO: Rick bean-head 2D no 3D. Personagem 2D de "
            "cabeça branca oval enorme, tronco pequeno com figurino "
            "detalhado e consistente, braços e pernas pretos finos como "
            "linhas que dobram sem articulação marcada, atuando dentro de "
            "cenário 3D detalhado com asset pronto, objeto herói gigante "
            "integrado à cena, câmera em movimento quase contínuo e "
            "ritmo de corte a cada cerca de 0,85 segundo (médio, close de "
            "rosto, objeto, reação), rosto como piada com expressão "
            "mudando a cada plano, visual pintado quente com tinta, "
            "névoa, brilho contido e desfoque de profundidade, e "
            "legenda palavra por palavra com destaque."),
        "regra_qa": (
            "Confira o estilo Rick bean-head: cabeça oval enorme e rosto "
            "mínimo, figurino consistente, ser vivo 2D integrado com "
            "sombra, objeto/cenário de verdade sem primitivas juntadas e "
            "câmera variando a cada plano, close de rosto presente, "
            "visual pintado com névoa/brilho sem apagar a ação e "
            "legenda dentro da tela. Personagem chibi, bicho 3D low-poly ou "
            "cenário reciclado são defeitos graves."),
    },
    "sen-yapardin-25d": {
        "id": "sen-yapardin-25d",
        "nome": "Sen Yapardın 2.5D pintado",
        "descricao": "Cartoon 2.5D desenhado à mão em mundo 3D pintado, "
                     "contorno de tinta marrom, brilho, névoa e desfoque "
                     "de profundidade.",
        "skill": "sen-yapardin-blender-shorts-25d-cartoon",
    },
    "roblox-e-se": {
        "id": "roblox-e-se",
        "nome": "Short Roblox E se",
        "descricao": "Short vertical estilo Roblox E se: pergunta curta, "
                     "regra absurda, onde piora e virada, com aprovação "
                     "do roteiro e da prévia antes do render final.",
        "skill": "short-roblox-e-se (skill separada do dono, na conta "
                 "do agente gerador)",
        "aprovacao": True,
        "campos": [
            {"nome": "duracao_alvo_s", "rotulo": "Duração alvo (segundos)",
             "tipo": "numero", "padrao": "", "minimo": 30, "maximo": 55},
            {"nome": "cor_primaria", "rotulo": "Cor primária",
             "tipo": "cor", "padrao": ""},
            {"nome": "cor_secundaria", "rotulo": "Cor secundária",
             "tipo": "cor", "padrao": ""},
            {"nome": "nome_canal", "rotulo": "Nome do canal (opcional)",
             "tipo": "texto", "padrao": ""},
            {"nome": "elenco", "rotulo": "Elenco ou alterações",
             "tipo": "textarea",
             "padrao": ""},
            {"nome": "palavra_comentario",
             "rotulo": "Palavra do comentário (vazia, o agente escolhe)",
             "tipo": "texto", "padrao": ""},
            {"nome": "voz", "rotulo": "Voz", "tipo": "texto",
             "padrao": ""},
            {"nome": "ritmo", "rotulo": "Ritmo", "tipo": "selecao",
             "padrao": "", "opcoes": ["normal", "rapido"]},
            {"nome": "observacoes", "rotulo": "Observações",
             "tipo": "textarea", "padrao": ""},
        ],
    },
    "animacao-pixel-art": {
        "id": "animacao-pixel-art",
        "ativo": True,
        "nome": "Animação Pixel Art",
        "descricao": "História curta em pixel art a partir de uma ideia "
                     "em uma frase, com aprovação do roteiro e da "
                     "prévia antes do render final.",
        "skill": "animacao-pixel-art (skill separada do dono, na conta "
                 "do agente gerador)",
        "aprovacao": True,
        "campos": [
            {"nome": "duracao_alvo_s", "rotulo": "Duração alvo (segundos)",
             "tipo": "numero", "padrao": "", "minimo": 20, "maximo": 45},
            {"nome": "palavra_comentario",
             "rotulo": "Palavra do comentário (opcional)",
             "tipo": "texto", "padrao": ""},
            {"nome": "personagem",
             "rotulo": "Personagem ou alterações (opcional)",
             "tipo": "textarea", "padrao": ""},
            {"nome": "observacoes", "rotulo": "Observações (opcional)",
             "tipo": "textarea", "padrao": ""},
        ],
    },
    "sociedade-simulada": {
        "id": "sociedade-simulada",
        "ativo": True,
        "nome": "Sociedade Simulada",
        "descricao": "Simulação de sociedade em vídeo 16:9 a partir de "
                     "uma ideia, com capas, legendas e aprovação do "
                     "roteiro e da prévia antes do final.",
        "skill": "sociedade-simulada (skill separada do dono, na conta "
                 "do agente gerador)",
        "aprovacao": True,
        "campos": [
            {"nome": "duracao_alvo_s", "rotulo": "Duração alvo (segundos)",
             "tipo": "numero", "padrao": "", "minimo": 30, "maximo": 300},
            {"nome": "foco_simulacao",
             "rotulo": "O que muda na simulação (opcional)",
             "tipo": "textarea", "padrao": ""},
            {"nome": "palavra_comentario",
             "rotulo": "Palavra do comentário (opcional)",
             "tipo": "texto", "padrao": ""},
            {"nome": "observacoes", "rotulo": "Observações (opcional)",
             "tipo": "textarea", "padrao": ""},
        ],
    },
    "cidade-absurda": {
        "id": "cidade-absurda", "ativo": True, "nome": "Cidade Absurda",
        "descricao": "Cidade com regra absurda em vídeo curto a partir de uma ideia, com aprovação do roteiro e da prévia.",
        "skill": "cidade-absurda (skill separada do dono, na conta do agente gerador)",
        "aprovacao": True,
        "campos": [
            {"nome": "duracao_alvo_s", "rotulo": "Duração alvo (segundos)", "tipo": "numero", "padrao": "", "minimo": 20, "maximo": 90},
            {"nome": "regra_cidade", "rotulo": "Regra absurda da cidade (opcional)", "tipo": "textarea", "padrao": ""},
            {"nome": "palavra_comentario", "rotulo": "Palavra do comentário (opcional)", "tipo": "texto", "padrao": ""},
            {"nome": "observacoes", "rotulo": "Observações (opcional)", "tipo": "textarea", "padrao": ""},
        ],
    },
    "palito-a4-acolhedor": {
        "id": "palito-a4-acolhedor", "ativo": True, "nome": "Palito A4 Acolhedor",
        "descricao": "Boneco palito acolhedor em história curta e calorosa, com aprovação do roteiro e da prévia.",
        "skill": "palito-a4-acolhedor (skill separada do dono, na conta do agente gerador)",
        "aprovacao": True,
        "campos": [
            {"nome": "duracao_alvo_s", "rotulo": "Duração alvo (segundos)", "tipo": "numero", "padrao": "", "minimo": 20, "maximo": 90},
            {"nome": "formato", "rotulo": "Formato (opcional, vazio a skill decide)", "tipo": "selecao", "padrao": "", "opcoes": ["9:16", "16:9"]},
            {"nome": "personagem", "rotulo": "Personagem ou alterações (opcional)", "tipo": "textarea", "padrao": ""},
            {"nome": "palavra_comentario", "rotulo": "Palavra do comentário (opcional)", "tipo": "texto", "padrao": ""},
            {"nome": "observacoes", "rotulo": "Observações (opcional)", "tipo": "textarea", "padrao": ""},
        ],
    },
    "palito-b6-meme": {
        "id": "palito-b6-meme", "ativo": True, "nome": "Palito B6 Meme",
        "descricao": "Boneco palito em meme curto e direto, com aprovação do roteiro e da prévia.",
        "skill": "palito-b6-meme (skill separada do dono, na conta do agente gerador)",
        "aprovacao": True,
        "campos": [
            {"nome": "duracao_alvo_s", "rotulo": "Duração alvo (segundos)", "tipo": "numero", "padrao": "", "minimo": 15, "maximo": 60},
            {"nome": "personagem", "rotulo": "Personagem ou alterações (opcional)", "tipo": "textarea", "padrao": ""},
            {"nome": "palavra_comentario", "rotulo": "Palavra do comentário (opcional)", "tipo": "texto", "padrao": ""},
            {"nome": "observacoes", "rotulo": "Observações (opcional)", "tipo": "textarea", "padrao": ""},
        ],
    },
    "conto-da-regra": {
        "id": "conto-da-regra", "ativo": True, "nome": "Conto da Regra",
        "descricao": "Conto em primeira pessoa de criança num mundo com regra absurda, bonecos 2D em cenários 3D, legenda de uma palavra e cartão de votação no fim.",
        "skill": "conto-da-regra (skill separada do dono, na conta do agente gerador)",
        "aprovacao": True,
        "campos": [
            {"nome": "duracao_alvo_s", "rotulo": "Duração alvo (segundos, você escolhe)", "tipo": "numero", "padrao": "", "minimo": 20, "maximo": 180},
            {"nome": "personagens", "rotulo": "Personagens (opcional)", "tipo": "textarea", "padrao": ""},
            {"nome": "voz", "rotulo": "Voz (opcional)", "tipo": "texto", "padrao": ""},
            {"nome": "palavra_comentario", "rotulo": "Palavra do comentário (opcional)", "tipo": "texto", "padrao": ""},
            {"nome": "observacoes", "rotulo": "Observações (opcional)", "tipo": "textarea", "padrao": ""},
        ],
    },
    "palito-a1-preto-e-branco": {
        "id": "palito-a1-preto-e-branco", "ativo": True, "nome": "Palito A1 Preto e Branco",
        "descricao": "Boneco palito em preto e branco, contraste forte e história curta, com aprovação do roteiro e da prévia.",
        "skill": "palito-a1-preto-e-branco (skill separada do dono, na conta do agente gerador)",
        "aprovacao": True,
        "campos": [
            {"nome": "duracao_alvo_s", "rotulo": "Duração alvo (segundos)", "tipo": "numero", "padrao": "", "minimo": 20, "maximo": 90},
            {"nome": "formato", "rotulo": "Formato (opcional, vazio a skill decide)", "tipo": "selecao", "padrao": "", "opcoes": ["9:16", "16:9"]},
            {"nome": "personagem", "rotulo": "Personagem ou alterações (opcional)", "tipo": "textarea", "padrao": ""},
            {"nome": "palavra_comentario", "rotulo": "Palavra do comentário (opcional)", "tipo": "texto", "padrao": ""},
            {"nome": "observacoes", "rotulo": "Observações (opcional)", "tipo": "textarea", "padrao": ""},
        ],
    },
    "palito-a2-pop-moderno": {
        "id": "palito-a2-pop-moderno", "ativo": True, "nome": "Palito A2 Pop Moderno",
        "descricao": "Boneco palito em visual pop moderno, cores vivas e ritmo rápido, com aprovação do roteiro e da prévia.",
        "skill": "palito-a2-pop-moderno (skill separada do dono, na conta do agente gerador)",
        "aprovacao": True,
        "campos": [
            {"nome": "duracao_alvo_s", "rotulo": "Duração alvo (segundos)", "tipo": "numero", "padrao": "", "minimo": 15, "maximo": 60},
            {"nome": "formato", "rotulo": "Formato (opcional, vazio a skill decide)", "tipo": "selecao", "padrao": "", "opcoes": ["9:16", "16:9"]},
            {"nome": "personagem", "rotulo": "Personagem ou alterações (opcional)", "tipo": "textarea", "padrao": ""},
            {"nome": "palavra_comentario", "rotulo": "Palavra do comentário (opcional)", "tipo": "texto", "padrao": ""},
            {"nome": "observacoes", "rotulo": "Observações (opcional)", "tipo": "textarea", "padrao": ""},
        ],
    },
    "palito-b3-tv-retro": {
        "id": "palito-b3-tv-retro", "ativo": True, "nome": "Palito B3 TV Retrô",
        "descricao": "Boneco palito em clima de TV retrô, como programa antigo, com aprovação do roteiro e da prévia.",
        "skill": "palito-b3-tv-retro (skill separada do dono, na conta do agente gerador)",
        "aprovacao": True,
        "campos": [
            {"nome": "duracao_alvo_s", "rotulo": "Duração alvo (segundos)", "tipo": "numero", "padrao": "", "minimo": 20, "maximo": 90},
            {"nome": "formato", "rotulo": "Formato (opcional, vazio a skill decide)", "tipo": "selecao", "padrao": "", "opcoes": ["9:16", "16:9"]},
            {"nome": "personagem", "rotulo": "Personagem ou alterações (opcional)", "tipo": "textarea", "padrao": ""},
            {"nome": "palavra_comentario", "rotulo": "Palavra do comentário (opcional)", "tipo": "texto", "padrao": ""},
            {"nome": "observacoes", "rotulo": "Observações (opcional)", "tipo": "textarea", "padrao": ""},
        ],
    },
    "palito-b5-explicador": {
        "id": "palito-b5-explicador", "ativo": True, "nome": "Palito B5 Explicador",
        "descricao": "Boneco palito explicador: explica um tema passo a passo com exemplos visuais, com aprovação do roteiro e da prévia.",
        "skill": "palito-b5-explicador (skill separada do dono, na conta do agente gerador)",
        "aprovacao": True,
        "campos": [
            {"nome": "duracao_alvo_s", "rotulo": "Duração alvo (segundos)", "tipo": "numero", "padrao": "", "minimo": 20, "maximo": 120},
            {"nome": "formato", "rotulo": "Formato (opcional, vazio a skill decide)", "tipo": "selecao", "padrao": "", "opcoes": ["9:16", "16:9"]},
            {"nome": "tema", "rotulo": "Tema para explicar (opcional)", "tipo": "textarea", "padrao": ""},
            {"nome": "palavra_comentario", "rotulo": "Palavra do comentário (opcional)", "tipo": "texto", "padrao": ""},
            {"nome": "observacoes", "rotulo": "Observações (opcional)", "tipo": "textarea", "padrao": ""},
        ],
    },
}

def instrucoes_estilo(valor) -> dict:
    """Info simples do estilo: nome, skill e como pedir, sem vício nosso."""
    estilo = obter_estilo(valor)
    if estilo["id"] == "rick-bean-head":
        return {
            "resumo": "Estilo pausado por enquanto. Não entra pedido "
                      "novo neste estilo até o Rafael mandar reativar.",
            "mandar": ["Agora não adianta mandar: pedido novo neste "
                       "estilo é recusado."],
            "aprovacao": "Sem aprovação nova enquanto pausado.",
            "custo": "Zero enquanto pausado, porque nada é gerado.",
        }
    return {
        "resumo": estilo["descricao"],
        "mandar": [
            "Ideia ou tema em uma frase. Só isso é obrigatório.",
            "O agente segue a skill do jeito dela, sem adaptar ao "
            "nosso padrão.",
            "Duração e formato são opcionais: vazio, a skill decide.",
            "Roteiro é opcional: vazio, a skill monta a partir da ideia.",
            "Vozes são opcionais no painel: sem escolha, vale a voz "
            "padrão da skill. Para trocar, escolha ElevenLabs com voz "
            "brasileira na etapa Vozes do vídeo.",
        ],
        "aprovacao": "Você aprova o roteiro e depois a prévia no "
                     "painel. O final só sai depois do seu pode e "
                     "nada é publicado pelo agente.",
        "custo": "Custo separado por vídeo no pedido. Sem voz paga "
                 "escolhida, o esperado é zero.",
    }


def listar_estilos_info() -> list[dict]:
    """Todos os estilos com instruções, incluindo o pausado."""
    return [{"id": e["id"], "nome": e["nome"],
             "descricao": e["descricao"],
             "skill": e["skill"],
             "ativo": bool(e.get("ativo", True)),
             "instrucoes": instrucoes_estilo(e["id"])}
            for e in ESTILOS.values()]


ALIASES_ESTILO = {"pixel-art": "animacao-pixel-art"}


def normalizar_estilo(valor) -> str:
    """Id válido do estilo; vazio ou desconhecido cai no padrão Rick."""
    estilo = ALIASES_ESTILO.get(str(valor or "").strip(),
                                str(valor or "").strip())
    return estilo if estilo in ESTILOS else ESTILO_PADRAO


def obter_estilo(valor) -> dict:
    return ESTILOS[normalizar_estilo(valor)]


def estilo_ativo(valor) -> bool:
    return bool(obter_estilo(valor).get("ativo", True))


def exigir_estilo_ativo(valor) -> str:
    """Id do estilo para pedido novo; desativado é recusado em pt-BR."""
    bruto = ALIASES_ESTILO.get(str(valor or "").strip(), str(valor or "").strip())
    estilo_id = bruto if bruto in ESTILOS else ESTILO_PADRAO_ATIVO
    if not estilo_ativo(estilo_id):
        raise ValueError(
            f"O estilo {ESTILOS[estilo_id]['nome']} está pausado e "
            "desativado por enquanto. Escolha outro estilo ativo.")
    return estilo_id


def listar_estilos() -> list[dict]:
    """Opções ativas para o seletor do painel (sem as regras longas)."""
    ativos = [e for e in ESTILOS.values() if e.get("ativo", True)]
    padrao = ESTILO_PADRAO if estilo_ativo(ESTILO_PADRAO) else \
        ESTILO_PADRAO_ATIVO
    return [{"id": e["id"], "nome": e["nome"],
             "descricao": e["descricao"], "skill": e["skill"],
             "aprovacao": bool(e.get("aprovacao")),
             "campos": e.get("campos", []),
             "instrucoes": instrucoes_estilo(e["id"]),
             "ativo": True,
             "padrao": e["id"] == padrao}
            for e in ativos]


def regra_estilo(valor, etapa: str = "direcao") -> str:
    """Sem regra nossa por cima da skill (Rafael, 2026-12-22).

    Rick intocado: devolve as regras dele como estavam. Nos outros
    estilos, direção e conferência são da skill com a ideia do
    usuário; aqui só fica o operacional de aprovação/publicação.
    """
    estilo = obter_estilo(valor)
    if estilo["id"] == "rick-bean-head":
        return estilo["regra_qa"] if etapa == "qa" else estilo["regra_direcao"]
    if etapa == "qa":
        return ""
    return (f"ESTILO DO VÍDEO: {estilo['nome']}. Quem manda é a skill "
            f"{estilo['skill']} com a ideia deste pedido, do jeito "
            "dela, sem adaptar ao nosso padrão. Nada repete "
            "de vídeo anterior nem de modelo de perfil, salvo os itens "
            "que o usuário marcou para repetir neste pedido. Não "
            "misture com outro estilo. Aprovação do dono quando o "
            "estilo pedir: pare em aguardando_roteiro e em "
            "aguardando_previa, final só depois do pode, e nunca "
            "publique pelo usuário.")
