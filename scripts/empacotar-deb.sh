#!/usr/bin/env bash
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSAO="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$RAIZ/waytempo/__init__.py")"
APP_ID="io.github.shovelcheco2.Waytempo"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
PKG="$TMP/waytempo_${VERSAO}_all"
LIB="$PKG/usr/lib/waytempo"

mkdir -p "$LIB" "$PKG/usr/bin" "$PKG/usr/share/applications" "$PKG/usr/share/metainfo" \
    "$PKG/usr/share/icons/hicolor/scalable/apps" "$PKG/usr/share/icons/hicolor/symbolic/apps" \
    "$PKG/usr/lib/systemd/user" "$PKG/DEBIAN"
cp -r "$RAIZ/waytempo" "$RAIZ/data" "$RAIZ/scripts" "$LIB/"
/usr/bin/python3 "$RAIZ/scripts/po.py" compilar --destino "$LIB/locale" >/dev/null
find "$LIB" -name __pycache__ -type d -prune -exec rm -rf {} +
/usr/bin/python3 -m venv "$TMP/venv"
"$TMP/venv/bin/pip" install -q --disable-pip-version-check --no-compile --target "$LIB/vendor" -r "$RAIZ/requirements.txt"
rm -rf "$LIB/vendor/bin"

cat > "$PKG/usr/bin/waytempo" <<'EOF'
#!/bin/sh
export PYTHONPATH="/usr/lib/waytempo:/usr/lib/waytempo/vendor${PYTHONPATH:+:$PYTHONPATH}"
exec /usr/bin/python3 -m waytempo "$@"
EOF
chmod 755 "$PKG/usr/bin/waytempo"
cp "$RAIZ/data/$APP_ID.desktop" "$PKG/usr/share/applications/"
cp "$RAIZ/data/$APP_ID.metainfo.xml" "$PKG/usr/share/metainfo/"
cp "$RAIZ/data/icones/hicolor/scalable/apps/$APP_ID.svg" "$PKG/usr/share/icons/hicolor/scalable/apps/"
cp "$RAIZ/data/icones/hicolor/symbolic/apps/$APP_ID-symbolic.svg" "$PKG/usr/share/icons/hicolor/symbolic/apps/"
sed 's|%h/.local/bin/waytempo|/usr/bin/waytempo|' "$RAIZ/data/systemd/waytempo-lembretes.service" > "$PKG/usr/lib/systemd/user/waytempo-lembretes.service"
cp "$RAIZ/data/systemd/waytempo-lembretes.timer" "$PKG/usr/lib/systemd/user/"

TAM="$(du -sk "$PKG/usr" | cut -f1)"
cat > "$PKG/DEBIAN/control" <<EOF
Package: waytempo
Version: $VERSAO
Section: education
Priority: optional
Architecture: all
Installed-Size: $TAM
Depends: python3 (>= 3.12), python3-gi, gir1.2-gtk-4.0, gir1.2-adw-1 (>= 1.7), gir1.2-secret-1, libnotify-bin
Recommends: gir1.2-webkit-6.0, git, gh
Maintainer: shovelcheco2 <125098571+shovelcheco2@users.noreply.github.com>
Homepage: https://github.com/shovelcheco2/waytempo
Description: Trilha de programação gamificada que respeita a escala de plantões
 Fases com chefões, foco com Pomodoro, revisão espaçada, anotações em Markdown
 e metas diárias ajustadas à escala de trabalho.
EOF
cat > "$PKG/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
command -v update-desktop-database >/dev/null && update-desktop-database -q /usr/share/applications || true
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
EOF
chmod 755 "$PKG/DEBIAN/postinst"

mkdir -p "$RAIZ/dist"
fakeroot dpkg-deb --build --root-owner-group "$PKG" "$RAIZ/dist/" >/dev/null
echo "$RAIZ/dist/waytempo_${VERSAO}_all.deb"
echo "Lembretes no .deb: systemctl --user enable --now waytempo-lembretes.timer"
