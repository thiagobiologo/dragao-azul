"""Sem chave nenhuma: confere se o Python instalado fala com segurança com as IAs de verdade.

Uma recusa da chave falsa é o esperado; o que reprova é falha de certificado, de conexão
ou modelo da NVIDIA fora do ar (a lista dela é aberta, então dá para conferir).
"""
import json
import sys
import tempfile
import urllib.error

sys.path.insert(0, sys.argv[1])
import nucleo  # noqa: E402

motor = nucleo.Dragao(tempfile.mkdtemp())
falhas = 0
for pid, info in nucleo.PROVEDORES.items():
    try:
        if pid == "nvidia":
            with nucleo._pedir(info["base"] + "/models", None, None, 40) as r:
                modelos = motor.candidatos(pid, [m["id"] for m in json.load(r)["data"]])
            print(f"{pid}: modelos conhecidos no ar: {modelos}")
            if not motor._provar(info["base"], "chave-invalida-de-teste", modelos):
                raise RuntimeError("nenhum modelo conhecido no ar")
        else:
            nucleo._pedir(info["base"] + ("/key" if pid == "openrouter" else "/models"),
                          "chave-invalida-de-teste", None, 40).close()
        print(f"{pid}: respondeu sem chave válida (inesperado)")
        falhas += 1
    except urllib.error.HTTPError as e:
        print(f"{pid}: conexão ok, chave falsa recusada com {e.code}")
        falhas += 0 if e.code in (400, 401, 403) else 1
    except Exception as e:  # noqa: BLE001
        print(f"{pid}: FALHA: {e}")
        falhas += 1
raise SystemExit(1 if falhas else 0)
