"""Programa do Dragão Azul: servidor local (só neste computador), conector de IAs, medidor e atalhos.

Comandos:  preparar | servir | abrir | ias | parar
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes
import hmac
import json
import os
import pathlib
import secrets
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))  # o Python portátil não inclui a pasta do programa sozinho
import nucleo  # noqa: E402

PORTA = 47821
PASTA_PADRAO = pathlib.Path(os.environ.get("LOCALAPPDATA", str(AQUI))) / "DragaoAzul"
ESPERA_CHAVE = 300


def segredo(pasta: pathlib.Path) -> str:
    arquivo = pasta / "segredo.txt"
    if not arquivo.exists():
        pasta.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(secrets.token_urlsafe(32), encoding="ascii")
    return arquivo.read_text(encoding="ascii").strip()


# ---------------------------------------------------------------- área de transferência
def ler_copiado() -> str:
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    u.GetClipboardData.restype = ctypes.c_void_p
    k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalLock.argtypes = k.GlobalUnlock.argtypes = [ctypes.c_void_p]
    k.GlobalSize.restype = ctypes.c_size_t
    k.GlobalSize.argtypes = [ctypes.c_void_p]
    if not u.OpenClipboard(None):
        return ""
    try:
        bloco = u.GetClipboardData(13)  # texto
        if not bloco or k.GlobalSize(bloco) > 4096:  # chave é curta; texto grande é ignorado
            return ""
        ponteiro = k.GlobalLock(bloco)
        if not ponteiro:
            return ""
        try:
            return ctypes.wstring_at(ponteiro)
        finally:
            k.GlobalUnlock(bloco)
    finally:
        u.CloseClipboard()


def limpar_copiado() -> None:
    u = ctypes.windll.user32
    if u.OpenClipboard(None):
        u.EmptyClipboard()
        u.CloseClipboard()


class Captura:
    """Depois que a pessoa pede, espera ela copiar a chave daquela IA. Só olha textos com o formato da chave."""

    def __init__(self, dragao, ler=ler_copiado, limpar=limpar_copiado, intervalo: float = 1.0):
        self.dragao, self.ler, self.limpar, self.intervalo = dragao, ler, limpar, intervalo
        self.situacao = {"provedor": None, "fase": "parada", "mensagem": ""}
        self._vez = 0

    def iniciar(self, provedor: str, duracao: float = ESPERA_CHAVE) -> None:
        self._vez += 1
        self.situacao = {"provedor": provedor, "fase": "esperando", "mensagem": ""}
        threading.Thread(target=self._esperar, args=(provedor, self._vez, duracao), daemon=True).start()

    def cancelar(self) -> None:
        self._vez += 1
        self.situacao = {"provedor": None, "fase": "parada", "mensagem": ""}

    def _esperar(self, provedor: str, vez: int, duracao: float) -> None:
        fim, recusadas = time.time() + duracao, set()
        while vez == self._vez and time.time() < fim:
            chave = self.dragao.reconhecer(provedor, self.ler())
            if chave and chave not in recusadas:
                self.situacao = {"provedor": provedor, "fase": "testando", "mensagem": ""}
                ok, mensagem = self.dragao.conectar(provedor, chave)
                if vez != self._vez:
                    return
                if ok:
                    self.limpar()
                    self.situacao = {"provedor": provedor, "fase": "pronto", "mensagem": mensagem}
                    return
                recusadas.add(chave)
                self.situacao = {"provedor": provedor, "fase": "esperando", "mensagem": mensagem}
            time.sleep(self.intervalo)
        if vez == self._vez:
            self.situacao = {"provedor": provedor, "fase": "venceu",
                             "mensagem": "Não vi a chave ser copiada. Clique de novo quando quiser."}


# ---------------------------------------------------------------- servidor local
def _resposta_pronta(texto: str, fluxo: bool) -> bytes:
    base = {"id": "dragao-aviso", "created": int(time.time()), "model": "dragao"}
    if not fluxo:
        return json.dumps(dict(base, object="chat.completion", choices=[
            {"index": 0, "message": {"role": "assistant", "content": texto}, "finish_reason": "stop"}],
            usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0})).encode()
    partes = [dict(base, object="chat.completion.chunk", choices=[
        {"index": 0, "delta": {"role": "assistant", "content": texto}, "finish_reason": None}]),
        dict(base, object="chat.completion.chunk", choices=[{"index": 0, "delta": {}, "finish_reason": "stop"}])]
    return ("".join(f"data: {json.dumps(p)}\n\n" for p in partes) + "data: [DONE]\n\n").encode()


def criar_servidor(dragao, porta: int = PORTA, captura=None) -> ThreadingHTTPServer:
    chave_local = segredo(dragao.pasta)
    chave_pagina = secrets.token_urlsafe(24)
    captura = captura or Captura(dragao)

    class Pedido(BaseHTTPRequestHandler):
        server_version = "DragaoAzul"

        def log_message(self, *_):  # nada de registrar endereços ou conteúdo
            pass

        def enviar(self, codigo: int, corpo, tipo="application/json", extra=None):
            if not isinstance(corpo, bytes):
                corpo = json.dumps(corpo, ensure_ascii=False).encode()
            self.send_response(codigo)
            self.send_header("Content-Type", tipo + "; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            for nome, valor in (extra or {}).items():
                self.send_header(nome, valor)
            self.end_headers()
            self.wfile.write(corpo)

        def origem_ok(self) -> bool:
            porta_real = self.server.server_address[1]
            nomes = {f"127.0.0.1:{porta_real}", f"localhost:{porta_real}"}
            origem = self.headers.get("Origin")
            return self.headers.get("Host") in nomes and (origem is None or origem in {"http://" + n for n in nomes})

        def autorizado(self, esperado: str, cabecalho: str) -> bool:
            return hmac.compare_digest(self.headers.get(cabecalho, "").encode(), esperado.encode())

        def corpo_json(self) -> dict:
            tamanho = int(self.headers.get("Content-Length") or 0)
            if not 0 < tamanho <= 20_000_000:
                raise ValueError("tamanho inválido")
            dados = json.loads(self.rfile.read(tamanho))
            if not isinstance(dados, dict):
                raise ValueError("formato inválido")
            return dados

        def do_GET(self):
            if not self.origem_ok():
                return self.enviar(403, {"erro": "pedido recusado"})
            url = urllib.parse.urlsplit(self.path)
            consulta = urllib.parse.parse_qs(url.query)
            if url.path == "/saude":
                return self.enviar(200, {"app": "dragao-azul", "versao": nucleo.VERSAO})
            if url.path == "/":
                pagina = (AQUI / "pagina.html").read_text(encoding="utf-8").replace("__CHAVE_PAGINA__", chave_pagina)
                return self.enviar(200, pagina.encode(), "text/html")
            if url.path == "/api/estado" and self.autorizado(chave_pagina, "X-Dragao"):
                return self.enviar(200, {"ias": dragao.estado(), "captura": captura.situacao})
            if url.path == "/openrouter/entrar":
                retorno = f"http://localhost:{self.server.server_address[1]}/openrouter/retorno"
                return self.enviar(302, b"", "text/plain", {"Location": dragao.iniciar_login(retorno)})
            if url.path == "/openrouter/retorno":
                ok, _ = dragao.concluir_login(consulta.get("code", [""])[0])
                return self.enviar(302, b"", "text/plain", {"Location": "/?login=" + ("ok" if ok else "falhou")})
            if url.path == "/v1/models" and self.autorizado("Bearer " + chave_local, "Authorization"):
                return self.enviar(200, {"object": "list", "data": [{"id": "dragao", "object": "model"}]})
            return self.enviar(404, {"erro": "não encontrado"})

        def do_POST(self):
            if not self.origem_ok():
                return self.enviar(403, {"erro": "pedido recusado"})
            caminho = urllib.parse.urlsplit(self.path).path
            try:
                if caminho == "/v1/chat/completions":
                    if not self.autorizado("Bearer " + chave_local, "Authorization"):
                        return self.enviar(401, {"error": {"message": "sem autorização"}})
                    return self.conversar(self.corpo_json())
                if caminho == "/api/parar" and self.autorizado("Bearer " + chave_local, "Authorization"):
                    self.enviar(200, {"ok": True})
                    return threading.Thread(target=self.server.shutdown, daemon=True).start()
                if not self.autorizado(chave_pagina, "X-Dragao"):
                    return self.enviar(401, {"erro": "sem autorização"})
                dados = self.corpo_json()
                provedor = dados.get("provedor")
                if caminho == "/api/cancelar":
                    captura.cancelar()
                    return self.enviar(200, {"ok": True})
                if provedor not in dragao.provedores:
                    return self.enviar(400, {"erro": "IA desconhecida"})
                if caminho == "/api/capturar":
                    captura.iniciar(provedor)
                    return self.enviar(200, {"ok": True})
                if caminho == "/api/chave":
                    captura.cancelar()
                    ok, mensagem = dragao.conectar(provedor, str(dados.get("chave", "")))
                    return self.enviar(200, {"ok": ok, "mensagem": mensagem})
                if caminho == "/api/remover":
                    dragao.cofre.remover(provedor)
                    return self.enviar(200, {"ok": True})
                return self.enviar(404, {"erro": "não encontrado"})
            except (ValueError, KeyError):
                return self.enviar(400, {"erro": "pedido inválido"})

        def conversar(self, pedido: dict):
            fluxo = bool(pedido.get("stream"))
            tipo = "text/event-stream" if fluxo else "application/json"
            provedor, resposta, primeiro = dragao.completar(pedido)
            if provedor is None:
                return self.enviar(200, _resposta_pronta(resposta, fluxo), tipo)
            with resposta:
                if not fluxo:
                    return self.enviar(200, primeiro, tipo)
                self.send_response(200)
                self.send_header("Content-Type", tipo)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "close")
                self.end_headers()
                self.close_connection = True
                pedaco = primeiro
                try:
                    while pedaco:
                        self.wfile.write(pedaco)
                        if not pedaco.strip():
                            self.wfile.flush()
                        pedaco = resposta.readline()
                    self.wfile.write(b"\n")
                    self.wfile.flush()
                except (OSError, ValueError):  # a pessoa parou a resposta ou a conexão caiu; não repetir
                    dragao.anotar(f"{provedor}: resposta interrompida")

    class Servidor(ThreadingHTTPServer):
        daemon_threads = True
        allow_reuse_address = False  # no Windows, impede dois programas na mesma porta

    return Servidor(("127.0.0.1", porta), Pedido)


# ---------------------------------------------------------------- comandos
def no_ar(porta: int = PORTA) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{porta}/saude", timeout=2) as r:
            return json.load(r).get("app") == "dragao-azul"
    except (OSError, ValueError):
        return False


def ligar(pasta: pathlib.Path) -> bool:
    if no_ar():
        return True
    sinais = 0x00000008 | 0x00000200  # solto da janela atual
    subprocess.Popen([sys.executable, str(AQUI / "dragao.py"), "servir", "--pasta", str(pasta)],
                     creationflags=sinais, close_fds=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        if no_ar():
            return True
        time.sleep(0.5)
    return False


def preparar(pasta: pathlib.Path, goose: str, trabalho: str, provedores_goose: pathlib.Path) -> None:
    """Cria o segredo local e ensina o Goose a usar o Dragão como a IA dele."""
    chave = segredo(pasta)
    (pasta / "app.json").write_text(json.dumps({"goose": goose, "trabalho": trabalho}), encoding="utf-8")
    provedores_goose.mkdir(parents=True, exist_ok=True)
    definicao = {
        "name": "custom_dragao", "engine": "openai", "display_name": "Dragao Azul",
        "description": "IAs gratis com troca automatica", "api_key_env": "", "requires_auth": False,
        "base_url": f"http://127.0.0.1:{PORTA}/v1/chat/completions",
        "headers": {"Authorization": "Bearer " + chave},
        "models": [{"name": "dragao", "context_limit": 128000}],
        "dynamic_models": False, "supports_streaming": True, "timeout_seconds": 600,
    }
    (provedores_goose / "custom_dragao.json").write_text(json.dumps(definicao, indent=2), encoding="utf-8")


def avisar(texto: str) -> None:
    ctypes.windll.user32.MessageBoxW(None, texto, "Dragão Azul", 0x30)


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("comando", choices=["preparar", "servir", "abrir", "ias", "parar"])
    a.add_argument("--pasta", default=str(PASTA_PADRAO))
    a.add_argument("--goose")
    a.add_argument("--trabalho")
    a.add_argument("--provedores")
    o = a.parse_args()
    pasta = pathlib.Path(o.pasta)

    if o.comando == "preparar":
        preparar(pasta, o.goose, o.trabalho, pathlib.Path(o.provedores))
        return 0
    if o.comando == "servir":
        try:
            criar_servidor(nucleo.Dragao(pasta)).serve_forever()
        except OSError:
            return 0 if no_ar() else 1
        return 0
    if o.comando == "parar":
        if no_ar():
            pedido = urllib.request.Request(f"http://127.0.0.1:{PORTA}/api/parar", b"{}",
                                            {"Authorization": "Bearer " + segredo(pasta)})
            urllib.request.urlopen(pedido, timeout=10).close()
        return 0
    if not ligar(pasta):
        avisar("Não consegui ligar o Dragão Azul. Use o PEDIR-AJUDA.")
        return 1
    pagina = f"http://127.0.0.1:{PORTA}/"
    if o.comando == "ias":
        webbrowser.open(pagina)
        return 0
    dados = json.loads((pasta / "app.json").read_text(encoding="utf-8"))
    if not nucleo.Cofre(pasta).ler():
        webbrowser.open(pagina)
    subprocess.Popen([dados["goose"]], cwd=dados["trabalho"], env=dict(os.environ, GOOSE_MODE="smart_approve"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
