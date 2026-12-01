"""IAs de mentira para os testes: nenhuma chave real e nenhuma internet."""
import base64
import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CHAVE_BOA = "gsk_" + "t" * 48  # chave inventada, só vale nas IAs de mentira


class Falsas:
    def __init__(self):
        self.pedidos: list = []          # (ia, caminho, corpo)
        self.erro: dict = {}             # ia -> código de erro forçado
        self.responder = None            # função(corpo) -> mensagem do assistente
        self.desafio = None
        self.lista: list = []            # modelos extras anunciados
        self.sumidos: set = set()        # modelos que respondem 410
        dono = self

        class Pedido(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def _json(self, codigo, dados, extra=None):
                corpo = json.dumps(dados).encode()
                self.send_response(codigo)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(corpo)))
                for nome, valor in (extra or {}).items():
                    self.send_header(nome, valor)
                self.end_headers()
                self.wfile.write(corpo)

            def do_GET(self):
                _, ia, *resto = self.path.split("/")
                dono.pedidos.append((ia, "/".join(resto), None))
                if self.headers.get("Authorization") != "Bearer " + CHAVE_BOA:
                    return self._json(401, {"error": "chave"})
                extras = [{"id": m} for m in dono.lista]
                return self._json(200, {"data": [{"id": "models/modelo-" + ia}, {"id": "outro-pago"}] + extras})

            def do_POST(self):
                _, ia, *resto = self.path.split("/")
                caminho = "/".join(resto)
                corpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                dono.pedidos.append((ia, caminho, corpo))
                if ia == "login":
                    desafio = base64.urlsafe_b64encode(
                        hashlib.sha256(corpo["code_verifier"].encode()).digest()).decode().rstrip("=")
                    if corpo["code"] == "codigo-bom" and desafio == dono.desafio:
                        return self._json(200, {"key": CHAVE_BOA})
                    return self._json(403, {"error": "codigo"})
                if corpo.get("model") in dono.sumidos:
                    return self._json(410, {"error": "modelo retirado"})
                if ia in dono.erro:
                    return self._json(dono.erro[ia], {"error": {"message": "falha simulada"}}, {"retry-after": "30"})
                mensagem = dono.responder(corpo) if dono.responder else {"content": "resposta de " + ia}
                fim = "tool_calls" if mensagem.get("tool_calls") else "stop"
                base = {"id": "x", "created": 1, "model": corpo["model"]}
                extra = {"x-ratelimit-remaining-requests": "900", "x-ratelimit-limit-requests": "1000"} if ia == "groq" else {}
                if not corpo.get("stream"):
                    return self._json(200, dict(base, object="chat.completion", choices=[
                        {"index": 0, "message": dict(mensagem, role="assistant"), "finish_reason": fim}]), extra)
                delta = dict(mensagem, role="assistant")
                for n, chamada in enumerate(delta.get("tool_calls") or []):
                    chamada["index"] = n
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                for nome, valor in extra.items():
                    self.send_header(nome, valor)
                self.end_headers()
                for pedaco in (dict(base, object="chat.completion.chunk",
                                    choices=[{"index": 0, "delta": delta, "finish_reason": None}]),
                               dict(base, object="chat.completion.chunk",
                                    choices=[{"index": 0, "delta": {}, "finish_reason": fim}])):
                    self.wfile.write(f"data: {json.dumps(pedaco)}\n\n".encode())
                self.wfile.write(b"data: [DONE]\n\n")

        self.servidor = ThreadingHTTPServer(("127.0.0.1", 0), Pedido)
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.servidor.server_address[1]}"

    def provedores(self, originais: dict) -> dict:
        """Mesmas IAs, mas apontando para os endereços de mentira."""
        return {pid: dict(info, base=f"{self.url}/{pid}", modelos=["modelo-" + pid], reserva=None)
                for pid, info in originais.items()}

    def parar(self):
        self.servidor.shutdown()
        self.servidor.server_close()
