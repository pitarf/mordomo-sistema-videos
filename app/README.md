# Novo sistema de vídeos por prompt

Roda local e na VPS Ubuntu, acesso pelo navegador.

```bash
cd app && python3 server.py   # http://localhost:8000
```

Na VPS: mesmo comando atrás de Caddy/HTTPS, com login. Requisitos: Python 3, Pillow, ffmpeg.

## IA atrás de adaptador
- `AI_PROVIDER=mock` (padrão): diretor local, custo US$ 0, prova de fluxo.
- `AI_PROVIDER=gemini` ou `openai`: adaptador em `adapters.py`, ligar a chamada JSON estruturada quando Rafael escolher. Nada mais muda.
- Sem ElevenLabs por enquanto.

## Fluxo
Prompt no painel -> plano de cenas JSON validado (fala, cenário, objeto herói, personagem entra/ação/expressão/sai, câmera, legenda, SFX) -> render determinístico (cenário + rig consistente + legenda + câmera) -> folha QA com 3 frames por cena -> custo visível na resposta.

## Limites honestos da prova
Cenários são imagens reaproveitadas de teste, não geradas por IA ainda, então não ilustram a história da loteria. Personagem é rig por código. Sem narração nesta prova. O salto de qualidade vem quando ligar a IA de imagem por plano, conforme PLANO-NOVO-SISTEMA.md.
