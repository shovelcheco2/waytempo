# Waytempo

[![Versão](https://img.shields.io/github/v/release/shovelcheco2/waytempo?label=vers%C3%A3o)](https://github.com/shovelcheco2/waytempo/releases/latest)
[![Plataforma](https://img.shields.io/badge/plataforma-GNOME-informational)](#requisitos)
[![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-green)](LICENSE)
[![Testes](https://github.com/shovelcheco2/waytempo/actions/workflows/testes.yml/badge.svg)](https://github.com/shovelcheco2/waytempo/actions/workflows/testes.yml)

[English](README.en.md)

Rotas de estudo de programação para o GNOME, com metas diárias que se ajustam à sua rotina de trabalho. Você escolhe uma rota montada a partir de um currículo aberto, diz quanto tempo tem em cada tipo de dia, e o app mostra o que estudar agora e quando você termina no seu ritmo.

Funciona em português e em inglês e não depende de conta, servidor nem IA.

![Tela Início no tema escuro: meta do dia, o tópico atual da rota Universidade Livre e os tópicos seguintes](docs/inicio.png)

- Rotas prontas do OSSU, da Universidade Livre, da Coding Interview University e do The Odin Project
- Importar uma rota de qualquer lista em Markdown com links, como um README do GitHub
- Meta diária diferente para cada tipo de dia da sua escala, com exceções lidas de uma agenda iCal
- Prazo ou ritmo: diga até quando quer terminar e veja quantos minutos por dia isso pede
- Tela de estudo com o vídeo da aula, timer e anotação lado a lado
- Revisão espaçada (FSRS) com cartões criados a partir das anotações
- Foco com Pomodoro ou modo livre, com o tempo registrado no tópico
- Estatísticas, mapa de calor do ano e previsão de conclusão pelo ritmo real
- XP, moedas, conquistas e chefões de fase, que dá para desligar
- Sincronização entre computadores por um repositório git privado e backup semanal

| Trilha da fase com o tópico atual | Agenda com a meta de cada dia da escala |
| --- | --- |
| ![Trilha da fase 2 da Universidade Livre com as disciplinas concluídas e a atual, no tema escuro](docs/trilha.png) | ![Agenda de março com dias de trabalho, folga e plantão, cada um com a meta e os minutos feitos](docs/agenda.png) |

| Revisão espaçada no tema claro | Foco com Pomodoro |
| --- | --- |
| ![Revisão no tema claro com o cartão do dia e o baralho](docs/revisao.png) | ![Foco com o timer de 25 minutos e o tempo registrado hoje](docs/foco.png) |

| Tópico com material e anotação | Assistente de primeiro uso |
| --- | --- |
| ![Diálogo do tópico no tema claro com links do curso e a anotação em Markdown](docs/topico.png) | ![Primeiro passo do assistente, a escolha do idioma, no tema claro](docs/assistente.png) |

| Estatísticas | Conquistas |
| --- | --- |
| ![Estatísticas no tema claro com XP por semana e mapa de calor dos minutos estudados](docs/estatisticas.png) | ![Conquistas comuns, com as ganhas destacadas e o progresso das outras](docs/conquistas.png) |

## Instalação

```bash
curl -fsSL https://raw.githubusercontent.com/shovelcheco2/waytempo/main/instalar.sh | bash
```

Instala a última versão só para o seu usuário, sem `sudo`, em `~/.local`: menu de aplicativos, comando `waytempo` e um timer de lembretes do systemd. Também dá para baixar o código de uma [release](https://github.com/shovelcheco2/waytempo/releases/latest), extrair e rodar `./instalar.sh` na pasta. Para rodar sem instalar, veja [Desenvolvimento](#desenvolvimento).

Desinstalar: `./instalar.sh --remover`. Anotações e progresso não são apagados.

### Requisitos

Ubuntu 24.04 ou mais novo (testado no 26.04), GTK 4, libadwaita 1.7 ou mais nova e WebKitGTK 6 para o vídeo embutido. Se faltar algum pacote, o instalador diz qual.

## Uso

Na primeira vez, um assistente pergunta o idioma, a rota, a sua rotina (semana fixa, plantões, escala ou uma agenda iCal), o prazo ou o ritmo e se você quer o modo jogo. Tudo pode ser mudado depois em **Preferências**.

1. Clique em **Começar sessão** (Ctrl+Enter). O timer começa e abre o material do tópico, ou o editor e o terminal se a fase tiver um projeto vinculado.
2. Marque o tópico como concluído, registre exercícios e escreva a anotação. **Abrir nota** usa o Obsidian se estiver instalado; senão, o editor padrão de Markdown.
3. Na **Agenda**, clique num dia para corrigir o tipo, ou use **Pintar** para marcar vários de uma vez (férias, viagem).

### Rotas

| Rota | Idioma | Tópicos | Fonte e licença |
| --- | --- | --- | --- |
| OSSU Computer Science | inglês | 31 cursos | [ossu/computer-science](https://github.com/ossu/computer-science), MIT |
| Ciência da Computação (Universidade Livre) | português | 35 disciplinas | [Universidade-Livre/ciencia-da-computacao](https://github.com/Universidade-Livre/ciencia-da-computacao), MIT |
| Coding Interview University | inglês | 71 tópicos | [jwasham/coding-interview-university](https://github.com/jwasham/coding-interview-university), CC BY-SA 4.0 |
| The Odin Project: Foundations e Full Stack JavaScript | inglês | 183 lições | [TheOdinProject/curriculum](https://github.com/TheOdinProject/curriculum), CC BY-NC-SA 4.0 |
| Desenvolvimento web | português | 6 fases | montada à mão, com links para material oficial |

As horas de cada tópico vêm da duração dos vídeos ou de estimativas da fonte e são recalibradas pelo seu ritmo real. Cada pasta em `data/rotas/` traz a licença da fonte original.

Em **Preferências → Rota → Trocar rota → Importar de um link**, cole o endereço de uma lista em Markdown: cada item com link vira um tópico de 2 h, que você revisa antes de aceitar.

### Escala

A meta de cada dia vem de um perfil de escala. O assistente monta os casos comuns (5x2, 6x1, 12x36, 24x48). Para outra rotina, edite `~/.config/waytempo/escala.toml`:

```toml
ciclo_inicio = "2027-01-04"

[[tipos]]
id = "sobreaviso"
nome = "Sobreaviso"
meta = 15
cor = "atencao"
hachura = true     # dia opcional: nada bloqueia
silencioso = true  # sem lembretes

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

[[ciclo]]
tipo = "trabalho"

[[ciclo]]
tipo = "sobreaviso"

[[ciclo]]
tipo = "folga"

[[regras]]
comeca = "Viagem"
tipo = "folga"
```

- `[[tipos]]` vêm em ordem de prioridade, do mais forte para o mais fraco
- `[[ciclo]]` repete a sequência de dias a partir de `ciclo_inicio`
- `[[regras]]` mudam o tipo do dia pelo título de um evento de dia inteiro da agenda, com `comeca`, `contem` ou `regex`

A agenda tem prioridade sobre o ciclo, e qualquer dia pode ser corrigido à mão na tela Agenda.

### Atalhos

| Atalho | Ação |
| --- | --- |
| Ctrl+Enter | Iniciar ou encerrar sessão |
| Ctrl+Espaço | Pausar ou retomar |
| Ctrl+1 a Ctrl+9 | Trocar de tela |
| Ctrl+N | Novo cartão |
| Ctrl+Shift+T | Terminal na pasta do projeto |
| Ctrl+Shift+E | Editor na pasta do projeto |
| Ctrl+R | Sincronizar |
| Ctrl+, | Preferências |

Os atalhos ficam na seção `[atalhos]` de `~/.config/waytempo/config.toml`.

## Dados

| O quê | Onde |
|---|---|
| Configuração e perfil de escala | `~/.config/waytempo/config.toml` e `escala.toml` |
| Anotações, certificados, materiais e backups | pasta de documentos (`~/Documentos/Waytempo`, ou `~/Waytempo` se não houver) |
| Progresso, um log por computador | `sync/` dentro dessa pasta |
| Rotas importadas e cache da agenda | `~/.local/share/waytempo/` |

O progresso é um log que só recebe acréscimos, um arquivo por computador, então dois computadores sincronizados não entram em conflito. A sincronização vem desligada e nada sai do computador até você criar o repositório em **Preferências → Dados**, o que pede o git e o GitHub CLI (`gh`) com login.

## Privacidade

O app não tem telemetria. Ele só acessa a rede para baixar a agenda iCal que você configurar, abrir os links das aulas, importar uma rota de um link e, se você ativar, sincronizar com o seu repositório.

A IA é opcional e só serve para preparar uma rota importada (ordem, fases e projeto final). Você escolhe o serviço (OpenAI, OpenRouter, Anthropic, Ollama, LM Studio ou outro compatível) e usa a sua própria chave, guardada no chaveiro do GNOME. O conteúdo da rota vai para esse serviço, e a mudança proposta aparece numa tela de comparação antes de valer.

## Desenvolvimento

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt pytest
.venv/bin/python -m pytest -q
.venv/bin/python -m waytempo
```

`WAYTEMPO_IDIOMA=en_US` força o idioma da interface. Antes de rodar em inglês a partir do repositório, gere o catálogo com `python3 scripts/po.py compilar`.

`scripts/capturas.py PASTA escuro|claro ROTA` gera as capturas com dados de exemplo numa pasta temporária. `scripts/rotas/` tem os geradores das rotas do catálogo, e `scripts/verificar-links.py` confere se os links continuam no ar.

## Créditos

Desenvolvido com auxílio de ferramentas de IA.

Rotas derivadas do [OSSU Computer Science](https://github.com/ossu/computer-science), da [Universidade Brasileira Livre](https://github.com/Universidade-Livre/ciencia-da-computacao) (que parte do [OSSU Brasil](https://github.com/ossu/computer-science-br)), da [Coding Interview University](https://github.com/jwasham/coding-interview-university) de John Washam e colaboradores e do [The Odin Project](https://github.com/TheOdinProject/curriculum). A rota Desenvolvimento web aponta para material oficial e gratuito: CS50x, Pro Git (CC BY-NC-SA), The Missing Semester, OverTheWire, javascript.info, MDN e a documentação de cada tecnologia.

Bibliotecas: py-fsrs (MIT), icalendar (BSD) e recurring-ical-events (LGPL).

As capturas usam dados de exemplo gerados por `scripts/capturas.py`.

## Licença

[MIT](LICENSE). As rotas em `data/rotas/` seguem a licença da fonte de cada uma, indicada no `LICENSE` da pasta.
