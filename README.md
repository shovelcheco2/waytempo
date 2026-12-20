# Waytempo

[![Versão](https://img.shields.io/github/v/release/shovelcheco2/waytempo?label=vers%C3%A3o)](https://github.com/shovelcheco2/waytempo/releases/latest)
[![Plataforma](https://img.shields.io/badge/plataforma-GNOME-informational)](#requisitos)
[![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-green)](LICENSE)

Rotas de estudo de programação para o GNOME, com metas diárias que se ajustam à sua rotina de trabalho. Você escolhe uma rota, diz quanto tempo tem em cada tipo de dia, e o app mostra o que estudar agora e quando você termina no seu ritmo.

Em desenvolvimento. Hoje o app traz uma rota de exemplo (fundamentos de computação até TypeScript, Node, React, AWS e Go). Rotas importadas de currículos abertos, como o OSSU, estão a caminho.

![Tela Início no tema escuro: meta do dia, próximo tópico da trilha e os tópicos seguintes](docs/inicio-escuro.png)

- Rota em fases, com tópicos, links oficiais, exercícios e um projeto no fim de cada fase
- Meta diária diferente para cada tipo de dia da sua escala, com exceções lidas de uma agenda iCal
- Tela de estudo com o vídeo da aula, timer e anotação lado a lado
- Revisão espaçada (FSRS) com cartões criados a partir das anotações
- Foco com Pomodoro ou modo livre, com o tempo registrado no tópico
- Estatísticas, mapa de calor do ano e previsão de conclusão pelo ritmo real
- XP, moedas, conquistas e chefões de fase; as moedas só compram tempo de estudo
- Sincronização entre computadores por um repositório git privado e backup semanal

| Trilha da fase com o tópico atual | Estatísticas com XP por semana e mapa de calor |
| --- | --- |
| ![Trilha da fase 0 com os tópicos em ordem, os concluídos e o atual](docs/trilha.png) | ![Estatísticas com cartões de resumo, barras de XP por semana e mapa de calor dos minutos estudados](docs/estatisticas.png) |


## Instalação

```bash
curl -fsSL https://raw.githubusercontent.com/shovelcheco2/waytempo/main/instalar.sh | bash
```

Instala só para o seu usuário, sem `sudo`, em `~/.local`: menu de aplicativos, comando `waytempo` e um timer de lembretes do systemd. Para rodar sem instalar, veja [Desenvolvimento](#desenvolvimento).

Desinstalar: `./instalar.sh --remover`. Anotações e progresso não são apagados.

### Requisitos

Ubuntu 24.04 ou mais novo (testado no 26.04), GTK 4, libadwaita 1.7 ou mais nova e WebKitGTK 6 para o vídeo embutido. Se faltar algum pacote, o instalador diz qual.

## Uso

1. Em **Preferências → Estudo**, ajuste a data de início e as metas de cada tipo de dia.
2. Em **Agenda → Configurar agenda**, cole o endereço iCal secreto da sua agenda. Ele fica guardado no chaveiro do GNOME.
3. Clique em **Começar sessão** (Ctrl+Enter). O timer começa e abre o material do tópico, ou o VS Code e o terminal se a fase tiver um projeto vinculado.
4. Marque o tópico como concluído, registre exercícios e escreva a anotação. **Abrir nota** usa o Obsidian se estiver instalado; senão, o editor padrão de Markdown.

### Escala

A meta de cada dia vem de um perfil de escala. Sem perfil, vale uma semana de cinco dias de trabalho e dois de folga. Para outra rotina, crie `~/.config/waytempo/escala.toml`:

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

## Dados

| O quê | Onde |
|---|---|
| Configuração e perfil de escala | `~/.config/waytempo/config.toml` e `escala.toml` |
| Anotações, certificados, materiais e backups | pasta de documentos (`~/Documentos/Waytempo`, ou `~/Waytempo` se não houver) |
| Progresso, um log por computador | `sync/` dentro dessa pasta |
| Cache da agenda | `~/.local/share/waytempo/` |

O progresso é um log que só recebe acréscimos, um arquivo por computador, então dois computadores sincronizados não entram em conflito. A sincronização vem desligada e nada sai do computador até você criar o repositório em **Preferências → Dados**, o que pede o git e o GitHub CLI (`gh`) com login.

## Desenvolvimento

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt pytest
.venv/bin/python -m pytest -q
.venv/bin/python -m waytempo
.venv/bin/python scripts/capturas.py /tmp/capturas escuro
```

`scripts/capturas.py` usa dados de exemplo numa pasta temporária. `scripts/verificar-links.py` confere se os links das rotas continuam no ar.

## Créditos

Desenvolvido com auxílio de ferramentas de IA.

Bibliotecas: py-fsrs (MIT), icalendar (BSD) e recurring-ical-events (LGPL). A rota de exemplo aponta para material oficial e gratuito: CS50x, Pro Git (CC BY-NC-SA), The Missing Semester, OverTheWire, javascript.info, MDN e a documentação de cada tecnologia.

## Licença

[MIT](LICENSE)
