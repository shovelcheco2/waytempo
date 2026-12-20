from pathlib import Path

from scripts.rotas import ciu

DADOS = Path(__file__).resolve().parent / "dados" / "rotas"


def test_ciu_subsecoes_viram_topicos_com_links_e_exercicios():
    sec = ciu.secoes((DADOS / "ciu" / "trecho.md").read_text(encoding="utf-8"))
    blocos = ciu.blocos("Data Structures", sec["Data Structures"], "sub")
    assert [t for t, _ in blocos] == ["Stack", "Queue"]
    itens, exercicios = ciu.itens(blocos[1][1])
    assert [i.tipo for i in itens] == ["video", "artigo", "yt"]
    assert itens[2].yt == "D6gu-_tmEpQ"
    assert exercicios == 3
    _, ex_stack = ciu.itens(blocos[0][1])
    assert ex_stack == 0


def test_ciu_horas_somam_youtube_medido_e_estimam_o_resto():
    sec = ciu.secoes((DADOS / "ciu" / "trecho.md").read_text(encoding="utf-8"))
    _, linhas = ciu.blocos("Data Structures", sec["Data Structures"], "sub")[1]
    t = ciu.topico("Queue", linhas, {"videos": {"D6gu-_tmEpQ": 1800}, "listas": {}}, set())
    assert t["videos"] == [{"yt": "D6gu-_tmEpQ", "titulo": "[Review] Queues in 3 minutes", "idioma": "en"}]
    assert t["horas"] == round(
        0.5 + ciu.ESTIMATIVA["video"] + ciu.ESTIMATIVA["artigo"] + 3 * ciu.ESTIMATIVA["exercicio"], 1
    )
    assert "estimadas" in t["nota"]


def test_ciu_playlist_sem_duracao_usa_numero_de_videos():
    sec = ciu.secoes((DADOS / "ciu" / "trecho.md").read_text(encoding="utf-8"))
    itens, _ = ciu.itens(sec["Final Review"])
    lista = itens[0]
    assert (lista.tipo, lista.aulas, lista.lista) == ("playlist", 23, "PLmVb1OknmNJuC5POdcDv5oCS7_OUkDgpj")
    assert [i.tipo for i in itens[-2:]] == ["curso", "curso"]


def test_ciu_ids_repetidos_ganham_sufixo():
    usados: set[str] = set()
    a = ciu.topico("Trees", [], {"videos": {}, "listas": {}}, usados)
    b = ciu.topico("Trees", [], {"videos": {}, "listas": {}}, usados)
    assert (a["id"], b["id"]) == ("trees", "trees-2")
    assert a["horas"] == 0.5


def test_ciu_aula_de_playlist_ja_contada_nao_soma_de_novo():
    linhas = [
        "- [ ] [MIT (23 videos)](https://www.youtube.com/playlist?list=PLx)",
        "- [ ] [Aula 1](https://www.youtube.com/watch?v=abc123def45&list=PLx&index=1)",
        "- [ ] [Outro](https://www.youtube.com/watch?v=zzz999zzz99)",
    ]
    t = ciu.topico(
        "Seg", linhas, {"videos": {"abc123def45": 3600, "zzz999zzz99": 1800}, "listas": {"PLx": 36000}}, set()
    )
    assert t["horas"] == 10.5
    assert [v["yt"] for v in t["videos"]] == ["zzz999zzz99"]
