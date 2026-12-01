"""Núcleo do Dragão Azul: chaves protegidas, IAs grátis, troca automática e medidor.

Usa só a biblioteca padrão do Python. Nunca grava chaves ou conversas em registros.
"""
from __future__ import annotations

import base64
import copy
import ctypes
import ctypes.wintypes
import datetime
import hashlib
import json
import os
import pathlib
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

VERSAO = "0.2"
AGENTE = "DragaoAzul/" + VERSAO

# Lista FECHADA de IAs e modelos gratuitos. Nenhum modelo fora daqui é chamado.
PROVEDORES = {
    "gemini": {
        "nome": "Google Gemini",
        "base": "https://generativelanguage.googleapis.com/v1beta/openai",
        "pagina": "https://aistudio.google.com/apikey",
        "formato": r"(AIza[0-9A-Za-z_\-]{30,60}|AQ\.[0-9A-Za-z_\-]{30,160})",
        "modelos": ["gemini-3.6-flash", "gemini-3-flash-preview", "gemini-flash-latest", "gemini-2.5-flash"],
        "reserva": r"^gemini-[0-9.]+-flash(-lite)?(-preview)?$",
        "limite_dia": 250,
    },
    "groq": {
        "nome": "Groq",
        "base": "https://api.groq.com/openai/v1",
        "pagina": "https://console.groq.com/keys",
        "formato": r"gsk_[0-9A-Za-z]{30,100}",
        "modelos": ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "llama-3.3-70b-versatile"],
        "reserva": r"^(openai/gpt-oss-[0-9]+b|llama-[0-9.]+-[0-9]+b.*|qwen/qwen[0-9].*)$",
        "limite_dia": 1000,
    },
    "openrouter": {
        "nome": "OpenRouter",
        "base": "https://openrouter.ai/api/v1",
        "pagina": "https://openrouter.ai/settings/keys",
        "formato": r"sk-or-v1-[0-9a-f]{30,100}",
        "modelos": ["openrouter/free"],
        "reserva": None,
        "limite_dia": 50,
    },
    "nvidia": {
        "nome": "NVIDIA",
        "base": "https://integrate.api.nvidia.com/v1",
        "pagina": "https://build.nvidia.com/settings/api-keys",
        "formato": r"nvapi-[0-9A-Za-z_\-]{30,120}",
        "modelos": ["nvidia/nemotron-3.5-lightning-30b-a3b", "nvidia/nemotron-3-ultra-550b-a55b", "z-ai/glm-5.3-flash"],
        "reserva": r"^(z-ai/glm.*flash|nvidia/nemotron-[0-9.]+-(lightning|ultra|super)(?!.*(vl|safety|embed)).*)$",
        "limite_dia": 1000,
    },
}
ORDEM = ["gemini", "groq", "openrouter", "nvidia"]
OPENROUTER_LOGIN = "https://openrouter.ai/auth"
OPENROUTER_TROCA = "https://openrouter.ai/api/v1/auth/keys"
ASSINATURA_FALSA = "skip_thought_signature_validator"  # aceita pelo Gemini em chamadas vindas de outra IA


# ---------------------------------------------------------------- proteção das chaves (DPAPI do Windows)
class _Blob(ctypes.Structure):
    _fields_ = [("tam", ctypes.wintypes.DWORD), ("dados", ctypes.POINTER(ctypes.c_char))]


def _dpapi(dados: bytes, proteger: bool) -> bytes:
    crypt, kernel = ctypes.windll.crypt32, ctypes.windll.kernel32
    buffer = ctypes.create_string_buffer(dados, len(dados))
    entrada = _Blob(len(dados), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
    saida = _Blob()
    funcao = crypt.CryptProtectData if proteger else crypt.CryptUnprotectData
    if not funcao(ctypes.byref(entrada), None, None, None, None, 0x1, ctypes.byref(saida)):
        raise OSError("O Windows não conseguiu proteger ou abrir as chaves.")
    try:
        return ctypes.string_at(saida.dados, saida.tam)
    finally:
        kernel.LocalFree(ctypes.cast(saida.dados, ctypes.c_void_p))


class Cofre:
    def __init__(self, pasta: pathlib.Path):
        self.arquivo = pasta / "chaves.dat"
        self.trava = threading.Lock()

    def ler(self) -> dict:
        if not self.arquivo.exists():
            return {}
        try:
            return json.loads(_dpapi(self.arquivo.read_bytes(), False))
        except (OSError, ValueError):
            return {}

    def _gravar(self, tudo: dict) -> None:
        temporario = self.arquivo.with_suffix(".tmp")
        temporario.write_bytes(_dpapi(json.dumps(tudo).encode(), True))
        os.replace(temporario, self.arquivo)

    def guardar(self, provedor: str, chave: str, modelo: str) -> None:
        with self.trava:
            tudo = self.ler()
            tudo[provedor] = {"chave": chave, "modelo": modelo}
            self._gravar(tudo)

    def remover(self, provedor: str) -> None:
        with self.trava:
            tudo = self.ler()
            if tudo.pop(provedor, None) is not None:
                self._gravar(tudo)


# ---------------------------------------------------------------- chamadas HTTP
def _pedir(url: str, chave: str | None = None, corpo: dict | None = None, tempo: int = 30):
    cabecalhos = {"User-Agent": AGENTE, "Accept": "application/json"}
    if chave:
        cabecalhos["Authorization"] = "Bearer " + chave
    dados = None
    if corpo is not None:
        dados = json.dumps(corpo).encode()
        cabecalhos["Content-Type"] = "application/json"
    return urllib.request.urlopen(urllib.request.Request(url, dados, cabecalhos), timeout=tempo)


class Dragao:
    def __init__(self, pasta: pathlib.Path, provedores: dict | None = None):
        self.pasta = pathlib.Path(pasta)
        self.pasta.mkdir(parents=True, exist_ok=True)
        self.provedores = provedores or PROVEDORES
        self.login_url, self.troca_url = OPENROUTER_LOGIN, OPENROUTER_TROCA
        self.cofre = Cofre(self.pasta)
        self.pausas: dict = {}      # provedor -> (quando volta, motivo)
        self.reais: dict = {}       # provedor -> saldo informado pela própria IA
        self.em_uso: str | None = None
        self.trava = threading.Lock()

    # ------------------------------------------------------------ registro e medidor
    def anotar(self, texto: str) -> None:
        arquivo = self.pasta / "gateway.log"
        with self.trava:
            if arquivo.exists() and arquivo.stat().st_size > 200_000:
                os.replace(arquivo, arquivo.with_suffix(".log.antigo"))
            with arquivo.open("a", encoding="utf-8") as f:
                f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {texto}\n")

    @staticmethod
    def _hoje() -> str:
        return datetime.datetime.now(datetime.timezone.utc).date().isoformat()

    def _uso(self) -> dict:
        try:
            uso = json.loads((self.pasta / "uso.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            uso = {}
        return uso if uso.get("dia") == self._hoje() else {"dia": self._hoje(), "ias": {}}

    def contar(self, provedor: str, ok: bool) -> None:
        with self.trava:
            uso = self._uso()
            item = uso["ias"].setdefault(provedor, {"pedidos": 0, "falhas": 0})
            item["pedidos"] += 1
            item["falhas"] += 0 if ok else 1
            (self.pasta / "uso.json").write_text(json.dumps(uso), encoding="utf-8")

    def estado(self) -> list:
        chaves, uso, agora = self.cofre.ler(), self._uso()["ias"], time.time()
        saida = []
        for pid in [p for p in ORDEM if p in self.provedores] + [p for p in self.provedores if p not in ORDEM]:
            info = self.provedores[pid]
            pedidos = uso.get(pid, {}).get("pedidos", 0)
            item = {"id": pid, "nome": info["nome"], "pagina": info["pagina"], "conectada": pid in chaves,
                    "modelo": chaves.get(pid, {}).get("modelo"), "pedidos": pedidos, "estimado": True,
                    "pausa_min": 0, "motivo": "", "em_uso": pid == self.em_uso}
            resta = max(0.0, 1 - pedidos / info["limite_dia"])
            if pid in self.reais:
                sobra, total = self.reais[pid]
                resta, item["estimado"] = max(0.0, min(1.0, sobra / total)), False
            volta, motivo = self.pausas.get(pid, (0, ""))
            if volta > agora:
                item["pausa_min"], item["motivo"], resta = int((volta - agora) // 60) + 1, motivo, 0.0
            item["resta"] = round(resta * 100)
            saida.append(item)
        return saida

    # ------------------------------------------------------------ conectar uma IA
    def reconhecer(self, provedor: str, texto: str) -> str | None:
        achado = re.fullmatch(self.provedores[provedor]["formato"], (texto or "").strip())
        return achado.group(0) if achado else None

    def candidatos(self, provedor: str, ids: list) -> list:
        """Modelos gratuitos conhecidos que a IA diz ter agora, do preferido ao reserva."""
        info = self.provedores[provedor]
        ids = [i.split("models/", 1)[-1] for i in ids]
        escolhidos = [m for m in info["modelos"] if m in ids]
        if info.get("reserva"):
            escolhidos += sorted((i for i in ids if i not in escolhidos and re.search(info["reserva"], i)), reverse=True)
        return escolhidos

    def _provar(self, base: str, chave: str, modelos: list) -> str | None:
        """Faz um pedido mínimo; pula modelo que saiu do ar (404 ou 410)."""
        for modelo in modelos[:5]:
            try:
                _pedir(base + "/chat/completions", chave,
                       {"model": modelo, "max_tokens": 1, "messages": [{"role": "user", "content": "oi"}]}, 90).close()
                return modelo
            except urllib.error.HTTPError as e:
                if e.code == 429:  # chave aceita, só está sem cota agora
                    return modelo
                if e.code not in (404, 410):
                    raise
                self.anotar(f"modelo fora do ar: {modelo}")
        return None

    def conectar(self, provedor: str, chave: str) -> tuple:
        """Testa a chave na própria IA e guarda. Devolve (deu certo, mensagem)."""
        info = self.provedores[provedor]
        chave = (chave or "").strip()
        if not re.fullmatch(r"[\x21-\x7e]{16,300}", chave):
            return False, "Isso não parece uma chave. Copie de novo, sem espaços."
        modelo = None
        try:
            if provedor == "openrouter":
                _pedir(info["base"] + "/key", chave).close()
                modelo = info["modelos"][0]
            else:
                with _pedir(info["base"] + "/models", chave) as r:
                    ids = [m.get("id", "") for m in json.load(r).get("data", [])]
                modelos = self.candidatos(provedor, ids)
                if provedor == "nvidia":  # a lista de modelos da NVIDIA é aberta; só um pedido prova a chave
                    modelo = self._provar(info["base"], chave, modelos)
                else:
                    modelo = modelos[0] if modelos else None
                if not modelo:
                    return False, "A chave abriu, mas não achei um modelo grátis conhecido. Peça ajuda."
        except urllib.error.HTTPError as e:
            self.anotar(f"conectar {provedor}: HTTP {e.code}")
            if e.code in (400, 401, 403):
                return False, "A IA recusou essa chave. Crie outra e copie de novo."
            return False, f"A IA respondeu com erro {e.code}. Tente de novo em alguns minutos."
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            self.anotar(f"conectar {provedor}: sem resposta")
            return False, "Não consegui falar com a IA. Confira a internet e tente de novo."
        self.cofre.guardar(provedor, chave, modelo)
        self.pausas.pop(provedor, None)
        self.anotar(f"conectar {provedor}: ok, modelo {modelo}")
        return True, f"{info['nome']} conectada."

    # ------------------------------------------------------------ login do OpenRouter (OAuth PKCE)
    def iniciar_login(self, retorno: str) -> str:
        verificador = secrets.token_urlsafe(48)
        desafio = base64.urlsafe_b64encode(hashlib.sha256(verificador.encode()).digest()).decode().rstrip("=")
        self._login = (verificador, time.time() + 600)
        return self.login_url + "?" + urllib.parse.urlencode(
            {"callback_url": retorno, "code_challenge": desafio, "code_challenge_method": "S256"})

    def concluir_login(self, codigo: str) -> tuple:
        verificador, validade = getattr(self, "_login", (None, 0))
        self._login = (None, 0)  # vale uma vez só
        if not verificador or time.time() > validade or not codigo:
            return False, "O pedido de entrada venceu. Clique em Entrar de novo."
        try:
            with _pedir(self.troca_url, None, {"code": codigo, "code_verifier": verificador,
                                               "code_challenge_method": "S256"}) as r:
                chave = json.load(r)["key"]
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError) as e:
            self.anotar(f"login openrouter: falhou ({type(e).__name__} {getattr(e, 'code', '')})")
            return False, "O OpenRouter não entregou a chave. Tente de novo."
        return self.conectar("openrouter", chave)

    # ------------------------------------------------------------ troca automática
    @staticmethod
    def adaptar(provedor: str, modelo: str, pedido: dict) -> dict:
        corpo = copy.deepcopy(pedido)
        corpo["model"] = modelo
        for campo in ("store", "metadata", "reasoning_effort", "service_tier"):
            corpo.pop(campo, None)
        if provedor in ("nvidia", "openrouter") and "max_completion_tokens" in corpo:
            corpo["max_tokens"] = corpo.pop("max_completion_tokens")
        if provedor == "openrouter":
            corpo.pop("models", None)  # impede lista alternativa com modelo pago
            corpo.pop("route", None)
        for mensagem in corpo.get("messages", []):
            for chamada in mensagem.get("tool_calls") or []:
                if provedor == "gemini":
                    google = chamada.setdefault("extra_content", {}).setdefault("google", {})
                    google.setdefault("thought_signature", ASSINATURA_FALSA)
                else:
                    chamada.pop("extra_content", None)
        return corpo

    def _pausar(self, provedor: str, segundos: float, motivo: str) -> None:
        self.pausas[provedor] = (time.time() + segundos, motivo)

    def _tratar_erro(self, provedor: str, erro: urllib.error.HTTPError) -> None:
        codigo = erro.code
        if codigo == 401:
            self._pausar(provedor, 86400, "chave recusada: conecte de novo")
        elif codigo in (402, 403, 404, 410):
            self._pausar(provedor, 6 * 3600, "indisponível para esta conta")
        elif codigo == 429:
            try:
                espera = float(erro.headers.get("retry-after", ""))
            except ValueError:
                espera = 90
            try:
                texto = erro.read(2000).decode("utf-8", "replace").lower()
            except OSError:
                texto = ""
            if "per day" in texto or "daily" in texto or "perday" in texto:
                espera = max(espera, 3600)
            self._pausar(provedor, min(max(espera, 20), 86400), "limite atingido")
        elif codigo >= 500:
            self._pausar(provedor, 60, "instável")
        # 400, 413 e 422: o problema é este pedido; tenta a próxima sem pausar

    def completar(self, pedido: dict):
        """Tenta cada IA conectada. Devolve (provedor, resposta aberta, primeiro pedaço) ou (None, aviso, None)."""
        chaves = self.cofre.ler()
        candidatas = [p for p in ORDEM if p in chaves and p in self.provedores]
        if not candidatas:
            return None, ("Ainda não há nenhuma inteligência artificial conectada. "
                          "Abra o atalho Dragão Azul - IAs, na área de trabalho, e conecte pelo menos uma."), None
        agora = time.time()
        livres = [p for p in candidatas if self.pausas.get(p, (0, ""))[0] <= agora]
        for pid in livres:
            info, guardado = self.provedores[pid], chaves[pid]
            modelo = guardado["modelo"]
            if pid == "openrouter" and not (modelo == "openrouter/free" or modelo.endswith(":free")):
                modelo = "openrouter/free"
            try:
                resposta = _pedir(info["base"] + "/chat/completions", guardado["chave"],
                                  self.adaptar(pid, modelo, pedido), 180)
                primeiro = resposta.readline() if pedido.get("stream") else resposta.read()
                while pedido.get("stream") and primeiro and (not primeiro.strip() or primeiro.startswith(b":")):
                    primeiro = resposta.readline()
                if not primeiro or (primeiro.startswith((b"data:", b"{")) and b'"error"' in primeiro[:400]
                                    and b'"choices"' not in primeiro):
                    raise ValueError("resposta vazia ou com erro")
            except urllib.error.HTTPError as e:
                self.anotar(f"{pid}: HTTP {e.code}")
                self.contar(pid, False)
                self._tratar_erro(pid, e)
                continue
            except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
                self.anotar(f"{pid}: falha ({type(e).__name__})")
                self.contar(pid, False)
                self._pausar(pid, 60, "sem resposta")
                continue
            sobra = resposta.headers.get("x-ratelimit-remaining-requests")
            total = resposta.headers.get("x-ratelimit-limit-requests")
            if sobra and total and sobra.isdigit() and total.isdigit() and int(total):
                self.reais[pid] = (int(sobra), int(total))
            self.em_uso = pid
            self.contar(pid, True)
            self.anotar(f"{pid}: ok")
            return pid, resposta, primeiro
        voltas = [self.pausas[p][0] for p in candidatas if p in self.pausas and self.pausas[p][0] > time.time()]
        espera = f" Tente de novo em cerca de {int((min(voltas) - time.time()) // 60) + 1} minuto(s)." if voltas else " Tente de novo."
        return None, ("Nenhuma das inteligências artificiais grátis respondeu agora." + espera +
                      " Conectar mais uma no atalho Dragão Azul - IAs ajuda."), None
