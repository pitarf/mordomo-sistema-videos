"""Login do admin do ambiente e dos usuários criados na tela. Senha vem de variável de ambiente, guardada como hash.

PAINEL_USUARIO        usuário (padrão: rafael)
PAINEL_SENHA_HASH     hash pbkdf2 gerado por `python3 -m sistema.auth`
PAINEL_SENHA          alternativa simples: senha em texto no ambiente,
                      hasheada na subida e nunca gravada em disco
PAINEL_SEGREDO        segredo para assinar o cookie de sessão
"""
import hashlib
import hmac
import os
import secrets


def gerar_hash(senha: str) -> str:
    sal = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", senha.encode(), sal, 200_000)
    return f"pbkdf2$200000${sal.hex()}${dk.hex()}"


_SENHAS_FRACAS = {
    "123456", "12345678", "123456789", "1234567890", "123123123",
    "111111111111", "000000000000", "senha123456", "password123",
    "admin123456", "mordomo1234", "rafael12345", "qwerty12345",
}


def validar_senha_forte(senha: str, login: str = "") -> None:
    """Recusa senha fraca na recuperação: nada de sequência ou repetição."""
    senha = senha or ""
    if len(senha) < 12:
        raise ValueError("Senha nova com pelo menos 12 caracteres.")
    if len(senha) > 200:
        raise ValueError("Senha nova longa demais (máximo 200).")
    if not any(c.isalpha() for c in senha) or \
            not any(c.isdigit() for c in senha):
        raise ValueError("Senha nova precisa de letras e números.")
    if len(set(senha)) < 6:
        raise ValueError("Senha nova repetida demais; varie os caracteres.")
    baixa = senha.lower()
    if baixa in _SENHAS_FRACAS or baixa.isdigit():
        raise ValueError("Essa senha é fraca demais; escolha outra.")
    login = (login or "").strip().lower()
    if login and login in baixa:
        raise ValueError("Senha nova não pode conter o usuário.")


def conferir_hash(senha: str, guardado: str) -> bool:
    try:
        _, iteracoes, sal_hex, dk_hex = guardado.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", senha.encode(),
                                  bytes.fromhex(sal_hex), int(iteracoes))
        return hmac.compare_digest(dk.hex(), dk_hex)
    except (ValueError, AttributeError):
        return False


class Auth:
    def __init__(self):
        self.usuario = os.environ.get("PAINEL_USUARIO", "rafael")
        self.hash = os.environ.get("PAINEL_SENHA_HASH", "")
        if not self.hash and os.environ.get("PAINEL_SENHA"):
            self.hash = gerar_hash(os.environ["PAINEL_SENHA"])
        self.segredo = os.environ.get("PAINEL_SEGREDO", "")
        self.conferir_externo = None  # usuarios_painel, ligado pelo Painel
        # Hash redefinido pela recuperação (banco) tem prioridade sobre o
        # ambiente; versão de sessão sobe a cada troca e derruba cookie
        # antigo do admin principal.
        self.hash_principal = None
        self.versao_sessao_principal = None
        self.senha_temporaria = ""
        if not self.hash:
            # Sem senha configurada: gera uma temporária e mostra no log de subida.
            self.senha_temporaria = secrets.token_urlsafe(9)
            self.hash = gerar_hash(self.senha_temporaria)
        if not self.segredo:
            self.segredo = secrets.token_hex(32)

    def login_ok(self, usuario: str, senha: str) -> bool:
        return self.autenticar(usuario, senha) is not None

    def autenticar(self, usuario: str, senha: str):
        usuario = (usuario or "").strip().lower()
        if hmac.compare_digest(usuario, self.usuario):
            guardado = ""
            if self.hash_principal:
                guardado = self.hash_principal() or ""
            if conferir_hash(senha or "", guardado or self.hash):
                return {"login": self.usuario, "nome": "Admin",
                        "admin": True}
            return None
        if self.conferir_externo:
            return self.conferir_externo(usuario, senha)
        return None

    def _versao(self, usuario: str) -> int:
        if usuario == self.usuario and self.versao_sessao_principal:
            try:
                return int(self.versao_sessao_principal() or 0)
            except (TypeError, ValueError):
                return 0
        return 0

    def cookie_sessao(self, usuario: str | None = None) -> str:
        usuario = usuario or self.usuario
        versao = self._versao(usuario)
        assinatura = hmac.new(
            self.segredo.encode(), f"{usuario}.{versao}".encode(),
            hashlib.sha256).hexdigest()
        return f"{usuario}.{versao}.{assinatura}"

    def sessao_usuario(self, cookie: str | None):
        if not cookie or "." not in cookie:
            return None
        partes = cookie.rsplit(".", 2)
        if len(partes) == 3 and partes[1].isdigit():
            usuario = partes[0]
            if hmac.compare_digest(cookie, self.cookie_sessao(usuario)):
                return usuario
            return None
        # Cookie antigo (sem versão): só vale enquanto nunca houve troca
        # de senha do principal; depois da troca, sessão velha cai.
        usuario = cookie.rsplit(".", 1)[0]
        if self._versao(usuario) != 0:
            return None
        assinatura = hmac.new(self.segredo.encode(), usuario.encode(),
                              hashlib.sha256).hexdigest()
        if hmac.compare_digest(cookie, f"{usuario}.{assinatura}"):
            return usuario
        return None

    def sessao_ok(self, cookie: str | None) -> bool:
        return self.sessao_usuario(cookie) is not None


if __name__ == "__main__":
    import getpass
    senha = getpass.getpass("Senha do painel: ")
    print("PAINEL_SENHA_HASH=" + gerar_hash(senha))
