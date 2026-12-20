from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from gettext import gettext as _
from pathlib import Path

from ..i18n import N_

CORES = ("", "atencao", "livre")
FORMAS = ("comeca", "contem", "regex")
_ID = re.compile(r"[a-z0-9_-]+")


@dataclass(frozen=True)
class TipoEscala:
    id: str
    nome: str
    meta: int
    cor: str = ""
    hachura: bool = False
    silencioso: bool = False
    feriado_vira: str = ""


@dataclass(frozen=True)
class EntradaCiclo:
    tipo: str
    codigo: str
    detalhe: str = ""


@dataclass(frozen=True)
class Regra:
    forma: str
    texto: str
    tipo: str
    codigo: str
    detalhe: str = ""
    dia_seguinte: bool = False
    padrao: re.Pattern = field(compare=False, repr=False, default=None)

    @property
    def exemplo(self) -> str:
        return self.codigo.format(*["Nome"] * self.padrao.groups) if self.forma == "regex" else self.codigo

    def aplicar(self, titulo: str) -> tuple[str, str] | None:
        m = self.padrao.search(titulo)
        if not m:
            return None
        if self.forma != "regex":
            return self.codigo, self.detalhe
        grupos = [g or "" for g in m.groups()]
        return self.codigo.format(*grupos), self.detalhe.format(*grupos)


@dataclass(frozen=True)
class Dia:
    data: date
    tipo: str
    codigo: str
    detalhe: str = ""
    origem: str = "escala"


# A ordem de `tipos` é a prioridade e o mapa de regras só depende do perfil, então
# interpretar um título é um método do perfil: dá para testar sem montar uma Escala.
@dataclass(frozen=True)
class Perfil:
    tipos: tuple[TipoEscala, ...]
    ciclo: tuple[EntradaCiclo, ...]
    ciclo_inicio: date = date(2024, 1, 1)
    regras: tuple[Regra, ...] = ()

    def tipo(self, tid: str | None) -> TipoEscala | None:
        return next((t for t in self.tipos if t.id == tid), None)

    def prioridade(self, tid: str) -> int:
        return next(i for i, t in enumerate(self.tipos) if t.id == tid)

    def metas(self) -> dict[str, int]:
        return {t.id: t.meta for t in self.tipos}

    def hachurados(self) -> frozenset[str]:
        return frozenset(t.id for t in self.tipos if t.hachura)

    def entrada(self, d: date) -> EntradaCiclo:
        return self.ciclo[(d - self.ciclo_inicio).days % len(self.ciclo)]

    def interpretar_titulo(self, titulo: str) -> tuple[Regra, str, str] | None:
        for r in self.regras:
            achou = r.aplicar(titulo or "")
            if achou:
                return r, *achou
        return None


def _texto(d: dict, chave: str, onde: str, obrigatorio: bool = False) -> str:
    v = d.get(chave, "")
    if not isinstance(v, str):
        raise ValueError(_("{onde}: '{chave}' tem de ser texto").format(onde=onde, chave=chave))
    if obrigatorio and not v.strip():
        raise ValueError(_("{onde}: falta '{chave}'").format(onde=onde, chave=chave))
    return v


def _bool(d: dict, chave: str, onde: str) -> bool:
    v = d.get(chave, False)
    if not isinstance(v, bool):
        raise ValueError(_("{onde}: '{chave}' tem de ser true ou false").format(onde=onde, chave=chave))
    return v


def _tipo_ref(d: dict, ids: set[str], onde: str, chave: str = "tipo") -> str:
    tid = _texto(d, chave, onde, obrigatorio=True)
    if tid not in ids:
        raise ValueError(_("{onde}: tipo '{tipo}' não existe em [[tipos]]").format(onde=onde, tipo=tid))
    return tid


def _tabelas(d: dict, chave: str, obrigatorio: bool) -> list[dict]:
    lista = d.get(chave, [])
    if not isinstance(lista, list):
        raise ValueError(_("'{chave}' tem de ser uma lista de tabelas [[{chave}]]").format(chave=chave))
    if obrigatorio and not lista:
        raise ValueError(_("o perfil precisa de pelo menos um [[{chave}]]").format(chave=chave))
    for i, item in enumerate(lista, 1):
        if not isinstance(item, dict):
            raise ValueError(_("{chave} #{i}: tem de ser uma tabela [[{chave}]]").format(chave=chave, i=i))
    return lista


def _tipos(lista: list[dict]) -> tuple[TipoEscala, ...]:
    tipos, vistos = [], set()
    for i, t in enumerate(lista, 1):
        onde = f"tipos #{i}"
        tid = _texto(t, "id", onde, obrigatorio=True)
        if not _ID.fullmatch(tid):
            raise ValueError(_("{onde}: id '{id}' só pode ter a-z, 0-9, _ e -").format(onde=onde, id=tid))
        if tid in vistos:
            raise ValueError(_("{onde}: id '{id}' repetido").format(onde=onde, id=tid))
        vistos.add(tid)
        meta = t.get("meta", 0)
        if not isinstance(meta, int) or isinstance(meta, bool) or meta < 0:
            raise ValueError(_("{onde}: 'meta' tem de ser um inteiro >= 0").format(onde=onde))
        cor = _texto(t, "cor", onde)
        if cor not in CORES:
            validas = ", ".join(repr(c) for c in CORES)
            raise ValueError(
                _("{onde}: cor '{cor}' inválida (use {validas})").format(onde=onde, cor=cor, validas=validas)
            )
        tipos.append(
            TipoEscala(
                tid,
                _texto(t, "nome", onde, obrigatorio=True),
                meta,
                cor,
                _bool(t, "hachura", onde),
                _bool(t, "silencioso", onde),
                _texto(t, "feriado_vira", onde),
            )
        )
    for i, t in enumerate(tipos, 1):
        if t.feriado_vira and t.feriado_vira not in vistos:
            raise ValueError(
                _("tipos #{i}: feriado_vira '{tipo}' não existe em [[tipos]]").format(i=i, tipo=t.feriado_vira)
            )
    return tuple(tipos)


def _regra(r: dict, tipos: dict[str, TipoEscala], onde: str) -> Regra:
    formas = [f for f in FORMAS if f in r]
    if len(formas) != 1:
        raise ValueError(_("{onde}: use exatamente uma de {formas}").format(onde=onde, formas=", ".join(FORMAS)))
    forma = formas[0]
    texto = _texto(r, forma, onde, obrigatorio=True)
    tid = _tipo_ref(r, set(tipos), onde)
    if forma == "regex":
        try:
            padrao = re.compile(texto)
        except re.error as e:
            raise ValueError(_("{onde}: regex inválida ({erro})").format(onde=onde, erro=e)) from None
        codigo = _texto(r, "codigo", onde) or tipos[tid].nome.upper()
    else:
        fim = r"(?!\w)" if forma == "comeca" else ""
        inicio = r"^\s*" if forma == "comeca" else ""
        padrao = re.compile(inicio + re.escape(texto) + fim, re.I)
        codigo = _texto(r, "codigo", onde) or texto.upper()
    detalhe = _texto(r, "detalhe", onde)
    if forma == "regex":
        try:
            codigo.format(*[""] * padrao.groups)
            detalhe.format(*[""] * padrao.groups)
        except (IndexError, KeyError, ValueError):
            raise ValueError(
                _("{onde}: codigo ou detalhe usa um grupo que a regex não tem").format(onde=onde)
            ) from None
    return Regra(forma, texto, tid, codigo, detalhe, _bool(r, "dia_seguinte", onde), padrao)


def perfil_de_dados(d: dict) -> Perfil:
    tipos = _tipos(_tabelas(d, "tipos", True))
    por_id = {t.id: t for t in tipos}
    ciclo_bruto = _tabelas(d, "ciclo", True)
    ciclo = []
    for i, c in enumerate(ciclo_bruto, 1):
        onde = f"ciclo #{i}"
        tid = _tipo_ref(c, set(por_id), onde)
        ciclo.append(
            EntradaCiclo(tid, _texto(c, "codigo", onde) or por_id[tid].nome.upper(), _texto(c, "detalhe", onde))
        )
    inicio = d.get("ciclo_inicio", date(2024, 1, 1))
    if isinstance(inicio, str):
        try:
            inicio = date.fromisoformat(inicio)
        except ValueError:
            raise ValueError(_("ciclo_inicio '{valor}' não é uma data AAAA-MM-DD").format(valor=inicio)) from None
    if not isinstance(inicio, date):
        raise ValueError(_("ciclo_inicio tem de ser uma data AAAA-MM-DD"))
    regras = tuple(_regra(r, por_id, f"regras #{i}") for i, r in enumerate(_tabelas(d, "regras", False), 1))
    return Perfil(tipos, tuple(ciclo), inicio, regras)


def carregar_perfil(caminho: Path, traduzir: bool = False) -> Perfil:
    caminho = Path(caminho)
    try:
        dados = tomllib.loads(caminho.read_text(encoding="utf-8"))
        if traduzir:
            # Só o perfil de exemplo do app: o nome vira também o código mostrado no dia (TRABALHO, WORK).
            for t in dados.get("tipos", []):
                if isinstance(t, dict) and isinstance(t.get("nome"), str) and t["nome"]:
                    t["nome"] = _(t["nome"])
        return perfil_de_dados(dados)
    except ValueError as e:
        raise ValueError(f"{caminho}: {e}") from None


def _str(v: str) -> str:
    return '"' + v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def perfil_para_toml(p: Perfil) -> str:
    linhas = [f"ciclo_inicio = {_str(p.ciclo_inicio.isoformat())}"]
    for t in p.tipos:
        linhas += ["", "[[tipos]]", f"id = {_str(t.id)}", f"nome = {_str(t.nome)}", f"meta = {t.meta}"]
        if t.cor:
            linhas.append(f"cor = {_str(t.cor)}")
        if t.hachura:
            linhas.append("hachura = true")
        if t.silencioso:
            linhas.append("silencioso = true")
        if t.feriado_vira:
            linhas.append(f"feriado_vira = {_str(t.feriado_vira)}")
    for c in p.ciclo:
        linhas += ["", "[[ciclo]]", f"tipo = {_str(c.tipo)}", f"codigo = {_str(c.codigo)}"]
        if c.detalhe:
            linhas.append(f"detalhe = {_str(c.detalhe)}")
    for r in p.regras:
        linhas += [
            "",
            "[[regras]]",
            f"{r.forma} = {_str(r.texto)}",
            f"tipo = {_str(r.tipo)}",
            f"codigo = {_str(r.codigo)}",
        ]
        if r.detalhe:
            linhas.append(f"detalhe = {_str(r.detalhe)}")
        if r.dia_seguinte:
            linhas.append("dia_seguinte = true")
    return "\n".join(linhas) + "\n"


POS_TRABALHO = TipoEscala("pos", N_("Pós-trabalho"), 45)

# O dia depois de um turno de 24 horas é de descanso, não de folga inteira.
CICLOS: dict[str, tuple[str, ...]] = {
    "5x2": ("trabalho",) * 5 + ("folga",) * 2,
    "6x1": ("trabalho",) * 6 + ("folga",),
    "12x36": ("trabalho", "folga"),
    "24x48": ("trabalho", "pos", "folga"),
}


def perfil_ciclo(base: Perfil, ciclo: str, inicio: date, metas: dict[str, int] | None = None) -> Perfil:
    sequencia = CICLOS[ciclo]
    tipos = list(base.tipos)
    ids = {t.id for t in tipos}
    if "pos" in sequencia and "pos" not in ids:
        pos = replace(POS_TRABALHO, nome=_(POS_TRABALHO.nome))
        tipos.insert(next((i for i, t in enumerate(tipos) if t.id == "trabalho"), len(tipos)), pos)
    tipos = [replace(t, meta=int(metas[t.id])) if metas and t.id in metas else t for t in tipos]
    por_id = {t.id: t for t in tipos}
    entradas = tuple(EntradaCiclo(tid, por_id[tid].nome.upper()) for tid in sequencia)
    return Perfil(tuple(tipos), entradas, inicio, base.regras)


def pascoa(ano: int) -> date:
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = (h + l - 7 * m + 114) % 31 + 1
    return date(ano, mes, dia)


def feriados_nacionais(ano: int, incluir_facultativos: bool = True) -> dict[date, str]:
    p = pascoa(ano)
    f = {
        date(ano, 1, 1): _("Confraternização Universal"),
        p - timedelta(days=2): _("Sexta-feira Santa"),
        date(ano, 4, 21): _("Tiradentes"),
        date(ano, 5, 1): _("Dia do Trabalho"),
        date(ano, 9, 7): _("Independência"),
        date(ano, 10, 12): _("Nossa Senhora Aparecida"),
        date(ano, 11, 2): _("Finados"),
        date(ano, 11, 15): _("Proclamação da República"),
        date(ano, 11, 20): _("Consciência Negra"),
        date(ano, 12, 25): _("Natal"),
    }
    if incluir_facultativos:
        f[p - timedelta(days=48)] = _("Carnaval")
        f[p - timedelta(days=47)] = _("Carnaval")
        f[p + timedelta(days=60)] = _("Corpus Christi")
    return f


class Escala:
    def __init__(self, perfil: Perfil, feriados_facultativos: bool = True, usar_feriados: bool = True):
        self.perfil = perfil
        self.feriados_facultativos = feriados_facultativos
        self.usar_feriados = usar_feriados
        self.agenda: dict[date, list[tuple[str, str, str]]] = {}
        self.ajustes: dict[date, str] = {}
        self._feriados: dict[int, dict[date, str]] = {}

    def tipo(self, tid: str | None) -> TipoEscala | None:
        return self.perfil.tipo(tid)

    def definir_agenda(self, eventos: list[tuple[date, str]]) -> None:
        self.agenda = {}
        for data, titulo in eventos:
            r = self.perfil.interpretar_titulo(titulo)
            if not r:
                continue
            regra, codigo, detalhe = r
            self.agenda.setdefault(data, []).append((regra.tipo, codigo, detalhe))
            if regra.dia_seguinte:
                self.agenda.setdefault(data + timedelta(days=1), []).append((regra.tipo, codigo, detalhe))

    def feriado(self, d: date) -> str | None:
        if not self.usar_feriados:
            return None
        if d.year not in self._feriados:
            self._feriados[d.year] = feriados_nacionais(d.year, self.feriados_facultativos)
        return self._feriados[d.year].get(d)

    def dia(self, d: date) -> Dia:
        ajuste = self.perfil.tipo(self.ajustes.get(d))
        if ajuste:
            return Dia(d, ajuste.id, ajuste.nome.upper(), _("ajuste manual"), "manual")
        if d in self.agenda:
            tipo, codigo, detalhe = min(self.agenda[d], key=lambda r: self.perfil.prioridade(r[0]))
            return Dia(d, tipo, codigo, detalhe, "agenda")
        e = self.perfil.entrada(d)
        vira = self.perfil.tipo(e.tipo).feriado_vira
        if vira:
            nome = self.feriado(d)
            if nome:
                return Dia(d, vira, _("FERIADO"), nome, "feriado")
        return Dia(d, e.tipo, e.codigo, e.detalhe, "escala")

    def intervalo(self, inicio: date, fim: date) -> list[Dia]:
        return [self.dia(inicio + timedelta(days=i)) for i in range((fim - inicio).days + 1)]


def inicio_semana(d: date) -> date:
    return d - timedelta(days=d.weekday())


def semana(d: date) -> list[date]:
    s = inicio_semana(d)
    return [s + timedelta(days=i) for i in range(7)]
