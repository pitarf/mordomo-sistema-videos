#!/usr/bin/env python3
"""Sobe o painel. Uso: python3 app.py  (variáveis no README)."""
import os

from sistema.web import Painel


def main():
    pasta_dados = os.environ.get(
        "PASTA_DADOS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "dados"))
    painel = Painel(pasta_dados)
    if os.environ.get("SEED_DEMO", "1") == "1":
        painel.seed_demo()
    host = os.environ.get("HOST", "127.0.0.1")
    porta = int(os.environ.get("PORTA", "8765"))
    servidor = painel.servir(host, porta)
    print(f"Painel em http://{host}:{porta}  usuário: {painel.auth.usuario}")
    if painel.auth.senha_temporaria:
        print(f"Senha temporária desta subida: {painel.auth.senha_temporaria}")
        print("Defina PAINEL_SENHA_HASH para uma senha fixa (ver README).")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        painel.fila.parar()


if __name__ == "__main__":
    main()
