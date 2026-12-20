import zipfile
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from waytempo.config import Config, dump_toml
from waytempo.integracoes import agenda, backup
from waytempo.integracoes.coleta import Resultado

HOJE = date(2027, 3, 16)


@pytest.fixture
def servico(tmp_path, monkeypatch):
    monkeypatch.setattr("waytempo.servico.DIR_DADOS", tmp_path / "dados")
    monkeypatch.setattr("waytempo.servico.ARQ_ESCALA", Path(__file__).parent / "dados" / "escala.toml")
    est = tmp_path / "Estudos"
    cfg = tmp_path / "config.toml"
    cfg.write_text(
        '[geral]\ninicio = "2027-03-01"\nmaquina = "teste"\n[pastas]\n'
        + "".join(
            f'{k} = "{est / v}"\n'
            for k, v in (
                ("estudos", ""),
                ("anotacoes", "Anotações"),
                ("materiais", "Materiais"),
                ("certificados", "Certificados"),
                ("backups", "Backups"),
                ("projetos", "Projetos"),
            )
        )
    )
    from waytempo.servico import Servico

    return Servico(Config(cfg), hoje=lambda: HOJE, agora=lambda: datetime(2027, 3, 16, 20, tzinfo=UTC))


def test_config_preenche_padroes_e_round_trip(tmp_path):
    arq = tmp_path / "c.toml"
    c = Config(arq)
    assert c["metas"] == {}
    c.definir("metas", "posto", 75)
    assert Config(arq)["metas"]["posto"] == 75
    assert "[atalhos]" in dump_toml(c.dados)


def test_config_invalida_vira_padrao(tmp_path):
    arq = tmp_path / "c.toml"
    arq.write_text("isso [não é toml")
    c = Config(arq)
    assert c["pomodoro"]["foco"] == 25
    assert (tmp_path / "c.toml.invalido").exists()


def test_perfil_padrao_sem_escala_toml(servico, tmp_path, monkeypatch):
    monkeypatch.setattr("waytempo.servico.ARQ_ESCALA", tmp_path / "nao-existe.toml")
    from waytempo.servico import Servico

    s = Servico(servico.config, hoje=lambda: HOJE)
    assert [t.id for t in s.perfil.tipos] == ["indisponivel", "ferias", "folga", "trabalho"]
    assert s.escala().dia(HOJE).tipo == "trabalho"


@pytest.mark.parametrize("texto", ["isso [não é toml", "regras = [1]\n", '[[tipos]]\nid = "a"\nnome = "A"\n'])
def test_escala_invalida_cai_no_padrao(servico, tmp_path, monkeypatch, texto):
    arq = tmp_path / "escala.toml"
    arq.write_text(texto)
    monkeypatch.setattr("waytempo.servico.ARQ_ESCALA", arq)
    from waytempo.servico import Servico

    s = Servico(servico.config, hoje=lambda: HOJE)
    assert [t.id for t in s.perfil.tipos] == ["indisponivel", "ferias", "folga", "trabalho"]
    assert s.erro_escala and "escala.toml" in s.erro_escala
    assert servico.erro_escala is None


def test_metas_da_config_sobrescrevem_o_perfil(servico):
    servico.config.definir("metas", "posto", 75)
    servico.config.definir("metas", "sumiu", 10)
    assert servico.metas_tipo() == {"posto": 75}
    servico.mudou()
    assert servico.estado.planejador.dia(HOJE).meta == 75
    assert servico.estado.planejador.dia(date(2027, 3, 20)).meta == 15


def test_ajuste_de_dia_grava_o_id(servico):
    servico.ajustar_dia(HOJE, "ferias")
    assert servico.estado.escala.dia(HOJE).tipo == "ferias"
    servico.ajustar_dia(HOJE, None)
    assert servico.estado.escala.dia(HOJE).tipo == "posto"


def test_compra_desconta_moedas_e_recusa_sem_saldo(servico):
    assert servico.comprar("dia_livre", date(2027, 3, 20)) == "Faltam 5 moedas."
    for i in range(4):
        servico.registrar_foco(datetime(2027, 3, 15, 10 + i, tzinfo=UTC), 25 * 60)
    antes = servico.estado.moedas
    assert servico.comprar("meia_meta", date(2027, 3, 18)) is None
    assert servico.estado.moedas == antes - 10
    assert servico.estado.planejador.dia(date(2027, 3, 18)).meta == 30


def test_dia_livre_sem_custo_zera_meta_e_nao_gasta_moedas(servico):
    assert servico.estado.planejador.dia(date(2027, 3, 20)).meta > 0
    moedas = servico.estado.moedas
    assert servico.liberar_dia(date(2027, 3, 20)) is None
    e = servico.estado
    dm = e.planejador.dia(date(2027, 3, 20))
    assert dm.meta == 0 and "dia_livre" in dm.itens
    assert e.moedas == moedas
    assert e.planejador.dias_livres_na_semana(date(2027, 3, 20)) == 0
    assert servico.liberar_dia(date(2027, 3, 20)) is not None
    assert servico.liberar_dia(date(2027, 3, 20), False) is None
    assert servico.estado.planejador.dia(date(2027, 3, 20)).meta > 0


def test_dia_livre_sem_custo_recusa_passado(servico):
    assert servico.liberar_dia(date(2027, 3, 15)) is not None
    assert servico.estado.planejador.dia(HOJE).meta >= 0


def test_anotacao_so_da_xp_com_texto_proprio(servico):
    t = servico.curriculo.topico("sinapse-dev/git-1")
    modelo = servico.modelo_anotacao(t)
    servico.salvar_anotacao(t, modelo + "uma\nduas\n")
    assert "sinapse-dev/git-1" not in servico.estado.anotacao_bonus
    servico.salvar_anotacao(t, modelo + "uma\nduas\ntrês\nquatro\ncinco\n")
    assert "sinapse-dev/git-1" in servico.estado.anotacao_bonus
    assert servico.caminho_anotacao(t).read_text().endswith("cinco\n")


def test_aplicar_coleta_sem_duplicar_e_requisitos_automaticos(servico):
    servico.vincular_repo(0, "eu/projeto")
    r = Resultado(
        commits=[
            {"repo": "eu/projeto", "sha": f"s{i}", "data": "2027-03-10T12:00:00Z", "mensagem": "m"} for i in range(15)
        ],
        exercicios=[
            {"id": "exercism:typescript/two-fer", "fonte": "exercism", "titulo": "Two Fer", "dificuldade": "easy"}
        ],
        readme={"eu/projeto": True},
    )
    novidades = servico.aplicar(r)
    servico.aplicar(r)
    e = servico.estado
    assert len(e.commits) == 15 and len(e.exercicios) == 1
    assert {"sinapse-dev/f0-repo", "sinapse-dev/f0-commits", "sinapse-dev/f0-readme"} <= e.requisitos[0]
    assert any(n.startswith("requisito do projeto: ") for n in novidades)


def test_ics_dia_inteiro_e_multiplos_dias():
    ics = b"""BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:1
DTSTART;VALUE=DATE:20270320
DTEND;VALUE=DATE:20270321
SUMMARY:Bia\xe2\x86\x92
END:VEVENT
BEGIN:VEVENT
UID:2
DTSTART;VALUE=DATE:20270401
DTEND;VALUE=DATE:20270404
SUMMARY:VIAG
END:VEVENT
END:VCALENDAR
"""
    ev = agenda.eventos_do_ics(ics, date(2027, 3, 1), date(2027, 4, 30))
    assert (date(2027, 3, 20), "Bia→") in ev
    assert [d for d, t in ev if t == "VIAG"] == [date(2027, 4, 1), date(2027, 4, 2), date(2027, 4, 3)]


def test_backup_e_importacao(tmp_path):
    est = tmp_path / "Estudos"
    (est / "sync").mkdir(parents=True)
    (est / "sync" / "pc.jsonl").write_text('{"x": 1}\n')
    (est / "Anotações").mkdir()
    (est / "Anotações" / "a.md").write_text("nota")
    arq = backup.criar(est, tmp_path / "bk")
    with zipfile.ZipFile(arq) as z:
        assert set(z.namelist()) == {"sync/pc.jsonl", "Anotações/a.md"}
    outro = tmp_path / "Outro"
    assert backup.importar(arq, outro) == 2
    assert (outro / "Anotações" / "a.md").read_text() == "nota"
    assert len(list((outro / "sync").glob("importado-*.jsonl"))) == 1
    for i in range(10):
        (tmp_path / "bk" / f"waytempo-2027-01-{i + 10:02d}-0000.zip").write_bytes(b"")
    backup.limpar_antigos(tmp_path / "bk", 3)
    assert len(list((tmp_path / "bk").glob("waytempo-*.zip"))) == 3


def test_backup_recusa_caminhos_fora_da_pasta(tmp_path):
    arq = tmp_path / "mal.zip"
    with zipfile.ZipFile(arq, "w") as z:
        z.writestr("../fora.txt", "x")
        z.writestr("Anotações/../../fora2.txt", "x")
    assert backup.importar(arq, tmp_path / "E") == 0
    assert not (tmp_path / "fora.txt").exists()


def test_url_publica_do_google_e_recusada():
    assert "secreto" in agenda.problema_url("https://calendar.google.com/calendar/ical/x%40gmail.com/public/basic.ics")
    assert agenda.problema_url("https://calendar.google.com/calendar/ical/x%40gmail.com/private-abc/basic.ics") is None
    assert agenda.problema_url("https://exemplo.com/agenda") is not None


def test_tempo_manual_conta_e_pode_ser_apagado(servico):
    from datetime import datetime, timedelta

    s = servico
    dia = s.hoje()
    fim = datetime(dia.year, dia.month, dia.day, 10, 0).astimezone()
    s.registrar_foco(fim - timedelta(minutes=29), 29 * 60, "sinapse-dev/cs50-s0", "manual")
    assert s.estado.minutos[dia] == 29
    assert s.estado.minutos_topico["sinapse-dev/cs50-s0"] == 29
    ev = s.focos_do_dia(dia)[0]
    assert ev.dados["tipo"] == "manual"
    s.remover_foco(ev.id)
    assert s.estado.minutos[dia] == 0
    assert s.estado.minutos_topico["sinapse-dev/cs50-s0"] == 0
    assert s.focos_do_dia(dia) == []


def test_posicao_do_video_e_onde_parei(servico):
    s = servico
    s.salvar_posicao("sinapse-dev/cs50-s2", "h5Gc1n8ZuU8", 1745.6)
    s.salvar_posicao("sinapse-dev/cs50-s2", "vdCJU-1mB-A", 300)
    p = s.estado.posicoes["sinapse-dev/cs50-s2"]
    assert p["video"] == "vdCJU-1mB-A" and p["videos"]["h5Gc1n8ZuU8"] == 1745.6
    s.salvar_posicao("git-2", texto=" cap. 2.3 ")
    assert s.estado.posicoes["git-2"]["texto"] == "cap. 2.3"


def test_nota_existente_nao_e_sobrescrita_e_resumo_vai_pro_fim(servico):
    s = servico
    t = s.curriculo.topico("sinapse-dev/cs50-s0")
    p = s.caminho_anotacao(t)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("# minha nota\nlinha minha\n", encoding="utf-8")
    assert s.garantir_nota(t).read_text(encoding="utf-8") == "# minha nota\nlinha minha\n"
    s.anexar_resumo(t, "Binário usa posição.")
    texto = p.read_text(encoding="utf-8")
    assert (
        texto.startswith("# minha nota\nlinha minha")
        and "## Resumo de" in texto
        and texto.rstrip().endswith("Binário usa posição.")
    )


def test_nota_nova_usa_o_modelo_e_xp_vem_do_arquivo(servico):
    s = servico
    t = s.curriculo.topico("sinapse-dev/cs50-s1")
    p = s.garantir_nota(t)
    assert p.read_text(encoding="utf-8") == s.modelo_anotacao(t)
    assert not s.checar_nota(t)
    p.write_text(s.modelo_anotacao(t) + "\n".join(f"ideia {i}" for i in range(5)), encoding="utf-8")
    assert s.checar_nota(t)
    assert t.id in s.estado.anotacao_bonus
    assert not s.checar_nota(t)


def test_nota_antiga_ganha_nome_legivel_sem_titulo_repetido(servico):
    s = servico
    t = s.curriculo.topico("sinapse-dev/cs50-s0")
    pasta = s.config.pasta("anotacoes") / "Fase 0 - Fundamentos"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "semana-0-scratch.md").write_text(
        "# Semana 0 · Scratch\n\n- [Aula](u)\n\n## O que aprendi\nbinário\n", encoding="utf-8"
    )
    p = s.caminho_anotacao(t)
    assert p.name == "Semana 0 · Scratch.md"
    assert not (pasta / "semana-0-scratch.md").exists()
    assert p.read_text(encoding="utf-8") == "- [Aula](u)\n\n## O que aprendi\nbinário\n"
    assert not s.modelo_anotacao(t).startswith("#")


def test_ler_mmss():
    import pytest

    from waytempo.ui.estudo import ler_mmss, mmss

    assert ler_mmss("32:13") == 1933 and ler_mmss("1:05:00") == 3900 and ler_mmss("90") == 90
    assert mmss(3900) == "1:05:00"
    for ruim in ("1:75", "a:b", "", "-1:00"):
        with pytest.raises(ValueError):
            ler_mmss(ruim)


def test_pasta_vazia_da_rota_mantem_caminhos(servico, tmp_path):
    t = servico.curriculo.topico("sinapse-dev/git-1")
    est = tmp_path / "Estudos"
    assert (
        servico.caminho_anotacao(t).parent
        == est / "Anotações" / f"Fase {t.fase} - {servico.curriculo.fase(t.fase).nome}"
    )
    assert servico.material(t, "a.pdf") == est / "Materiais" / f"Fase {t.fase}" / "a.pdf"


def test_rota_sem_pasta_usa_subpasta_com_o_id(servico, tmp_path):
    from dataclasses import replace

    servico.curriculo = replace(servico.curriculo, pasta="sinapse-dev")
    t = servico.curriculo.topico("sinapse-dev/git-1")
    est = tmp_path / "Estudos"
    assert servico.caminho_anotacao(t).parent.parent == est / "Anotações" / "sinapse-dev"
    assert servico.material(t, "a.pdf") == est / "Materiais" / "sinapse-dev" / f"Fase {t.fase}" / "a.pdf"


def test_pasta_do_projeto_usa_chave_da_fase_na_config(servico, tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    servico.vincular_repo(2, "eu/api", str(proj))
    assert Config(servico.config.arquivo)["projetos"] == {"sinapse-dev/fase-2": str(proj)}
    assert '"sinapse-dev/fase-2"' in dump_toml(servico.config.dados)
    assert servico.pasta_projeto(2) == proj and servico.pasta_projeto(1) is None


def test_ajuste_em_lote_grava_um_evento_por_dia_e_avisa_uma_vez(servico):
    avisos = []
    servico.ouvir(lambda: avisos.append(1))
    dias = [date(2027, 3, 10), date(2027, 3, 18), date(2027, 3, 19)]
    antes = len(servico.registro.todos("escala_ajuste"))
    assert servico.ajustar_dias(dias, "ferias") == 3
    assert len(servico.registro.todos("escala_ajuste")) == antes + 3
    assert len(avisos) == 1
    assert [servico.estado.escala.dia(d).tipo for d in dias] == ["ferias"] * 3
    assert servico.ajustar_dias(dias, "ferias") == 0
    assert len(avisos) == 1
    assert servico.ajustar_dias(dias[:2], None) == 2
    assert servico.estado.escala.dia(dias[0]).tipo != "ferias"
    assert servico.estado.escala.dia(dias[2]).tipo == "ferias"
    assert dias[0] not in servico.estado.escala.ajustes
