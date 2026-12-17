# Mordomo premium (preparação local)

React + Node + PostgreSQL. Ver ARQUITETURA-PREMIUM.md.

## Rodar local
```bash
cd web && npm install && npm run dev        # http://127.0.0.1:5173
cd api && node src/server.mjs               # http://127.0.0.1:3333 (mock sem DATABASE_URL)
docker compose up -d db                     # Postgres local opcional
```
Login da demonstração: admin / qualquer senha (mock). Produção usa hash scrypt no banco.
