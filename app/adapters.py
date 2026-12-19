"""Adaptadores de IA. Escolha depois: AI_PROVIDER=mock|gemini|openai.
Mock roda local sem custo. Gemini/OpenAI só chamam API se chave existir."""
import os, json, urllib.request

class MockDirector:
    name="mock"; cost_usd=0.0
    def plan(self, prompt):
        tema=prompt.strip() or "caixa de loteria"
        frases=[f"Ele trabalhava com {tema} todo dia.",
                "E todo dia via o mesmo bilhete perder.",
                "Até que um dia, o scanner apitou diferente.",
                "PRÊMIO. Na tela, bem na frente dele.",
                "Ele podia trocar o bilhete. Ninguém ia saber.",
                "Mas foi exatamente aí que tudo deu errado."]
        cenas=[]
        for i,f in enumerate(frases):
            cenas.append({"id":i+1,"fala":f,"duracao":2.5,"cenario":f"bg{(i%5)+1}_hd.jpg",
              "objeto_heroi":["balcão","bilhete","scanner","tela PRÊMIO","bilhete no bolso","porta"][i],
              "personagem":{"entra":"esquerda" if i%2==0 else "direita","acao":["aponta","olha","segura bilhete","comemora","hesita","corre"][i],
                            "expressao":["neutro","triste","surpreso","feliz","culpado","medo"][i],"sai":"corte"},
              "camera":["pan direita","zoom in","zoom scanner","punch zoom","pan esquerda","zoom out"][i],
              "legenda_ancora":"centro-baixo","sfx":["pop","papel","beep","fanfarra","silencio","alarme"][i]})
        return {"tema":tema,"duracao_total":15.0,"cenas":cenas,"custo_usd":0.0,"provedor":"mock"}

class HttpDirector:
    def __init__(self, provider): self.name=provider
    def plan(self, prompt):
        key=os.environ.get("GEMINI_API_KEY" if self.name=="gemini" else "OPENAI_API_KEY")
        if not key: raise RuntimeError(f"Defina a chave de {self.name} no .env da VPS para usar este provedor.")
        raise RuntimeError("Adaptador pronto para ligar: implementar chamada JSON estruturada aqui, sem mudar o resto do sistema.")

def get_director():
    p=os.environ.get("AI_PROVIDER","mock").lower()
    return MockDirector() if p=="mock" else HttpDirector(p)

def validate(plan):
    erros=[]
    if not plan.get("cenas"): erros.append("sem cenas")
    for c in plan.get("cenas",[]):
        for k in ["fala","cenario","objeto_heroi","personagem","camera","legenda_ancora","sfx"]:
            if k not in c: erros.append(f"cena {c.get('id')} sem {k}")
        p=c.get("personagem",{})
        for k in ["entra","acao","expressao","sai"]:
            if k not in p: erros.append(f"cena {c.get('id')} personagem sem {k}")
    return erros
