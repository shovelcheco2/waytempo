from scripts.rotas import odin

LICOES_RB = """def react_lessons
  {
    'Intro' => {
      title: 'Intro',
      is_project: false,
      github_path: '/react/intro.md',
    },
    'Where\\'s Waldo' => {
      title: 'Where\\'s Waldo',
      is_project: true,
      github_path: '/react/waldo.md',
    },
  }
end
"""

SEED_RB = """path.title = 'Full Stack JavaScript'
  path.short_title = 'Node Path'
course = @path.add_course do |course|
  course.title = 'React'
end
course.add_section do |section|
  section.title = 'Getting Started'
  section.add_lessons(
    react_lessons.fetch('Intro'),
    react_lessons.fetch('Where\\'s Waldo'),
  )
end
"""


def test_odin_le_licoes_e_ordem_do_seed_como_texto():
    nome, ls = odin.licoes(LICOES_RB)
    assert nome == "react_lessons"
    assert ls["Where's Waldo"] == {"title": "Where's Waldo", "is_project": True, "github_path": "/react/waldo.md"}
    cursos = odin.estrutura([SEED_RB])
    assert cursos == [
        {
            "titulo": "React",
            "caminho_curto": "Node Path",
            "secoes": [
                {
                    "titulo": "Getting Started",
                    "licoes": [("react_lessons", "Intro"), ("react_lessons", "Where's Waldo")],
                }
            ],
        }
    ]


def test_odin_slug_longo_quando_o_curto_ja_foi_usado_por_outro_caminho():
    cursos = odin.estrutura([SEED_RB])
    caminhos = {"foundations": [], "full_stack_rails": cursos, "full_stack_javascript": odin.estrutura([SEED_RB])}
    titulos = {("react_lessons", "Intro"): "Intro", ("react_lessons", "Where's Waldo"): "Where's Waldo"}
    mapa = odin.slugs(caminhos, titulos, set())
    assert mapa[("full_stack_rails", "React", ("react_lessons", "Where's Waldo"))] == "react-where-s-waldo"
    assert mapa[("full_stack_javascript", "React", ("react_lessons", "Intro"))] == "node-path-react-intro"


def test_odin_horas_por_tamanho_links_e_projeto():
    md = "### Assignment\n\n1. [a](https://a.org)\n1. [b](https://b.org)\n\n### Knowledge check\n" + "word " * 900
    assert odin.horas(md, False) == 0.5
    assert odin.horas(md, True) == 8.0


def test_odin_slug_vem_da_pagina_do_curso():
    pagina = """<li><a class="grow" href="https://www.theodinproject.com/lessons/node-path-react-new-cv-application">
      <svg><title>Project</title><path d="M1"/></svg>
      <span>Project: CV &amp; Application</span></a></li>"""
    assert odin.licoes_da_pagina(pagina) == [["node-path-react-new-cv-application", "Project: CV & Application"]]
    assert odin.chave_curso("full_stack_javascript", "Intermediate HTML and CSS") == (
        "full-stack-javascript/intermediate-html-and-css"
    )
