#!/usr/bin/env python3
import os
import random
import sys
import tempfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

saida = Path(sys.argv[1] if len(sys.argv) > 1 else RAIZ / "docs" / "capturas")
tema = sys.argv[2] if len(sys.argv) > 2 else "escuro"
ROTA = sys.argv[3] if len(sys.argv) > 3 else "universidade-livre"
tmp = Path(tempfile.mkdtemp(prefix="waytempo-demo-"))
os.environ["XDG_CONFIG_HOME"] = str(tmp / "config")
os.environ["XDG_DATA_HOME"] = str(tmp / "data")
estudos = tmp / "Estudos"
(tmp / "config" / "waytempo").mkdir(parents=True)
HOJE = date(2027, 3, 16)
INICIO = date(2027, 1, 4)
(tmp / "config" / "waytempo" / "config.toml").write_text(
    f'[geral]\ninicio = "{INICIO.isoformat()}"\nmaquina = "demo"\nboas_vindas = true\nrota = "{ROTA}"\n\n[pastas]\n'
    + "".join(
        f'{k} = "{estudos / v}"\n'
        for k, v in (
            ("estudos", ""),
            ("anotacoes", "Anotações"),
            ("materiais", "Materiais"),
            ("certificados", "Certificados"),
            ("backups", "Backups"),
            ("projetos", "Projetos"),
        )
    )
    + "\n[sync]\nativo = false\nbackup_semanal = false\n\n[notificacoes]\nativas = false\n"
)
# Perfil de demonstração com plantão, para as capturas mostrarem hachura, coberturas e códigos da agenda.
ESCALA = (
    """
[[tipos]]
id = "indisponivel"
nome = "Indisponível"
meta = 0

[[tipos]]
id = "plantao"
nome = "Plantão"
meta = 15
cor = "atencao"
hachura = true
silencioso = true

[[tipos]]
id = "ferias"
nome = "Férias"
meta = 150
cor = "livre"

[[tipos]]
id = "folga"
nome = "Folga"
meta = 120
cor = "livre"

[[tipos]]
id = "trabalho"
nome = "Trabalho"
meta = 60
feriado_vira = "folga"
"""
    + '\n[[ciclo]]\ntipo = "trabalho"\n' * 4
    + '\n[[ciclo]]\ntipo = "folga"\n'
    + '\n[[ciclo]]\ntipo = "plantao"\n'
    + '\n[[ciclo]]\ntipo = "folga"\n'
    + """
[[regras]]
regex = '^\\s*(?:→|->)\\s*(\\w+)'
tipo = "plantao"
codigo = "→{0}"
detalhe = "cobrindo {0}"

[[regras]]
regex = '^\\s*(\\w+)\\s*(?:→|->)'
tipo = "folga"
codigo = "{0}→"
detalhe = "{0} cobre"

[[regras]]
comeca = "Plantão"
tipo = "plantao"
"""
)
PLANTAO = "Plantão"
if os.environ.get("WAYTEMPO_IDIOMA", "").startswith("en"):
    PLANTAO = "On call"
    for pt, en in (
        ("Indisponível", "Unavailable"),
        ("Plantão", "On call"),
        ("Férias", "Vacation"),
        ("Folga", "Day off"),
        ("Trabalho", "Work"),
        ("cobrindo {0}", "covering {0}"),
        ("{0} cobre", "{0} covers"),
    ):
        ESCALA = ESCALA.replace(f'"{pt}"', f'"{en}"')
(tmp / "config" / "waytempo" / "escala.toml").write_text(ESCALA)

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

from waytempo import i18n  # noqa: E402
from waytempo.config import Config  # noqa: E402
from waytempo.integracoes import agenda  # noqa: E402
from waytempo.servico import Servico  # noqa: E402
from waytempo.ui import tema as mod_tema  # noqa: E402

CARTOES = [
    ("Qual a complexidade da busca binária?", "O(log n), porque cada passo descarta metade do intervalo."),
    ("O que uma pilha garante na ordem de saída?", "O último a entrar é o primeiro a sair (LIFO)."),
    ("Para que serve um índice num banco de dados?", "Encontrar linhas sem ler a tabela inteira."),
    ("Diferença entre processo e thread?", "Threads do mesmo processo dividem a memória; processos não."),
    ("O que o `git rebase -i` permite?", "Reordenar, juntar ou editar commits antes de publicar."),
    ("O que é uma função pura?", "Mesma entrada, mesma saída, sem efeito colateral."),
    ("Quando usar uma tabela hash?", "Quando a busca por chave precisa ser O(1) em média."),
]
if os.environ.get("WAYTEMPO_IDIOMA", "").startswith("en"):
    CARTOES = [
        ("What is the time complexity of binary search?", "O(log n), each step discards half of the range."),
        ("What order does a stack guarantee?", "Last in, first out (LIFO)."),
        ("What is a database index for?", "Finding rows without reading the whole table."),
        ("Process vs. thread?", "Threads in a process share memory; processes do not."),
        ("What does `git rebase -i` let you do?", "Reorder, squash or edit commits before publishing."),
        ("What is a pure function?", "Same input, same output, no side effects."),
        ("When to use a hash table?", "When key lookup must be O(1) on average."),
    ]


def popular(s: Servico) -> str:
    r = random.Random(4)
    reg = s.registro

    def ts(d: date, h: int = 20) -> datetime:
        return datetime(d.year, d.month, d.day, h, r.randint(0, 59), tzinfo=UTC)

    d = INICIO
    while d < HOJE:
        dm_tipo = s.escala().dia(d).tipo
        alvo = 0 if s.perfil.tipo(dm_tipo).hachura else s.perfil.tipo(dm_tipo).meta
        if r.random() < 0.85 and alvo:
            mins = int(alvo * r.uniform(0.6, 1.4))
            reg.adicionar("foco", {"inicio": ts(d).isoformat(), "segundos": mins * 60, "topico": ""}, ts(d))
        elif dm_tipo == "plantao" and r.random() < 0.25:
            reg.adicionar("foco", {"inicio": ts(d, 14).isoformat(), "segundos": 25 * 60, "topico": ""}, ts(d, 14))
        d += timedelta(days=1)
    c = s.curriculo
    ordem = [t for f in c.fases for t in f.ordem()]
    concl, atual = ordem[:9], ordem[9]
    for i, t in enumerate(concl):
        reg.adicionar("topico_concluido", {"topico": t.id}, ts(INICIO + timedelta(days=6 * i + 3)))
    reg.adicionar("atual", {"topico": atual.id}, ts(HOJE - timedelta(days=2)))
    exercicios = [e for t in concl for e in t.exercicios][:4]
    for i, ex in enumerate(exercicios):
        reg.adicionar(
            "exercicio",
            {"id": ex.id, "fonte": "manual", "titulo": ex.titulo, "evidencia": "https://github.com/" if i % 2 else ""},
            ts(INICIO + timedelta(days=9 * i + 5)),
        )
    for i, (frente, verso) in enumerate(CARTOES * 2):
        reg.adicionar(
            "cartao_criado",
            {"id": f"c{i}", "frente": frente, "verso": verso, "topico": concl[-1 - i % 3].id},
            ts(HOJE - timedelta(days=3)),
        )
    fase = next((f for f in c.fases if f.chefao), None)
    if fase:
        for req in fase.chefao.requisitos[:3]:
            reg.adicionar(
                "requisito",
                {"fase": c.chave_fase(fase.id), "requisito": req.id, "feito": True},
                ts(HOJE - timedelta(days=5)),
            )
        reg.adicionar(
            "repo_vinculado",
            {"fase": c.chave_fase(fase.id), "repo": "exemplo/projeto-final"},
            ts(HOJE - timedelta(days=20)),
        )
    reg.adicionar(
        "foco",
        {
            "inicio": datetime(HOJE.year, HOJE.month, HOJE.day, 17, 5, tzinfo=UTC).isoformat(),
            "segundos": 35 * 60,
            "topico": atual.id,
        },
        ts(HOJE, 18),
    )
    s.agenda = [
        (date(2027, 3, 20), "Bia→"),
        (date(2027, 3, 21), PLANTAO),
        (date(2027, 3, 13), "→Lia"),
        (date(2027, 3, 7), PLANTAO),
    ]
    s.agenda_status = agenda.atualizada()
    s.mudou()
    for _ in s.novas_conquistas():
        pass
    return atual.id


def capturar(janela, nome: str, depois, tentativas: int = 30) -> bool:
    w, h = janela.get_width(), janela.get_height()
    pint = Gtk.WidgetPaintable(widget=janela)
    snap = Gtk.Snapshot()
    pint.snapshot(snap, w, h)
    node = snap.to_node()
    if node is None:
        # Logo depois de trocar de página o GTK ainda não desenhou nada; espera o próximo quadro.
        if tentativas:
            GLib.timeout_add(100, capturar, janela, nome, depois, tentativas - 1)
        else:
            print(f"sem imagem: {nome}", file=sys.stderr)
            depois()
        return False
    tex = janela.get_renderer().render_texture(node, None)
    tex.save_to_png(str(saida / f"{nome}-{tema}.png"))
    depois()
    return False


def main():
    i18n.configurar()
    saida.mkdir(parents=True, exist_ok=True)
    app = Adw.Application(
        application_id="io.github.shovelcheco2.Waytempo.Capturas", flags=Gio.ApplicationFlags.NON_UNIQUE
    )

    def ativar(a):
        # Sem animação a troca de página é imediata e a captura não pega a tela anterior no meio da transição.
        Gtk.Settings.get_default().set_property("gtk-enable-animations", False)
        Adw.StyleManager.get_default().set_color_scheme(
            Adw.ColorScheme.FORCE_DARK if tema == "escuro" else Adw.ColorScheme.FORCE_LIGHT
        )
        mod_tema.carregar()
        from waytempo.ui.janela import Janela

        s = Servico(
            Config(), hoje=lambda: HOJE, agora=lambda: datetime(HOJE.year, HOJE.month, HOJE.day, 19, 0).astimezone()
        )
        atual = popular(s)
        j = Janela(a, s)
        j._primeira_sincronia = lambda: False
        j.sincronizar = lambda *x, **k: None
        j.set_default_size(1360, 900)
        j.present()
        telas = [
            "inicio",
            "estudo",
            "trilha",
            "trilha-arvore",
            "foco",
            "revisao",
            "agenda",
            "estatisticas",
            "conquistas",
            "loja",
            "biblioteca",
        ]
        fila = list(telas)

        def passo():
            if not fila:
                from waytempo.ui.agenda import DialogoDia
                from waytempo.ui.assistente import Assistente
                from waytempo.ui.biblioteca import DialogoCertificado
                from waytempo.ui.boas_vindas import BoasVindas
                from waytempo.ui.dialogos import DialogoAgenda, DialogoRepo
                from waytempo.ui.estudo import DialogoAjuste
                from waytempo.ui.foco import DialogoTempo
                from waytempo.ui.preferencias import Preferencias
                from waytempo.ui.revisao import DialogoCartao
                from waytempo.ui.trilha import DialogoTopico

                dialogos = [
                    ("assistente", lambda: Assistente(j)),
                    ("boas-vindas", lambda: BoasVindas(j)),
                    ("topico", lambda: DialogoTopico(j, atual)),
                    ("dia", lambda: DialogoDia(j, date(2027, 3, 20))),
                    ("preferencias", lambda: Preferencias(j)),
                    ("cartao", lambda: DialogoCartao(j, "Pergunta")),
                    ("repo", lambda: DialogoRepo(j, s.curriculo.fases[0].id)),
                    ("agenda-ics", lambda: DialogoAgenda(j)),
                    ("certificado", lambda: DialogoCertificado(j)),
                    ("tempo", lambda: DialogoTempo(j, atual, 29)),
                    ("ajuste", lambda: DialogoAjuste(j.paginas["estudo"])),
                ]

                def proximo_dialogo():
                    if not dialogos:
                        a.quit()
                        return False
                    nome, fazer = dialogos.pop(0)
                    d = fazer()
                    d.present(j)

                    def seguir():
                        d.force_close()
                        GLib.timeout_add(150, proximo_dialogo)

                    def fim():
                        if nome in ("assistente", "topico", "dia", "boas-vindas", "tempo", "ajuste"):
                            capturar(j, nome, seguir)
                        else:
                            seguir()
                        return False

                    GLib.timeout_add(700, fim)
                    return False

                j.sessao.iniciar(atual)
                j.ir("foco")
                GLib.timeout_add(400, proximo_dialogo)
                return False
            nome = fila.pop(0)
            if nome == "trilha-arvore":
                j.ir("trilha", modo="arvore")
            else:
                j.ir(nome)
            GLib.timeout_add(600, capturar, j, nome, lambda: GLib.timeout_add(50, passo))
            return False

        GLib.timeout_add(1200, passo)

    app.connect("activate", ativar)
    app.run([])
    print(saida)


main()
