"""Abre o programa instalado (na nuvem) e fotografa as telas reais, para conferir e montar o guia."""
import os
import pathlib
import subprocess
import time
import urllib.request

from playwright.sync_api import sync_playwright

SAIDA = pathlib.Path("resultados")
PORTA = 9222
FIM = chr(10)
CONTROLES = "button, input, [role=button], a"
JS_CONTROLES = (
    "els => els.map(e => [e.tagName, (e.innerText || '').trim().slice(0, 60),"
    " e.getAttribute('aria-label') || '', e.getAttribute('placeholder') || ''].join(' | '))"
)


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
    pagina.wait_for_timeout(4000)
    pagina.screenshot(path=str(SAIDA / f"{nome}.png"))
    textos.append(FIM.join([f"===== {nome} =====", pagina.inner_text("body"), "--- controles ---"]))
    textos.append(FIM.join(pagina.eval_on_selector_all(CONTROLES, JS_CONTROLES)))


def clicar(pagina, rotulos: list, nome: str, textos: list) -> bool:
    for rotulo in rotulos:
        alvo = pagina.get_by_text(rotulo, exact=True)
        if not alvo.count():
            alvo = pagina.get_by_text(rotulo, exact=False)
        if alvo.count():
            try:
                alvo.first.click(timeout=10000)
            except Exception as erro:  # registra e tenta o proximo rotulo
                textos.append(f"Nao consegui clicar em {rotulo}: {erro}")
                continue
            foto(pagina, nome, textos)
            return True
    textos.append(f"Nao achei: {rotulos}")
    return False


def main() -> int:
    SAIDA.mkdir(exist_ok=True)
    goose = pathlib.Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Goose" / "Goose.exe"
    trabalho = pathlib.Path.home() / "Documents" / "Dragao Azul"
    ambiente = dict(os.environ, GOOSE_MODE="smart_approve")
    processo = subprocess.Popen([str(goose), f"--remote-debugging-port={PORTA}"], cwd=trabalho, env=ambiente)
    textos: list = []
    try:
        if not esperar_porta():
            textos.append("O programa nao abriu a porta de inspecao.")
            from PIL import ImageGrab

            ImageGrab.grab().save(SAIDA / "area-de-trabalho.png")
            return 1
        with sync_playwright() as p:
            navegador = p.chromium.connect_over_cdp(f"http://127.0.0.1:{PORTA}")
            time.sleep(20)
            paginas = [pg for c in navegador.contexts for pg in c.pages]
            if not paginas:
                textos.append("Nenhuma janela encontrada.")
                return 1
            pagina = paginas[0]
            pagina.set_viewport_size({"width": 1280, "height": 800})
            foto(pagina, "01-abertura", textos)
            clicar(pagina, ["Connect to a Provider"], "02-provedores", textos)
            campo = pagina.locator("input").first
            campo.click()
            campo.press_sequentially("Google", delay=80)
            foto(pagina, "03-lista", textos)
            if clicar(pagina, ["Google Gemini"], "04-google-chave", textos):
                chave = pagina.locator("input[type=password], input[placeholder*=KEY i]")
                if chave.count():
                    chave.first.fill("exemplo-de-chave-nao-real")
                    foto(pagina, "05-chave-colada", textos)
        return 0
    finally:
        (SAIDA / "textos-das-telas.txt").write_text((FIM + FIM).join(textos), encoding="utf-8")
        processo.terminate()
        subprocess.run(["taskkill", "/IM", "Goose.exe", "/F"], capture_output=True)
        subprocess.run(["taskkill", "/IM", "goosed.exe", "/F"], capture_output=True)


if __name__ == "__main__":
    raise SystemExit(main())
