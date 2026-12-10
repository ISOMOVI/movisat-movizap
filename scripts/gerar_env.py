"""Gera o .env do MoviZap sem que a senha passe por linha de comando.

Lê a senha de um arquivo temporário (modo 600), grava só o HASH no .env e
apaga o temporário. Nada de segredo é impresso -- só a confirmação.

Uso:  ./venv/bin/python gerar_env.py /tmp/pw
"""
import base64
import os
import secrets
import sys
from pathlib import Path

from passlib.context import CryptContext

# 🚨 `.parent.parent` DESDE 28/08. O arquivo saiu da raiz do repositório para
# `scripts/`, e com um `.parent` só ele passaria a gravar o `.env` DENTRO de
# `scripts/` -- sem erro, sem aviso, e o painel continuaria lendo o `.env`
# antigo da raiz. Mover arquivo que resolve caminho por `__file__` nunca é só
# mover: é mover e conferir a âncora.
RAIZ = Path(__file__).resolve().parent.parent
ENV = RAIZ / ".env"

if len(sys.argv) < 2:
    sys.exit("uso: gerar_env.py <arquivo_com_a_senha>")

arquivo_senha = Path(sys.argv[1])
if not arquivo_senha.exists():
    sys.exit(f"não encontrei {arquivo_senha}")

if ENV.exists():
    sys.exit(f"{ENV} já existe -- não vou sobrescrever. Apague antes se for intencional.")

senha = arquivo_senha.read_text(encoding="utf-8").strip()
if not senha:
    sys.exit("arquivo da senha está vazio")

pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")

# 🔵 22/10/2026: o segredo dos tokens dos formularios publicos. Assina a
# abertura do formulario (o tempo minimo de preenchimento) e o desafio -- e
# NENHUM dos dois e credencial de ninguem.
#
# 🚨 SEGREDO PROPRIO, NUNCA O `jwt_secret`: os dois tokens saem para a
# internet. O `movizap/formularios.py` deriva um do jwt_secret quando este
# falta, e AVISA no log -- mas derivacao e fallback, nao o normal. Sem esta
# linha, maquina nova nasceria no fallback em silencio.
FORMULARIOS_SEGREDO = secrets.token_hex(32)

conteudo = f"""# MoviZap -- gerado automaticamente. NUNCA versionar.
APP_NOME=MoviZap
DOMINIO=movizap.movisat.com.br
PORTA=8008
AMBIENTE=desenvolvimento

MOVIZAP_JWT_SECRET={secrets.token_urlsafe(48)}
MOVIZAP_ADMIN_LOGIN=movizap
MOVIZAP_ADMIN_SENHA_HASH={pwd_ctx.hash(senha)}

FPSL_BASE_URL=http://127.0.0.1:8005

# ---- formularios publicos (Etapa 1, 2026-10-22) ----
# Assina a abertura do formulario e o desafio. NAO e credencial.
MOVIZAP_FORMULARIOS_SEGREDO={FORMULARIOS_SEGREDO}

# 09/12: cifra do refresh token das caixas de e-mail (Fernet). Guardar junto
# das credenciais: perder esta chave obriga toda caixa OAuth a reconectar.
MOVIZAP_EMAIL_CIFRA={base64.urlsafe_b64encode(os.urandom(32)).decode()}

# 09/12: janela do "Desfazer envio" do e-mail, em segundos (0 a 120).
MOVIZAP_EMAIL_DESFAZER_S=10

# Calculadora de KM do tecnico (26/10). Vazia = o calculo fica desligado e a
# tela pede o km a mao, dizendo por que. Preencher exige criar a chave da
# Routes API no Google Cloud.
MOVIZAP_ROTAS_CHAVE=
"""

# grava com 600 desde o nascimento, não depois -- não existe janela aberta
fd = os.open(ENV, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "w", encoding="utf-8") as f:
    f.write(conteudo)

# destrói o temporário: sobrescreve antes de remover
tamanho = arquivo_senha.stat().st_size
with open(arquivo_senha, "wb") as f:
    f.write(b"\x00" * tamanho)
arquivo_senha.unlink()

print(f".env criado com modo {oct(ENV.stat().st_mode)[-3:]}")
print(f"arquivo temporário da senha destruído: {arquivo_senha}")
print("nenhum segredo foi impresso")
