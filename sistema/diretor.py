"""IA diretora: o cérebro que faltava no sistema.

Lê o prompt/roteiro, imagina e dirige cena por cena, escreve o código da
cena usando o kit de peças (motor/kit.js), olha os stills renderizados com
visão, corrige a incoerência e só então libera o render completo. É o
mesmo processo feito à mão nas rodadas V1-V7, agora dentro do sistema.

Provedor: Gemini via API (chave já existente na VPS), modelo configurável.
Teto de custo de IA por vídeo configurável e custo real registrado por
vídeo, separado do custo de GPU. O código gerado roda só no Chromium
isolado do worker Modal, nunca na VPS.
"""
import base64
import json
import os
import re
import urllib.error
import urllib.request

from .estilos import normalizar_estilo, obter_estilo, regra_estilo
from .plano import _frases
from .regras import CAMERAS, EXPRESSOES, TRANSICOES

MODELO_PADRAO = "gemini-3.8-flash"
# Preço público do gemini-3.8-flash em 2026-12 (US$ por 1M tokens).
# Pro foi testado e estourou US$ 0.80 sem aprovar; flash converge mais barato.
# Configurável por ambiente; o custo registrado é estimativa pelos tokens.
PRECO_ENTRADA_USD_M = float(os.environ.get("DIRETOR_PRECO_ENTRADA_USD_M", "0.75"))
PRECO_SAIDA_USD_M = float(os.environ.get("DIRETOR_PRECO_SAIDA_USD_M", "3.75"))
TETO_IA_PADRAO_USD = 0.50
MAX_RODADAS_CORRECAO = int(os.environ.get("DIRETOR_MAX_RODADAS", "5"))

REGRAS_VISUAIS = """REGRAS OBRIGATÓRIAS (vieram de TODAS as correções reais do dono do sistema nas rodadas V1-V7 e nas réplicas; documento completo em REGRAS-DIRECAO.md):
PERSONAGEM: cabeça branca oval enorme (40-45% da altura), contorno preto grosso, rosto mínimo, olhos pequenos afastados, sobrancelha grossa, boca pequena, sem nariz, sem orelha, sem massa de cabelo colorido (chapéu/cabelo só peça no topo). Tronco pequeno em forma de feijão com figurino detalhado e CONSISTENTE o vídeo inteiro: mesmo figurino em todas as cenas, trocar de roupa entre beats é defeito grave. Braços e pernas pretos finos e longos como linhas contínuas que dobram suavemente, sem articulação marcada, sem cotovelo/joelho pontudo, sem braço virado; mãos e pés são pequenas elipses pretas. Anatomia e proporção certas em todo frame; personagem grande e presente, nunca cortado sem intenção, nunca fundido com objeto atrás, nunca tampado por objeto herói (xícara gigante tampando o rosto é defeito grave), figurante nunca copia o principal.
EXPRESSÃO: atuação por beat, nunca carimbo. Biblioteca ampla (neutro, curioso, preocupado, assustado, aliviado, pensando, surpreso, triste, feliz, determinado, cansado, desconfiado, dor, choque...), variando sobrancelha, pálpebra, direção do olhar, boca e piscada; suor só ocasional e ligado à frase; olhar aponta para o objeto da cena; mesma expressão nunca em beats vizinhos nem mais de 2x no vídeo; transição suave entre expressões; expressão extrema desenhada quando a frase pede (olho > <, dente cerrado, mão na cabeça, marcas de dor). Boca invertida (sereno virando triste) é defeito.
BICHO: animal sempre 2D cartoon detalhado (gato laranja de contorno grosso, listras, olho grande, barriga branca), nunca modelo 3D low-poly facetado; integrado com sombra de contato e luz da cena; dinossauro e qualquer animal também 2D.
OBJETO/CENÁRIO: mesa é mesa, carro é carro, árvore é árvore. Asset pronto e acabado ou desenho 2D detalhado integrado; nunca primitivas visíveis juntadas (esfera+cubo+cone) sugerindo o objeto, nunca objeto solto aleatório sem relação com a frase (relógio/livro/chave/globo genéricos são o defeito clássico, proibido). Forma geométrica só quando o objeto real tem aquela forma e mesmo assim acabado (cone de trânsito com base, faixa refletiva e topo arredondado; esfera só se for bola, cubo só se for caixa). Objeto herói gigante em primeiro plano com perspectiva quando a frase pede, sem tampar o rosto. Placa/documento/mapa com arte completa e texto legível em português contando a piada (carimbo, preço riscado, "você está aqui"), texto inteiro dentro do quadro, nunca cortado, nunca espelhado; objeto e placa são parte da piada, não enfeite. Objeto pode virar personagem 2D com rosto e bracinhos quando a história pede. Cenário detalhado em camadas com profundidade até o horizonte, fundo nunca lendo como ilustração chapada, nunca limpo demais (fio, detrito, cinza, poça, fundo em camadas); casa com janela/porta de verdade, nunca placa preta; veículo com roda, vidro, farol e lataria; vulcão com encosta irregular, rocha e rio de lava, nunca cone liso; Lua com cratera, Terra com continente e nuvem parcial (nuvem não cobre a Terra de branco).
ESPAÇO: lógica espacial declarada por cena (dentro/fora, frente/fundo, o que oclui o quê). Nenhum corpo atravessa parede, janela, chão ou outro corpo; Lua nunca dentro da casa; janela é abertura com moldura que oclui, céu e Lua fora e longe com parallax menor que o quarto. Pé plantado com chão de verdade e sola no piso (erro do pier: boneco sobre a água com deck desconectado é proibido), sombra de contato coerente com a luz, escala coerente, contato mão-objeto real: segurar, entregar, empurrar, usar, filmar; nunca só apontar de perto. Nada flutuando ou cortado na borda sem intenção; planta em floreira/vaso, regador reconhecível como regador (não balde), helicóptero em voo nivelado com um rotor só e sem placa solta.
DIREÇÃO: imaginação a partir de prompt curto; cada cena montada com objeto entrando, fazendo algo e saindo, ação e expressão ligadas à frase falada naquele beat; nada de poucos cenários reciclados trocando adereço; ritmo de corte do motor: plano novo a cada ~0,85s dentro do beat (médio, close de rosto, objeto, reação, médio invertido); rosto em close é a piada, expressão muda a cada plano e reação cai na palavra forte, câmera em movimento quase contínuo, poucos ou nenhum corte seco; transições dirigidas variadas sem repetir em sequência (zoom entrando no olho e saindo em outra cena, papel em close jogado para o lado revelando cena, câmera atravessando porta/janela/objeto, objeto gigante tampando a tela e saindo, chicote seguindo objeto em movimento, mergulho céu-chão e inverso, giro ao redor do boneco); gancho nos primeiros 3 segundos (frame 0 já é a imagem do gancho), virada perto de 75% do tempo, fechamento com frase de efeito; duração perto do pedido.
MOVIMENTO VIVO: nada congelado por 4+ frames. Câmera sempre deslizando (o motor faz creep, mas dê cameraFim diferente da camera), boneco respirando/piscando/reagindo (o kit faz idle), ação com antecipação -> impacto -> acomodação usando kit.antecipa(u)/kit.impacto(u)/kit.mola(u), movimento secundário quando a cena pede (poeira/folhas/fagulhas via kit.particulas, kit.chuva, água, fogueira, pano balançando). Reação visual cai na palavra que a provoca, nunca depois. Movimento linear constante é robô: proibido como animação principal.
LUZ/MATERIAL/ATMOSFERA: luz com direção e sombra suave coerente, contraluz/rim no boneco 2D integrado à luz da cena, céu de verdade, névoa com profundidade quando pede, material com textura pintada e desgaste, sem estouro de branco (banheiro/terminal estourado é defeito), sem cena escura ilegível, grade de cor consistente por clima.
DEFEITOS DE RENDER PROIBIDOS (todos já vistos): distorção progressiva de cabeça/membro ao longo dos frames, sombra pontilhada, cunha escura desenhada, z-fighting de planos sobrepostos na mesma altura, sombra dupla desenhada, casa placa preta, objeto cortado na borda, planta flutuando, legenda vazando da tela ou tampando rosto/objeto, mensagem vazando da tela do celular, texto de cenário cortado, cabeça fundida com objeto atrás, figurante cortado, despertador/objeto importante fora de quadro, placa escondida atrás de contêiner/objeto, vazio sob deck/calçadão, nuvem pesada tampando a cena.
LEGENDA: palavra por palavra já desenhada pelo motor embaixo; não coloque rosto nem objeto importante atrás dela (evite o terço inferior central para a ação principal).
ARMADILHAS DO QUADRO VERTICAL: objeto tampando o rosto, câmera dentro de parede/móvel/arbusto, herói escondido atrás de poste/pilar, primeiro plano a menos de 2 unidades tampando a ação, grade/corrimão atravessando o rosto, texto espelhado/cortado/ilegível, ação pequena demais no fundo. Estageie em profundidade: herói e boneco grandes no meio, fundo em camadas atrás."""

API_KIT = """API DO KIT (motor/kit.js) — você escreve UMA função JavaScript:

function cena(kit, beat, i) {
  // monta a cena do beat i e devolve:
  return { grupo, atualizar(t, u, beat) {}, camera: [x,y,z], alvo: [x,y,z],
           cameraFim: [x,y,z], alvoFim: [x,y,z],
           focoRosto: [x,y,z], focoObjeto: [x,y,z] }; // focos do ritmo de corte: cabeça do boneco e objeto herói
}

- t = tempo absoluto em segundos; u = progresso do beat (0 a 1). Tudo determinístico em função de t/u, sem Math.random sem semente, sem setTimeout, sem fetch, sem import.
- Palco: câmera padrão em [0,1.95,7.6] olhando [0,1.55,0]. Visível em z=0: x de -2.2 a 2.2, y de 0 a 3.9. Fundo em z=-6 a -16. Primeiro plano em z=1 a 2 (grande, pode cortar de propósito).
- kit.em(obj, x, y, z, escala, rotY) posiciona e devolve obj. kit.grupo(...filhos) agrupa.
- Ambientes prontos (chão + fundo em camadas): kit.ambienteRua(noite), kit.ambientePraia(), kit.ambienteCampo(), kit.ambienteEspaco(), kit.comodo({corParede, corChao, tipoChao:'madeira'|'azulejo', janela:true, ceuJanela:0x9fd4ef}), kit.chao(cor, 'terra'|'grama'|'areia'|'asfalto'|'madeira'|'gelo'|'rachado'|'azulejo'), kit.agua(cor) em z negativo.
- Móveis: kit.mesa(), kit.cadeira(), kit.xicara(cor), kit.bule(), kit.geladeira(), kit.fogao(), kit.sofa(cor), kit.cama(), kit.estante(), kit.tv(texto), kit.luminaria().
- Cenário: kit.casa(corParede, corTelhado, janelaAcesa), kit.predio(cor, altura, janelasAcesas), kit.arvore(escala), kit.pinheiro(escala), kit.poste(ligado), kit.montanha(cor, altura), kit.nuvem(escala), kit.cerca(largura), kit.ponte(largura), kit.barraca(cor), kit.fogueira().
- Veículos/objetos: kit.carro(cor) (frente para +x, comprimento 3.5), kit.onibus(cor), kit.bicicleta(cor), kit.navio(), kit.barco(), kit.aviao(), kit.foguete(), kit.satelite(), kit.lua(raio), kit.terra(raio), kit.vulcao(escala), kit.coneTransito(), kit.caixaPapelao(), kit.mala(cor), kit.guardaChuva(cor), kit.balaoAr(cor), kit.bauTesouro(), kit.coroa(), kit.telescopio(), kit.termometro(), kit.ancora(), kit.chave(), kit.moeda('R$').
- Texto na cena: kit.placa(texto, sub), kit.documento(titulo, [linhas], carimbo), kit.celular(textoTela, sub), kit.livro(titulo, cor), kit.relogio().
- Efeitos: kit.particulas(cor, n, largura, alturaBase, altura, tamanho), kit.chuva(n). Peças com animação própria (foguete, relógio, moeda, vulcão, fogueira, termômetro, partículas, água) já se animam sozinhas.

- ASSETS 3D PRONTOS (biblioteca motor/assets, modelo real com licença registrada; PREFIRA asset ao kit desenhado quando existir o objeto): kit.asset(nome, altura?) clona normalizado com origem no chão e centro em x/z; altura padrão já é a escala certa, só passe altura para herói gigante ou fundo. Nomes válidos, só estes: casa, predio, predio-b, arranha-ceu, carro, taxi, onibus, caminhao, pickup, aviao, helicoptero, drone, barco, navio, conteiner, guindaste, arvore, palmeira, pinheiro, montanhas, milho, cerca, cerca-metal, barreira, cone, poste, farol, telescopio, caixa-correio, prateleira, mesa-real, cadeira-real, cama-real, criado-mudo, banco-real, estante-real, despertador, barril. Ex.: kit.em(kit.asset("carro"), 1.0, 0, -1.9), kit.em(kit.asset("navio", 3.2), 1.0, 0.1, -2.4), kit.em(kit.asset("mesa-real"), 0.8, 0, -0.8). Asset é objeto de verdade: carro é carro, casa é casa, mesa é mesa. Não monte com primitivas o que existe em asset. Não invente nome de asset fora da lista.
- REPROVAÇÃO É ORDEM DE CORREÇÃO: beat reprovado ou quebrado é refeito pelo sistema até entregar; beat aprovado fica travado e não muda. Escreva código simples e garantido por beat, só com funções listadas, para nunca quebrar: cena certa e simples vale mais que cena complexa quebrada.
- Boneco 2D: kit.boneco({figurino:'cidadao'|'cidada'|'cientista'|'turista'|'soldado'|'fazendeiro'|'crianca'|'pistoleiro'|'capitao'|'operador', expressao: nome OU lista de nomes (troca a cada plano de ~0,85s, rosto é a piada; ex.: ['curioso','surpreso','feliz']), pose:'em-pe'|'apontando'|'apontando-esq'|'segurando'|'segurando-alto'|'assustado'|'comemorando'|'andando'|'correndo'|'empurrando'|'filmando'|'sentado'|'flutuando'|'caindo'|'nadando'|'mao-na-cabeca'|'rezando', escala, sombra:true, olhar:0.45}) — origem nos pés, altura ~2.48*escala. Posicione com kit.em(boneco, x, y, z). Para segurar objeto, coloque o objeto na altura da mão (y≈1.35*escala, ao lado do boneco).
- Bicho 2D: kit.bicho('gato'|'cachorro'|'passaro'|'gaivota'|'peixe'|'dinossauro', {escala, sombra}) — origem nos pés, largura ~1.7*escala.
- Primitivas só como material de construção de peça acabada, nunca como objeto final: kit.box(w,h,d,kit.M(cor),x,y,z), kit.cyl(rt,rb,h,mat,x,y,z), kit.sph(r,mat,x,y,z), kit.cone(r,h,mat,x,y,z), kit.torus(r,t,mat,x,y,z), kit.M(cor, rugosidade, {metalness, emissive, emissiveIntensity, transparent, opacity}).
- Animação da cena: no atualizar(t,u,beat), mova/rotacione/escale as peças que você guardou em variáveis. Ex.: flutuar = y sobe com u e gira devagar; cair = y despenca no fim do beat; objeto entra de um lado, faz algo e sai.
- Easing vivo do kit: kit.suave(u) smootherstep, kit.antecipa(u) recua antes de avançar, kit.impacto(u) chega rápido e acomoda com overshoot, kit.mola(u) quica até parar. Use para entrada de objeto, queda, carimbo, porta, salto. Movimento linear e constante parece robô: proibido como animação principal.
- Movimento secundário: kit.particulas(cor,n,largura,alturaBase,altura,tamanho) para poeira/folhas/fagulhas/neve, kit.chuva(n), kit.agua() e kit.fogueira() já animam sozinhos. Pelo menos um elemento secundário mexendo por cena quando o lugar pede (rua: folhas/poeira; praia: água/gaivotas; interior: vapor/poeira na luz).
- Câmera por beat: varie enquadramento (macro no objeto, plano aberto baixo, close no rosto, órbita, revelação subindo). cameraFim/alvoFim dão o movimento durante o beat. Não deixe a ação fora do quadro nem pequena demais: objeto herói e boneco grandes e legíveis.
- Reaproveite o mesmo ambiente entre beats do mesmo lugar (mesma função de ambiente), mudando ação/objetos/câmera. Troque de ambiente quando a história muda de lugar.

ENQUADRAMENTO (limites duros, conferidos nos stills):
- Câmera padrão [0,1.95,7.6] alvo [0,1.55,0] funciona para quase tudo. Só aproxime (z>=6.2) em macro de objeto pequeno; só afaste (z<=9.5) em plano aberto. Nunca câmera dentro do cenário nem colada no objeto.
- Boneco: escala 0.8 a 1.0, posição x entre -1.3 e 1.3, z entre -0.5 e 1.2, cabeça abaixo de y=3.3, corpo inteiro visível (pés acima da legenda). Nunca rotacione o grupo do boneco/bicho em Y além de 0.3 rad, senão ele vira uma linha de perfil.
- Objeto herói: largura final entre 1.2 e 2.6 unidades, centro x entre -1.4 e 1.4, topo abaixo de y=3.5. Veículo (carro/ônibus/navio) escala 0.55 a 0.8 e z entre -2.5 e -0.5, senão tampa a tela e esmaga o boneco.
- Nada de peça gigante em primeiro plano tampando o boneco. Se o objeto é grande por natureza (onda, prédio, vulcão), ele fica no fundo (z<=-4) e o boneco na frente reagindo.
- Interior (kit.comodo): boneco e móveis entre z=-2 e z=1.2, mesa escala 0.8 a 1.0. A parede do fundo fica em z=-3.4; não coloque câmera perto dela.
- Confira mentalmente cada beat: boneco inteiro visível? objeto herói inteiro visível e reconhecível? os dois se relacionando? Se não, ajuste posição/escala/câmera antes de entregar o código.

ESQUELETO DE REFERÊNCIA (adapte, não copie cego):
function cena(kit, beat, i) {
  const g = kit.grupo(kit.comodo({}));
  const mesa = kit.em(kit.mesa(), 0.75, 0, -0.5, 0.9); g.add(mesa);
  const xicara = kit.em(kit.xicara(), 0.35, 1.0, 0.1, 1.3); g.add(xicara);
  const boneco = kit.em(kit.boneco({expressao: beat.expressao, pose: "segurando"}), -0.95, 0, 0.5, 0.92);
  g.add(boneco);
  return { grupo: g,
    atualizar(t, u) { xicara.position.y = 1.0 + u * 0.9; xicara.rotation.z = Math.sin(t*1.6)*0.25*u; },
    camera: [0, 1.95, 7.6], alvo: [0, 1.55, 0], cameraFim: [0.4, 2.1, 6.9] };
}"""


class ErroDiretor(Exception):
    pass


class DiretorIA:
    """Cliente do LLM diretor com teto e contabilidade de custo por vídeo."""

    def __init__(self):
        self.ativado = os.environ.get("DIRETOR_ATIVADO", "1") == "1"
        self.modelo = os.environ.get("DIRETOR_MODELO", MODELO_PADRAO)
        self.chave = (os.environ.get("GEMINI_API_KEY")
                      or os.environ.get("DIRETOR_API_KEY") or "")
        self.teto_usd = float(os.environ.get(
            "DIRETOR_TETO_USD", TETO_IA_PADRAO_USD))
        self.custo_usd = 0.0
        self.chamadas = 0
        self.tokens_entrada = 0
        self.tokens_saida = 0

    def conferir(self):
        if not self.ativado:
            raise ErroDiretor("IA diretora desligada (DIRETOR_ATIVADO=0)")
        if not self.chave:
            raise ErroDiretor(
                "chave da IA diretora não configurada (GEMINI_API_KEY); "
                "nada foi gerado sem direção")

    def _chamar(self, prompt: str, imagens: list[str] | None = None,
                max_tokens: int = 8192, json_saida: bool = False) -> str:
        self.conferir()
        if self.custo_usd >= self.teto_usd:
            raise ErroDiretor(
                f"teto de custo de IA atingido (US$ {self.custo_usd:.3f} de "
                f"US$ {self.teto_usd:.2f}); direção interrompida")
        partes = [{"text": prompt}]
        for caminho in imagens or []:
            with open(caminho, "rb") as f:
                partes.append({"inline_data": {
                    "mime_type": "image/jpeg",
                    "data": base64.b64encode(f.read()).decode()}})
        corpo = json.dumps({
            "contents": [{"role": "user", "parts": partes}],
            "generationConfig": {"temperature": 0.7,
                                 "maxOutputTokens": max_tokens,
                                 **({"responseMimeType": "application/json"}
                                    if json_saida else {})},
        }).encode()
        url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
               f"{self.modelo}:generateContent")
        req = urllib.request.Request(
            url, data=corpo, method="POST",
            headers={"Content-Type": "application/json",
                     "x-goog-api-key": self.chave})
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                dados = json.loads(resp.read().decode())
        except urllib.error.HTTPError as exc:
            detalhe = exc.read().decode(errors="ignore")[:400]
            raise ErroDiretor(f"API da IA diretora falhou (HTTP {exc.code}): {detalhe}")
        except OSError as exc:
            raise ErroDiretor(f"API da IA diretora inacessível: {exc}")
        uso = dados.get("usageMetadata") or {}
        entrada = int(uso.get("promptTokenCount") or 0)
        saida = int(uso.get("candidatesTokenCount") or 0) + int(uso.get("thoughtsTokenCount") or 0)
        self.tokens_entrada += entrada
        self.tokens_saida += saida
        self.custo_usd = round(
            self.tokens_entrada / 1e6 * PRECO_ENTRADA_USD_M
            + self.tokens_saida / 1e6 * PRECO_SAIDA_USD_M, 4)
        self.chamadas += 1
        try:
            textos = [p.get("text", "") for p in
                      dados["candidates"][0]["content"]["parts"]]
        except (KeyError, IndexError, TypeError):
            raise ErroDiretor("resposta da IA diretora sem texto utilizável: "
                              + json.dumps(dados)[:400])
        texto = "".join(textos).strip()
        if not texto:
            raise ErroDiretor("IA diretora devolveu resposta vazia")
        return texto

    def _chamar_json(self, prompt, imagens=None, max_tokens=8192) -> dict:
        ultimo_erro = None
        for tentativa in range(3):
            texto = self._chamar(
                prompt if tentativa == 0 else
                prompt + "\n\nATENÇÃO: a resposta anterior veio com JSON "
                "inválido. Responda de novo, só JSON válido, sem vírgula "
                "sobrando e sem aspas não escapadas dentro dos textos.",
                imagens=imagens, max_tokens=max_tokens, json_saida=True)
            try:
                return _extrair_json(texto)
            except ErroDiretor as exc:
                ultimo_erro = exc
        raise ultimo_erro

    # -- etapa 1: roteiro + direção por beat -------------------------------
    def dirigir(self, video: dict) -> dict:
        duracao = float(video.get("duracao_s") or 60)
        ideia = (video.get("ideia") or "").strip()
        roteiro = (video.get("roteiro") or "").strip()
        palavras_alvo = int(duracao * 3.25)
        n_beats = max(8, min(24, round(duracao / 3.2)))
        prompt = f"""Você é o diretor de um canal de Shorts verticais de curiosidade no estilo: boneco 2D de cabeça grande atuando dentro de cenário 3D detalhado, câmera em movimento, história estranha com gancho forte e virada no final, narração em português brasileiro.

PEDIDO DO USUÁRIO
- Ideia: {ideia}
{roteiro or "(sem roteiro, você escreve)"}
- Marcações entre [colchetes] no roteiro são instrução visual do usuário para aquele trecho: obedeça na direção da cena e NÃO fale o texto entre colchetes.
- Duração alvo: {duracao:.0f} segundos (cerca de {palavras_alvo} palavras faladas)
- Título pedido: {video.get('titulo') or "(você cria)"}
- Personagens: {video.get('personagens') or "(você decide)"}
- Cenário/época: {video.get('cenario') or "(você decide)"}
- Tom: {video.get('tom') or "curioso e exagerado"}
- Estilo visual escolhido: {obter_estilo(video.get('estilo'))['nome']} ({normalizar_estilo(video.get('estilo'))})
- Não pode faltar: {video.get('nao_pode_faltar') or "-"}
- Evitar: {video.get('evitar') or "-"}

TAREFA
1. Roteiro final em pt-BR com cerca de {palavras_alvo} palavras (aceitável: {int(palavras_alvo*0.92)} a {int(palavras_alvo*1.05)}; passar do alvo estoura a duração pedida, então erre para menos). Fórmula: gancho na primeira frase, fato absurdo dito como verdade, sem preparação; cenário em 1-2 frases (quando, onde, quem, um detalhe concreto); escalada em 2-4 beats cada vez maiores, com alguém duvidando ou zombando e uma piada de exagero; pivô perto de 75% ("mas quando...", "o detalhe é que...") revelando o mecanismo, de preferência com analogia do dia a dia; virada e frase final curta e irônica, as últimas palavras do vídeo. Se o usuário mandou roteiro, preserve as ideias e a ordem dele, expandindo com cenas concretas se estiver curto para a duração, ou enxugando se estiver longo. Frases curtas e faláveis (8-15 palavras), números por extenso, nunca descreva o que o espectador já está vendo. Nada de marcação entre colchetes no texto falado.
2. Quebre em {n_beats} beats (um por frase ou trecho curto). Para cada beat, dirija a cena com imaginação: onde acontece, qual objeto de verdade aparece grande, o que o boneco faz com ele, expressão, câmera e transição. A cena precisa ilustrar a frase falada naquele beat.
3. Escolha o céu predominante: "dia", "noite", "por-do-sol", "espaco", "interior" ou "tempestade".
4. Escolha UM figurino para o protagonista e use o mesmo em todos os beats: "cidadao", "cidada", "cientista", "turista", "soldado", "fazendeiro", "crianca", "pistoleiro", "capitao" ou "operador". Trocar de figurino entre cenas é defeito grave.

{regra_estilo(video.get('estilo'))}

{REGRAS_VISUAIS}

Expressões permitidas: {", ".join(EXPRESSOES)}.
Câmeras permitidas: {", ".join(CAMERAS)}.
Transições permitidas: {", ".join(TRANSICOES)}.
Não repita expressão nem transição em beats vizinhos; expressão no máximo 2x no vídeo.

Responda SOMENTE com JSON válido neste formato, sem texto fora dele:
{{"titulo": "...", "ceu": "dia", "figurino_protagonista": "cidadao", "roteiro_final": "texto corrido completo",
  "beats": [{{"frase": "frase exata falada neste beat",
              "cenario": "onde acontece, detalhado",
              "objeto_heroi": "objeto de verdade grande na cena",
              "acao": "o que acontece, com interação mão-objeto e trajetória",
              "expressao": "curioso", "camera": "macro-objeto",
              "transicao": "zoom-no-olho",
              "placa_ou_documento": "texto da placa se houver, senão vazio"}}]}}"""
        dados = self._chamar_json(prompt, max_tokens=16384)
        beats_brutos = dados.get("beats") or []
        if len(beats_brutos) < 4:
            raise ErroDiretor("direção devolveu beats insuficientes")
        beats = []
        for i, b in enumerate(beats_brutos):
            frase = str(b.get("frase") or "").strip()
            if not frase:
                continue
            beats.append({
                "indice": len(beats), "inicio_s": 0, "fim_s": 0, "frase": frase,
                "cenario": str(b.get("cenario") or ""),
                "objeto_heroi": str(b.get("objeto_heroi") or ""),
                "acao": str(b.get("acao") or ""),
                "expressao": _da_lista(b.get("expressao"), EXPRESSOES, i),
                "camera": _da_lista(b.get("camera"), CAMERAS, i),
                "transicao": _da_lista(b.get("transicao"), TRANSICOES, i),
                "placa_ou_documento": str(b.get("placa_ou_documento") or ""),
                "seres_vivos": [{"nome": "protagonista", "tipo": "2d-cartoon"}],
                "objetos": [{"nome": str(b.get("objeto_heroi") or "objeto-heroi"),
                             "tipo": "3d-pronto",
                             "licenca": "peça própria do kit de cena (motor/kit.js)"}],
                "profundidade": "fundo em camadas, objeto herói na frente, boneco no meio, sombra de contato",
            })
        # tempos provisórios proporcionais; a narração define os reais
        total_chars = sum(len(b["frase"]) for b in beats) or 1
        t = 0.0
        for b in beats:
            passo = duracao * len(b["frase"]) / total_chars
            b["inicio_s"] = round(t, 2)
            b["fim_s"] = round(t + passo, 2)
            t += passo
        return {
            "versao_contrato": 2,
            "titulo": str(dados.get("titulo") or video.get("titulo") or ideia[:60]),
            "ideia": ideia,
            "duracao_s": duracao,
            "duracao_alvo_s": duracao,
            "formato": "vertical 9:16",
            "idioma": "pt-BR",
            "figurino_protagonista": dados.get("figurino_protagonista")
                if dados.get("figurino_protagonista") in
                ("cidadao", "cidada", "cientista", "turista", "soldado",
                 "fazendeiro", "crianca", "pistoleiro", "capitao", "operador")
                else "cidadao",
            "ceu": dados.get("ceu") if dados.get("ceu") in
                   ("dia", "noite", "por-do-sol", "espaco", "interior", "tempestade") else "dia",
            "roteiro_final": str(dados.get("roteiro_final") or
                                 " ".join(b["frase"] for b in beats)),
            "estilo": normalizar_estilo(video.get("estilo")),
            "estilo_nome": obter_estilo(video.get("estilo"))["nome"],
            "nao_pode_faltar": video.get("nao_pode_faltar") or "",
            "evitar": video.get("evitar") or "",
            "direcao": "ia-diretora",
            "modelo_diretor": self.modelo,
            "beats": beats,
        }

    # -- etapa 2: código da cena -------------------------------------------
    def gerar_codigo(self, plano: dict, correcoes: str = "",
                     codigo_anterior: str = "") -> str:
        beats_txt = "\n".join(
            f"Beat {b['indice']} ({b['inicio_s']:.1f}s-{b['fim_s']:.1f}s): "
            f"frase \"{b['frase']}\" | cenário: {b['cenario']} | objeto herói: "
            f"{b['objeto_heroi']} | ação: {b['acao']} | expressão: {b['expressao']} | "
            f"câmera: {b['camera']} | transição: {b['transicao']}"
            + (f" | placa: {b['placa_ou_documento']}" if b.get("placa_ou_documento") else "")
            for b in plano["beats"])
        extra = ""
        if codigo_anterior and correcoes:
            extra = f"""
CORREÇÃO PEDIDA APÓS CONFERIR OS STILLS:
{correcoes}

Código anterior. CORREÇÃO CIRÚRGICA: copie o código anterior e altere SOMENTE os beats apontados. Os beats não apontados devem voltar idênticos, caractere a caractere. Reescrever tudo de novo regride o que já estava bom e é proibido:
```js
{codigo_anterior}
```
"""
        prompt = f"""Você é o diretor técnico que escreve o código das cenas de um Short vertical (720x1280). Título: "{plano['titulo']}". Céu predominante: {plano.get('ceu', 'dia')}.

DIREÇÃO POR BEAT:
{beats_txt}
NÃO PODE FALTAR: {plano.get('nao_pode_faltar') or '-'} | EVITAR: {plano.get('evitar') or '-'}

{regra_estilo(plano.get('estilo'))}

{REGRAS_VISUAIS}

{API_KIT}
{extra}
FIGURINO DO PROTAGONISTA: "{plano.get('figurino_protagonista', 'cidadao')}" em TODAS as cenas, sem exceção. Figurante pode ter outro, mas nunca copie o principal nem troque o do protagonista entre beats.
Escreva a função cena(kit, beat, i) completa, tratando todos os {len(plano['beats'])} beats (use if/else por i ou tabela de funções por beat). Cada beat: ambiente coerente com o lugar da história, objeto herói de verdade grande, boneco interagindo, animação ligada à frase no atualizar(t,u), câmera variada com movimento. Capriche na encenação: é isso que separa vídeo bom de template.

Responda SOMENTE com o código JavaScript da função cena, dentro de um bloco ```js ... ```, sem explicação fora dele."""
        for tentativa in range(3):
            texto = self._chamar(prompt, max_tokens=16384)
            try:
                codigo = _extrair_codigo(texto)
                _validar_codigo(codigo)
                return codigo
            except ErroDiretor as exc:
                if tentativa == 2:
                    raise
                prompt += (f"\n\nA tentativa anterior foi REJEITADA na validação: "
                           f"{exc}. Corrija exatamente isso e devolva o código "
                           f"completo de novo, só com funções do kit listadas.")

    # -- etapa 3: conferência visual dos stills -----------------------------
    def conferir_stills(self, plano: dict, caminhos: list[str]) -> dict:
        beats_txt = "\n".join(
            f"Imagem {i + 1} = beat {b['indice']}: frase \"{b['frase']}\" | "
            f"cenário dirigido: {b['cenario']} | objeto herói: {b['objeto_heroi']} | "
            f"ação dirigida: {b['acao']}"
            for i, b in enumerate(plano["beats"]))
        prompt = f"""Você é o conferente de qualidade de um Short vertical. As imagens anexadas são stills do meio de cada beat, na ordem; a última imagem, se houver, é a folha de sequência (início e fim de cada beat em resolução cheia) para conferir movimento, distorção progressiva de cabeça/membro, transição e expressão variada no conjunto. Confira cada uma contra a frase e a direção:

{beats_txt}
NÃO PODE FALTAR: {plano.get('nao_pode_faltar') or '-'} (ausência é grave) | EVITAR: {plano.get('evitar') or '-'} (presença é grave)

{regra_estilo(plano.get('estilo'), 'qa')}

{REGRAS_VISUAIS}

Classifique cada problema:
- "grave" SOMENTE quando quem assiste não entende a frase pela imagem: objeto principal da frase ausente ou irreconhecível, objeto aleatório sem relação com a frase, boneco ausente, quadro vazio/escuro/quebrado, cena em lugar totalmente errado. É o defeito do sistema antigo: relógio/livro/chave aleatórios em cena genérica. Também é grave: objeto tampando o rosto do boneco, câmera dentro de parede/móvel, herói escondido atrás de poste/pilar, primeiro plano tampando a ação, texto espelhado/cortado/ilegível quando a placa é a piada, figurino do protagonista diferente do das outras cenas, boneco sem chão/pé flutuando sem motivo, corpo atravessando parede/janela/outro corpo, objeto de fora dentro do cômodo, animal em 3D low-poly, primitiva visível sugerindo o objeto, cabeça/membro deformado ou braço virado, casa placa preta, sombra pontilhada/cunha/z-fighting visível, legenda tampando rosto/objeto. Confira também o conjunto: expressão repetida como carimbo entre beats e cenário reciclado trocando só o adereço são graves no conjunto. Se a imagem mostra incoerência, reprove: falso positivo é proibido, nunca aprove cena incoerente por educação.
- "leve" é só acabamento que não quebra a leitura: fundo simples, escala um pouco fora, texto pequeno mas legível, enquadramento apertado sem cortar nada importante. Leve não reprova. Todo o resto nomeado nas regras (pé sem chão, sem contato mão-objeto, primitiva visível, clipando, expressão carimbo, figurino trocado) é grave e entra na correção.
- Seja honesto e econômico: vídeo coerente com defeitos leves está aprovado. Não invente um problema grave por beat para parecer rigoroso; grave é exceção, não cota.

Responda SOMENTE com JSON válido:
{{"aprovado": true/false,
  "problemas": [{{"beat": 0, "gravidade": "grave",
                  "problema": "o que está errado, concreto",
                  "correcao": "como corrigir no código da cena"}}]}}
aprovado=true quando não houver nenhum problema grave, mesmo que restem leves. Não aprove cena incoerente por educação, mas também não reprove vídeo coerente por detalhe leve."""
        dados = self._chamar_json(prompt, imagens=caminhos, max_tokens=8192)
        problemas = dados.get("problemas") or []
        graves = [p for p in problemas
                  if str(p.get("gravidade") or "grave").lower() == "grave"]
        return {"aprovado": not graves, "problemas": problemas,
                "graves": graves}

    def resumo_custo(self) -> dict:
        return {"modelo": self.modelo, "chamadas": self.chamadas,
                "tokens_entrada": self.tokens_entrada,
                "tokens_saida": self.tokens_saida,
                "custo_usd": round(self.custo_usd, 4),
                "teto_usd": self.teto_usd}


def _da_lista(valor, lista, i):
    return valor if valor in lista else lista[i % len(lista)]


def _extrair_json(texto: str) -> dict:
    texto = texto.strip()
    texto = re.sub(r"^```(?:json)?\s*|\s*```$", "", texto)
    inicio, fim = texto.find("{"), texto.rfind("}")
    if inicio < 0 or fim <= inicio:
        raise ErroDiretor("IA diretora não devolveu JSON: " + texto[:300])
    bruto = texto[inicio:fim + 1]
    try:
        return json.loads(bruto, strict=False)
    except json.JSONDecodeError:
        reparado = re.sub(r",\s*([}\]])", r"\1", bruto)
        reparado = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", reparado)
        try:
            return json.loads(reparado, strict=False)
        except json.JSONDecodeError as exc:
            raise ErroDiretor(f"JSON da IA diretora inválido: {exc}")


def _extrair_codigo(texto: str) -> str:
    m = re.search(r"```(?:js|javascript)?\s*(.*?)```", texto, re.S)
    codigo = (m.group(1) if m else texto).strip()
    if "function cena" not in codigo:
        raise ErroDiretor("IA diretora não devolveu a função cena")
    return codigo


def _validar_codigo(codigo: str):
    """Trava básica: código da IA roda só no Chromium isolado do Modal,
    mas nada de rede, import ou acesso fora do kit."""
    proibidos = ["fetch(", "XMLHttpRequest", "import(", "import ",
                 "require(", "eval(", "Function(", "document.cookie",
                 "localStorage", "sessionStorage", "WebSocket", "navigator.",
                 "setTimeout", "setInterval", "Date.now", "performance.now"]
    achados = [p for p in proibidos if p in codigo]
    if achados:
        raise ErroDiretor("código da cena usa recurso proibido: "
                          + ", ".join(achados))
    try:
        _cat = json.load(open(os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "motor", "assets", "catalogo.json"), encoding="utf-8"))
        _validos = {a["nome"] for a in _cat.get("assets", [])}
    except (OSError, ValueError):
        _validos = set()
    _usados = set(re.findall(r"kit\.asset\(\s*[\"']([a-z0-9-]+)[\"']", codigo))
    _invalidos = _usados - _validos
    if _invalidos:
        raise ErroDiretor("asset fora do catálogo: " + ", ".join(sorted(_invalidos))
                          + ". Use só nomes da lista de assets.")
    figurinos = set(re.findall(r"figurino\s*:\s*[\"']([a-z0-9-]+)[\"']", codigo))
    if len(figurinos) > 2:
        raise ErroDiretor("código troca o figurino entre cenas: "
                          + ", ".join(sorted(figurinos)))
    if "Math.random" in codigo:
        raise ErroDiretor("código usa Math.random sem semente (não determinístico)")
    if len(codigo) > 120_000:
        raise ErroDiretor("código da cena grande demais")
