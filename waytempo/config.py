from __future__ import annotations

import copy
import os
import tomllib
from datetime import date
from pathlib import Path

APP_ID = "io.github.shovelcheco2.Waytempo"
NOME = "waytempo"


def _xdg(var: str, padrao: str) -> Path:
    return Path(os.environ.get(var) or Path.home() / padrao)


DIR_CONFIG = _xdg("XDG_CONFIG_HOME", ".config") / NOME
DIR_DADOS = _xdg("XDG_DATA_HOME", ".local/share") / NOME
ARQ_CONFIG = DIR_CONFIG / "config.toml"
ARQ_ESCALA = DIR_CONFIG / "escala.toml"
RAIZ_APP = Path(__file__).resolve().parent.parent
DIR_RECURSOS = Path(os.environ.get("WAYTEMPO_RECURSOS") or RAIZ_APP / "data")


def _documentos() -> Path:
    casa = Path.home()
    try:
        import subprocess

        out = subprocess.run(["xdg-user-dir", "DOCUMENTS"], capture_output=True, text=True, timeout=3).stdout.strip()
        if out and Path(out) != casa:
            return Path(out)
    except Exception:
        pass
    return next((p for p in (casa / "Documentos", casa / "Documents") if p.is_dir()), casa)


ESTUDOS = _documentos() / "Waytempo"
# Quem já usava o app antes da escolha de rota seguia a rota pessoal, a única que existia.
ROTA_ANTIGA = "sinapse-dev"


def idioma_do_sistema() -> str:
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        valor = os.environ.get(var, "")
        if valor and valor not in ("C", "POSIX") and not valor.startswith("C."):
            return "pt-BR" if valor.lower().startswith("pt") else "en"
    return "en"


PADRAO = {
    "geral": {
        "inicio": "",
        "maquina": "",
        "boas_vindas": False,
        "esconder_passos": False,
        "modo_trilha": "roteiro",
        "modo_jogo": True,
        "prazo": "",
        "rota": "",
        "idioma": "",
    },
    "pastas": {
        "estudos": str(ESTUDOS),
        "anotacoes": str(ESTUDOS / "Anotações"),
        "materiais": str(ESTUDOS / "Materiais"),
        "certificados": str(ESTUDOS / "Certificados"),
        "backups": str(ESTUDOS / "Backups"),
        "projetos": str(Path.home() / "Projetos" / "Waytempo"),
    },
    "metas": {},
    "escala": {"feriados": True, "facultativos": True, "agenda_ativa": False},
    "pomodoro": {"foco": 25, "pausa_curta": 5, "pausa_longa": 15, "ciclos": 4, "som": False},
    "notificacoes": {
        "ativas": True,
        "lembrete_hora": "20:00",
        "revisoes_minimo": 10,
        "planejamento_domingo": "20:00",
        "dias_sem_commit": 3,
    },
    "sync": {"ativo": False, "backup_semanal": True, "manter_backups": 8},
    "ia": {"servico": "", "base": "", "modelo": ""},
    "ferramentas": {"ordem": ["vscode", "terminal", "dbeaver", "bruno", "obsidian", "navegador"], "extras": []},
    "atalhos": {
        "sessao": "<Ctrl>Return",
        "pausar": "<Ctrl>space",
        "terminal": "<Ctrl><Shift>t",
        "vscode": "<Ctrl><Shift>e",
        "novo-cartao": "<Ctrl>n",
        "preferencias": "<Ctrl>comma",
        "sincronizar": "<Ctrl>r",
    },
    "projetos": {},
}


def _mesclar(base: dict, novo: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in novo.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _mesclar(out[k], v)
        else:
            out[k] = v
    return out


def _valor(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, str):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if isinstance(v, list):
        return "[" + ", ".join(_valor(i) for i in v) + "]"
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{_chave(k)} = {_valor(i)}" for k, i in v.items()) + " }"
    raise TypeError(type(v))


def _chave(k: str) -> str:
    return k if k.replace("_", "").replace("-", "").isalnum() and k.isascii() else _valor(k)


def dump_toml(d: dict) -> str:
    linhas = []
    for k, v in d.items():
        if not isinstance(v, dict):
            linhas.append(f"{_chave(k)} = {_valor(v)}")
    for k, v in d.items():
        if isinstance(v, dict):
            linhas.append(f"\n[{_chave(k)}]")
            for k2, v2 in v.items():
                linhas.append(f"{_chave(k2)} = {_valor(v2)}")
    return "\n".join(linhas).lstrip() + "\n"


class Config:
    def __init__(self, arquivo: Path = ARQ_CONFIG):
        self.arquivo = Path(arquivo)
        dados = {}
        if self.arquivo.exists():
            try:
                dados = tomllib.loads(self.arquivo.read_text(encoding="utf-8"))
            except tomllib.TOMLDecodeError:
                self.arquivo.rename(self.arquivo.with_suffix(".toml.invalido"))
        if dados and "rota" not in dados.get("geral", {}):
            dados.setdefault("geral", {})["rota"] = ROTA_ANTIGA
        self.dados = _mesclar(PADRAO, dados)
        if not self.dados["geral"]["inicio"]:
            self.dados["geral"]["inicio"] = date.today().isoformat()
            self.salvar()

    def __getitem__(self, secao: str) -> dict:
        return self.dados[secao]

    def pasta(self, nome: str) -> Path:
        return Path(self.dados["pastas"][nome]).expanduser()

    @property
    def inicio(self) -> date:
        return date.fromisoformat(self.dados["geral"]["inicio"])

    @property
    def prazo(self) -> date | None:
        texto = self.dados["geral"].get("prazo", "")
        return date.fromisoformat(texto) if texto else None

    @property
    def idioma(self) -> str:
        return self.dados["geral"].get("idioma") or idioma_do_sistema()

    def definir(self, secao: str, chave: str, valor) -> None:
        self.dados.setdefault(secao, {})[chave] = valor
        self.salvar()

    def salvar(self) -> None:
        self.arquivo.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.arquivo.with_suffix(".tmp")
        tmp.write_text(dump_toml(self.dados), encoding="utf-8")
        tmp.replace(self.arquivo)
