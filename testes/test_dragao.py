"""Testes do Dragão Azul com IAs de mentira.  Rodar:  python -m unittest discover -s testes -v"""
import json
import pathlib
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "pacote" / "app"), str(RAIZ / "testes")]
import dragao  # noqa: E402
import falsas  # noqa: E402
import nucleo  # noqa: E402

CHAVE = falsas.CHAVE_BOA


class SemRedirecionar(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


class Base(unittest.TestCase):
    def setUp(self):
        self.pasta = pathlib.Path(tempfile.mkdtemp())
        self.ias = falsas.Falsas()
        self.d = nucleo.Dragao(self.pasta, self.ias.provedores(nucleo.PROVEDORES))
        self.d.login_url, self.d.troca_url = self.ias.url + "/login/auth", self.ias.url + "/login/troca"
        self.captura = dragao.Captura(self.d, ler=lambda: self.copiado, limpar=self._limpar, intervalo=0.05)
        self.copiado, self.limpou = "", False
        self.srv = dragao.criar_servidor(self.d, 0, self.captura)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        self.local = {"Authorization": "Bearer " + dragao.segredo(self.pasta)}

    def _limpar(self):
        self.limpou, self.copiado = True, ""

    def tearDown(self):
        self.captura.cancelar()
        self.srv.shutdown()
        self.srv.server_close()
        self.ias.parar()

    def conectar(self, *nomes):
        for nome in nomes:
            ok, mensagem = self.d.conectar(nome, CHAVE)
            self.assertTrue(ok, mensagem)

    def pedir(self, caminho, corpo=None, cabecalhos=None):
        dados = None if corpo is None else json.dumps(corpo).encode()
        pedido = urllib.request.Request(self.url + caminho, dados, dict(cabecalhos or {}))
        try:
            with urllib.request.build_opener(SemRedirecionar).open(pedido, timeout=20) as r:
                return r.status, r.read().decode(), r.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode(), e.headers

    def conversa(self, fluxo=False, **extra):
        corpo = dict({"model": "modelo-pago-caro", "stream": fluxo,
                      "messages": [{"role": "user", "content": "SEGREDO-DA-CONVERSA"}]}, **extra)
        return self.pedir("/v1/chat/completions", corpo, self.local)

    def chamadas(self):
        return [(ia, c) for ia, caminho, c in self.ias.pedidos if caminho.endswith("completions")]


class Chaves(Base):
    def test_chave_guardada_cifrada_e_fora_dos_registros(self):
        self.conectar("groq")
        self.conversa()
        self.assertEqual(self.d.cofre.ler()["groq"]["chave"], CHAVE)
        for arquivo in self.pasta.iterdir():
            dados = arquivo.read_bytes()
            self.assertNotIn(CHAVE.encode(), dados, arquivo.name)
            self.assertNotIn(b"SEGREDO-DA-CONVERSA", dados, arquivo.name)

    def test_chave_errada_nao_e_guardada(self):
        ok, _ = self.d.conectar("groq", "gsk_" + "x" * 48)
        self.assertFalse(ok)
        self.assertEqual(self.d.cofre.ler(), {})

    def test_remover(self):
        self.conectar("groq", "gemini")
        self.d.cofre.remover("groq")
        self.assertEqual(list(self.d.cofre.ler()), ["gemini"])

    def test_formatos_reconhecidos(self):
        self.assertEqual(self.d.reconhecer("groq", f"  {CHAVE}\n"), CHAVE)
        self.assertIsNone(self.d.reconhecer("groq", "minha senha do banco"))
        self.assertIsNone(self.d.reconhecer("nvidia", CHAVE))

    def test_captura_so_pega_a_chave_certa_e_limpa(self):
        self.copiado = "um texto pessoal qualquer"
        self.captura.iniciar("groq", 5)
        time.sleep(0.2)
        self.assertEqual(self.d.cofre.ler(), {})
        self.assertFalse(self.limpou)
        self.copiado = CHAVE
        for _ in range(100):
            if self.captura.situacao["fase"] == "pronto":
                break
            time.sleep(0.05)
        self.assertEqual(self.captura.situacao["fase"], "pronto")
        self.assertTrue(self.limpou)
        self.assertIn("groq", self.d.cofre.ler())

    def test_captura_vence(self):
        self.captura.iniciar("groq", 0.2)
        time.sleep(0.5)
        self.assertEqual(self.captura.situacao["fase"], "venceu")


class Troca(Base):
    def test_sem_ia_conectada_explica(self):
        codigo, texto, _ = self.conversa()
        self.assertEqual(codigo, 200)
        self.assertIn("conecte", json.loads(texto)["choices"][0]["message"]["content"])

    def test_modelo_pago_nunca_passa(self):
        self.conectar("openrouter")
        self.conversa(models=["modelo-pago-caro"], route="fallback")
        ia, corpo = self.chamadas()[-1]
        self.assertEqual(corpo["model"], "openrouter/free")
        self.assertNotIn("models", corpo)
        self.assertNotIn("route", corpo)

    def test_openrouter_forca_gratuito(self):
        self.d.cofre.guardar("openrouter", CHAVE, "anthropic/modelo-pago")
        self.conversa()
        self.assertEqual(self.chamadas()[-1][1]["model"], "openrouter/free")

    def test_troca_quando_acaba_a_cota(self):
        self.conectar("gemini", "groq")
        self.ias.erro["gemini"] = 429
        codigo, texto, _ = self.conversa()
        self.assertIn("resposta de groq", texto)
        antes = len(self.chamadas())
        self.conversa()
        self.assertEqual([ia for ia, _ in self.chamadas()[antes:]], ["groq"])  # gemini ficou em pausa
        gemini = next(i for i in self.d.estado() if i["id"] == "gemini")
        self.assertEqual((gemini["resta"], gemini["motivo"]), (0, "limite atingido"))

    def test_troca_em_fluxo(self):
        self.conectar("gemini", "groq")
        self.ias.erro["gemini"] = 503
        codigo, texto, cab = self.conversa(fluxo=True)
        self.assertIn("text/event-stream", cab["Content-Type"])
        self.assertIn("resposta de groq", texto)
        self.assertIn("[DONE]", texto)

    def test_pedido_grande_nao_pausa(self):
        self.conectar("gemini", "groq")
        self.ias.erro["gemini"] = 413
        self.conversa()
        self.assertNotIn("gemini", self.d.pausas)

    def test_tudo_esgotado_avisa_sem_repetir_sem_fim(self):
        self.conectar("gemini", "groq", "openrouter", "nvidia")
        for ia in nucleo.ORDEM:
            self.ias.erro[ia] = 429
        antes = len(self.chamadas())
        codigo, texto, _ = self.conversa(fluxo=True)
        self.assertEqual(codigo, 200)
        self.assertIn("Nenhuma das intel", json.loads(texto.split("data: ")[1])["choices"][0]["delta"]["content"])
        self.assertEqual(len(self.chamadas()) - antes, 4)

    def test_modelo_fora_do_ar_tenta_o_proximo(self):
        self.d.provedores["nvidia"] = dict(self.d.provedores["nvidia"], modelos=["sumiu", "modelo-nvidia"])
        self.ias.lista = ["sumiu", "modelo-nvidia"]
        self.ias.sumidos = {"sumiu"}
        self.conectar("nvidia")
        self.assertEqual(self.d.cofre.ler()["nvidia"]["modelo"], "modelo-nvidia")

    def test_assinatura_do_gemini(self):
        pedido = {"messages": [{"role": "assistant", "tool_calls": [{"id": "1", "type": "function"}]}]}
        g = nucleo.Dragao.adaptar("gemini", "m", pedido)
        self.assertIn("thought_signature", g["messages"][0]["tool_calls"][0]["extra_content"]["google"])
        q = nucleo.Dragao.adaptar("groq", "m", g)
        self.assertNotIn("extra_content", q["messages"][0]["tool_calls"][0])
        self.assertNotIn("extra_content", pedido["messages"][0]["tool_calls"][0])

    def test_medidor_usa_saldo_informado(self):
        self.conectar("groq")
        self.conversa()
        groq = next(i for i in self.d.estado() if i["id"] == "groq")
        self.assertEqual((groq["resta"], groq["estimado"], groq["pedidos"], groq["em_uso"]), (90, False, 1, True))


class Seguranca(Base):
    def test_exige_senha_local(self):
        codigo, _, _ = self.pedir("/v1/chat/completions", {"messages": []})
        self.assertEqual(codigo, 401)
        self.assertEqual(self.pedir("/api/estado")[0], 404)
        self.assertEqual(self.pedir("/api/chave", {"provedor": "groq", "chave": CHAVE})[0], 401)

    def test_recusa_pagina_de_fora(self):
        for cabecalho in ({"Origin": "https://site-estranho.example"}, {"Host": "site-estranho.example"}):
            self.assertEqual(self.pedir("/", cabecalhos=cabecalho)[0], 403)
            self.assertEqual(self.pedir("/v1/chat/completions", {"messages": []}, dict(self.local, **cabecalho))[0], 403)

    def test_pagina_conecta_com_a_chave_dela(self):
        _, html, _ = self.pedir("/")
        token = html.split("const CHAVE = '")[1].split("'")[0]
        cab = {"X-Dragao": token}
        _, texto, _ = self.pedir("/api/chave", {"provedor": "groq", "chave": CHAVE}, cab)
        self.assertTrue(json.loads(texto)["ok"])
        _, estado, _ = self.pedir("/api/estado", cabecalhos=cab)
        self.assertNotIn(CHAVE, estado)

    def test_login_openrouter_de_ponta_a_ponta(self):
        codigo, _, cab = self.pedir("/openrouter/entrar")
        self.assertEqual(codigo, 302)
        consulta = urllib.parse.parse_qs(urllib.parse.urlsplit(cab["Location"]).query)
        self.assertEqual(consulta["code_challenge_method"], ["S256"])
        self.assertTrue(consulta["callback_url"][0].endswith("/openrouter/retorno"))
        self.ias.desafio = consulta["code_challenge"][0]
        _, _, cab = self.pedir("/openrouter/retorno?code=codigo-bom")
        self.assertEqual(cab["Location"], "/?login=ok")
        self.assertIn("openrouter", self.d.cofre.ler())
        _, _, cab = self.pedir("/openrouter/retorno?code=codigo-bom")  # só vale uma vez
        self.assertEqual(cab["Location"], "/?login=falhou")

    def test_preparar_nao_deixa_chave_de_ia(self):
        dragao.preparar(self.pasta, "goose.exe", "pasta", self.pasta / "custom_providers")
        definicao = json.loads((self.pasta / "custom_providers" / "custom_dragao.json").read_text(encoding="utf-8"))
        self.assertTrue(definicao["base_url"].startswith("http://127.0.0.1:"))
        self.assertFalse(definicao["requires_auth"])


if __name__ == "__main__":
    unittest.main()
