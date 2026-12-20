# Waytempo

[![Version](https://img.shields.io/github/v/release/shovelcheco2/waytempo?label=version)](https://github.com/shovelcheco2/waytempo/releases/latest)
[![Platform](https://img.shields.io/badge/platform-GNOME-informational)](#requirements)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Tests](https://github.com/shovelcheco2/waytempo/actions/workflows/testes.yml/badge.svg)](https://github.com/shovelcheco2/waytempo/actions/workflows/testes.yml)

[Português](README.md)

Programming study routes for GNOME, with daily goals that adapt to your work routine. You pick a route built from an open curriculum, say how much time you have on each kind of day, and the app shows what to study now and when you will finish at your pace.

It works in English and Portuguese and needs no account, server or AI.

![Home screen in the dark theme: today's goal, the current OSSU topic and the next topics](docs/inicio-en.png)

- Ready routes from OSSU, Universidade Livre, Coding Interview University and The Odin Project
- Import a route from any Markdown list of links, such as a GitHub README
- A different daily goal for each kind of day in your schedule, with exceptions read from an iCal calendar
- Deadline or pace: say when you want to finish and see how many minutes a day it takes
- Study screen with the lecture video, timer and note side by side
- Spaced review (FSRS) with cards created from your notes
- Focus with Pomodoro or free mode, with the time logged on the topic
- Statistics, a yearly heat map and a completion forecast from your real pace
- XP, coins, achievements and phase bosses, which you can turn off
- Sync between computers through a private git repository, plus a weekly backup

| Phase tree with the current topic | Schedule with each day's goal |
| --- | --- |
| ![OSSU Core CS phase in tree view, with tracks side by side](docs/trilha-en.png) | ![March schedule with work days, days off and on-call days, each with its goal and minutes done](docs/agenda-en.png) |

| Spaced review in the light theme | Pomodoro focus |
| --- | --- |
| ![Review in the light theme with today's card and the deck](docs/revisao-en.png) | ![Focus with the 25-minute timer and the time logged today](docs/foco-en.png) |

| Topic with material and note | First-run assistant |
| --- | --- |
| ![Topic dialog in the light theme with course links and support material](docs/topico-en.png) | ![First assistant step, choosing the language, in the light theme](docs/assistente-en.png) |

| Statistics | Achievements |
| --- | --- |
| ![Statistics in the light theme with XP per week and a heat map of minutes studied](docs/estatisticas-en.png) | ![Common achievements, with the earned ones highlighted and progress on the others](docs/conquistas-en.png) |

## Installation

```bash
curl -fsSL https://raw.githubusercontent.com/shovelcheco2/waytempo/main/instalar.sh | bash
```

Installs the latest release for your user only, without `sudo`, in `~/.local`: app menu entry, a `waytempo` command and a systemd reminder timer. You can also download the source from a [release](https://github.com/shovelcheco2/waytempo/releases/latest), extract it and run `./instalar.sh` in the folder. To run without installing, see [Development](#development).

Uninstall: `./instalar.sh --remover`. Notes and progress are kept.

### Requirements

Ubuntu 24.04 or newer (tested on 26.04), GTK 4, libadwaita 1.7 or newer and WebKitGTK 6 for the embedded video. If a package is missing, the installer says which one.

## Usage

On first run, a setup assistant asks for the language, the route, your routine (fixed week, on-call days, shift pattern or an iCal calendar), the deadline or pace, and whether you want game mode. Everything can be changed later in **Preferences**.

1. Click **Start session** (Ctrl+Enter). The timer starts and opens the topic's material, or the editor and terminal if the phase has a linked project.
2. Mark the topic as done, log exercises and write your note. **Open note** uses Obsidian if installed; otherwise, the default Markdown editor.
3. In **Schedule**, click a day to change its kind, or use **Paint** to mark several at once (vacation, travel).

### Routes

| Route | Language | Topics | Source and license |
| --- | --- | --- | --- |
| OSSU Computer Science | English | 31 courses | [ossu/computer-science](https://github.com/ossu/computer-science), MIT |
| Ciência da Computação (Universidade Livre) | Portuguese | 35 courses | [Universidade-Livre/ciencia-da-computacao](https://github.com/Universidade-Livre/ciencia-da-computacao), MIT |
| Coding Interview University | English | 71 topics | [jwasham/coding-interview-university](https://github.com/jwasham/coding-interview-university), CC BY-SA 4.0 |
| The Odin Project: Foundations and Full Stack JavaScript | English | 183 lessons | [TheOdinProject/curriculum](https://github.com/TheOdinProject/curriculum), CC BY-NC-SA 4.0 |
| Desenvolvimento web | Portuguese | 6 phases | hand-made, with links to official material |

Topic hours come from video length or the source's estimates and are recalibrated by your real pace. Each folder in `data/rotas/` carries the original source's license.

In **Preferences → Route → Change route → Import from a link**, paste the address of a Markdown list: each linked item becomes a 2 h topic, which you review before accepting.

### Schedule

Each day's goal comes from a schedule profile. The assistant sets up the common cases (5x2, 6x1, 12x36, 24x48). For another routine, edit `~/.config/waytempo/escala.toml`:

```toml
ciclo_inicio = "2027-01-04"

[[tipos]]
id = "oncall"
nome = "On call"
meta = 15
cor = "atencao"
hachura = true     # optional day: nothing blocks
silencioso = true  # no reminders

[[tipos]]
id = "off"
nome = "Day off"
meta = 120
cor = "livre"

[[tipos]]
id = "work"
nome = "Work"
meta = 60
feriado_vira = "off"

[[ciclo]]
tipo = "work"

[[ciclo]]
tipo = "oncall"

[[ciclo]]
tipo = "off"

[[regras]]
comeca = "Trip"
tipo = "off"
```

- `[[tipos]]` (kinds) come in priority order, strongest first
- `[[ciclo]]` (cycle) repeats the sequence of days from `ciclo_inicio`
- `[[regras]]` (rules) change a day's kind from the title of an all-day calendar event, with `comeca` (starts with), `contem` (contains) or `regex`

The calendar takes priority over the cycle, and any day can be corrected by hand on the Schedule screen.

### Shortcuts

| Shortcut | Action |
| --- | --- |
| Ctrl+Enter | Start or end session |
| Ctrl+Space | Pause or resume |
| Ctrl+1 to Ctrl+9 | Switch screen |
| Ctrl+N | New card |
| Ctrl+Shift+T | Terminal in the project folder |
| Ctrl+Shift+E | Editor in the project folder |
| Ctrl+R | Sync |
| Ctrl+, | Preferences |

Shortcuts live in the `[atalhos]` section of `~/.config/waytempo/config.toml`.

## Data

| What | Where |
|---|---|
| Settings and schedule profile | `~/.config/waytempo/config.toml` and `escala.toml` |
| Notes, certificates, materials and backups | documents folder (`~/Documents/Waytempo`, or `~/Waytempo` if there is none) |
| Progress, one log per computer | `sync/` inside that folder |
| Imported routes and calendar cache | `~/.local/share/waytempo/` |

Progress is an append-only log, one file per computer, so two synced computers never conflict. Sync is off by default and nothing leaves your computer until you create the repository in **Preferences → Data**, which needs git and the GitHub CLI (`gh`) logged in.

## Privacy

The app has no telemetry. It only goes online to download the iCal calendar you set up, open lecture links, import a route from a link and, if you turn it on, sync with your repository.

AI is optional and only helps prepare an imported route (order, phases and final project). You choose the service (OpenAI, OpenRouter, Anthropic, Ollama, LM Studio or another compatible one) and use your own key, stored in the GNOME keyring. The route's content goes to that service, and the proposed change shows on a comparison screen before it applies.

## Development

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt pytest
.venv/bin/python -m pytest -q
.venv/bin/python -m waytempo
```

`WAYTEMPO_IDIOMA=en_US` forces the interface language. Before running in English from the repository, build the catalog with `python3 scripts/po.py compilar`.

`scripts/capturas.py FOLDER escuro|claro ROUTE` makes the screenshots with sample data in a temporary folder. `scripts/rotas/` has the generators for the catalog routes, and `scripts/verificar-links.py` checks that the links are still up.

## Credits

Developed with the help of AI tools.

Routes derived from [OSSU Computer Science](https://github.com/ossu/computer-science), [Universidade Brasileira Livre](https://github.com/Universidade-Livre/ciencia-da-computacao) (itself based on [OSSU Brasil](https://github.com/ossu/computer-science-br)), [Coding Interview University](https://github.com/jwasham/coding-interview-university) by John Washam and contributors, and [The Odin Project](https://github.com/TheOdinProject/curriculum). The Desenvolvimento web route points to official free material: CS50x, Pro Git (CC BY-NC-SA), The Missing Semester, OverTheWire, javascript.info, MDN and each technology's documentation.

Libraries: py-fsrs (MIT), icalendar (BSD) and recurring-ical-events (LGPL).

Screenshots use sample data generated by `scripts/capturas.py`.

## License

[MIT](LICENSE). The routes in `data/rotas/` follow each source's license, stated in the folder's `LICENSE`.
