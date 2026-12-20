from __future__ import annotations

import json
import time
from datetime import datetime, timedelta
from gettext import gettext as _

from gi.repository import Adw, Gdk, GLib, Gtk

from ..core.pomodoro import Fase
from ..i18n import N_
from ..integracoes import ferramentas
from .comum import botao, hbox, limpar, modo_jogo, painel, rotulo, vbox

try:
    import gi

    gi.require_version("WebKit", "6.0")
    from gi.repository import WebKit
except (ImportError, ValueError):
    WebKit = None

PLAYER = """<!doctype html><html style="height:100%"><head><meta charset="utf-8"></head>
<body style="margin:0;height:100%;background:#000;overflow:hidden"><div id="p"></div>
<script src="https://www.youtube.com/iframe_api"></script>
<script>
var player;
function post(o){window.webkit.messageHandlers.waytempo.postMessage(JSON.stringify(o))}
function onYouTubeIframeAPIReady(){
  player = new YT.Player('p',{width:'100%',height:'100%',videoId:'__ID__',
    playerVars:{start:__INICIO__,playsinline:1,rel:0,modestbranding:1,hl:'pt-BR',cc_lang_pref:'pt',origin:location.origin},
    events:{onReady:function(){post({k:'pronto'})},
            onStateChange:function(e){post({k:'estado',v:e.data,t:player.getCurrentTime()})},
            onError:function(e){post({k:'erro',v:e.data})}}});
  setInterval(function(){ if(player && player.getCurrentTime) post({k:'t',t:player.getCurrentTime(),s:player.getPlayerState()}) }, 3000);
}
function waytempo(cmd, arg){ if(!player) return;
  if(cmd==='pausar') player.pauseVideo();
  if(cmd==='ir') player.seekTo(arg, true);
}
</script></body></html>"""


def mmss(seg: float) -> str:
    s = int(seg)
    h, r = divmod(s, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


class PaginaEstudo(Gtk.Box):
    titulo = N_("Estudando")
    icone = "media-playback-start-symbolic"

    def __init__(self, janela):
        super().__init__(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10,
            margin_top=12,
            margin_bottom=12,
            margin_start=16,
            margin_end=16,
        )
        self.janela = janela
        self.servico = janela.servico
        self.sessao = janela.sessao
        self.t = None
        self.video = None
        self.pos = 0.0
        self.salvo_em = 0.0
        self.salvo_pos = -1.0
        self.tocando = False
        self.erro_video = None
        self.web = None

        self.cinema = False
        tecla = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        tecla.connect("key-pressed", self._tecla)
        self.add_controller(tecla)
        topo = hbox(12)
        self.topo = topo
        cab = vbox(2, hexpand=True)
        self.l_onde = rotulo("", "destaque", "minusculo")
        self.l_titulo = rotulo("", "titulo-dia", ellipsize=3)
        cab.append(self.l_onde)
        cab.append(self.l_titulo)
        topo.append(cab)
        self.relogio = painel(2)
        self.relogio.add_css_class("relogio-estudo")
        linha_rel = hbox(10, valign=Gtk.Align.CENTER)
        self.l_fase = rotulo("", "minusculo", "sutil")
        self.l_tempo = rotulo("00:00", "numero", "titulo-dia")
        info = vbox(0, valign=Gtk.Align.CENTER)
        info.append(self.l_fase)
        info.append(self.l_tempo)
        linha_rel.append(info)
        self.b_sessao = botao(_("Começar"), "suggested-action", "pill", ao_clicar=self._botao_sessao)
        self.b_sessao.set_valign(Gtk.Align.CENTER)
        linha_rel.append(self.b_sessao)
        self.b_parar = botao(
            _("Parar por hoje"),
            "pill",
            ao_clicar=self.parar_por_hoje,
            dica=_("Salva onde você parou e encerra a sessão"),
        )
        self.b_parar.set_valign(Gtk.Align.CENTER)
        linha_rel.append(self.b_parar)
        b_tempo = botao(
            "",
            "flat",
            "circular",
            icone="list-add-symbolic",
            ao_clicar=self._registrar_tempo,
            dica=_("Registrar tempo que o cronômetro não pegou"),
        )
        b_tempo.set_valign(Gtk.Align.CENTER)
        linha_rel.append(b_tempo)
        self.relogio.append(linha_rel)
        topo.append(self.relogio)
        self.append(topo)

        self.area = vbox(8, vexpand=True)
        self.append(self.area)

        self.barra = hbox(8)
        self.append(self.barra)

        self.sessao.connect("mudou", lambda *_: self._relogio())
        self.sessao.connect("fase-trocada", self._fase_trocada)
        GLib.timeout_add_seconds(1, self._tick)

    def abrir(self, tid: str) -> None:
        if self.t and self.t.id != tid:
            self._salvar_posicao(forcar=True)
        self.t = self.servico.curriculo.topico(tid)
        self.video = None
        self.atualizar(recarregar=True)

    def atualizar(self, recarregar: bool = False) -> None:
        s = self.servico
        if self.t is None:
            prox = s.estado.proximo()
            if prox is None:
                return
            self.t = prox
            recarregar = True
        t = self.t
        fase = s.curriculo.fase(t.fase)
        tr = next(x for x in fase.trilhas if x.id == t.trilha)
        self.l_onde.set_text(_("Fase {n} · {trilha}").format(n=fase.id, trilha=tr.nome))
        self.l_titulo.set_text(t.titulo)
        self._barra(tr)
        if recarregar or not self.area.get_first_child():
            self._montar_area(tr)
        self._relogio()

    def _pos_salva(self) -> dict:
        return self.servico.estado.posicoes.get(self.t.id, {"videos": {}})

    def _escolher_video(self):
        vids = self.t.videos
        if not vids:
            return None
        p = self._pos_salva()
        if p.get("video"):
            for v in vids:
                if v.yt == p["video"]:
                    return v
        pref = self.servico.config["geral"].get("idioma_video", "pt")
        return next((v for v in vids if v.idioma == pref), vids[0])

    def _montar_area(self, tr) -> None:
        limpar(self.area)
        self.web = None
        t = self.t
        if t.videos:
            self.video = self.video or self._escolher_video()
            seletor = hbox(8)
            if len(t.videos) > 1:
                grupo = Adw.ToggleGroup()
                for v in t.videos:
                    grupo.add(Adw.Toggle(label=v.titulo, name=v.yt))
                grupo.set_active_name(self.video.yt)
                grupo.connect("notify::active-name", self._trocou_video)
                seletor.append(grupo)
            self.l_pos = rotulo("", "minusculo", "sutil", "numero", hexpand=True, xalign=1)
            seletor.append(self.l_pos)
            seletor.append(
                botao(
                    _("Tela cheia"),
                    "flat",
                    icone="view-fullscreen-symbolic",
                    ao_clicar=lambda: self.tela_cheia(True),
                    dica=_("Vídeo na tela toda (Esc para sair)"),
                )
            )
            seletor.append(
                botao(
                    _("Abrir no navegador"),
                    "flat",
                    icone="adw-external-link-symbolic",
                    ao_clicar=self._no_navegador,
                    dica=_("Abre no YouTube no minuto em que você está"),
                )
            )
            self.area.append(seletor)
            self.seletor = seletor
            self.pos = self._pos_salva()["videos"].get(self.video.yt, 0.0)
            self.salvo_pos = self.pos
            self._atualizar_pos()
            if WebKit is None:
                self.area.append(self._sem_player(_("O player embutido precisa do pacote gir1.2-webkit-6.0.")))
            else:
                self._player()
        else:
            p = painel(10)
            p.append(rotulo(_("Este tópico é leitura ou prática no site do curso."), "sutil"))
            lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
            lista.add_css_class("boxed-list")
            for l in t.links:
                row = Adw.ActionRow(use_markup=False, title=l.titulo, subtitle=l.url.split("/")[2], activatable=True)
                row.add_suffix(Gtk.Image(icon_name="adw-external-link-symbolic"))
                row.connect("activated", lambda _r, u=l.url: ferramentas.abrir_url(u))
                lista.append(row)
            p.append(lista)
            self.onde = Adw.EntryRow(
                title=_("Onde parei (ex.: cap. 2.3, nível 7)"),
                text=self._pos_salva().get("texto", ""),
                show_apply_button=True,
            )
            self.onde.connect("apply", lambda w: self._salvar_onde())
            g = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
            g.add_css_class("boxed-list")
            g.append(self.onde)
            p.append(g)
            self.area.append(p)

    def _sem_player(self, motivo: str) -> Gtk.Widget:
        c = vbox(10, vexpand=True, valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER)
        c.append(rotulo(motivo, "sutil", wrap=True, xalign=0.5))
        c.append(
            botao(
                _("Assistir no navegador a partir de {tempo}").format(tempo=mmss(self.pos)),
                "suggested-action",
                "pill",
                ao_clicar=self._no_navegador,
            )
        )
        return c

    def _player(self) -> None:
        ucm = WebKit.UserContentManager()
        ucm.register_script_message_handler("waytempo", None)
        ucm.connect("script-message-received::waytempo", self._mensagem)
        web = WebKit.WebView(user_content_manager=ucm, vexpand=True, hexpand=True)
        web.add_css_class("player")
        cfg = web.get_settings()
        cfg.set_media_playback_requires_user_gesture(False)
        cfg.set_enable_developer_extras(False)
        web.connect("decide-policy", self._politica)
        web.connect("enter-fullscreen", lambda *_: self.tela_cheia(True, pelo_player=True))
        web.connect("leave-fullscreen", lambda *_: self.tela_cheia(False, pelo_player=True))
        html = PLAYER.replace("__ID__", self.video.yt).replace("__INICIO__", str(int(self.pos)))
        web.load_html(html, "https://waytempo.local/")
        self.web = web
        self.erro_video = None
        self.area.append(web)

    def tela_cheia(self, ativo: bool, pelo_player: bool = False) -> bool:
        if ativo == self.cinema:
            return False
        self.cinema = ativo
        for w in (self.topo, self.barra, getattr(self, "seletor", None)):
            if w is not None:
                w.set_visible(not ativo)
        for lado in ("top", "bottom", "start", "end"):
            getattr(self, f"set_margin_{lado}")(0 if ativo else (12 if lado in ("top", "bottom") else 16))
        self.janela.modo_cinema(ativo)
        if not ativo:
            self._relogio()
        if not ativo and not pelo_player and self.web:
            self.web.evaluate_javascript(
                "document.fullscreenElement && document.exitFullscreen()", -1, None, None, None, None, None
            )
        if ativo and self.web:
            self.web.grab_focus()
        return False

    def _tecla(self, _c, tecla, _cod, _mod) -> bool:
        if tecla == Gdk.KEY_Escape and self.cinema:
            self.tela_cheia(False)
            return True
        return False

    def _politica(self, _web, decisao, tipo):
        if tipo == WebKit.PolicyDecisionType.NEW_WINDOW_ACTION:
            uri = decisao.get_navigation_action().get_request().get_uri()
            if uri:
                ferramentas.abrir_url(uri)
            decisao.ignore()
            return True
        return False

    def _mensagem(self, _ucm, valor) -> None:
        try:
            m = json.loads(valor.to_string())
        except ValueError:
            return
        if "t" in m and m["t"] is not None:
            self.pos = float(m["t"])
            self._atualizar_pos()
        if m.get("k") == "estado":
            self.tocando = m["v"] == 1
            if m["v"] in (0, 2):
                self._salvar_posicao(forcar=True)
        elif m.get("k") == "t":
            self.tocando = m.get("s") == 1
            self._salvar_posicao()
        elif m.get("k") == "erro":
            self.erro_video = m.get("v")
            limpar(self.area)
            self._montar_area_erro()

    def _montar_area_erro(self) -> None:
        self.area.append(self._sem_player(_("O YouTube não deixou tocar este vídeo aqui dentro.")))

    def _atualizar_pos(self) -> None:
        if getattr(self, "l_pos", None) is not None and self.video:
            self.l_pos.set_text(f"{self.video.titulo} · {mmss(self.pos)}")

    def _salvar_posicao(self, forcar: bool = False) -> None:
        if not self.t or not self.video:
            return
        agora = time.monotonic()
        mudou = abs(self.pos - self.salvo_pos) >= (1 if forcar else 30)
        if mudou and (forcar or agora - self.salvo_em >= 60):
            self.salvo_em = agora
            self.salvo_pos = self.pos
            self.servico.salvar_posicao(self.t.id, self.video.yt, self.pos)

    def _salvar_onde(self) -> None:
        if self.t and not self.t.videos and getattr(self, "onde", None) is not None:
            texto = self.onde.get_text().strip()
            if texto != self._pos_salva().get("texto", ""):
                self.servico.salvar_posicao(self.t.id, texto=texto)

    def _trocou_video(self, grupo, *_):
        novo = next((v for v in self.t.videos if v.yt == grupo.get_active_name()), None)
        if not novo or novo == self.video:
            return
        self._salvar_posicao(forcar=True)
        mesmo_assunto = novo.titulo.split(" (")[0] == self.video.titulo.split(" (")[0]
        inicio = self.pos if mesmo_assunto else self._pos_salva()["videos"].get(novo.yt, 0.0)
        self.video = novo
        if novo.idioma in ("pt", "en") and mesmo_assunto:
            self.servico.config.definir("geral", "idioma_video", novo.idioma)
        self.pos = inicio
        if self.web:
            self.area.remove(self.web)
        self._atualizar_pos()
        self._player()

    def _no_navegador(self) -> None:
        if self.video:
            if self.web:
                self.web.evaluate_javascript("waytempo('pausar')", -1, None, None, None, None, None)
            ferramentas.abrir_url(f"https://www.youtube.com/watch?v={self.video.yt}&t={int(self.pos)}s")

    def _barra(self, tr) -> None:
        limpar(self.barra)
        nota = botao(
            _("Abrir nota"),
            "suggested-action",
            icone="accessories-text-editor-symbolic",
            ao_clicar=self._nota,
            dica=_("Cria a nota desta aula, se ainda não existir, e abre no seu editor"),
        )
        self.barra.append(nota)
        if self.t.links and self.t.videos:
            self.barra.append(
                botao(
                    _("Material da aula"),
                    "flat",
                    icone="adw-external-link-symbolic",
                    ao_clicar=lambda: ferramentas.abrir_url(self.t.links[0].url),
                )
            )
        if tr.ambiente:
            self.barra.append(
                botao(
                    _("Abrir o {ambiente}").format(ambiente=tr.ambiente.titulo),
                    "flat",
                    icone="utilities-terminal-symbolic",
                    ao_clicar=lambda: ferramentas.abrir_url(tr.ambiente.url),
                )
            )
        self.barra.append(Gtk.Box(hexpand=True))
        self.barra.append(
            rotulo(_("Ctrl+Alt+P pausa a sessão de qualquer janela"), "minusculo", "sutil", valign=Gtk.Align.CENTER)
        )
        self.barra.append(botao(_("Ver tópico"), "flat", ao_clicar=lambda: self.janela.abrir_topico(self.t.id)))
        feito = self.t.id in self.servico.estado.concluidos_set()
        if not feito:
            self.barra.append(
                botao(_("Concluir aula"), "flat", icone="object-select-symbolic", ao_clicar=self._concluir)
            )

    def _nota(self) -> None:
        p = self.servico.garantir_nota(self.t)
        ferramentas.abrir_nota(self.servico.config.pasta("anotacoes"), p)

    def _concluir(self) -> None:
        self._salvar_posicao(forcar=True)
        self.servico.concluir_topico(self.t.id)
        self.janela.mostrar_toast(_("{titulo} concluído.").format(titulo=self.t.titulo))
        self.t = None
        self.video = None
        self.atualizar(recarregar=True)

    def _registrar_tempo(self) -> None:
        if self.t:
            DialogoAjuste(self).present(self.janela)

    def ir_para(self, segundos: float) -> None:
        self.pos = max(0.0, segundos)
        self._atualizar_pos()
        self._salvar_posicao(forcar=True)
        if self.web:
            self.web.evaluate_javascript(f"waytempo('ir', {int(self.pos)})", -1, None, None, None, None, None)

    def _botao_sessao(self) -> None:
        if not self.sessao.ativa:
            self.sessao.iniciar(self.t.id if self.t else "")
        else:
            self.sessao.pausar_ou_retomar()

    def _relogio(self) -> None:
        if self.cinema:
            return
        ses = self.sessao
        if not ses.ativa:
            self.l_fase.set_text(_("Sessão parada"))
            self.l_tempo.set_text("--:--")
            self.b_sessao.set_label(_("Começar"))
            self.b_parar.set_sensitive(self.t is not None)
            return
        fase = ses.timer.fase
        nome = {
            Fase.FOCO: _("Foco"),
            Fase.LIVRE: _("Foco livre"),
            Fase.PAUSA_CURTA: _("Pausa"),
            Fase.PAUSA_LONGA: _("Pausa longa"),
        }.get(fase, "")
        self.l_fase.set_text(_("{fase} · pausado").format(fase=nome) if ses.timer.pausado else nome)
        self.l_tempo.set_text(ses.texto_relogio())
        self.b_sessao.set_label(_("Retomar") if ses.timer.pausado else _("Pausar"))
        self.b_parar.set_sensitive(True)

    def _fase_trocada(self, _s, _antes: str, depois: str) -> None:
        if depois in (Fase.PAUSA_CURTA.value, Fase.PAUSA_LONGA.value) and self.web and self.tocando:
            self.web.evaluate_javascript("waytempo('pausar')", -1, None, None, None, None, None)

    def _tick(self) -> bool:
        if self.sessao.ativa:
            self._relogio()
        return True

    def checar_nota(self) -> None:
        if self.t and self.servico.checar_nota(self.t) and modo_jogo(self.servico):
            self.janela.mostrar_toast(_("+15 XP · anotação"))

    def sair(self) -> None:
        self.tela_cheia(False)
        self._salvar_posicao(forcar=True)
        self._salvar_onde()
        self.checar_nota()

    def parar_por_hoje(self) -> None:
        if self.web:
            self.web.evaluate_javascript("waytempo('pausar')", -1, None, None, None, None, None)
        self._salvar_posicao(forcar=True)
        self._salvar_onde()
        if self.sessao.ativa:
            self.sessao.parar()
        DialogoResumo(self.janela, self.t).present(self.janela)


class DialogoResumo(Adw.Dialog):
    def __init__(self, janela, t):
        super().__init__(title=_("Parar por hoje"), content_width=560)
        self.janela = janela
        self.t = t
        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar(show_end_title_buttons=False, show_start_title_buttons=False)
        hb.pack_start(botao(_("Pular"), ao_clicar=self._fim))
        hb.pack_end(botao(_("Salvar na nota"), "suggested-action", ao_clicar=self._salvar))
        tv.add_top_bar(hb)
        c = vbox(10, margin_top=12, margin_bottom=18, margin_start=18, margin_end=18)
        pos = janela.servico.estado.posicoes.get(t.id, {}) if t else {}
        onde = ""
        if pos.get("video"):
            onde = _("Você parou em {tempo}. O Início vai mostrar Retomar.").format(
                tempo=mmss(pos["videos"][pos["video"]])
            )
        elif pos.get("texto"):
            onde = _("Você parou em: {lugar}. O Início vai mostrar Retomar.").format(lugar=pos["texto"])
        if onde:
            c.append(rotulo(onde, "destaque", wrap=True))
        c.append(
            rotulo(
                _("Resumo rápido (opcional). Vai para o fim da nota desta aula, com a data de hoje."),
                "sutil",
                wrap=True,
            )
        )
        self.texto = Gtk.TextView(
            wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=10, bottom_margin=10, left_margin=10, right_margin=10
        )
        self.texto.add_css_class("card")
        rol = Gtk.ScrolledWindow(child=self.texto, min_content_height=160)
        c.append(rol)
        tv.set_content(c)
        self.set_child(tv)

    def _salvar(self) -> None:
        b = self.texto.get_buffer()
        texto = b.get_text(b.get_start_iter(), b.get_end_iter(), False)
        if self.t and texto.strip():
            self.janela.servico.anexar_resumo(self.t, texto)
            self.janela.mostrar_toast(_("Resumo salvo na nota."))
        self._fim()

    def _fim(self) -> None:
        self.close()


def ler_mmss(texto: str) -> float:
    partes = [int(x) for x in texto.strip().split(":")]
    if not 1 <= len(partes) <= 3 or any(p < 0 for p in partes) or any(p >= 60 for p in partes[1:]):
        raise ValueError(texto)
    seg = 0
    for p in partes:
        seg = seg * 60 + p
    return float(seg)


class DialogoAjuste(Adw.Dialog):
    def __init__(self, pagina: PaginaEstudo):
        super().__init__(title=_("Ajustar tempo e posição"), content_width=520)
        self.pagina = pagina
        s = pagina.servico
        t = pagina.t
        hoje = s.hoje()
        self.registrado = sum(
            int(ev.dados["segundos"]) // 60 for ev in s.focos_do_dia(hoje) if ev.dados.get("topico") == t.id
        )
        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar(show_end_title_buttons=False, show_start_title_buttons=False)
        hb.pack_start(botao(_("Cancelar"), ao_clicar=self.close))
        hb.pack_end(botao(_("Salvar"), "suggested-action", ao_clicar=self._salvar))
        tv.add_top_bar(hb)
        c = vbox(18, margin_top=12, margin_bottom=18, margin_start=18, margin_end=18)

        g = Adw.PreferencesGroup(title=_("Tempo de estudo"))
        sessao = pagina.sessao
        descricao = _(
            "Se o cronômetro perdeu tempo, aumente o total; a diferença entra como tempo registrado à mão. "
            "Para tirar tempo, apague o bloco na tela Foco."
        )
        if sessao.ativa and sessao.topico == t.id and sessao.em_foco:
            descricao += " " + _("O bloco que está rodando agora ({tempo}) entra quando fechar.").format(
                tempo=sessao.texto_relogio()
            )
        g.set_description(descricao)
        g.add(Adw.ActionRow(use_markup=False, title=_("Tópico"), subtitle=t.titulo))
        self.minutos = Adw.SpinRow.new_with_range(self.registrado, self.registrado + 600, 5)
        self.minutos.set_title(_("Estudado hoje nesta aula (min)"))
        self.minutos.set_value(self.registrado)
        g.add(self.minutos)
        c.append(g)

        self.posicao = None
        if pagina.video:
            gv = Adw.PreferencesGroup(
                title=_("Vídeo"),
                description=_("Onde a aula está. Mude se o ponto de retomada se perdeu; o player pula para lá."),
            )
            self.posicao = Adw.EntryRow(
                title=_("Posição em {video} (mm:ss)").format(video=pagina.video.titulo), text=mmss(pagina.pos)
            )
            gv.add(self.posicao)
            c.append(gv)
        tv.set_content(c)
        self.set_child(tv)

    def _salvar(self) -> None:
        p = self.pagina
        nova_pos = None
        if self.posicao is not None:
            try:
                nova_pos = ler_mmss(self.posicao.get_text())
            except ValueError:
                p.janela.mostrar_toast(_("Posição inválida. Use mm:ss, por exemplo 32:13 ou 1:05:00."))
                return
        a_mais = int(self.minutos.get_value()) - self.registrado
        if a_mais > 0:
            fim = datetime.now().astimezone()
            p.servico.registrar_foco(fim - timedelta(minutes=a_mais), a_mais * 60, p.t.id, "manual")
        if nova_pos is not None and abs(nova_pos - p.pos) >= 1:
            p.ir_para(nova_pos)
        self.close()
        if a_mais > 0:
            p.janela.mostrar_toast(_("+{n} min registrados.").format(n=a_mais))
