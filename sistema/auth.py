"""Login de um usuário. Senha vem de variável de ambiente, guardada como hash.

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
        self.senha_temporaria = ""
        if not self.hash:
            # Sem senha configurada: gera uma temporária e mostra no log de subida.
            self.senha_temporaria = secrets.token_urlsafe(9)
            self.hash = gerar_hash(self.senha_temporaria)
        if not self.segredo:
            self.segredo = secrets.token_hex(32)

    def login_ok(self, usuario: str, senha: str) -> bool:
        return hmac.compare_digest(usuario, self.usuario) and conferir_hash(senha, self.hash)

    def cookie_sessao(self) -> str:
        assinatura = hmac.new(self.segredo.encode(), self.usuario.encode(),
                              hashlib.sha256).hexdigest()
        return f"{self.usuario}.{assinatura}"

    def sessao_ok(self, cookie: str | None) -> bool:
        return bool(cookie) and hmac.compare_digest(cookie, self.cookie_sessao())


if __name__ == "__main__":
    import getpass
    senha = getpass.getpass("Senha do painel: ")
    print("PAINEL_SENHA_HASH=" + gerar_hash(senha))
