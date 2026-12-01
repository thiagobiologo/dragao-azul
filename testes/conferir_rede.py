"""Sem chave nenhuma: confere se o Python instalado fala com segurança com as IAs de verdade.

Uma recusa (400/401/403/404) é o esperado; o que reprova é falha de certificado ou de conexão.
"""
import sys
import urllib.error

sys.path.insert(0, sys.argv[1])
import nucleo  # noqa: E402

falhas = 0
for pid, info in nucleo.PROVEDORES.items():
    caminho = "/key" if pid == "openrouter" else "/chat/completions" if pid == "nvidia" else "/models"
    corpo = {"model": info["modelos"][0], "max_tokens": 1, "messages": []} if pid == "nvidia" else None
    try:
        nucleo._pedir(info["base"] + caminho, "chave-invalida-de-teste", corpo, 40).close()
        print(f"{pid}: respondeu sem chave válida (inesperado, mas a conexão funciona)")
    except urllib.error.HTTPError as e:
        print(f"{pid}: conexão ok, chave falsa recusada com {e.code}")
        falhas += 0 if e.code in (400, 401, 403, 404, 422) else 1
    except Exception as e:  # noqa: BLE001
        print(f"{pid}: FALHA de conexão: {e}")
        falhas += 1
raise SystemExit(1 if falhas else 0)
