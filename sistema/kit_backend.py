"""Kit do back end servido pelo próprio mordomo, com token.

Atualização sem zip na mão e sem git público: o worker do back end baixa
o pacote daqui usando o token que já tem, confere o sha256 do pacote e de
cada arquivo, troca só os arquivos da lista fechada abaixo e prova com
--help. Identidade, token, skill licenciada e pedidos nunca entram no
pacote nem são tocados na atualização.

Subir a versão: editar os arquivos, aumentar KIT_VERSAO aqui e no
worker.py (VERSAO_KIT) e publicar na VPS. O painel admin mostra a versão
publicada e a última reportada pelo back end, com aviso de atraso.
"""
import hashlib
import io
import os
import re
import zipfile

KIT_VERSAO = "2026-12-21.1"

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Lista fechada: caminho no pacote -> caminho no repositório/servidor.
# Nada fora daqui entra no pacote. Sem segredo, sem skill licenciada.
ARQUIVOS_KIT = {
    "agente-worker/worker.py": "agente-worker/worker.py",
    "agente-worker/README-AGENTE.md": "agente-worker/README-AGENTE.md",
    "README.md": "kit/README.md",
    "TREINAMENTO.md": "kit/TREINAMENTO.md",
    "FILA-AGENTE.md": "kit/FILA-AGENTE.md",
    "CHECKLIST-INSTALACAO-E-TESTE.md": "kit/CHECKLIST-INSTALACAO-E-TESTE.md",
    "TROCA-E-ROLLBACK.md": "kit/TROCA-E-ROLLBACK.md",
    "agente-rick/AGENTE.md": "kit/agente-rick/AGENTE.md",
    "conector-cliente/mcp_mordomo.py": "conector-cliente/mcp_mordomo.py",
    "CONECTOR-MCP.md": "kit/CONECTOR-MCP.md",
}

# Trava de segurança: se algum arquivo da lista ganhar um segredo de
# verdade, o pacote não é servido. Nome de variável citado em documento
# não dispara; valor comprido depois de = ou : dispara.
_PADRAO_SEGREDO = re.compile(
    r"(AGENTE_WORKER_TOKEN|worker-token|chave|senha|token|api[_-]?key)"
    r"[^a-zA-Z0-9]{0,3}[=:]\s*[A-Za-z0-9_./+\-]{16,}", re.IGNORECASE)


def _conteudos() -> dict:
    saida = {}
    for destino, origem in ARQUIVOS_KIT.items():
        caminho = os.path.join(RAIZ, origem)
        with open(caminho, "rb") as f:
            dados = f.read()
        if _PADRAO_SEGREDO.search(dados.decode("utf-8", "replace")):
            raise ValueError(
                f"arquivo do kit com possível segredo: {destino}")
        saida[destino] = dados
    return saida


def pacote_zip() -> bytes:
    """Zip determinístico do kit, só com a lista fechada."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for nome in sorted(_conteudos()):
            info = zipfile.ZipInfo(nome, date_time=(2026, 12, 18, 0, 0, 0))
            info.external_attr = 0o644 << 16
            z.writestr(info, _conteudos()[nome])
    return buffer.getvalue()


def manifesto() -> dict:
    conteudos = _conteudos()
    pacote = pacote_zip()
    return {
        "versao": KIT_VERSAO,
        "pacote_sha256": hashlib.sha256(pacote).hexdigest(),
        "pacote_tamanho": len(pacote),
        "arquivos": [
            {"caminho": nome,
             "sha256": hashlib.sha256(dados).hexdigest(),
             "tamanho": len(dados)}
            for nome, dados in sorted(conteudos.items())
        ],
    }
