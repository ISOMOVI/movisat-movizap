"""Cifra do refresh token das caixas de e-mail (09/12/2026, bloco E1).

📏 Medido em 09/12: `email_conta.refresh_token` ficava em TEXTO PURO, e o backup
do banco carregava a credencial de longo prazo de quem conectou a caixa.

Fernet (AES-128-CBC + HMAC), chave em `MOVIZAP_EMAIL_CIFRA` (`.env`). O valor
cifrado leva o prefixo `enc1:` -- é ele que permite os DOIS formatos
conviverem: o token guardado antes da cifra continua sendo lido como está até
o `scripts/cifrar_tokens_email.py` cifrá-lo, e nada quebra no meio.

🚨 PERDER A CHAVE É PERDER AS CAIXAS: sem ela, todo token `enc1:` vira lixo e
cada caixa OAuth precisa reconectar. A chave mora no `.env` (600) e na cópia
de credenciais dele, nunca no git nem no log.
"""
import logging

from cryptography.fernet import Fernet, InvalidToken

from .config import settings

log = logging.getLogger("movizap.cifra")

PREFIXO = "enc1:"


class CifraIndisponivel(Exception):
    """Token cifrado sem chave (ou com a chave errada) no servidor."""


def _fernet() -> Fernet | None:
    chave = (getattr(settings, "email_cifra", "") or "").strip()
    return Fernet(chave.encode()) if chave else None


def cifrar(texto: str | None) -> str | None:
    """Cifra para gravar. ⚠️ Sem chave configurada, grava como veio e AVISA no
    log -- recusar aqui derrubaria o "Conectar minha caixa" numa máquina nova."""
    if texto is None or texto.startswith(PREFIXO):
        return texto
    f = _fernet()
    if f is None:
        log.warning("MOVIZAP_EMAIL_CIFRA vazia: token gravado SEM cifra")
        return texto
    return PREFIXO + f.encrypt(texto.encode()).decode()


def decifrar(valor: str | None) -> str | None:
    """Devolve o token em claro, só para a troca com o Google."""
    if valor is None or not valor.startswith(PREFIXO):
        return valor                      # formato antigo: texto puro
    f = _fernet()
    if f is None:
        raise CifraIndisponivel("Token cifrado e MOVIZAP_EMAIL_CIFRA vazia no servidor.")
    try:
        return f.decrypt(valor[len(PREFIXO):].encode()).decode()
    except InvalidToken:
        raise CifraIndisponivel("A chave MOVIZAP_EMAIL_CIFRA não abre este token.") from None
