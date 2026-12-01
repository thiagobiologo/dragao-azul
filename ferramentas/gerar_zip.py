"""Monta o Dragao-Azul.zip a partir da pasta pacote/ (formato que o Windows entende)."""
import pathlib
import zipfile

RAIZ = pathlib.Path(__file__).resolve().parent.parent
PACOTE = RAIZ / "pacote"
SAIDA = RAIZ / "Dragao-Azul.zip"


def conteudo(arquivo: pathlib.Path) -> bytes:
    sufixo = arquivo.suffix.lower()
    if sufixo in (".ps1", ".bat", ".txt"):
        texto = arquivo.read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\n", "\r\n")
        # O PowerShell 5.1 e o Bloco de Notas precisam do BOM para ler acentos; o .bat nao pode ter.
        return texto.encode("ascii" if sufixo == ".bat" else "utf-8-sig")
    return arquivo.read_bytes()


def main() -> None:
    arquivos = sorted(p for p in PACOTE.rglob("*") if p.is_file())
    with zipfile.ZipFile(SAIDA, "w", zipfile.ZIP_DEFLATED) as z:
        for p in arquivos:
            info = zipfile.ZipInfo("Dragao-Azul/" + p.relative_to(PACOTE).as_posix(), (2026, 12, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, conteudo(p))
    print(f"{SAIDA.name}: {len(arquivos)} arquivos, {SAIDA.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
