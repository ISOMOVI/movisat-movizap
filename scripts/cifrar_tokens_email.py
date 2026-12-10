"""Cifra os refresh tokens de `email_conta` que ainda estão em texto puro.

🚨 RODAR SÓ DEPOIS DO RESTART do MoviZap: o serviço antigo não sabe decifrar.
(O cron `ler_caixa.py` já sobe processo novo a cada 2 min e lê os dois
formatos.) Reversível: a chave está no `.env`; e antes de mexer guarda a
cópia `email_conta_token_copia_0912` -- APAGAR a cópia depois de conferir
que a caixa leu (ela tem o token em claro).

Uso: venv/bin/python scripts/cifrar_tokens_email.py [--gravar]
"""
import sys

sys.path.insert(0, "/home/claude/movizap_painel")
from movizap import banco, cifra  # noqa: E402
from movizap.config import settings  # noqa: E402

banco.abrir()
if not settings.email_cifra:
    sys.exit("MOVIZAP_EMAIL_CIFRA vazia -- nada a fazer")
linhas = banco.varios("SELECT id, endereco, refresh_token FROM email_conta "
                      "WHERE refresh_token IS NOT NULL AND refresh_token NOT LIKE 'enc1:%%'")
print("a cifrar:", len(linhas), [l["endereco"] for l in linhas])
if "--gravar" not in sys.argv:
    sys.exit(0)
if not banco.um("SELECT 1 AS x FROM information_schema.tables WHERE table_name='email_conta_token_copia_0912'"):
    banco.executar("CREATE TABLE email_conta_token_copia_0912 AS "
                   "SELECT id, endereco, refresh_token, now() AS copiado_em FROM email_conta "
                   "WHERE refresh_token IS NOT NULL")
for l in linhas:
    c = cifra.cifrar(l["refresh_token"])
    assert cifra.decifrar(c) == l["refresh_token"], "a ida e volta falhou -- nada gravado"
    banco.executar("UPDATE email_conta SET refresh_token = %s WHERE id = %s AND refresh_token = %s",
                   (c, l["id"], l["refresh_token"]))
print("cifrados:", len(linhas), "| restam em claro:",
      banco.um("SELECT count(*) n FROM email_conta WHERE refresh_token IS NOT NULL "
               "AND refresh_token NOT LIKE 'enc1:%%'")["n"])
print("depois de conferir a leitura: DROP TABLE email_conta_token_copia_0912;")
