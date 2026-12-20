from datetime import date

import pytest

from waytempo.integracoes import coleta, git_estudos, github


@pytest.fixture
def sem(monkeypatch):
    chamadas = []

    def usar(*faltando):
        def tem(binario):
            return binario not in faltando

        def rodar(cmd, *a, **k):
            chamadas.append(cmd)
            raise AssertionError(f"não devia rodar {cmd}")

        for mod in (git_estudos, github):
            monkeypatch.setattr(mod, "tem", tem)
            monkeypatch.setattr(mod, "rodar", rodar)
        return chamadas

    return usar


def test_sem_git_nada_roda(tmp_path, sem):
    chamadas = sem("git", "gh")
    (tmp_path / ".git").mkdir()
    assert not git_estudos.disponivel()
    assert git_estudos.enviar(tmp_path) is None
    assert git_estudos.puxar(tmp_path) is None
    assert not git_estudos.tem_remoto(tmp_path)
    git_estudos.garantir_identidade(tmp_path)
    ok, msg = git_estudos.criar(tmp_path / "Estudos")
    assert not ok and "Git" in msg
    assert not (tmp_path / "Estudos").exists()
    assert chamadas == []


def test_sem_gh_criar_repo_recusa_antes_de_mexer_na_pasta(tmp_path, sem):
    chamadas = sem("gh")
    ok, msg = git_estudos.criar(tmp_path / "Estudos")
    assert not ok and "GitHub CLI" in msg
    assert not (tmp_path / "Estudos").exists()
    assert not github.disponivel()
    assert chamadas == []


def test_coleta_sem_gh_avisa_e_segue(sem, monkeypatch):
    sem("gh")
    monkeypatch.setattr(coleta.exercism, "token", lambda: None)
    r = coleta.coletar(None, (date(2027, 1, 1), date(2027, 1, 31)), {1: "eu/projeto"}, usar_agenda=False)
    assert r.commits == [] and len(r.avisos) == 1


def test_enviar_pela_linha_de_comando_sem_git(monkeypatch, sem):
    from waytempo import app

    sem("git", "gh")

    class Falso:
        config = {"sync": {"ativo": True}}
        pasta_estudos = None

    monkeypatch.setattr(app, "_servico", lambda: Falso())
    assert app._cli(["--enviar"]) == 0


@pytest.mark.parametrize("tem_obsidian", [True, False])
def test_abrir_nota_usa_obsidian_so_se_instalado(tmp_path, monkeypatch, tem_obsidian):
    from waytempo.integracoes import ferramentas

    soltos = []
    monkeypatch.setattr(ferramentas, "abre_obsidian", lambda: tem_obsidian)
    monkeypatch.setattr(ferramentas, "soltar", lambda cmd, *a, **k: soltos.append(cmd))
    nota = tmp_path / "Anotações" / "aula.md"
    ferramentas.abrir_nota(tmp_path / "Anotações", nota)
    assert len(soltos) == 1 and soltos[0][0] == "xdg-open"
    if tem_obsidian:
        assert soltos[0][1].startswith("obsidian://open?path=")
    else:
        assert soltos[0][1] == str(nota)


@pytest.mark.parametrize("faltando", ["git", "gh"])
def test_passo_do_repositorio_some_sem_git_ou_gh(tmp_path, monkeypatch, faltando):
    from waytempo.ui import boas_vindas

    monkeypatch.setattr(git_estudos, "tem", lambda b: b != faltando)
    monkeypatch.setattr(boas_vindas, "tem", lambda b: b != faltando)

    class Servico:
        estado = type("E", (), {"minutos": {}, "concluidos": set()})()
        config = {"geral": {}, "escala": {"agenda_ativa": False}}
        agenda_status = ""
        pasta_estudos = tmp_path

    assert "repo" not in [p[2] for p in boas_vindas.passos_iniciais(Servico())]
