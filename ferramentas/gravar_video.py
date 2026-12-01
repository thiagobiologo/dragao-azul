"""Grava o vídeo do guia (MP4) usando o Chrome instalado.

Precisa das narrações em ferramentas/voz/<cena>.wav.
Uso:  python ferramentas/gravar_video.py                      grava o vídeo
      python ferramentas/gravar_video.py --previa PASTA       salva uma folha com as cenas paradas
"""
import base64
import functools
import http.server
import io
import pathlib
import sys
import threading

import av
from playwright.sync_api import sync_playwright

AQUI = pathlib.Path(__file__).resolve().parent
SAIDA = AQUI.parent / "video" / "passo-a-passo.mp4"
CAPA = AQUI.parent / "video" / "capa.jpg"
CENAS = ["inicio", "baixar", "extrair", "instalar", "aviso", "janela", "chave", "openrouter", "medidor", "pedir", "permitir", "cuidados"]


class Quieto(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def remontar(origem: bytes, destino: pathlib.Path) -> None:
    """Troca o MP4 fragmentado do navegador por um MP4 comum, que toca em qualquer lugar."""
    with av.open(io.BytesIO(origem)) as entrada, av.open(str(destino), "w", options={"movflags": "faststart"}) as saida:
        fluxos = {s.index: saida.add_stream_from_template(s) for s in entrada.streams}
        for pacote in entrada.demux():
            if pacote.dts is None:
                continue
            pacote.stream = fluxos[pacote.stream.index]
            saida.mux(pacote)


def main() -> None:
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quieto, directory=str(AQUI)))
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        navegador = p.chromium.launch(channel="chrome", args=["--autoplay-policy=no-user-gesture-required"])
        pagina = navegador.new_page()
        erros: list = []
        pagina.on("pageerror", lambda e: erros.append(str(e)))
        pagina.goto(f"http://127.0.0.1:{servidor.server_port}/video/video.html")
        if "--previa" in sys.argv:
            from PIL import Image

            pasta = pathlib.Path(sys.argv[sys.argv.index("--previa") + 1])
            pasta.mkdir(parents=True, exist_ok=True)
            quadros = [(c, t) for c in CENAS for t in (0.3, 0.93)]
            folha = Image.new("RGB", (4 * 480, 6 * 270), "white")
            for n, (cena, t) in enumerate(quadros):
                dados = pagina.evaluate("([c, t]) => mostrar(c, t)", [cena, t])
                imagem = Image.open(io.BytesIO(base64.b64decode(dados))).convert("RGB").resize((480, 270))
                folha.paste(imagem, ((n % 4) * 480, (n // 4) * 270))
            folha.save(pasta / "folha.png")
            print("previa salva; erros:", erros)
        else:
            r = pagina.evaluate("() => gravar()")
            SAIDA.parent.mkdir(parents=True, exist_ok=True)
            remontar(base64.b64decode(r["b64"]), SAIDA)
            capa = base64.b64decode(pagina.evaluate("() => mostrar('inicio', 0.0)"))
            from PIL import Image

            Image.open(io.BytesIO(capa)).convert("RGB").save(CAPA, quality=85)
            with av.open(str(SAIDA)) as v:
                trilhas = [(s.type, s.codec_context.name) for s in v.streams]
                print(f"{SAIDA.name}: {v.duration / 1e6:.1f}s, {SAIDA.stat().st_size / 1048576:.1f} MB, {trilhas}")
            print("erros:", erros)
        navegador.close()
    servidor.shutdown()


if __name__ == "__main__":
    main()
