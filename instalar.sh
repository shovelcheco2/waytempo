#!/usr/bin/env bash
set -euo pipefail

APP_ID="io.github.shovelcheco2.Waytempo"
ORIGEM="$(cd "$(dirname "${BASH_SOURCE[0]:-.}")" && pwd)"
REPO="shovelcheco2/waytempo"
DESTINO="${XDG_DATA_HOME:-$HOME/.local/share}/waytempo/app"
BIN="$HOME/.local/bin"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICONES="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor"
METAINFO="${XDG_DATA_HOME:-$HOME/.local/share}/metainfo"
SYSTEMD="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"

azul() { printf '\033[36m%s\033[0m\n' "$*"; }
erro() { printf '\033[31m%s\033[0m\n' "$*" >&2; }

ATALHO_SCHEMA="org.gnome.settings-daemon.plugins.media-keys"
ATALHO_CAMINHO="/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/waytempo-pausar/"

atalho_global() {
    command -v gsettings >/dev/null || return 0
    gsettings list-schemas | grep -qx "$ATALHO_SCHEMA" || return 0
    local lista
    lista="$(gsettings get "$ATALHO_SCHEMA" custom-keybindings)"
    if [[ "$1" == "ligar" && "$lista" != *"$ATALHO_CAMINHO"* ]]; then
        lista="$(/usr/bin/python3 -c 'import ast,sys; l=ast.literal_eval(sys.argv[1].replace("@as ","")); l.append(sys.argv[2]); print(l)' "$lista" "$ATALHO_CAMINHO")"
        gsettings set "$ATALHO_SCHEMA" custom-keybindings "$lista"
    elif [[ "$1" == "desligar" && "$lista" == *"$ATALHO_CAMINHO"* ]]; then
        lista="$(/usr/bin/python3 -c 'import ast,sys; l=ast.literal_eval(sys.argv[1].replace("@as ","")); l.remove(sys.argv[2]); print(l)' "$lista" "$ATALHO_CAMINHO")"
        gsettings set "$ATALHO_SCHEMA" custom-keybindings "$lista"
        return 0
    fi
    local k="$ATALHO_SCHEMA.custom-keybinding:$ATALHO_CAMINHO"
    gsettings set "$k" name "Waytempo: pausar ou retomar a sessão"
    gsettings set "$k" command "$BIN/waytempo --pausar"
    gsettings set "$k" binding "<Control><Alt>p"
}

remover() {
    systemctl --user disable --now waytempo-lembretes.timer 2>/dev/null || true
    rm -f "$SYSTEMD/waytempo-lembretes.service" "$SYSTEMD/waytempo-lembretes.timer"
    systemctl --user daemon-reload 2>/dev/null || true
    rm -rf "$DESTINO"
    rm -f "$BIN/waytempo" "$APPS/$APP_ID.desktop" "$METAINFO/$APP_ID.metainfo.xml"
    rm -f "$ICONES/scalable/apps/$APP_ID.svg" "$ICONES/symbolic/apps/$APP_ID-symbolic.svg"
    update-desktop-database "$APPS" 2>/dev/null || true
    atalho_global desligar || true
    azul "Waytempo removido. Seus dados continuam em ~/.local/share/waytempo, ~/.config/waytempo e na pasta Waytempo dos documentos."
}

if [[ "${1:-}" == "--remover" ]]; then
    remover
    exit 0
fi

if [[ ! -d "$ORIGEM/waytempo" ]]; then
    TMP="$(mktemp -d)"
    trap 'rm -rf "$TMP"' EXIT
    TAG="$(curl -fsSL "https://api.github.com/repos/$REPO/releases/latest" 2>/dev/null | /usr/bin/python3 -c 'import json,sys; print(json.load(sys.stdin)["tag_name"])' 2>/dev/null || true)"
    azul "Baixando o Waytempo ${TAG:-(main)}…"
    REF="refs/heads/main"
    [[ -n "$TAG" ]] && REF="refs/tags/$TAG"
    curl -fsSL "https://github.com/$REPO/archive/$REF.tar.gz" | tar -xz -C "$TMP" --strip-components=1
    ORIGEM="$TMP"
fi

azul "Conferindo dependências do sistema…"
faltam=()
/usr/bin/python3 - <<'PY' || faltam+=("python3-gi gir1.2-gtk-4.0 gir1.2-adw-1")
import gi
gi.require_version("Gtk", "4.0"); gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw
assert (Adw.get_major_version(), Adw.get_minor_version()) >= (1, 7)
PY
/usr/bin/python3 -c 'import gi; gi.require_version("Secret", "1"); from gi.repository import Secret' 2>/dev/null || faltam+=("gir1.2-secret-1")
/usr/bin/python3 -c 'import venv, ensurepip' 2>/dev/null || faltam+=("python3-venv")
if ((${#faltam[@]})); then
    erro "Faltam pacotes do sistema: ${faltam[*]}"
    echo "Instale com: sudo apt install ${faltam[*]}"
    exit 1
fi

azul "Copiando o app para $DESTINO…"
mkdir -p "$DESTINO"
rm -rf "$DESTINO/waytempo" "$DESTINO/data" "$DESTINO/scripts" "$DESTINO/locale"
cp -r "$ORIGEM/waytempo" "$ORIGEM/data" "$ORIGEM/scripts" "$ORIGEM/requirements.txt" "$DESTINO/"
/usr/bin/python3 "$ORIGEM/scripts/po.py" compilar --destino "$DESTINO/locale" >/dev/null
find "$DESTINO" -name __pycache__ -type d -prune -exec rm -rf {} +

if [[ ! -x "$DESTINO/venv/bin/python" ]]; then
    azul "Criando ambiente Python…"
    /usr/bin/python3 -m venv --system-site-packages "$DESTINO/venv"
fi
azul "Instalando bibliotecas Python (fsrs, icalendar)…"
"$DESTINO/venv/bin/pip" install -q --disable-pip-version-check -r "$DESTINO/requirements.txt"

mkdir -p "$BIN"
cat > "$BIN/waytempo" <<EOF
#!/usr/bin/env bash
cd "$DESTINO" && exec "$DESTINO/venv/bin/python" -m waytempo "\$@"
EOF
chmod +x "$BIN/waytempo"

azul "Registrando no menu de aplicativos…"
mkdir -p "$APPS" "$ICONES/scalable/apps" "$ICONES/symbolic/apps" "$METAINFO"
sed "s|^Exec=waytempo|Exec=$BIN/waytempo|" "$ORIGEM/data/$APP_ID.desktop" > "$APPS/$APP_ID.desktop"
cp "$ORIGEM/data/icones/hicolor/scalable/apps/$APP_ID.svg" "$ICONES/scalable/apps/"
cp "$ORIGEM/data/icones/hicolor/symbolic/apps/$APP_ID-symbolic.svg" "$ICONES/symbolic/apps/"
cp "$ORIGEM/data/$APP_ID.metainfo.xml" "$METAINFO/"
update-desktop-database "$APPS" 2>/dev/null || true
gtk-update-icon-cache -q -t -f "$ICONES" 2>/dev/null || true

azul "Ativando lembretes (timer do systemd do usuário)…"
mkdir -p "$SYSTEMD"
cp "$ORIGEM/data/systemd/waytempo-lembretes.service" "$ORIGEM/data/systemd/waytempo-lembretes.timer" "$SYSTEMD/"
systemctl --user daemon-reload
systemctl --user enable --now waytempo-lembretes.timer >/dev/null

azul "Atalho global Ctrl+Alt+P (pausar/retomar a sessão de qualquer janela)…"
atalho_global ligar || erro "Não consegui criar o atalho global; dá para criar em Configurações › Teclado."

azul "Pronto. Abra pelo menu (Waytempo) ou rode: waytempo"
