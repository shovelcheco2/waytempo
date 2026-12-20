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
    assert ia.extrair_json('Resposta: {"a": 1} e mais {"b": 2}') == {"a": 1}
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
    assert configuracao_ia(cfg, ler)[2] == "segredo" and lidas == ["ia"]
    assert "segredo" not in (tmp_path / "config.toml").read_text(encoding="utf-8")
