#!/bin/sh
# Publica o frontend do painel POR TROCA DE PASTA e mantem os arquivos do build anterior.
#
# 17/12 (auditoria do Financeiro): cada tela e um arquivo com o hash do build no nome. Publicado um
# build novo, quem estava com o painel aberto pedia o arquivo antigo e recebia 404 -- o clique nao
# fazia nada (16/12 12:09: 6 cliques em Conferencia, 2 em Gastos). O roteador agora recarrega a
# pagina nesse caso (`src/router/recarga.js`); este script evita ate a recarga, deixando os arquivos
# do build ANTERIOR (so o anterior, nao os mais velhos) junto com os novos.
#
# Os passos da troca sao os de sempre: build em `dist_novo`, `dist` vira `dist_anterior_<sufixo>`,
# `dist_novo` vira `dist`, e so entao `conferir:css` (ele le o `dist`).
#
# Uso:  scripts/publicar_por_troca.sh <sufixo>      ex.: scripts/publicar_por_troca.sh 1712m
set -e
cd "$(dirname "$0")/.."
S="$1"
[ -n "$S" ] || { echo "uso: $0 <sufixo do dist_anterior, ex.: 1712m>"; exit 2; }
[ ! -e "dist_anterior_$S" ] || { echo "dist_anterior_$S ja existe: escolha outro sufixo"; exit 2; }

rm -rf dist_novo
npx vite build --outDir dist_novo
# O que ESTE build produziu, para o proximo saber o que e "do build anterior".
ls dist_novo/assets > dist_novo/.arquivos_do_build

mv dist "dist_anterior_$S"
mv dist_novo dist
npm run conferir:css

ANT="dist_anterior_$S"
if [ -f "$ANT/.arquivos_do_build" ]; then LISTA=$(cat "$ANT/.arquivos_do_build"); else LISTA=$(ls "$ANT/assets"); fi
n=0
for b in $LISTA; do
  case "$b" in *.map) continue ;; esac
  if [ -f "$ANT/assets/$b" ] && [ ! -e "dist/assets/$b" ]; then
    cp -p "$ANT/assets/$b" "dist/assets/$b"
    n=$((n + 1))
  fi
done
echo "publicado. anterior guardado em $ANT; $n arquivo(s) do build anterior mantido(s) em dist/assets."
