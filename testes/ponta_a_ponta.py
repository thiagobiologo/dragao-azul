"""Na nuvem: página das IAs + captura da chave copiada + conversa no Goose + pedido de permissão.

Usa IAs de mentira (testes/falsas.py). Fotografa as telas reais para conferir e montar o guia.
"""
import json
import os
import pathlib
import subprocess
import sys
import threading
import time
import urllib.request

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "pacote" / "app"), str(RAIZ / "testes")]
import dragao  # noqa: E402
import falsas  # noqa: E402
import nucleo  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

SAIDA = RAIZ / "resultados"
DADOS = pathlib.Path(os.environ["LOCALAPPDATA"]) / "DragaoAzul"
TRABALHO = pathlib.Path.home() / "Documents" / "Dragao Azul"
ARQUIVO = TRABALHO / "teste-dragao.txt"
textos: list = []
contexto: list = []   # tudo que o Goose mandou para a IA
nomes: set = set()    # ferramentas oferecidas
falhas = 0


def conferir(nome: str, ok: bool) -> None:
    global falhas
    falhas += 0 if ok else 1
    linha = ("APROVADO   " if ok else "REPROVADO  ") + nome
    print(linha, flush=True)
    with (SAIDA / "testes.txt").open("a", encoding="utf-8") as f:
        f.write(linha + "\n")


def foto(pagina, nome: str) -> None:
    pagina.wait_for_timeout(1500)
    pagina.screenshot(path=str(SAIDA / f"{nome}.png"))
    textos.append(f"===== {nome} =====\n{pagina.inner_text('body')[:3000]}")


def texto_de(mensagem: dict) -> str:
    conteudo = mensagem.get("content") or ""
    if isinstance(conteudo, list):
        return " ".join(p.get("text", "") for p in conteudo if isinstance(p, dict))
    return conteudo


def responder(corpo: dict) -> dict:
    """A 'inteligência' de mentira: responde oi, ou pede para criar um arquivo usando a ferramenta do Goose."""
    mensagens = corpo.get("messages", [])
    ultima = mensagens[-1] if mensagens else {}
    ferramentas = {f["function"]["name"]: f["function"].get("parameters", {}) for f in corpo.get("tools") or []}
    if ferramentas:
        textos.append("ferramentas oferecidas: " + ", ".join(sorted(ferramentas)))
        contexto.append(" ".join(texto_de(m) for m in mensagens) + " " + json.dumps(corpo.get("tools"), ensure_ascii=False))
        nomes.update(ferramentas)
    if ultima.get("role") == "tool":
        textos.append("retorno da ferramenta: " + texto_de(ultima)[:300])
        return {"content": "ARQUIVO-PRONTO"}
    if ferramentas and "crie o arquivo" in texto_de(ultima).lower():
        for nome, esquema in sorted(ferramentas.items(), key=lambda i: ("write" not in i[0], "shell" not in i[0])):
            campos = esquema.get("properties", {})
            if "write" in nome and "path" in campos and "content" in campos:
                argumentos = {"path": str(ARQUIVO), "content": "criado pelo teste"}
            elif "shell" in nome and "command" in campos:
                argumentos = {"command": f"echo criado pelo teste > \"{ARQUIVO}\""}
            else:
                continue
            return {"content": None, "tool_calls": [{"id": "chamada1", "type": "function",
                    "function": {"name": nome, "arguments": json.dumps(argumentos)}}]}
        return {"content": "SEM-FERRAMENTA-DE-ARQUIVO"}
    return {"content": "OI-DO-DRAGAO"}


def esperar(url: str, segundos: int = 120) -> bool:
    fim = time.time() + segundos
    while time.time() < fim:
        try:
            urllib.request.urlopen(url, timeout=3).close()
            return True
        except OSError:
            time.sleep(2)
    return False


def pagina_das_ias(p) -> None:
    navegador = p.chromium.launch(channel="chrome")
    contexto = navegador.new_context(viewport={"width": 1280, "height": 800})
    contexto.route(lambda u: not u.startswith("http://127.0.0.1"), lambda rota: rota.abort())
    pagina = contexto.new_page()
    pagina.goto(f"http://127.0.0.1:{dragao.PORTA}/")
    pagina.wait_for_selector("#ia-groq button")
    foto(pagina, "01-ias-vazio")
    subprocess.run(["powershell", "-NoProfile", "-Command", "Set-Clipboard -Value 'texto comum'"], check=True)
    pagina.locator("#ia-groq button").first.click()
    pagina.wait_for_selector("#ia-groq .aviso")
    pagina.bring_to_front()
    pagina.locator("#ia-groq").scroll_into_view_if_needed()
    foto(pagina, "02-ias-esperando")
    subprocess.run(["powershell", "-NoProfile", "-Command", f"Set-Clipboard -Value '{falsas.CHAVE_BOA}'"], check=True)
    try:
        pagina.wait_for_selector("#ia-groq .selo.ok", timeout=30000)
        conferir("a chave copiada foi capturada e conectada sozinha", True)
    except Exception:  # noqa: BLE001
        conferir("a chave copiada foi capturada e conectada sozinha", False)
    foto(pagina, "03-ias-conectada")
    sobra = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Clipboard"], capture_output=True, text=True)
    conferir("a chave foi apagada da área de transferência", falsas.CHAVE_BOA not in sobra.stdout)
    navegador.close()


def diagnostico(processo) -> None:
    textos.append(f"Goose ainda rodando: {processo.poll() is None}")
    lista = subprocess.run(["tasklist"], capture_output=True, text=True, errors="replace").stdout
    textos.append("processos: " + "; ".join(l.split()[0] for l in lista.splitlines() if "goose" in l.lower()))
    for base in (os.environ["APPDATA"],):
        registros = sorted((r for r in pathlib.Path(base).glob("*oose*/**/*.log")), key=lambda r: r.stat().st_mtime)
        registros += sorted(pathlib.Path(base, "Block").glob("**/*.log"), key=lambda r: r.stat().st_mtime)
        for r in registros[-4:]:
            textos.append(f"--- {r.name}\n" + r.read_text(encoding="utf-8", errors="replace")[-2500:])
    try:
        from PIL import ImageGrab

        ImageGrab.grab().save(SAIDA / "area-de-trabalho.png")
    except OSError as erro:
        textos.append(f"sem foto da área de trabalho: {erro}")


def conversa_no_goose(p) -> None:
    goose = pathlib.Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Goose" / "Goose.exe"
    processo = subprocess.Popen([str(goose), "--remote-debugging-port=9222"], cwd=TRABALHO,
                                env=dict(os.environ, GOOSE_MODE="smart_approve"))
    try:
        if not esperar("http://127.0.0.1:9222/json/version"):
            conferir("Goose abriu", False)
            return
        pagina = None
        for tentativa in range(24):
            time.sleep(5)
            navegador = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
            paginas = [pg for c in navegador.contexts for pg in c.pages]
            if paginas and tentativa >= 4:
                pagina = paginas[0]
                break
        if pagina is None:
            diagnostico(processo)
            conferir("janela do Goose apareceu", False)
            return
        pagina.set_viewport_size({"width": 1280, "height": 800})
        foto(pagina, "04-goose-aberto")
        conferir("Goose abre direto, sem pedir provedor", "Welcome to goose" not in pagina.inner_text("body"))
        campo = pagina.locator("textarea:visible, [contenteditable=true]:visible").first
        campo.click()
        campo.press_sequentially("diga oi", delay=40)
        campo.press("Enter")
        try:
            pagina.get_by_text("OI-DO-DRAGAO").first.wait_for(timeout=90000)
            conferir("a conversa passa pelo Dragão e responde", True)
        except Exception:  # noqa: BLE001
            conferir("a conversa passa pelo Dragão e responde", False)
        foto(pagina, "05-goose-respondeu")
        enviado = " ".join(contexto)
        conferir("as instruções em português chegam à IA", "Nunca envie e-mail" in enviado)
        conferir("as habilidades do Dragão chegam à IA", "dragao-documentos" in enviado)
        conferir("ferramentas de documentos (Word, Excel, PDF) ligadas",
                 any("docx" in n or "xlsx" in n or "pdf" in n for n in nomes))
        campo = pagina.locator("textarea:visible, [contenteditable=true]:visible").first
        campo.click()
        campo.press_sequentially("crie o arquivo teste-dragao.txt", delay=40)
        campo.press("Enter")
        permitir = pagina.get_by_role("button", name="Allow Once")
        try:
            permitir.or_(pagina.get_by_role("button", name="Allow")).first.wait_for(timeout=60000)
            pediu = True
        except Exception:  # noqa: BLE001
            pediu = False
        foto(pagina, "06-goose-permissao")
        conferir("pede permissão antes de criar o arquivo", pediu and not ARQUIVO.exists())
        if pediu:
            permitir.or_(pagina.get_by_role("button", name="Allow")).first.click()
        for _ in range(60):
            if ARQUIVO.exists():
                break
            time.sleep(1)
        conferir("depois de permitir, o arquivo é criado", ARQUIVO.exists())
        foto(pagina, "07-goose-arquivo")
    finally:
        processo.terminate()
        for nome in ("Goose.exe", "goosed.exe", "goose.exe"):
            subprocess.run(["taskkill", "/IM", nome, "/F"], capture_output=True)


def main() -> int:
    SAIDA.mkdir(exist_ok=True)
    ias = falsas.Falsas()
    ias.responder = responder
    motor = nucleo.Dragao(DADOS, ias.provedores(nucleo.PROVEDORES))
    servidor = dragao.criar_servidor(motor)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            for etapa in (pagina_das_ias, conversa_no_goose):
                try:
                    etapa(p)
                except Exception as erro:  # noqa: BLE001
                    textos.append(f"ERRO em {etapa.__name__}: {erro}")
                    conferir(f"etapa {etapa.__name__} sem erro", False)
    finally:
        textos.append("pedidos recebidos pelas IAs de mentira: " + str(len(ias.pedidos)))
        (SAIDA / "textos-das-telas.txt").write_text("\n\n".join(textos), encoding="utf-8")
        log = DADOS / "gateway.log"
        if log.exists():
            (SAIDA / "gateway.log").write_bytes(log.read_bytes())
        servidor.shutdown()
        ias.parar()
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main())
