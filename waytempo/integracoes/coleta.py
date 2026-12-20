from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from gettext import gettext as _

from . import agenda, chaveiro, exercism, github


@dataclass
class Resultado:
    agenda: list[tuple[date, str]] | None = None
    agenda_status: str = ""
    commits: list[dict] = field(default_factory=list)
    exercicios: list[dict] = field(default_factory=list)
    readme: dict[str, bool] = field(default_factory=dict)
    ci: dict[str, bool] = field(default_factory=dict)
    avisos: list[str] = field(default_factory=list)


def coletar(cache_agenda, janela: tuple[date, date], repos: dict[int, str], usar_agenda: bool) -> Resultado:
    r = Resultado()
    if usar_agenda:
        url = chaveiro.ler("agenda_ics")
        r.agenda, r.agenda_status = agenda.carregar(url, cache_agenda, *janela)
        if url and r.agenda_status != agenda.atualizada():
            r.avisos.append(_("Agenda: {status}").format(status=r.agenda_status))
    else:
        r.agenda, r.agenda_status = [], _("desligada")
    if repos:
        if github.disponivel():
            for repo in set(repos.values()):
                for c in github.commits(repo):
                    r.commits.append({"repo": repo, **c})
                r.readme[repo] = github.tem_readme(repo)
                r.ci[repo] = github.ci_verde(repo)
        else:
            r.avisos.append(_("GitHub CLI (gh) ausente ou sem login: commits não foram lidos."))
    tk = exercism.token()
    if tk:
        try:
            sols = exercism.solucoes(tk)
            trilhas = {((s.get("track") or {}).get("slug") or "") for s in sols} - {""}
            dific = {}
            for tr in trilhas:
                for ex in exercism.exercicios(tr, tk):
                    dific[(tr, ex["slug"])] = ex.get("difficulty", "easy")
            for s in sols:
                n = exercism.normalizar(s, dific)
                if n:
                    r.exercicios.append(n)
        except Exception:
            r.avisos.append(_("Exercism fora do ar: tento de novo mais tarde."))
    return r
