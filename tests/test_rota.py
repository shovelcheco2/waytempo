from datetime import date, datetime
from pathlib import Path

import pytest

from waytempo.core import conquistas
from waytempo.core.escala import Escala, carregar_perfil
from waytempo.core.estado import Estado
from waytempo.core.eventos import Registro
from waytempo.core.trilha import Curriculo

PERFIL = carregar_perfil(Path(__file__).parent / "dados" / "escala.toml")

REAL = Path(__file__).resolve().parent.parent / "data" / "trilha"
FASE = 'id = {id}\nnome = "F{id}"\n[[trilhas]]\nid = "t{id}"\nnome = "T"\n[[trilhas.topicos]]\nid = "x{id}"\ntitulo = "X"\nhoras = 1\n'
CHEFAO = '[chefao]\nnome = "C"\nrequisitos = [{ id = "r1", titulo = "R" }]\n'


SEG = date(2027, 3, 8)


def estado(pasta, cur, eventos=()):
    reg = Registro(pasta / "sync", "teste")
    for tipo, dados in eventos:
        reg.adicionar(tipo, dados, datetime(2027, 3, 8, 20).astimezone())
    return Estado(reg, cur, Escala(PERFIL), SEG, datetime(2027, 3, 8, 23).astimezone(), SEG)


def rota(tmp_path, cabeca='id = "r"\n', fases=None):
    tmp_path.mkdir(exist_ok=True)
    (tmp_path / "rota.toml").write_text(cabeca)
    for i, f in enumerate(fases or (FASE.format(id=0),)):
        (tmp_path / f"fase-{i}.toml").write_text(f)
    return tmp_path


def test_rota_minima_usa_padroes(curriculo):
    assert curriculo.nome == "teste" and curriculo.pasta == "teste"
    assert curriculo.banco_desde_fase is None
    assert curriculo.repositorios == {} and curriculo.cursos == () and curriculo.conquistas == []
    assert [f.curto for f in curriculo.fases] == [f.nome for f in curriculo.fases]


def test_rota_real_traz_valores_da_trilha():
    c = Curriculo.carregar(REAL)
    assert c.pasta == "" and c.banco_desde_fase == 2
    assert sorted(c.repositorios) == [0, 1, 2, 3, 4, 5]
    assert c.repositorios[0] == "cs50-projeto-final"
    assert [x.id for x in c.cursos] == ["cs50x", "exercism", "skillbuilder", "nextjs"]
    assert len(c.conquistas) == 8
    assert {x.metrica for x in c.conquistas if x.metrica.startswith("requisito:")} == {
        "requisito:sinapse-dev/f2-docker",
        "requisito:sinapse-dev/f4-deploy",
        "requisito:sinapse-dev/f4-ccp",
    }


def test_valores_migrados_da_trilha_pessoal():
    c = Curriculo.carregar(REAL)
    assert c.repositorios == {
        0: "cs50-projeto-final",
        1: "reescrita-ts",
        2: "api",
        3: "front",
        4: "infra-aws",
        5: "servico-go",
    }
    assert [(x.id, x.url) for x in c.cursos] == [
        ("cs50x", "https://cs50.harvard.edu/x/"),
        ("exercism", "https://exercism.org/tracks/typescript"),
        ("skillbuilder", "https://skillbuilder.aws/"),
        ("nextjs", "https://nextjs.org/learn"),
    ]
    assert [(x.id, x.metrica, x.alvo, x.raridade, x.icone, x.secreta) for x in c.conquistas] == [
        ("git-mestre", "trilha:git", 1.0, "rara", "branch", False),
        ("bandit-20", "trilha:terminal", 1.0, "rara", "terminal", False),
        ("cs50", "trilha:cs50", 1.0, "epica", "diploma", False),
        ("api-no-ar", "requisito:sinapse-dev/f2-docker", 1.0, "epica", "servidor", False),
        ("chefao-0", "chefao:0", 1.0, "epica", "escudo", False),
        ("deploy-aws", "requisito:sinapse-dev/f4-deploy", 1.0, "lendaria", "nuvem", False),
        ("certificado-aws", "requisito:sinapse-dev/f4-ccp", 1.0, "lendaria", "diploma", False),
        ("go", "chefao:5", 1.0, "lendaria", "escudo", False),
    ]
    assert [f.curto for f in c.fases] == ["Fundamentos", "JS · TS", "Back-end", "Front-end", "AWS", "Go"]


def test_conquista_da_rota_com_id_generico_e_recusada():
    genericas = conquistas.carregar(REAL.parent / "conquistas.toml")
    da_rota = Curriculo.carregar(REAL).conquistas
    with pytest.raises(ValueError, match="conquista repetida"):
        conquistas.juntar(genericas, da_rota + [genericas[0]])


@pytest.mark.parametrize(
    "cabeca, erro",
    [
        ('id = "r"\nbanco_desde_fase = 3\n', "banco_desde_fase"),
        ('id = "r"\n[repositorios]\n7 = "x"\n', "repositório"),
        ('id = "r"\n' + '[[cursos]]\nid = "a"\nnome = "A"\nurl = "https://a"\n' * 2, "curso"),
    ],
)
def test_rota_invalida_e_recusada(tmp_path, cabeca, erro):
    with pytest.raises(ValueError, match=erro):
        Curriculo.carregar(rota(tmp_path, cabeca))


def test_fase_sem_chefao_conclui_pelo_progresso(tmp_path):
    cur = Curriculo.carregar(rota(tmp_path / "rota", fases=(FASE.format(id=0), FASE.format(id=1) + CHEFAO)))
    assert cur.fase(0).chefao is None
    e = estado(tmp_path, cur)
    assert e.fase_atual() == 0 and e.vida_chefao(0) == 0
    e = estado(tmp_path / "b", cur, [("topico_concluido", {"topico": "r/x0"})])
    assert e.fase_atual() == 1
    m = e.metricas()
    assert "chefao:0" not in m and m["chefao:1"] == 0 and m["fase:0"] == 1
    assert [g for g in e.ganhos() if g.origem == "chefao"] == []
