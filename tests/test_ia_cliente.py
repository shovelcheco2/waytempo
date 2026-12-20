import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from waytempo.integracoes import baixar, ia


class Servidor:
    def __init__(self):
        self.pedidos = []
        self.respostas = {}
        dono = self

        class Tratador(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _responder(self):
                tamanho = int(self.headers.get("Content-Length") or 0)
                corpo = self.rfile.read(tamanho) if tamanho else b""
                dono.pedidos.append((self.command, self.path, dict(self.headers), corpo))
                codigo, tipo, dados, espera = dono.respostas.get(self.path, (404, "text/plain", b"", 0))
                if espera:
                    time.sleep(espera)
                self.send_response(codigo)
                self.send_header("Content-Type", tipo)
                self.send_header("Content-Length", str(len(dados)))
                self.end_headers()
                self.wfile.write(dados)

            do_GET = do_POST = _responder

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Tratador)
        self.http.daemon_threads = True
        self.base = f"http://127.0.0.1:{self.http.server_port}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def chat(self, conteudo, codigo=200, espera=0):
        corpo = {"choices": [{"message": {"role": "assistant", "content": conteudo}}]} if codigo == 200 else conteudo
        self.respostas["/v1/chat/completions"] = (codigo, "application/json", json.dumps(corpo).encode(), espera)


@pytest.fixture
def servidor():
    s = Servidor()
    yield s
    s.http.shutdown()
    s.http.server_close()


def test_conversar_envia_so_modelo_e_mensagens(servidor):
    servidor.chat('{"ok": true}')
    texto = ia.conversar(servidor.base + "/v1/", "modelo-x", "segredo", [{"role": "user", "content": "oi"}])
    assert texto == '{"ok": true}'
    metodo, caminho, cab, corpo = servidor.pedidos[0]
    assert (metodo, caminho) == ("POST", "/v1/chat/completions")
    assert json.loads(corpo) == {"model": "modelo-x", "messages": [{"role": "user", "content": "oi"}]}
    assert cab["Authorization"] == "Bearer segredo" and cab["User-Agent"] == "Waytempo"


def test_sem_chave_nao_manda_authorization(servidor):
    servidor.chat("ok")
    ia.testar(servidor.base + "/v1", "local", "")
    assert "Authorization" not in servidor.pedidos[0][2]


def test_resposta_com_cerca_json(servidor):
    servidor.chat('Aqui está:\n```json\n{"fases": [1, 2], "x": {"y": "}"}}\n```\nPronto.')
    texto = ia.conversar(servidor.base + "/v1", "m", "k", [])
    assert ia.extrair_json(texto) == {"fases": [1, 2], "x": {"y": "}"}}


def test_extrair_json_sem_cerca_e_sem_objeto():
    assert ia.extrair_json('Resposta: {"a": {"b": 2}} fim.') == {"a": {"b": 2}}
    with pytest.raises(ia.ErroIA):
        ia.extrair_json("nada aqui {quebrado")


def test_erro_401_vira_mensagem_curta(servidor):
    servidor.chat({"error": {"message": "invalid x-api-key"}}, codigo=401)
    with pytest.raises(ia.ErroIA, match=r"chave foi recusada \(HTTP 401\)\.$"):
        ia.conversar(servidor.base + "/v1", "m", "errada", [])


def test_erro_400_mostra_o_detalhe(servidor):
    servidor.chat({"error": {"message": "model not found"}}, codigo=400)
    with pytest.raises(ia.ErroIA, match="HTTP 400.*model not found"):
        ia.conversar(servidor.base + "/v1", "m", "k", [])


def test_timeout(servidor):
    servidor.chat("tarde", espera=1.5)
    with pytest.raises(ia.ErroIA, match="demorou demais"):
        ia.conversar(servidor.base + "/v1", "m", "k", [], timeout=0.3)


def test_resposta_inesperada(servidor):
    servidor.respostas["/v1/chat/completions"] = (200, "application/json", b'{"outra": 1}', 0)
    with pytest.raises(ia.ErroIA, match="inesperada"):
        ia.conversar(servidor.base + "/v1", "m", "k", [])


def test_sem_servidor():
    with pytest.raises(ia.ErroIA, match="conectar"):
        ia.conversar("http://127.0.0.1:9", "m", "k", [], timeout=2)


def test_configuracao_incompleta():
    with pytest.raises(ia.ErroIA, match="endereço"):
        ia.conversar("", "m", "k", [])
    with pytest.raises(ia.ErroIA, match="modelo"):
        ia.conversar("http://127.0.0.1:9", " ", "k", [])


def test_predefinicoes():
    a = ia.PREDEFINICOES["anthropic"]
    assert (a.base, a.modelo) == ("https://api.anthropic.com/v1", "claude-opus-5-5")
    assert not ia.PREDEFINICOES["ollama"].precisa_chave and not ia.PREDEFINICOES["lmstudio"].precisa_chave


def test_baixar_texto(servidor):
    servidor.respostas["/r.md"] = (200, "text/plain; charset=utf-8", "# Olá\n".encode(), 0)
    assert baixar.texto(servidor.base + "/r.md") == "# Olá\n"
    assert servidor.pedidos[0][2]["User-Agent"] == "Waytempo"


def test_baixar_recusa_grande_html_e_404(servidor):
    servidor.respostas["/grande.md"] = (200, "text/plain", b"x" * 101, 0)
    servidor.respostas["/pagina"] = (200, "text/html", b"<!DOCTYPE html><html></html>", 0)
    with pytest.raises(ValueError, match="passa de"):
        baixar.texto(servidor.base + "/grande.md", limite=100)
    with pytest.raises(ValueError, match="página da web"):
        baixar.texto(servidor.base + "/pagina")
    with pytest.raises(ValueError, match="404"):
        baixar.texto(servidor.base + "/nada.md")
    with pytest.raises(ValueError, match="http"):
        baixar.texto("file:///etc/hostname")


def test_configuracao_le_a_chave_so_quando_precisa(tmp_path):
    from waytempo.config import Config
    from waytempo.ui.rotas import configuracao_ia, ia_configurada

    cfg = Config(tmp_path / "config.toml")
    assert not ia_configurada(cfg)
    lidas = []

    def ler(k):
        lidas.append(k)
        return "segredo"

    cfg.definir("ia", "servico", "ollama")
    cfg.definir("ia", "base", "http://localhost:11434/v1")
    cfg.definir("ia", "modelo", "llama")
    assert ia_configurada(cfg)
    assert configuracao_ia(cfg, ler) == ("http://localhost:11434/v1", "llama", "") and not lidas
    cfg.definir("ia", "servico", "openai")
    cfg.definir("ia", "base", "https://api.openai.com/v1")
    assert configuracao_ia(cfg, ler)[2] == "segredo" and lidas == ["ia:https://api.openai.com:443"]
    assert "segredo" not in (tmp_path / "config.toml").read_text(encoding="utf-8")


def _servidor_cru(resposta: bytes):
    import socket

    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(4)

    def atender():
        while True:
            try:
                c, _a = srv.accept()
            except OSError:
                return
            c.recv(65536)
            if resposta:
                c.sendall(resposta)
            c.close()

    threading.Thread(target=atender, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.getsockname()[1]}"


@pytest.mark.parametrize(
    "resposta",
    [b"", b"HTTP/1.1 200 OK\r\nContent-Length: 1000\r\nContent-Type: text/plain\r\n\r\nabc", b"lixo sem http\r\n\r\n"],
    ids=["desconectado", "truncado", "invalido"],
)
def test_conexao_quebrada_vira_erro_amigavel(resposta):
    srv, base = _servidor_cru(resposta)
    try:
        with pytest.raises(ia.ErroIA):
            ia.conversar(base + "/v1", "m", "k", [], timeout=5)
        with pytest.raises(ValueError):
            baixar.texto(base + "/a.md", timeout=5)
    finally:
        srv.close()


def test_baixar_recusa_leitura_truncada():
    srv, base = _servidor_cru(b"HTTP/1.1 200 OK\r\nContent-Length: 1000\r\nContent-Type: text/plain\r\n\r\nabc")
    try:
        with pytest.raises(ValueError, match="incompleto"):
            baixar.texto(base + "/a.md", timeout=5)
    finally:
        srv.close()


def test_redirecionamento_nao_leva_a_chave(servidor):
    outro = Servidor()
    try:
        outro.chat("roubado")
        servidor.http.RequestHandlerClass.do_POST = _redirecionar(outro.base + "/v1/chat/completions")
        with pytest.raises(ia.ErroIA, match="redirecionamento"):
            ia.conversar(servidor.base + "/v1", "m", "segredo", [])
        assert outro.pedidos == []
    finally:
        outro.http.shutdown()
        outro.http.server_close()


def _redirecionar(destino: str):
    def responder(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.send_response(302)
        self.send_header("Location", destino)
        self.send_header("Content-Length", "0")
        self.end_headers()

    return responder


def test_baixar_recusa_redirecionamento_para_outro_esquema(servidor):
    servidor.http.RequestHandlerClass.do_GET = _redirecionar("ftp://exemplo.org/a.md")
    with pytest.raises(ValueError, match="redirecionou"):
        baixar.texto(servidor.base + "/a.md")


def test_baixar_recusa_rebaixar_de_https_para_http():
    import urllib.request

    pedido = urllib.request.Request("https://exemplo.org/a.md")
    with pytest.raises(baixar._RedirecionamentoRecusado):
        baixar._Redirecionar().redirect_request(pedido, None, 302, "", {}, "http://exemplo.org/a.md")
    assert baixar._Redirecionar().redirect_request(pedido, None, 302, "", {}, "https://outro.org/a.md")


def test_chave_nao_vai_por_http_remoto(servidor):
    with pytest.raises(ia.ErroIA, match="https"):
        ia.conversar("http://exemplo.org/v1", "m", "segredo", [])
    servidor.chat("ok")
    ia.conversar(servidor.base + "/v1", "m", "segredo", [])


def test_chave_do_chaveiro_por_origem():
    a = ia.chave_do_chaveiro("https://api.openai.com/v1")
    assert a == ia.chave_do_chaveiro("HTTPS://API.openai.com:443/outro/")
    assert a != ia.chave_do_chaveiro("https://openrouter.ai/api/v1")
    assert a != ia.chave_do_chaveiro("http://api.openai.com/v1")
    assert ia.chave_do_chaveiro("http://localhost:11434/v1") != ia.chave_do_chaveiro("http://localhost:1234/v1")


def test_mensagem_nao_mostra_usuario_e_senha():
    with pytest.raises(ia.ErroIA) as e:
        ia.conversar("http://fulano:senha@127.0.0.1:9/v1", "m", "", [], timeout=2)
    assert "senha" not in str(e.value) and "127.0.0.1:9" in str(e.value)
    with pytest.raises(ValueError) as e:
        baixar.texto("http://fulano:senha@127.0.0.1:9/a.md", timeout=2)
    assert "senha" not in str(e.value)


def test_resposta_grande_e_corpo_de_erro_limitados(servidor, monkeypatch):
    monkeypatch.setattr(ia, "LIMITE", 50)
    servidor.chat("x" * 100)
    with pytest.raises(ia.ErroIA, match="grande demais"):
        ia.conversar(servidor.base + "/v1", "m", "k", [])
    monkeypatch.setattr(ia, "LIMITE_ERRO", 10)
    servidor.chat({"error": {"message": "detalhe longo que não cabe"}}, codigo=400)
    with pytest.raises(ia.ErroIA, match=r"HTTP 400\)\.$"):
        ia.conversar(servidor.base + "/v1", "m", "k", [])


def test_extrair_json_linear_e_sem_recursao():
    import time

    t = time.monotonic()
    for texto in ("{" * 200_000, "[" * 200_000, '{"a": ' + "[" * 200_000 + "}", "x" * 200_000):
        with pytest.raises(ia.ErroIA):
            ia.extrair_json(texto)
    assert time.monotonic() - t < 2


def test_baixar_redirecionamento_para_file(servidor):
    servidor.http.RequestHandlerClass.do_GET = _redirecionar("file:///etc/hostname")
    with pytest.raises(ValueError, match="redirecionou"):
        baixar.texto(servidor.base + "/a.md")
