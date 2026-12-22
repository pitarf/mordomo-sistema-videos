"""Registro de estilos visuais do gerador.

Cada estilo é uma skill separada trabalhando junto com a direção e o QA
do sistema. O vídeo guarda só o id do estilo; direção, código de cena e
conferência recebem as regras do estilo escolhido. Para adicionar um
estilo novo, acrescente uma entrada em ESTILOS (ver ESTILOS.md) — painel,
banco, plano e prompts passam a enxergar a opção sem outra mudança.
"""

from .exemplos_prompt import EXEMPLOS_PROMPT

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
        "regra_direcao": (
            "ESTILO DO VÍDEO: Sen Yapardın 2.5D pintado. Personagens "
            "cartoon desenhados à mão, de frente e expressivos, dentro de "
            "mundo 3D pintado com cores chapadas, contorno de tinta "
            "marrom escuro suave em toda a geometria, brilho (bloom), "
            "névoa atmosférica, desfoque de profundidade e câmera com "
            "microzoom contínuo, enquadramento novo a cada 1,3 a 2 "
            "segundos. Cena determinística, movimento vivo em todo shot "
            "(inclinar, piscar, andar, alcançar) e legenda curta dentro "
            "da tela. Não use o bean-head do estilo Rick neste vídeo."),
        "regra_qa": (
            "Confira o estilo Sen Yapardın 2.5D pintado: contorno de "
            "tinta marrom suave presente, cor pintada chapada, brilho, "
            "névoa e desfoque de profundidade sem tampar a ação, "
            "personagem desenhado expressivo se mexendo em todo shot, "
            "contato mão-objeto e legenda legível dentro da tela. "
            "Boneco parado como adesivo, contorno ausente ou bean-head "
            "do estilo Rick são defeitos graves."),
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
             "tipo": "numero", "padrao": 40, "minimo": 30, "maximo": 55},
            {"nome": "cor_primaria", "rotulo": "Cor primária",
             "tipo": "cor", "padrao": ""},
            {"nome": "cor_secundaria", "rotulo": "Cor secundária",
             "tipo": "cor", "padrao": ""},
            {"nome": "nome_canal", "rotulo": "Nome do canal (opcional)",
             "tipo": "texto", "padrao": ""},
            {"nome": "elenco", "rotulo": "Elenco ou alterações",
             "tipo": "textarea",
             "padrao": ""
                       "Amigo_FPS, Pequeno_Ping e Prof_Rede"},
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
        "regra_direcao": (
            "ESTILO DO VÍDEO: Short Roblox E se. Vertical 1080x1920, "
            "cerca de 40 segundos, pt-BR, legenda palavra por palavra, "
            "capa, título e descrição. Estrutura: pergunta curta, regra "
            "absurda, onde piora e virada. Este estilo tem aprovação do "
            "dono: pare em aguardando_roteiro e em aguardando_previa "
            "(720p) e devolva pela caixa de recados com referência ao "
            "pedido; nunca pule QA e nunca publique pelo usuário. "
            "Entrega final com aviso de animação de fã sem ligação com "
            "a Roblox Corporation e custo separado. Custo por vídeo "
            "IA/API US$ 0, GPU US$ 0 e bolso US$ 0, voz gratuita. Não "
            "use o bean-head do estilo Rick neste vídeo."),
        "regra_qa": (
            "Confira o estilo Short Roblox E se: pergunta curta, regra "
            "absurda, piora e virada legíveis, legenda palavra por "
            "palavra dentro da tela, capa, título e descrição com aviso "
            "de animação de fã, aprovação do roteiro e da prévia "
            "respeitadas e QA completo antes do final. Pular aprovação, "
            "publicar pelo usuário ou misturar o bean-head do Rick são "
            "defeitos graves."),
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
             "tipo": "numero", "padrao": 30, "minimo": 20, "maximo": 45},
            {"nome": "palavra_comentario",
             "rotulo": "Palavra do comentário (opcional)",
             "tipo": "texto", "padrao": ""},
            {"nome": "personagem",
             "rotulo": "Personagem ou alterações (opcional)",
             "tipo": "textarea", "padrao": ""},
            {"nome": "observacoes", "rotulo": "Observações (opcional)",
             "tipo": "textarea", "padrao": ""},
        ],
        "regra_direcao": (
            "ESTILO DO VÍDEO: Animação Pixel Art. Vertical 1080x1920, "
            "cerca de 30 segundos, pt-BR, história curta a partir de "
            "uma ideia em uma frase; roteiro opcional, se vier vazio o "
            "agente escreve. Mapa beat, cenário, ação e reação antes "
            "de renderizar, cenário novo por bloco ligado à frase, "
            "personagem agindo e maior no quadro, close, insert com "
            "função nova, interação por beat e ritmo de 1,5s a 2s por "
            "shot. Este estilo tem aprovação do dono: pare em "
            "aguardando_roteiro e em aguardando_previa e devolva pelo "
            "painel; final só depois do pode, nunca pule QA e nunca "
            "publique pelo usuário. Registre evidência da skill por "
            "vídeo, qual skill foi aberta e qual motor gerou voz, "
            "animação e render, sem chave exposta. Custo esperado por "
            "vídeo IA/API US$ 0, GPU US$ 0 e bolso US$ 0, voz "
            "gratuita. Não misture com Roblox E se nem com o "
            "bean-head do Rick."),
        "regra_qa": (
            "Confira o estilo Animação Pixel Art: pixel art legível e "
            "consistente, história acompanhando a ideia e o roteiro, "
            "cenário novo por bloco, personagem agindo e maior no "
            "quadro, close presente, título e etiquetas inteiros, "
            "legenda fora do rosto, último frame limpo, movimento e "
            "ritmo dentro da meta, áudio ouvido de verdade, aprovação "
            "do roteiro e da prévia respeitadas e evidência da skill "
            "registrada. Defeito básico conhecido não sobe como "
            "pronto: o agente se reprova, corrige só o beat afetado e "
            "gera folha nova antes de subir. Misturar Roblox ou Rick, "
            "pular aprovação ou publicar pelo usuário são defeitos "
            "graves."),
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
             "tipo": "numero", "padrao": 60, "minimo": 30, "maximo": 300},
            {"nome": "foco_simulacao",
             "rotulo": "O que muda na simulação (opcional)",
             "tipo": "textarea", "padrao": ""},
            {"nome": "palavra_comentario",
             "rotulo": "Palavra do comentário (opcional)",
             "tipo": "texto", "padrao": ""},
            {"nome": "observacoes", "rotulo": "Observações (opcional)",
             "tipo": "textarea", "padrao": ""},
        ],
        "regra_direcao": (
            "ESTILO DO VÍDEO: Sociedade Simulada. Saída 16:9, pt-BR, "
            "capas e legendas, a partir de uma ideia obrigatória; "
            "roteiro opcional, se vier vazio o agente escreve. Mapa "
            "beat, cenário, ação e reação antes de renderizar, números "
            "da simulação conferidos contra o painel da cena, cenário "
            "novo por bloco ligado à frase, personagem agindo e maior "
            "no quadro, close, insert com função nova, interação por "
            "beat e ritmo de 1,5s a 2s por shot quando aplicável. "
            "Este estilo tem aprovação do dono: pare em "
            "aguardando_roteiro e em aguardando_previa e devolva pelo "
            "painel; final só depois do pode, nunca pule QA e nunca "
            "publique pelo usuário. Registre evidência da skill por "
            "vídeo, qual skill foi aberta e qual motor gerou voz, "
            "animação e render, sem chave exposta. Custo esperado por "
            "vídeo IA/API US$ 0, GPU US$ 0 e bolso US$ 0. Não misture "
            "com Roblox E se, Pixel Art nem com o bean-head do Rick."),
        "regra_qa": (
            "Confira o estilo Sociedade Simulada: saída 16:9, capas e "
            "legendas legíveis dentro do quadro, números da simulação "
            "batendo com o painel mostrado, história acompanhando a "
            "ideia e o roteiro, cenário novo por bloco, personagem "
            "agindo, título e etiquetas inteiros, legenda fora do "
            "rosto, último frame limpo, áudio ouvido de verdade, "
            "aprovação do roteiro e da prévia respeitadas e evidência "
            "da skill registrada. Defeito básico conhecido não sobe "
            "como pronto: o agente se reprova, corrige só o beat "
            "afetado e gera folha nova antes de subir. Misturar outro "
            "estilo, pular aprovação ou publicar pelo usuário são "
            "defeitos graves."),
    },
    "cidade-absurda": {
        "id": "cidade-absurda", "ativo": True, "nome": "Cidade Absurda",
        "descricao": "Cidade com regra absurda em vídeo curto a partir de uma ideia, com aprovação do roteiro e da prévia.",
        "skill": "cidade-absurda (skill separada do dono, na conta do agente gerador)",
        "aprovacao": True,
        "campos": [
            {"nome": "duracao_alvo_s", "rotulo": "Duração alvo (segundos)", "tipo": "numero", "padrao": 40, "minimo": 20, "maximo": 90},
            {"nome": "regra_cidade", "rotulo": "Regra absurda da cidade (opcional)", "tipo": "textarea", "padrao": ""},
            {"nome": "palavra_comentario", "rotulo": "Palavra do comentário (opcional)", "tipo": "texto", "padrao": ""},
            {"nome": "observacoes", "rotulo": "Observações (opcional)", "tipo": "textarea", "padrao": ""},
        ],
        "regra_direcao": ("ESTILO DO VÍDEO: Cidade Absurda. Pt-BR, a partir de uma ideia obrigatória; roteiro opcional, se vier vazio o agente escreve. A cidade inteira obedece uma regra absurda clara, com consequência visível em lugares diferentes e virada. Mapa beat, cenário, ação e reação antes de renderizar, cenário novo por bloco ligado à frase, personagem agindo e maior no quadro, close, insert com função nova, interação por beat e ritmo de 1,5s a 2s por shot. Este estilo tem aprovação do dono: pare em aguardando_roteiro e em aguardando_previa e devolva pelo painel; final só depois do pode, nunca pule QA e nunca publique pelo usuário. Registre evidência da skill por vídeo, qual skill foi aberta e qual motor gerou voz, animação e render, sem chave exposta. Custo esperado por vídeo IA/API US$ 0, GPU US$ 0 e bolso US$ 0. Não misture com outro estilo."),
        "regra_qa": ("Confira o estilo Cidade Absurda: regra da cidade legível e consistente, história acompanhando a ideia e o roteiro, cenário novo por bloco, personagem agindo e maior no quadro, close presente, título e etiquetas inteiros, legenda fora do rosto, último frame limpo, movimento e ritmo dentro da meta, áudio ouvido de verdade, aprovação do roteiro e da prévia respeitadas e evidência da skill registrada. Defeito básico conhecido não sobe como pronto: o agente se reprova, corrige só o beat afetado e gera folha nova antes de subir. Misturar outro estilo, pular aprovação ou publicar pelo usuário são defeitos graves."),
    },
    "palito-a4-acolhedor": {
        "id": "palito-a4-acolhedor", "ativo": True, "nome": "Palito A4 Acolhedor",
        "descricao": "Boneco palito acolhedor em história curta e calorosa, com aprovação do roteiro e da prévia.",
        "skill": "palito-a4-acolhedor (skill separada do dono, na conta do agente gerador)",
        "aprovacao": True,
        "campos": [
            {"nome": "duracao_alvo_s", "rotulo": "Duração alvo (segundos)", "tipo": "numero", "padrao": 45, "minimo": 20, "maximo": 90},
            {"nome": "personagem", "rotulo": "Personagem ou alterações (opcional)", "tipo": "textarea", "padrao": ""},
            {"nome": "palavra_comentario", "rotulo": "Palavra do comentário (opcional)", "tipo": "texto", "padrao": ""},
            {"nome": "observacoes", "rotulo": "Observações (opcional)", "tipo": "textarea", "padrao": ""},
        ],
        "regra_direcao": ("ESTILO DO VÍDEO: Palito A4 Acolhedor. Pt-BR, a partir de uma ideia obrigatória; roteiro opcional, se vier vazio o agente escreve. Tom acolhedor, personagem palito expressivo agindo, lugar pode durar mais mas corte a cada 1,5s a 2s. Mapa beat, cenário, ação e reação antes de renderizar, cenário novo por bloco ligado à frase, personagem agindo e maior no quadro, close, insert com função nova, interação por beat e ritmo de 1,5s a 2s por shot. Este estilo tem aprovação do dono: pare em aguardando_roteiro e em aguardando_previa e devolva pelo painel; final só depois do pode, nunca pule QA e nunca publique pelo usuário. Registre evidência da skill por vídeo, qual skill foi aberta e qual motor gerou voz, animação e render, sem chave exposta. Custo esperado por vídeo IA/API US$ 0, GPU US$ 0 e bolso US$ 0. Não misture com outro estilo."),
        "regra_qa": ("Confira o estilo Palito A4 Acolhedor: palito legível e consistente, tom acolhedor sem cena parada, corte a cada 1,5s a 2s mesmo com lugar durando, história acompanhando a ideia e o roteiro, cenário novo por bloco, personagem agindo e maior no quadro, close presente, título e etiquetas inteiros, legenda fora do rosto, último frame limpo, movimento e ritmo dentro da meta, áudio ouvido de verdade, aprovação do roteiro e da prévia respeitadas e evidência da skill registrada. Defeito básico conhecido não sobe como pronto: o agente se reprova, corrige só o beat afetado e gera folha nova antes de subir. Misturar outro estilo, pular aprovação ou publicar pelo usuário são defeitos graves."),
    },
    "palito-b6-meme": {
        "id": "palito-b6-meme", "ativo": True, "nome": "Palito B6 Meme",
        "descricao": "Boneco palito em meme curto e direto, com aprovação do roteiro e da prévia.",
        "skill": "palito-b6-meme (skill separada do dono, na conta do agente gerador)",
        "aprovacao": True,
        "campos": [
            {"nome": "duracao_alvo_s", "rotulo": "Duração alvo (segundos)", "tipo": "numero", "padrao": 30, "minimo": 15, "maximo": 60},
            {"nome": "personagem", "rotulo": "Personagem ou alterações (opcional)", "tipo": "textarea", "padrao": ""},
            {"nome": "palavra_comentario", "rotulo": "Palavra do comentário (opcional)", "tipo": "texto", "padrao": ""},
            {"nome": "observacoes", "rotulo": "Observações (opcional)", "tipo": "textarea", "padrao": ""},
        ],
        "regra_direcao": ("ESTILO DO VÍDEO: Palito B6 Meme. Pt-BR, a partir de uma ideia obrigatória; roteiro opcional, se vier vazio o agente escreve. Meme curto, piada visual clara, reação exagerada e virada rápida. Mapa beat, cenário, ação e reação antes de renderizar, cenário novo por bloco ligado à frase, personagem agindo e maior no quadro, close, insert com função nova, interação por beat e ritmo de 1,5s a 2s por shot. Este estilo tem aprovação do dono: pare em aguardando_roteiro e em aguardando_previa e devolva pelo painel; final só depois do pode, nunca pule QA e nunca publique pelo usuário. Registre evidência da skill por vídeo, qual skill foi aberta e qual motor gerou voz, animação e render, sem chave exposta. Custo esperado por vídeo IA/API US$ 0, GPU US$ 0 e bolso US$ 0. Não misture com outro estilo."),
        "regra_qa": ("Confira o estilo Palito B6 Meme: piada legível sem explicação, palito consistente, história acompanhando a ideia e o roteiro, cenário novo por bloco, personagem agindo e maior no quadro, close presente, título e etiquetas inteiros, legenda fora do rosto, último frame limpo, movimento e ritmo dentro da meta, áudio ouvido de verdade, aprovação do roteiro e da prévia respeitadas e evidência da skill registrada. Defeito básico conhecido não sobe como pronto: o agente se reprova, corrige só o beat afetado e gera folha nova antes de subir. Misturar outro estilo, pular aprovação ou publicar pelo usuário são defeitos graves."),
    },
    "conto-da-regra": {
        "id": "conto-da-regra", "ativo": True, "nome": "Conto da Regra",
        "descricao": "Conto em primeira pessoa de criança num mundo com regra absurda, bonecos 2D em cenários 3D, legenda de uma palavra e cartão de votação no fim.",
        "skill": "conto-da-regra (skill separada do dono, na conta do agente gerador)",
        "aprovacao": True,
        "campos": [
            {"nome": "duracao_alvo_s", "rotulo": "Duração alvo (segundos, você escolhe)", "tipo": "numero", "padrao": 60, "minimo": 20, "maximo": 180},
            {"nome": "personagens", "rotulo": "Personagens (opcional)", "tipo": "textarea", "padrao": ""},
            {"nome": "voz", "rotulo": "Voz (opcional)", "tipo": "texto", "padrao": ""},
            {"nome": "palavra_comentario", "rotulo": "Palavra do comentário (opcional)", "tipo": "texto", "padrao": ""},
            {"nome": "observacoes", "rotulo": "Observações (opcional)", "tipo": "textarea", "padrao": ""},
        ],
        "regra_direcao": ("ESTILO DO VÍDEO: Conto da Regra. Pt-BR, conto narrado em primeira pessoa por criança, mundo com uma regra absurda clara e consequência visível. Obrigatórios: estilo, título e prompt; opcionais: roteiro, duração escolhida pelo usuário, palavra do comentário, personagens, voz e observações. Bonecos 2D atuando em cenários 3D, legenda de uma palavra por vez dentro da tela e cartão de votação no fim. Mapa beat, cenário, ação e reação antes de renderizar, cenário novo por bloco ligado à frase, personagem agindo e maior no quadro, close, insert com função nova, interação por beat e ritmo de 1,5s a 2s por shot. Este estilo tem aprovação do dono: pare em aguardando_roteiro e em aguardando_previa e devolva pelo painel; final só depois do pode, nunca pule QA e nunca publique pelo usuário. Registre evidência da skill por vídeo, qual skill foi aberta e qual motor gerou voz, animação e render, sem chave exposta. Custo esperado por vídeo IA/API US$ 0, GPU US$ 0 e bolso US$ 0. Não misture com outro estilo."),
        "regra_qa": ("Confira o estilo Conto da Regra: narração em primeira pessoa de criança, regra absurda legível e consistente, bonecos 2D integrados em cenários 3D, legenda de uma palavra por vez fora do rosto, cartão de votação legível no fim, história acompanhando título, prompt e roteiro, cenário novo por bloco, personagem agindo e maior no quadro, close presente, título e etiquetas inteiros, último frame limpo, movimento e ritmo dentro da meta, áudio ouvido de verdade, aprovação do roteiro e da prévia respeitadas e evidência da skill registrada. Defeito básico conhecido não sobe como pronto: o agente se reprova, corrige só o beat afetado e gera folha nova antes de subir. Misturar outro estilo, pular aprovação ou publicar pelo usuário são defeitos graves."),
    },
    "palito-a1-preto-e-branco": {
        "id": "palito-a1-preto-e-branco", "ativo": True, "nome": "Palito A1 Preto e Branco",
        "descricao": "Boneco palito em preto e branco, contraste forte e história curta, com aprovação do roteiro e da prévia.",
        "skill": "palito-a1-preto-e-branco (skill separada do dono, na conta do agente gerador)",
        "aprovacao": True,
        "campos": [
            {"nome": "duracao_alvo_s", "rotulo": "Duração alvo (segundos)", "tipo": "numero", "padrao": 40, "minimo": 20, "maximo": 90},
            {"nome": "personagem", "rotulo": "Personagem ou alterações (opcional)", "tipo": "textarea", "padrao": ""},
            {"nome": "palavra_comentario", "rotulo": "Palavra do comentário (opcional)", "tipo": "texto", "padrao": ""},
            {"nome": "observacoes", "rotulo": "Observações (opcional)", "tipo": "textarea", "padrao": ""},
        ],
        "regra_direcao": ("ESTILO DO VÍDEO: Palito A1 Preto e Branco. Pt-BR, a partir de uma ideia obrigatória; roteiro opcional, se vier vazio o agente escreve. Traço do estilo, pelo nome: visual só em preto, branco e cinza, contraste forte, sem cor nenhuma na cena. Quem manda nos detalhes é a skill do estilo com o prompt deste pedido, sem copiar instrução licenciada para este sistema. Mapa beat, cenário, ação e reação antes de renderizar, cenário novo por bloco ligado à frase, personagem agindo e maior no quadro, close, insert com função nova, interação por beat e ritmo de 1,5s a 2s por shot. Este estilo tem aprovação do dono: pare em aguardando_roteiro e em aguardando_previa e devolva pelo painel; final só depois do pode, nunca pule QA e nunca publique pelo usuário. Registre evidência da skill por vídeo, qual skill foi aberta e qual motor gerou voz, animação e render, sem chave exposta. Custo esperado por vídeo IA/API US$ 0, GPU US$ 0 e bolso US$ 0. Não misture com outro estilo."),
        "regra_qa": ("Confira o estilo Palito A1 Preto e Branco: traço do estilo legível (visual só em preto, branco e cinza, contraste forte, sem cor nenhuma na cena), palito consistente, história acompanhando a ideia e o roteiro, cenário novo por bloco, personagem agindo e maior no quadro, close presente, título e etiquetas inteiros, legenda fora do rosto, último frame limpo, movimento e ritmo dentro da meta, áudio ouvido de verdade, aprovação do roteiro e da prévia respeitadas e evidência da skill registrada. Defeito básico conhecido não sobe como pronto: o agente se reprova, corrige só o beat afetado e gera folha nova antes de subir. Misturar outro estilo, pular aprovação ou publicar pelo usuário são defeitos graves."),
    },
    "palito-a2-pop-moderno": {
        "id": "palito-a2-pop-moderno", "ativo": True, "nome": "Palito A2 Pop Moderno",
        "descricao": "Boneco palito em visual pop moderno, cores vivas e ritmo rápido, com aprovação do roteiro e da prévia.",
        "skill": "palito-a2-pop-moderno (skill separada do dono, na conta do agente gerador)",
        "aprovacao": True,
        "campos": [
            {"nome": "duracao_alvo_s", "rotulo": "Duração alvo (segundos)", "tipo": "numero", "padrao": 35, "minimo": 15, "maximo": 60},
            {"nome": "personagem", "rotulo": "Personagem ou alterações (opcional)", "tipo": "textarea", "padrao": ""},
            {"nome": "palavra_comentario", "rotulo": "Palavra do comentário (opcional)", "tipo": "texto", "padrao": ""},
            {"nome": "observacoes", "rotulo": "Observações (opcional)", "tipo": "textarea", "padrao": ""},
        ],
        "regra_direcao": ("ESTILO DO VÍDEO: Palito A2 Pop Moderno. Pt-BR, a partir de uma ideia obrigatória; roteiro opcional, se vier vazio o agente escreve. Traço do estilo, pelo nome: visual pop moderno, cores vivas, formas gráficas simples e ritmo rápido. Quem manda nos detalhes é a skill do estilo com o prompt deste pedido, sem copiar instrução licenciada para este sistema. Mapa beat, cenário, ação e reação antes de renderizar, cenário novo por bloco ligado à frase, personagem agindo e maior no quadro, close, insert com função nova, interação por beat e ritmo de 1,5s a 2s por shot. Este estilo tem aprovação do dono: pare em aguardando_roteiro e em aguardando_previa e devolva pelo painel; final só depois do pode, nunca pule QA e nunca publique pelo usuário. Registre evidência da skill por vídeo, qual skill foi aberta e qual motor gerou voz, animação e render, sem chave exposta. Custo esperado por vídeo IA/API US$ 0, GPU US$ 0 e bolso US$ 0. Não misture com outro estilo."),
        "regra_qa": ("Confira o estilo Palito A2 Pop Moderno: traço do estilo legível (visual pop moderno, cores vivas, formas gráficas simples e ritmo rápido), palito consistente, história acompanhando a ideia e o roteiro, cenário novo por bloco, personagem agindo e maior no quadro, close presente, título e etiquetas inteiros, legenda fora do rosto, último frame limpo, movimento e ritmo dentro da meta, áudio ouvido de verdade, aprovação do roteiro e da prévia respeitadas e evidência da skill registrada. Defeito básico conhecido não sobe como pronto: o agente se reprova, corrige só o beat afetado e gera folha nova antes de subir. Misturar outro estilo, pular aprovação ou publicar pelo usuário são defeitos graves."),
    },
    "palito-b3-tv-retro": {
        "id": "palito-b3-tv-retro", "ativo": True, "nome": "Palito B3 TV Retrô",
        "descricao": "Boneco palito em clima de TV retrô, como programa antigo, com aprovação do roteiro e da prévia.",
        "skill": "palito-b3-tv-retro (skill separada do dono, na conta do agente gerador)",
        "aprovacao": True,
        "campos": [
            {"nome": "duracao_alvo_s", "rotulo": "Duração alvo (segundos)", "tipo": "numero", "padrao": 40, "minimo": 20, "maximo": 90},
            {"nome": "personagem", "rotulo": "Personagem ou alterações (opcional)", "tipo": "textarea", "padrao": ""},
            {"nome": "palavra_comentario", "rotulo": "Palavra do comentário (opcional)", "tipo": "texto", "padrao": ""},
            {"nome": "observacoes", "rotulo": "Observações (opcional)", "tipo": "textarea", "padrao": ""},
        ],
        "regra_direcao": ("ESTILO DO VÍDEO: Palito B3 TV Retrô. Pt-BR, a partir de uma ideia obrigatória; roteiro opcional, se vier vazio o agente escreve. Traço do estilo, pelo nome: clima de TV retrô, como programa antigo de televisão, sem copiar programa nem marca de ninguém. Quem manda nos detalhes é a skill do estilo com o prompt deste pedido, sem copiar instrução licenciada para este sistema. Mapa beat, cenário, ação e reação antes de renderizar, cenário novo por bloco ligado à frase, personagem agindo e maior no quadro, close, insert com função nova, interação por beat e ritmo de 1,5s a 2s por shot. Este estilo tem aprovação do dono: pare em aguardando_roteiro e em aguardando_previa e devolva pelo painel; final só depois do pode, nunca pule QA e nunca publique pelo usuário. Registre evidência da skill por vídeo, qual skill foi aberta e qual motor gerou voz, animação e render, sem chave exposta. Custo esperado por vídeo IA/API US$ 0, GPU US$ 0 e bolso US$ 0. Não misture com outro estilo."),
        "regra_qa": ("Confira o estilo Palito B3 TV Retrô: traço do estilo legível (clima de TV retrô, como programa antigo de televisão, sem copiar programa nem marca de ninguém), palito consistente, história acompanhando a ideia e o roteiro, cenário novo por bloco, personagem agindo e maior no quadro, close presente, título e etiquetas inteiros, legenda fora do rosto, último frame limpo, movimento e ritmo dentro da meta, áudio ouvido de verdade, aprovação do roteiro e da prévia respeitadas e evidência da skill registrada. Defeito básico conhecido não sobe como pronto: o agente se reprova, corrige só o beat afetado e gera folha nova antes de subir. Misturar outro estilo, pular aprovação ou publicar pelo usuário são defeitos graves."),
    },
    "palito-b5-explicador": {
        "id": "palito-b5-explicador", "ativo": True, "nome": "Palito B5 Explicador",
        "descricao": "Boneco palito explicador: explica um tema passo a passo com exemplos visuais, com aprovação do roteiro e da prévia.",
        "skill": "palito-b5-explicador (skill separada do dono, na conta do agente gerador)",
        "aprovacao": True,
        "campos": [
            {"nome": "duracao_alvo_s", "rotulo": "Duração alvo (segundos)", "tipo": "numero", "padrao": 60, "minimo": 20, "maximo": 120},
            {"nome": "tema", "rotulo": "Tema para explicar (opcional)", "tipo": "textarea", "padrao": ""},
            {"nome": "palavra_comentario", "rotulo": "Palavra do comentário (opcional)", "tipo": "texto", "padrao": ""},
            {"nome": "observacoes", "rotulo": "Observações (opcional)", "tipo": "textarea", "padrao": ""},
        ],
        "regra_direcao": ("ESTILO DO VÍDEO: Palito B5 Explicador. Pt-BR, a partir de uma ideia obrigatória; roteiro opcional, se vier vazio o agente escreve. Traço do estilo, pelo nome: explicação passo a passo com exemplo visual a cada etapa, sem texto longo parado na tela. Quem manda nos detalhes é a skill do estilo com o prompt deste pedido, sem copiar instrução licenciada para este sistema. Mapa beat, cenário, ação e reação antes de renderizar, cenário novo por bloco ligado à frase, personagem agindo e maior no quadro, close, insert com função nova, interação por beat e ritmo de 1,5s a 2s por shot. Este estilo tem aprovação do dono: pare em aguardando_roteiro e em aguardando_previa e devolva pelo painel; final só depois do pode, nunca pule QA e nunca publique pelo usuário. Registre evidência da skill por vídeo, qual skill foi aberta e qual motor gerou voz, animação e render, sem chave exposta. Custo esperado por vídeo IA/API US$ 0, GPU US$ 0 e bolso US$ 0. Não misture com outro estilo."),
        "regra_qa": ("Confira o estilo Palito B5 Explicador: traço do estilo legível (explicação passo a passo com exemplo visual a cada etapa, sem texto longo parado na tela), palito consistente, história acompanhando a ideia e o roteiro, cenário novo por bloco, personagem agindo e maior no quadro, close presente, título e etiquetas inteiros, legenda fora do rosto, último frame limpo, movimento e ritmo dentro da meta, áudio ouvido de verdade, aprovação do roteiro e da prévia respeitadas e evidência da skill registrada. Defeito básico conhecido não sobe como pronto: o agente se reprova, corrige só o beat afetado e gera folha nova antes de subir. Misturar outro estilo, pular aprovação ou publicar pelo usuário são defeitos graves."),
    },
}

# Instruções de uso para o dono, mostradas no ícone de info do painel.
# Orientação de como preparar o pedido, sem copiar instrução de skill.
INSTRUCOES_ESTILO = {
    "roblox-e-se": {
        "resumo": "Short vertical de pergunta absurda: regra maluca, "
                  "onde piora e virada no final.",
        "mandar": [
            "Ideia em uma frase, como pergunta curta: o título do vídeo.",
            "No prompt, conte a regra absurda, onde ela piora no dia a "
            "dia e qual é a virada. Roteiro pronto é opcional: sem ele, "
            "o agente escreve e sobe para você aprovar.",
            "Palavra do comentário: uma palavra só, a que o público "
            "comenta no fim. Vazia, o agente escolhe.",
            "Duração: perto de 40 segundos é o padrão (30 a 55).",
            "Observações: elenco, cores e canal já vêm do perfil; use "
            "para o que você quer ou não quer na tela neste vídeo.",
        ],
        "exemplo_bom": "E se a mochila da escola falasse? Ela conta o "
                       "que tem dentro, entrega a cola na prova e no "
                       "final vira a melhor amiga na hora do recreio. "
                       "Palavra: MOCHILA.",
        "exemplo_ruim": "Faz um vídeo engraçado de escola. Sem regra, "
                        "sem piora e sem virada, o agente tem que "
                        "inventar tudo e o resultado fica genérico.",
        "agente": [
            "Escreve o roteiro com mapa por bloco: cenário novo, ação "
            "do personagem e reação de quem está na cena.",
            "Personagem agindo e maior no quadro, close de rosto e "
            "corte a cada 1,5s a 2s.",
            "Confere a folha de frames e corrige defeito básico antes "
            "de subir a prévia para você.",
        ],
        "aprovacao": "Você aprova o roteiro e depois a prévia no "
                     "painel. O final só sai depois do seu pode e "
                     "nada é publicado pelo agente.",
        "custo": "Esperado zero por vídeo: IA/API US$ 0, GPU US$ 0 e "
                 "bolso US$ 0, com voz gratuita.",
        "dicas": [
            "Uma regra só por vídeo, fácil de entender em 3 segundos.",
            "Piora em lugares diferentes, escola, ônibus, casa, para "
            "o cenário mudar de verdade a cada bloco.",
            "Virada com objeto ou pessoa que já apareceu, fechando a "
            "história em vez de só acabar.",
        ],
    },
    "animacao-pixel-art": {
        "resumo": "História curta em pixel art a partir de uma ideia "
                  "em uma frase.",
        "mandar": [
            "Ideia em uma frase é a única coisa obrigatória: quem é o "
            "personagem e o que ele quer.",
            "Roteiro opcional: se já tiver, cole junto; se não, o "
            "agente escreve e sobe para você aprovar antes de gerar.",
            "Palavra do comentário opcional, uma palavra só.",
            "Duração: perto de 30 segundos é o padrão (20 a 45).",
            "Personagem opcional: descrição ou alterações do "
            "protagonista; vazio, o agente cria a partir da ideia.",
            "Observações: cenário, objeto importante ou final que "
            "você imagina.",
        ],
        "exemplo_bom": "Um gato que queria ser astronauta. Palavra: "
                       "LUA. Observação: ele treina no quintal com "
                       "capacete de aquário.",
        "exemplo_ruim": "Um vídeo bonito de espaço. Sem personagem "
                        "nem desejo, vira só paisagem parada.",
        "agente": [
            "Monta a história em blocos, cenário novo por bloco "
            "ligado à frase da narração.",
            "Personagem agindo e maior no quadro, close e corte a "
            "cada 1,5s a 2s.",
            "Confere stills e folha, corrige defeito básico e só "
            "sobe a prévia limpa.",
        ],
        "aprovacao": "Você aprova o roteiro e depois a prévia no "
                     "painel. O final só sai depois do seu pode e "
                     "nada é publicado pelo agente.",
        "custo": "Esperado zero por vídeo: IA/API US$ 0, GPU US$ 0 e "
                 "bolso US$ 0, com voz gratuita.",
        "dicas": [
            "Personagem com um desejo claro rende história melhor "
            "que tema solto.",
            "Um objeto marcante ajuda: capacete, mochila, chave, "
            "barco de papel.",
            "Final com conquista ou piada visual, fácil de lembrar.",
        ],
    },
    "sen-yapardin-25d": {
        "resumo": "Cartoon 2.5D desenhado à mão em mundo pintado, "
                  "bom para cena de lugar e clima.",
        "mandar": [
            "Ideia em uma frase: quem está onde, fazendo o quê.",
            "Roteiro opcional, corrido ou com marcações; sem ele, o "
            "agente monta a partir da ideia.",
            "Palavra do comentário opcional, se quiser chamada no "
            "final.",
            "Duração: perto de 30 segundos funciona bem.",
            "Observações: lugar, hora do dia, clima e objeto que "
            "precisa aparecer.",
        ],
        "exemplo_bom": "Um barista tímido tenta entregar um café "
                       "para a cliente de sempre e derruba tudo no "
                       "balcão. Observação: café de esquina de manhã.",
        "exemplo_ruim": "Um vídeo de café. Sem personagem nem "
                        "conflito, a cena fica bonita e vazia.",
        "agente": [
            "Desenha personagem expressivo se mexendo em todo plano, "
            "com contato mão e objeto.",
            "Cenário pintado com brilho, névoa e desfoque sem tampar "
            "a ação.",
            "Confere stills e legenda dentro da tela antes de subir.",
        ],
        "aprovacao": "Acompanhe pelo painel e peça ajuste se algo "
                     "sair do clima ou da história que você pediu.",
        "custo": "Confira o custo separado no pedido antes de "
                 "aprovar qualquer etapa com gasto.",
        "dicas": [
            "Um lugar só, bem descrito, rende mais que muitos "
            "lugares rasos.",
            "Ação simples e visível: entregar, derrubar, correr, "
            "abraçar.",
            "Objeto herói grande e claro na cena.",
        ],
    },
    "rick-bean-head": {
        "resumo": "Estilo pausado por enquanto. Não entra pedido "
                  "novo neste estilo até o Rafael mandar reativar.",
        "mandar": [
            "Agora não adianta mandar: pedido novo neste estilo é "
            "recusado e a fila não entrega para o agente.",
            "Quando reativar, a ideia em uma frase continua sendo o "
            "principal, com roteiro opcional.",
        ],
        "exemplo_bom": "Quando voltar: e se o Wi-Fi do mundo "
                       "caísse por um dia?",
        "exemplo_ruim": "Pedir agora esperando gerar: vai ficar "
                        "parado, porque o estilo está desativado.",
        "agente": [
            "Enquanto pausado, o agente não gera, não renderiza e "
            "não gasta nada neste estilo.",
            "Pedidos antigos continuam visíveis no painel, parados "
            "onde estavam.",
        ],
        "aprovacao": "Sem aprovação nova enquanto pausado. Para "
                     "voltar, o Rafael precisa mandar reativar.",
        "custo": "Zero enquanto pausado, porque nada é gerado.",
        "dicas": [
            "Use Short Roblox E se ou Animação Pixel Art para os "
            "testes de agora.",
        ],
    },
    "sociedade-simulada": {
        "resumo": "Simulação de sociedade em 16:9: uma mudança na "
                  "regra e o que acontece com todo mundo.",
        "mandar": [
            "Ideia em uma frase é a única coisa obrigatória: qual "
            "sociedade e o que muda nela.",
            "Roteiro opcional: se já tiver, cole junto; se não, o "
            "agente escreve e sobe para você aprovar antes de gerar.",
            "O que muda na simulação, opcional: estoque, preço, "
            "comida, trabalho ou outro foco que você quer ver.",
            "Palavra do comentário opcional, uma palavra só.",
            "Duração: perto de 60 segundos é o padrão (30 a 300).",
            "Observações: época, lugar ou final que você imagina.",
        ],
        "exemplo_bom": "E se Roma ficasse sem trigo por um ano? "
                       "Mostra estoque, preço do pão e a reação da "
                       "cidade. Palavra: ROMA.",
        "exemplo_ruim": "Um vídeo de Roma antiga. Sem mudança nem "
                        "consequência, vira só aula parada.",
        "agente": [
            "Roda a simulação e confere os números contra o painel "
            "mostrado na cena antes de renderizar.",
            "Monta blocos com cenário novo, ação e reação ligados "
            "à frase da narração.",
            "Entrega capas e legendas, confere a folha e corrige "
            "defeito básico antes de subir a prévia.",
        ],
        "aprovacao": "Você aprova o roteiro e depois a prévia no "
                     "painel. O final só sai depois do seu pode e "
                     "nada é publicado pelo agente.",
        "custo": "Esperado zero por vídeo: IA/API US$ 0, GPU US$ 0 e "
                 "bolso US$ 0.",
        "dicas": [
            "Uma mudança só, grande e fácil de entender.",
            "Mostre consequência em gente de verdade, não só número.",
            "Final com o que a sociedade aprendeu ou perdeu.",
        ],
    },
    "cidade-absurda": {
        "resumo": "Uma cidade inteira obedecendo uma regra absurda.",
        "mandar": [
            "Ideia em uma frase é a única coisa obrigatória.",
            "Roteiro opcional: se já tiver, cole junto; se não, o agente escreve e sobe para você aprovar antes de gerar.",
            "Regra absurda da cidade opcional: o que todo mundo é obrigado a fazer.",
            "Palavra do comentário opcional, uma palavra só.",
            "Observações: cenário, objeto importante ou final que você imagina.",
        ],
        "exemplo_bom": "Uma cidade onde ninguém pode andar, só pular. Palavra: PULO.",
        "exemplo_ruim": "Um vídeo de cidade engraçada. Sem regra, vira cena solta.",
        "agente": [
            "Monta mapa por bloco: cenário novo, ação do personagem e reação de quem está na cena.",
            "Personagem agindo e maior no quadro, close e corte a cada 1,5s a 2s.",
            "Confere stills e folha, corrige defeito básico e só sobe a prévia limpa.",
        ],
        "aprovacao": "Você aprova o roteiro e depois a prévia no painel. O final só sai depois do seu pode e nada é publicado pelo agente.",
        "custo": "Esperado zero por vídeo: IA/API US$ 0, GPU US$ 0 e bolso US$ 0.",
        "dicas": ["Uma regra só, fácil de entender em 3 segundos, piorando em lugares diferentes.", "Um objeto marcante ajuda a história a ficar na cabeça.", "Final com virada ou piada visual."],
    },
    "palito-a4-acolhedor": {
        "resumo": "História curta e calorosa com boneco palito.",
        "mandar": [
            "Ideia em uma frase é a única coisa obrigatória.",
            "Roteiro opcional: se já tiver, cole junto; se não, o agente escreve e sobe para você aprovar antes de gerar.",
            "Personagem opcional: quem é o palito e o que ele quer.",
            "Palavra do comentário opcional, uma palavra só.",
            "Observações: cenário, objeto importante ou final que você imagina.",
        ],
        "exemplo_bom": "Um palito tímido faz um amigo no ponto de ônibus. Palavra: AMIGO.",
        "exemplo_ruim": "Um vídeo fofo. Sem personagem nem desejo, fica parado.",
        "agente": [
            "Monta mapa por bloco: cenário novo, ação do personagem e reação de quem está na cena.",
            "Personagem agindo e maior no quadro, close e corte a cada 1,5s a 2s.",
            "Confere stills e folha, corrige defeito básico e só sobe a prévia limpa.",
        ],
        "aprovacao": "Você aprova o roteiro e depois a prévia no painel. O final só sai depois do seu pode e nada é publicado pelo agente.",
        "custo": "Esperado zero por vídeo: IA/API US$ 0, GPU US$ 0 e bolso US$ 0.",
        "dicas": ["Desejo simples e gesto de cuidado visível rendem mais que tema solto.", "Um objeto marcante ajuda a história a ficar na cabeça.", "Final com virada ou piada visual."],
    },
    "palito-b6-meme": {
        "resumo": "Meme curto com boneco palito e piada visual direta.",
        "mandar": [
            "Ideia em uma frase é a única coisa obrigatória.",
            "Roteiro opcional: se já tiver, cole junto; se não, o agente escreve e sobe para você aprovar antes de gerar.",
            "Personagem opcional: quem cai na piada e qual é a reação.",
            "Palavra do comentário opcional, uma palavra só.",
            "Observações: cenário, objeto importante ou final que você imagina.",
        ],
        "exemplo_bom": "Um palito tenta não olhar o celular por um minuto. Palavra: FOCO.",
        "exemplo_ruim": "Um meme engraçado. Sem situação, não tem piada.",
        "agente": [
            "Monta mapa por bloco: cenário novo, ação do personagem e reação de quem está na cena.",
            "Personagem agindo e maior no quadro, close e corte a cada 1,5s a 2s.",
            "Confere stills e folha, corrige defeito básico e só sobe a prévia limpa.",
        ],
        "aprovacao": "Você aprova o roteiro e depois a prévia no painel. O final só sai depois do seu pode e nada é publicado pelo agente.",
        "custo": "Esperado zero por vídeo: IA/API US$ 0, GPU US$ 0 e bolso US$ 0.",
        "dicas": ["Situação do dia a dia com exagero claro e virada rápida.", "Um objeto marcante ajuda a história a ficar na cabeça.", "Final com virada ou piada visual."],
    },
    "conto-da-regra": {
        "resumo": "Conto de criança em primeira pessoa num mundo com regra absurda, com votação no fim.",
        "mandar": [
            "Obrigatórios: estilo, título e prompt. No prompt, conte a regra absurda e o que ela muda no dia da criança.",
            "Roteiro opcional: se já tiver, cole junto; se não, o agente escreve e sobe para você aprovar antes de gerar.",
            "Duração você escolhe: perto de 60 segundos é o padrão (20 a 180).",
            "Palavra do comentário, personagens e voz são opcionais.",
            "Observações: lugar, objeto importante ou final que você imagina.",
        ],
        "exemplo_bom": "Título: A vila das 100 palavras. Prompt: cada pessoa só pode dizer 100 palavras por dia e a criança guarda as dela para o aniversário da avó. Palavra: PALAVRAS.",
        "exemplo_ruim": "Um conto engraçado. Sem regra nem título, o agente tem que inventar tudo.",
        "agente": [
            "Narra em primeira pessoa de criança, bonecos 2D em cenários 3D e legenda de uma palavra por vez.",
            "Monta mapa por bloco: cenário novo, ação do personagem e reação de quem está na cena, corte a cada 1,5s a 2s.",
            "Fecha com cartão de votação, confere stills e folha e corrige defeito básico antes de subir a prévia.",
        ],
        "aprovacao": "Você aprova o roteiro e depois a prévia no painel. O final só sai depois do seu pode e nada é publicado pelo agente.",
        "custo": "Esperado zero por vídeo: IA/API US$ 0, GPU US$ 0 e bolso US$ 0.",
        "dicas": ["Uma regra só, fácil de entender em 3 segundos, piorando em lugares diferentes.", "A criança precisa querer alguma coisa que a regra atrapalha.", "Votação no fim com duas escolhas claras para o público."],
    },
    "palito-a1-preto-e-branco": {
        "resumo": "Boneco palito em preto e branco, contraste forte e história curta.",
        "mandar": [
            "Ideia em uma frase é a única coisa obrigatória.",
            "Roteiro opcional: se já tiver, cole junto; se não, o agente escreve e sobe para você aprovar antes de gerar.",
            "Personagem ou alterações opcional.",
            "Palavra do comentário opcional, uma palavra só.",
            "Observações: cenário, objeto importante ou final que você imagina.",
        ],
        "exemplo_bom": "Um palito perde a própria sombra e sai procurando pela rua. Palavra: SOMBRA.",
        "exemplo_ruim": "Um vídeo preto e branco bonito. Sem personagem nem busca, fica parado.",
        "agente": [
            "Monta mapa por bloco: cenário novo, ação do personagem e reação de quem está na cena.",
            "Personagem agindo e maior no quadro, close e corte a cada 1,5s a 2s.",
            "Confere stills e folha, corrige defeito básico e só sobe a prévia limpa.",
        ],
        "aprovacao": "Você aprova o roteiro e depois a prévia no painel. O final só sai depois do seu pode e nada é publicado pelo agente.",
        "custo": "Esperado zero por vídeo: IA/API US$ 0, GPU US$ 0 e bolso US$ 0.",
        "dicas": ["Contraste claro entre personagem, objeto e fundo, sem depender de cor para entender a cena.", "Um objeto marcante ajuda a história a ficar na cabeça.", "Final com virada ou piada visual."],
    },
    "palito-a2-pop-moderno": {
        "resumo": "Boneco palito em visual pop moderno, cores vivas e ritmo rápido.",
        "mandar": [
            "Ideia em uma frase é a única coisa obrigatória.",
            "Roteiro opcional: se já tiver, cole junto; se não, o agente escreve e sobe para você aprovar antes de gerar.",
            "Personagem ou alterações opcional.",
            "Palavra do comentário opcional, uma palavra só.",
            "Observações: cenário, objeto importante ou final que você imagina.",
        ],
        "exemplo_bom": "Um palito tenta responder todas as notificações e elas se multiplicam. Palavra: NOTIFICA.",
        "exemplo_ruim": "Um vídeo colorido e rápido. Sem situação, vira só cor passando.",
        "agente": [
            "Monta mapa por bloco: cenário novo, ação do personagem e reação de quem está na cena.",
            "Personagem agindo e maior no quadro, close e corte a cada 1,5s a 2s.",
            "Confere stills e folha, corrige defeito básico e só sobe a prévia limpa.",
        ],
        "aprovacao": "Você aprova o roteiro e depois a prévia no painel. O final só sai depois do seu pode e nada é publicado pelo agente.",
        "custo": "Esperado zero por vídeo: IA/API US$ 0, GPU US$ 0 e bolso US$ 0.",
        "dicas": ["Uma situação atual e simples, com exagero visual claro a cada bloco.", "Um objeto marcante ajuda a história a ficar na cabeça.", "Final com virada ou piada visual."],
    },
    "palito-b3-tv-retro": {
        "resumo": "Boneco palito em clima de TV retrô, como programa antigo.",
        "mandar": [
            "Ideia em uma frase é a única coisa obrigatória.",
            "Roteiro opcional: se já tiver, cole junto; se não, o agente escreve e sobe para você aprovar antes de gerar.",
            "Personagem ou alterações opcional.",
            "Palavra do comentário opcional, uma palavra só.",
            "Observações: cenário, objeto importante ou final que você imagina.",
        ],
        "exemplo_bom": "Um palito vira apresentador do jornal da vila numa TV que só pega um canal. Palavra: CANAL.",
        "exemplo_ruim": "Um vídeo retrô engraçado. Sem programa nem situação, fica só o efeito antigo.",
        "agente": [
            "Monta mapa por bloco: cenário novo, ação do personagem e reação de quem está na cena.",
            "Personagem agindo e maior no quadro, close e corte a cada 1,5s a 2s.",
            "Confere stills e folha, corrige defeito básico e só sobe a prévia limpa.",
        ],
        "aprovacao": "Você aprova o roteiro e depois a prévia no painel. O final só sai depois do seu pode e nada é publicado pelo agente.",
        "custo": "Esperado zero por vídeo: IA/API US$ 0, GPU US$ 0 e bolso US$ 0.",
        "dicas": ["Pense como um programa curto: abertura, notícia ou quadro, e fechamento com virada.", "Um objeto marcante ajuda a história a ficar na cabeça.", "Final com virada ou piada visual."],
    },
    "palito-b5-explicador": {
        "resumo": "Boneco palito explicador: explica um tema passo a passo com exemplos visuais.",
        "mandar": [
            "Ideia em uma frase é a única coisa obrigatória.",
            "Roteiro opcional: se já tiver, cole junto; se não, o agente escreve e sobe para você aprovar antes de gerar.",
            "Tema para explicar opcional.",
            "Palavra do comentário opcional, uma palavra só.",
            "Observações: cenário, objeto importante ou final que você imagina.",
        ],
        "exemplo_bom": "Um palito explica por que a lua muda de formato, com exemplo visual a cada passo. Palavra: LUA.",
        "exemplo_ruim": "Explica a lua aí. Sem passo nem exemplo, vira aula parada.",
        "agente": [
            "Monta mapa por bloco: cenário novo, ação do personagem e reação de quem está na cena.",
            "Personagem agindo e maior no quadro, close e corte a cada 1,5s a 2s.",
            "Confere stills e folha, corrige defeito básico e só sobe a prévia limpa.",
        ],
        "aprovacao": "Você aprova o roteiro e depois a prévia no painel. O final só sai depois do seu pode e nada é publicado pelo agente.",
        "custo": "Esperado zero por vídeo: IA/API US$ 0, GPU US$ 0 e bolso US$ 0.",
        "dicas": ["Um tema só, dividido em passos curtos, cada passo com um exemplo que se vê.", "Um objeto marcante ajuda a história a ficar na cabeça.", "Final com virada ou piada visual."],
    },
}


def instrucoes_estilo(valor) -> dict:
    """Instruções de uso do estilo para o ícone de info do painel."""
    estilo_id = normalizar_estilo(valor)
    ins = dict(INSTRUCOES_ESTILO.get(estilo_id, {}))
    if EXEMPLOS_PROMPT.get(estilo_id):
        ins["exemplo_prompt"] = EXEMPLOS_PROMPT[estilo_id]
    return ins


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
    """QA continua conferindo; direção é da skill com o prompt.

    Decisão do Rafael (2026-12-21): regra de direção nossa por cima
    da skill engessa e mata a originalidade. Repetir elemento de
    vídeo anterior só por escolha marcada do usuário no pedido.
    """
    estilo = obter_estilo(valor)
    if etapa == "qa":
        return estilo["regra_qa"]
    return (f"ESTILO DO VÍDEO: {estilo['nome']}. Quem manda é a skill "
            f"{estilo['skill']} com o prompt deste pedido. Nada repete "
            "de vídeo anterior nem de modelo de perfil, salvo os itens "
            "que o usuário marcou para repetir neste pedido. Não "
            "misture com outro estilo. Aprovação do dono quando o "
            "estilo pedir: pare em aguardando_roteiro e em "
            "aguardando_previa, final só depois do pode, e nunca "
            "publique pelo usuário.")
