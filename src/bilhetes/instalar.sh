#!/usr/bin/env bash
# Bilhetes do Pomar OS (as notas autoadesivas do macOS, o Stickies). Idempotente.
#   /usr/local/bin/macbook-bilhetes                                    o app (um processo para todos os bilhetes)
#   /usr/local/share/applications/macbook-bilhetes.desktop             nos Apps (Produtividade e Finanças)
#   /usr/local/share/icons/hicolor/scalable/apps/macbook-bilhetes.svg  o ícone (desenho próprio)
#   /etc/xdg/autostart/macbook-bilhetes-sessao.desktop                 reabre os bilhetes ao entrar (--restaurar)
# Os bilhetes de cada usuário ficam em ~/.local/share/pomar/bilhetes (não são apagados ao remover).
# A ortografia usa o ortografia.py do Editor de Texto (/usr/local/share/pomar/editor), se estiver instalado.
# Uso (root): instalar.sh [usuário]        instalar.sh --remover [usuário]
set -euo pipefail
AQUI=$(cd "$(dirname "$0")" && pwd)
[ "$(id -u)" = 0 ] || { echo "ERRO: execute como root" >&2; exit 1; }
APPS=/usr/local/share/applications
ICO=/usr/local/share/icons/hicolor/scalable/apps
AUTO=/etc/xdg/autostart/macbook-bilhetes-sessao.desktop
if [ "${1:-}" = --remover ]; then
  U=${2:-}
  [ -z "$U" ] || pkill -TERM -u "$U" -f '/usr/local/bin/macbook-bilhetes' 2>/dev/null || true   # grava antes de sair
  rm -f /usr/local/bin/macbook-bilhetes "$APPS/macbook-bilhetes.desktop" "$ICO/macbook-bilhetes.svg" "$AUTO"
  update-desktop-database "$APPS" 2>/dev/null || true
  echo "bilhetes: removido (os bilhetes dos usuários ficam)"; exit 0
fi
dpkg -s python3-pyqt5 >/dev/null 2>&1 || apt-get -o DPkg::Lock::Timeout=600 install -y --no-install-recommends python3-pyqt5
install -Dm755 "$AQUI/bilhetes.py" /usr/local/bin/macbook-bilhetes
install -Dm644 "$AQUI/macbook-bilhetes.desktop" "$APPS/macbook-bilhetes.desktop"
install -Dm644 "$AQUI/macbook-bilhetes.svg" "$ICO/macbook-bilhetes.svg"
install -Dm644 "$AQUI/macbook-bilhetes-sessao.desktop" "$AUTO"
python3 -m py_compile /usr/local/bin/macbook-bilhetes
rm -rf /usr/local/bin/__pycache__
gtk-update-icon-cache -q /usr/local/share/icons/hicolor 2>/dev/null || true
update-desktop-database "$APPS" 2>/dev/null || true
echo "bilhetes: instalado"
