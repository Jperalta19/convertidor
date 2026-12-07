#!/usr/bin/env bash
set -uo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

PORT="${PORT:-5050}"
URL="http://127.0.0.1:${PORT}"
PYTHON_BIN="${DIR}/.venv/bin/python"

is_port_open() {
  "$PYTHON_BIN" -c "import socket, sys; s = socket.socket(); s.settimeout(0.4); sys.exit(0 if s.connect_ex(('127.0.0.1', int(sys.argv[1]))) == 0 else 1)" "$PORT" 2>/dev/null
}

open_browser() {
  if command -v xdg-open >/dev/null 2>&1 && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    nohup xdg-open "$URL" >/dev/null 2>&1 &
  fi
}

# Si ya está corriendo, solo abre el navegador
if is_port_open; then
  echo "Convertidor Universal ya está activo en ${URL}"
  open_browser
  exit 0
fi

# Si se abrió con doble clic sin terminal ("Ejecutar"), relanzar dentro de una terminal visible
if [ ! -t 0 ] && [ ! -t 1 ] && [ -z "${CONVERTIDOR_IN_TERM:-}" ] && [ -n "${DISPLAY:-}" ]; then
  export CONVERTIDOR_IN_TERM=1
  if command -v mate-terminal >/dev/null 2>&1; then
    exec mate-terminal --title="Convertidor Universal" -- bash -c "'$DIR/run.sh'"
  elif command -v gnome-terminal >/dev/null 2>&1; then
    exec gnome-terminal --title="Convertidor Universal" -- bash -c "'$DIR/run.sh'"
  elif command -v x-terminal-emulator >/dev/null 2>&1; then
    exec x-terminal-emulator -e bash -c "'$DIR/run.sh'"
  fi
fi

# Esperar en segundo plano a que el servidor escuche y abrir el navegador automáticamente
(
  for _ in $(seq 1 40); do
    if is_port_open; then
      open_browser
      break
    fi
    sleep 0.25
  done
) &

echo "=================================================="
echo "  Convertidor Universal de Archivos"
echo "  URL: ${URL}"
echo "  Cierra esta ventana o presiona Ctrl+C para salir"
echo "=================================================="
echo

"$PYTHON_BIN" "${DIR}/app.py"
EXIT_CODE=$?

if [ "$EXIT_CODE" -ne 0 ] && [ -t 0 ]; then
  echo
  echo "El servidor se detuvo con código ${EXIT_CODE}."
  read -r -p "Presiona Enter para cerrar..." _
fi
exit "$EXIT_CODE"
