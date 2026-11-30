#!/bin/sh
# Troca os marcadores embutidos no build pelos valores do ambiente.
# Roda a cada start do container (nginx executa /docker-entrypoint.d/*.sh).
set -eu

ROOT=/usr/share/nginx/html
: "${SUPABASE_URL:?defina SUPABASE_URL (endereço público do gateway, ex.: http://localhost:8000)}"
: "${SUPABASE_ANON_KEY:?defina SUPABASE_ANON_KEY}"
URL_APP_ESTUDANTE="${URL_APP_ESTUDANTE:-}"
URL_APP_MOTORISTA="${URL_APP_MOTORISTA:-}"

# Escapa \ & | para uso seguro no sed
esc() { printf '%s' "$1" | sed -e 's/[\\&|]/\\&/g'; }

U=$(esc "$SUPABASE_URL"); K=$(esc "$SUPABASE_ANON_KEY")
E=$(esc "$URL_APP_ESTUDANTE"); M=$(esc "$URL_APP_MOTORISTA")

# Só arquivos de texto; idempotente (se já trocou, não acha mais o marcador)
find "$ROOT" -type f \( -name '*.js' -o -name '*.html' -o -name '*.webmanifest' \) | while read -r f; do
  if grep -q '__SUPABASE_URL__\|__SUPABASE_ANON_KEY__\|__URL_APP_' "$f"; then
    sed -i \
      -e "s|__SUPABASE_URL__|$U|g" \
      -e "s|__SUPABASE_ANON_KEY__|$K|g" \
      -e "s|__URL_APP_ESTUDANTE__|$E|g" \
      -e "s|__URL_APP_MOTORISTA__|$M|g" "$f"
  fi
done
echo "runtime-config: SUPABASE_URL=$SUPABASE_URL aplicado"
