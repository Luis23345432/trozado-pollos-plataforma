#!/usr/bin/env bash
# Prepara todo lo que no va en git para correr la plataforma:
#   1. .env con claves aleatorias (solo si no existe)
#   2. Pesos del modelo v1 (best.pt)
#   3. Fotos de la faja simulada
# Uso: ./scripts/preparar.sh   (desde la raíz del repositorio)
set -euo pipefail
cd "$(dirname "$0")/.."

MODELO_URL="https://github.com/Luis23345432/trozado-pollos/releases/download/v1/best.pt"
MODELO_SHA256="6299b04bed42b21994f3404141f0f39f2ee5e205403ef5dbc9c1c9eafa6674ce"
REPO="Luis23345432/trozado-pollos-plataforma"

clave() { openssl rand -hex 24; }
sha256() { if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }

for cmd in docker curl unzip openssl gh; do
  command -v "$cmd" >/dev/null || { echo "Falta '$cmd'. Instálalo y vuelve a correr el script."; exit 1; }
done

# 1. .env
if [ -f .env ]; then
  echo "· .env ya existe: no se toca."
else
  db=$(clave); admin=$(openssl rand -hex 6)
  sed -e "s/cambia-esta-clave-de-admin/$admin/" \
      -e "s/cambia-esta-clave/$db/g" \
      -e "s/genera-una-clave-larga-y-aleatoria/$(clave)/" \
      -e "s/token-compartido-entre-vision-y-api/$(clave)/" \
      .env.example > .env
  echo "· .env creado con claves nuevas."
  echo "  Usuario administrador: admin   Contraseña: $admin   (cámbiala en Configuración → Usuarios)"
fi

# 2. Modelo
mkdir -p vision/recursos/modelos
if [ -f vision/recursos/modelos/best.pt ] && [ "$(sha256 vision/recursos/modelos/best.pt)" = "$MODELO_SHA256" ]; then
  echo "· Modelo ya descargado."
else
  echo "· Descargando el modelo v1..."
  curl -fsSL "$MODELO_URL" -o vision/recursos/modelos/best.pt
  [ "$(sha256 vision/recursos/modelos/best.pt)" = "$MODELO_SHA256" ] || { echo "El modelo descargado no coincide con su huella SHA-256."; exit 1; }
fi

# 3. Faja simulada (release privado: requiere `gh auth login` con acceso al repositorio)
if [ -d vision/recursos/faja/images/test ]; then
  echo "· Fotos de la faja simulada ya descargadas."
else
  echo "· Descargando las fotos de la faja simulada..."
  tmp=$(mktemp -d)
  gh release download recursos-v1 -R "$REPO" -p faja_simulada.zip -D "$tmp"
  unzip -q "$tmp/faja_simulada.zip" -d vision/recursos
  rm -rf "$tmp"
fi

echo
echo "Listo. Para levantar todo:"
echo "  docker compose --profile completo up -d --build"
echo "y abre http://localhost:8080"
