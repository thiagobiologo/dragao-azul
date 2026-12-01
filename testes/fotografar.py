"""Abre o programa instalado (na nuvem) e fotografa as telas reais, para conferir e montar o guia."""
import os
import pathlib
import subprocess
import time
import urllib.request

from playwright.sync_api import sync_playwright

SAIDA = pathlib.Path("resultados")
PORTA = 9222


def esperar_porta(segundos: int = 120) -> bool:
    fim = time.time() + segundos
    while time.time() < fim:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{PORTA}/json/version", timeout=3)
            return True
        except OSError:
            time.sleep(3)
    return False


def foto(pagina, nome: str, textos: list) -> None:
    pagina.wait_for_timeout(3000)
    pagina.screenshot(path=str(SAIDA / f"{nome}.png"))
    textos.append(f"===== {nome} =====\n{pagina.inner_text('body')}\n")


def main() -> int:
    SAIDA.mkdir(exist_ok=True)
    goose = pathlib.Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Goose" / "Goose.exe"
    trabalho = pathlib.Path.home() / "Documents" / "Dragao Azul"
    ambiente = dict(os.environ, GOOSE_MODE="smart_approve")
    processo = subprocess.Popen([str(goose), f"--remote-debugging-port={PORTA}"], cwd=trabalho, env=ambiente)
    textos: list = []
    try:
        if not esperar_porta():
            textos.append("O programa nao abriu a porta de inspecao.\n")
            from PIL import ImageGrab

            ImageGrab.grab().save(SAIDA / "area-de-trabalho.png")
            return 1
        with sync_playwright() as p:
            navegador = p.chromium.connect_over_cdp(f"http://127.0.0.1:{PORTA}")
            time.sleep(20)
            paginas = [pg for c in navegador.contexts for pg in c.pages]
            if not paginas:
                textos.append("Nenhuma janela encontrada.\n")
                return 1
            pagina = paginas[0]
            pagina.set_viewport_size({"width": 1280, "height": 800})
            foto(pagina, "01-abertura", textos)
            for numero, rotulo in enumerate(["Quick Setup with API Key", "Other Providers"], start=2):
                alvo = pagina.get_by_text(rotulo, exact=False)
                if alvo.count():
                    alvo.first.click()
                    foto(pagina, f"0{numero}-{rotulo.split()[0].lower()}", textos)
                    if numero == 2:
                        pagina.reload()
                        pagina.wait_for_timeout(8000)
                else:
                    textos.append(f"Nao achei o texto: {rotulo}\n")
        return 0
    finally:
        (SAIDA / "textos-das-telas.txt").write_text("\n".join(textos), encoding="utf-8")
        processo.terminate()
        subprocess.run(["taskkill", "/IM", "Goose.exe", "/F"], capture_output=True)
        subprocess.run(["taskkill", "/IM", "goosed.exe", "/F"], capture_output=True)


if __name__ == "__main__":
    raise SystemExit(main())
