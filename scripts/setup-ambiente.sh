#!/usr/bin/env bash
set -euo pipefail

ITENS=(base psql vscode vscode-ext docker go fnm bruno-cli awscli exercism dbeaver bruno obsidian)
BIN="$HOME/.local/bin"
TMP="$(mktemp -d)"
chmod 755 "$TMP"
trap 'rm -rf "$TMP"' EXIT
VAULT="${WAYTEMPO_ANOTACOES:-$(xdg-user-dir DOCUMENTS 2>/dev/null || echo "$HOME/Documentos")/Waytempo/Anotações}"
MARCA="# waytempo: ambiente"

c_ok=$'\e[32m'; c_falta=$'\e[33m'; c_cmd=$'\e[36m'; c_fim=$'\e[0m'

tem() { command -v "$1" >/dev/null 2>&1; }
pacote() { dpkg-query -W -f='${Status}' "$1" 2>/dev/null | grep -q "install ok installed"; }
mostrar() { printf '%s$ %s%s\n' "$c_cmd" "$*" "$c_fim"; }
rodar() { mostrar "$*"; "$@"; }
github_deb() {
    curl -fsSL "https://api.github.com/repos/$1/releases/latest" |
        python3 -c "import sys,json,re;print(next(a['browser_download_url'] for a in json.load(sys.stdin)['assets'] if re.search(sys.argv[1],a['name'])))" "$2"
}

instalado() {
    case "$1" in
        base) tem git && tem gh && tem curl && tem unzip && pacote build-essential ;;
        psql) tem psql ;;
        vscode) pacote code ;;
        vscode-ext) tem code && [ "$(code --list-extensions 2>/dev/null | grep -ciE 'eslint|prettier|golang.go|gitlens|vscode-containers|catppuccin|material-icon')" -ge 7 ] ;;
        docker) pacote docker-ce && docker compose version >/dev/null 2>&1 ;;
        go) [ -x /usr/local/go/bin/go ] ;;
        fnm) [ -x "$BIN/fnm" ] && "$BIN/fnm" ls 2>/dev/null | grep -q lts ;;
        bruno-cli) tem bru || [ -n "$(ls "$HOME"/.local/share/fnm/node-versions/*/installation/bin/bru 2>/dev/null)" ] ;;
        awscli) [ -x "$BIN/aws" ] || tem aws ;;
        exercism) [ -x "$BIN/exercism" ] ;;
        dbeaver) pacote dbeaver-ce ;;
        bruno) pacote bruno ;;
        obsidian) pacote obsidian ;;
    esac
}

descricao() {
    case "$1" in
        base) echo "git, gh, build-essential, curl, unzip (apt)" ;;
        psql) echo "cliente PostgreSQL (apt: postgresql-client)" ;;
        vscode) echo "VS Code (repositório apt da Microsoft)" ;;
        vscode-ext) echo "extensões e configuração do VS Code (IA inline desligada)" ;;
        docker) echo "Docker Engine + compose (repositório apt da Docker) + grupo docker" ;;
        go) echo "Go (tarball oficial do go.dev em /usr/local/go)" ;;
        fnm) echo "fnm (release oficial) + Node LTS como padrão" ;;
        bruno-cli) echo "bru, CLI do Bruno (npm, no Node do fnm)" ;;
        awscli) echo "AWS CLI v2 (instalador oficial, em ~/.local, sem sudo)" ;;
        exercism) echo "Exercism CLI (release oficial, checksum conferido)" ;;
        dbeaver) echo "DBeaver Community (.deb oficial do GitHub)" ;;
        bruno) echo "Bruno (.deb oficial do GitHub)" ;;
        obsidian) echo "Obsidian (.deb oficial) + vault na pasta de anotações" ;;
    esac
}

comandos() {
    case "$1" in
        base) echo "sudo apt-get install -y git build-essential curl unzip gh" ;;
        psql) echo "sudo apt-get install -y postgresql-client" ;;
        vscode) cat <<'EOF'
curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | sudo gpg --dearmor -o /etc/apt/keyrings/microsoft.gpg
(gravar /etc/apt/sources.list.d/vscode.sources apontando para https://packages.microsoft.com/repos/code stable main)
sudo apt-get update && sudo apt-get install -y code
EOF
        ;;
        vscode-ext) cat <<'EOF'
code --install-extension dbaeumer.vscode-eslint esbenp.prettier-vscode golang.go eamodio.gitlens
code --install-extension ms-azuretools.vscode-containers catppuccin.catppuccin-vsc pkief.material-icon-theme
(mesclar em ~/.config/Code/User/settings.json: tema claro/escuro do sistema, sem sugestões inline nem IA)
EOF
        ;;
        docker) cat <<'EOF'
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
(gravar /etc/apt/sources.list.d/docker.sources apontando para https://download.docker.com/linux/ubuntu)
sudo apt-get update && sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker $USER
EOF
        ;;
        go) cat <<'EOF'
curl -fLO https://go.dev/dl/<versão estável>.linux-amd64.tar.gz   (sha256 conferido com go.dev/dl)
sudo rm -rf /usr/local/go && sudo tar -C /usr/local -xzf go*.linux-amd64.tar.gz
(PATH em ~/.profile e ~/.bashrc: /usr/local/go/bin e ~/go/bin)
EOF
        ;;
        fnm) cat <<'EOF'
curl -fLO https://github.com/Schniz/fnm/releases/latest/download/fnm-linux.zip && unzip fnm-linux.zip -d ~/.local/bin
(~/.bashrc: eval "$(fnm env --use-on-cd --shell bash)")
fnm install --lts && fnm default lts-latest
EOF
        ;;
        bruno-cli) echo "npm install -g @usebruno/cli" ;;
        awscli) cat <<'EOF'
curl -fLO https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip && unzip awscli-exe-linux-x86_64.zip
./aws/install -i ~/.local/aws-cli -b ~/.local/bin
EOF
        ;;
        exercism) cat <<'EOF'
curl -fLO https://github.com/exercism/cli/releases/latest/download/exercism-<versão>-linux-x86_64.tar.gz (+ exercism_checksums.txt)
tar -xzf exercism-*.tar.gz exercism && mv exercism ~/.local/bin/
EOF
        ;;
        dbeaver) echo "curl -fLO <dbeaver-ce-*-linux-x86_64.deb da última release> && sudo apt-get install -y ./dbeaver-ce-*.deb" ;;
        bruno) echo "curl -fLO <bruno_*_amd64_linux.deb da última release> && sudo apt-get install -y ./bruno_*.deb" ;;
        obsidian) cat <<'EOF'
curl -fLO <obsidian_*_amd64.deb da última release> && sudo apt-get install -y ./obsidian_*.deb
(registrar o vault em ~/.config/obsidian/obsidian.json)
EOF
        ;;
    esac
}

linha_shell() {
    local arquivo="$1" texto="$2"
    touch "$arquivo"
    grep -qxF "$texto" "$arquivo" || printf '\n%s\n%s\n' "$MARCA" "$texto" >>"$arquivo"
}

repo_deb822() {
    local nome="$1" uri="$2" suite="$3" comp="$4" chave="$5"
    printf 'Types: deb\nURIs: %s\nSuites: %s\nComponents: %s\nArchitectures: %s\nSigned-By: %s\n' \
        "$uri" "$suite" "$comp" "$(dpkg --print-architecture)" "$chave" |
        sudo tee "/etc/apt/sources.list.d/$nome.sources" >/dev/null
}

instalar_deb_github() {
    local url
    url="$(github_deb "$1" "$2")"
    rodar curl -fL --output-dir "$TMP" -O "$url"
    rodar sudo apt-get install -y "$TMP/$(basename "$url")"
}

instalar() {
    case "$1" in
        base)
            local faltam=()
            for p in git build-essential curl unzip; do pacote "$p" || faltam+=("$p"); done
            tem gh || faltam+=(gh)
            [ ${#faltam[@]} -eq 0 ] || rodar sudo apt-get install -y "${faltam[@]}"
            ;;
        psql) rodar sudo apt-get install -y postgresql-client ;;
        vscode)
            rodar sudo install -d -m 0755 /etc/apt/keyrings
            mostrar "curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | sudo gpg --dearmor -o /etc/apt/keyrings/microsoft.gpg"
            curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | sudo gpg --dearmor --yes -o /etc/apt/keyrings/microsoft.gpg
            repo_deb822 vscode https://packages.microsoft.com/repos/code stable main /etc/apt/keyrings/microsoft.gpg
            echo "code code/add-microsoft-repo boolean false" | sudo debconf-set-selections
            rodar sudo apt-get update
            rodar sudo apt-get install -y code
            ;;
        vscode-ext)
            for e in dbaeumer.vscode-eslint esbenp.prettier-vscode golang.go eamodio.gitlens \
                ms-azuretools.vscode-containers catppuccin.catppuccin-vsc pkief.material-icon-theme; do
                rodar code --install-extension "$e" --force
            done
            local cfg="$HOME/.config/Code/User/settings.json"
            mkdir -p "$(dirname "$cfg")"
            python3 - "$cfg" <<'EOF'
import json, pathlib, re, sys
p = pathlib.Path(sys.argv[1])
atual = {}
if p.exists() and p.read_text().strip():
    texto = re.sub(r'^\s*//.*$', '', p.read_text(), flags=re.M)
    atual = json.loads(re.sub(r',(\s*[}\]])', r'\1', texto))
atual.update({
    "window.autoDetectColorScheme": True,
    "workbench.preferredDarkColorTheme": "Catppuccin Mocha",
    "workbench.preferredLightColorTheme": "Catppuccin Latte",
    "workbench.iconTheme": "material-icon-theme",
    "editor.inlineSuggest.enabled": False,
    "editor.inlineSuggest.edits.allowCodeShifting": "never",
    "chat.disableAIFeatures": True,
    "github.copilot.enable": {"*": False},
    "github.copilot.nextEditSuggestions.enabled": False,
    "editor.defaultFormatter": "esbenp.prettier-vscode",
    "[go]": {"editor.defaultFormatter": "golang.go"},
    "editor.formatOnSave": True,
})
p.write_text(json.dumps(atual, indent=4, ensure_ascii=False) + "\n")
print(f"configuração gravada em {p}")
EOF
            ;;
        docker)
            rodar sudo install -d -m 0755 /etc/apt/keyrings
            rodar sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
            sudo chmod a+r /etc/apt/keyrings/docker.asc
            repo_deb822 docker https://download.docker.com/linux/ubuntu "$(. /etc/os-release && echo "$VERSION_CODENAME")" stable /etc/apt/keyrings/docker.asc
            rodar sudo apt-get update
            rodar sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
            rodar sudo usermod -aG docker "$USER"
            echo "O grupo docker vale a partir do próximo login (ou rode: newgrp docker)."
            ;;
        go)
            local info nome sha
            info="$(curl -fsSL 'https://go.dev/dl/?mode=json' | python3 -c "import sys,json;f=[x for x in json.load(sys.stdin)[0]['files'] if x['os']=='linux' and x['arch']=='amd64' and x['kind']=='archive'][0];print(f['filename'],f['sha256'])")"
            nome="${info% *}"; sha="${info#* }"
            rodar curl -fL --output-dir "$TMP" -O "https://go.dev/dl/$nome"
            echo "$sha  $TMP/$nome" | sha256sum -c -
            rodar sudo rm -rf /usr/local/go
            rodar sudo tar -C /usr/local -xzf "$TMP/$nome"
            linha_shell "$HOME/.profile" 'export PATH="$PATH:/usr/local/go/bin:$HOME/go/bin"'
            linha_shell "$HOME/.bashrc" 'export PATH="$PATH:/usr/local/go/bin:$HOME/go/bin"'
            ;;
        fnm)
            mkdir -p "$BIN"
            if [ ! -x "$BIN/fnm" ]; then
                rodar curl -fL --output-dir "$TMP" -O https://github.com/Schniz/fnm/releases/latest/download/fnm-linux.zip
                rodar unzip -o "$TMP/fnm-linux.zip" -d "$BIN"
                chmod +x "$BIN/fnm"
            fi
            linha_shell "$HOME/.bashrc" 'eval "$(fnm env --use-on-cd --version-file-strategy=recursive --shell bash)"'
            rodar "$BIN/fnm" install --lts
            rodar "$BIN/fnm" default lts-latest
            ;;
        bruno-cli)
            eval "$("$BIN/fnm" env --shell bash)"
            "$BIN/fnm" use default >/dev/null
            rodar npm install -g @usebruno/cli
            ;;
        awscli)
            rodar curl -fL --output-dir "$TMP" -O https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip
            unzip -q "$TMP/awscli-exe-linux-x86_64.zip" -d "$TMP"
            rodar "$TMP/aws/install" -i "$HOME/.local/aws-cli" -b "$BIN" --update
            ;;
        exercism)
            local url base nome
            url="$(github_deb exercism/cli 'linux-x86_64\.tar\.gz$')"
            base="$(dirname "$url")"; nome="$(basename "$url")"
            rodar curl -fL --output-dir "$TMP" -O "$url"
            curl -fsSL --output-dir "$TMP" -O "$base/exercism_checksums.txt"
            (cd "$TMP" && grep " $nome\$" exercism_checksums.txt | sha256sum -c -)
            tar -xzf "$TMP/$nome" -C "$TMP" exercism
            mkdir -p "$BIN" && rodar install -m 0755 "$TMP/exercism" "$BIN/exercism"
            ;;
        dbeaver) instalar_deb_github dbeaver/dbeaver 'linux-x86_64\.deb$' ;;
        bruno) instalar_deb_github usebruno/bruno '_amd64_linux\.deb$' ;;
        obsidian)
            instalar_deb_github obsidianmd/obsidian-releases '_amd64\.deb$'
            mkdir -p "$VAULT"
            python3 - "$VAULT" <<'EOF'
import json, os, pathlib, secrets, sys, time
vault = os.path.realpath(sys.argv[1])
cfg = pathlib.Path.home() / ".config/obsidian/obsidian.json"
dados = json.loads(cfg.read_text()) if cfg.exists() else {}
cofres = dados.setdefault("vaults", {})
if not any(v.get("path") == vault for v in cofres.values()):
    cofres[secrets.token_hex(8)] = {"path": vault, "ts": int(time.time() * 1000), "open": True}
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(json.dumps(dados))
print(f"vault do Obsidian: {vault}")
EOF
            ;;
    esac
}

versao() {
    local v=""
    case "$1" in
        base) v="$(git --version | awk '{print $3}') · gh $(gh --version 2>/dev/null | head -1 | awk '{print $3}')" ;;
        psql) v="$(psql --version | awk '{print $3}')" ;;
        vscode) v="$(code --version 2>/dev/null | head -1)" ;;
        vscode-ext) v="$(code --list-extensions 2>/dev/null | wc -l) extensões" ;;
        docker) v="$(docker --version | awk '{print $3}' | tr -d ,) · compose $(docker compose version --short 2>/dev/null)" ;;
        go) v="$(/usr/local/go/bin/go version | awk '{print $3}')" ;;
        fnm) v="$("$BIN/fnm" --version | awk '{print $2}') · node $("$BIN/fnm" exec --using=default node --version 2>/dev/null)" ;;
        bruno-cli) v="$("$BIN/fnm" exec --using=default bru --version 2>/dev/null)" ;;
        awscli) v="$("$BIN/aws" --version 2>/dev/null | awk '{print $1}')" ;;
        exercism) v="$("$BIN/exercism" version | awk '{print $3}')" ;;
        dbeaver) v="$(dpkg-query -W -f='${Version}' dbeaver-ce)" ;;
        bruno) v="$(dpkg-query -W -f='${Version}' bruno)" ;;
        obsidian) v="$(dpkg-query -W -f='${Version}' obsidian)" ;;
    esac
    echo "${v:-?}"
}

listar() {
    for i in "${ITENS[@]}"; do
        if instalado "$i"; then
            printf '%s✔ %-11s%s %s\n' "$c_ok" "$i" "$c_fim" "$(descricao "$i")"
        else
            printf '%s✘ %-11s%s %s\n' "$c_falta" "$i" "$c_fim" "$(descricao "$i")"
            comandos "$i" | sed 's/^/      /'
        fi
    done
}

verificar() {
    printf '\n%-12s %-9s %s\n' "ITEM" "STATUS" "VERSÃO"
    for i in "${ITENS[@]}"; do
        if instalado "$i"; then
            printf '%-12s %s%-9s%s %s\n' "$i" "$c_ok" "ok" "$c_fim" "$(versao "$i")"
        else
            printf '%-12s %s%-9s%s %s\n' "$i" "$c_falta" "falta" "$c_fim" "-"
        fi
    done
}

proximos_passos() {
    cat <<'EOF'

Passos que dependem de você:
  1. GitHub: gh auth status (se não estiver logado: gh auth login)
  2. Exercism: pegue o token em https://exercism.org/settings/api_cli e rode
       exercism configure --token=SEU_TOKEN
     depois ative as trilhas em https://exercism.org/tracks/typescript e https://exercism.org/tracks/go
  3. AWS (só na Fase 4): crie a conta e, antes de qualquer outra coisa, um alerta
     de US$ 5 no AWS Budgets. O Waytempo tem o passo a passo.
  4. Abra um terminal novo (ou faça logout/login) para valer o PATH do Go, o fnm e o grupo docker.
EOF
}

uso() {
    echo "uso: $0 [--listar | --verificar | --item NOME | --todos]"
    echo "itens: ${ITENS[*]}"
}

case "${1:---listar}" in
    --listar) listar ;;
    --verificar) verificar ;;
    --item)
        [ -n "${2:-}" ] || { uso; exit 1; }
        instalado "$2" && echo "$2 já está instalado." || instalar "$2"
        ;;
    --todos)
        sudo -v
        for i in "${ITENS[@]}"; do
            if instalado "$i"; then
                printf '%s✔ %s já instalado%s\n' "$c_ok" "$i" "$c_fim"
            else
                printf '\n%s== %s ==%s\n' "$c_cmd" "$(descricao "$i")" "$c_fim"
                instalar "$i"
            fi
        done
        verificar
        proximos_passos
        ;;
    *) uso; exit 1 ;;
esac
