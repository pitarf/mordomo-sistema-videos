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
        if hmac.compare_digest(usuario, self.usuario) and \
                conferir_hash(senha or "", self.hash):
            return {"login": self.usuario, "nome": "Admin", "admin": True}
        if self.conferir_externo:
            return self.conferir_externo(usuario, senha)
        return None

    def cookie_sessao(self, usuario: str | None = None) -> str:
        usuario = usuario or self.usuario
        assinatura = hmac.new(self.segredo.encode(), usuario.encode(),
                              hashlib.sha256).hexdigest()
        return f"{usuario}.{assinatura}"

    def sessao_usuario(self, cookie: str | None):
        if not cookie or "." not in cookie:
            return None
        usuario = cookie.rsplit(".", 1)[0]
        if hmac.compare_digest(cookie, self.cookie_sessao(usuario)):
            return usuario
        return None

    def sessao_ok(self, cookie: str | None) -> bool:
        return self.sessao_usuario(cookie) is not None


if __name__ == "__main__":
    import getpass
    senha = getpass.getpass("Senha do painel: ")
    print("PAINEL_SENHA_HASH=" + gerar_hash(senha))
