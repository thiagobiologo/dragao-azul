# Dragão Azul

Uma assistente de inteligência artificial no seu computador com Windows, instalada com dois cliques, para quem não entende de informática.

**Guia com vídeo:** https://thiagobiologo.github.io/dragao-azul/

> Versão 0.2, em teste. Em um Windows de servidor na nuvem são testados automaticamente: instalação, captura da chave copiada, conversa, pedido de permissão, criação de arquivo e remoção, com IAs de mentira. Falta confirmar com contas reais e em computador doméstico.

## O que o instalador faz

1. Confere o computador (só leitura).
2. Baixa o [Goose](https://github.com/aaif-goose/goose) 1.61.1 do endereço oficial e confere a assinatura SHA-256.
3. Instala só para o seu usuário, sem senha de administrador.
4. Liga o modo que pergunta antes de alterar arquivos, desliga a telemetria em uma instalação nova, liga as ferramentas de Word, Excel e PDF, coloca instruções em português e três habilidades.
5. Baixa o Python portátil 3.13 (python.org, SHA-256 conferido) e instala o ajudante do Dragão.
6. Cria os atalhos **Dragão Azul** e **Dragão Azul - IAs** e a pasta `Documentos\Dragao Azul`.

Nada que já exista é substituído.

## Ajudante do Dragão

Um programa pequeno (`pacote/app/`, só biblioteca padrão) que atende apenas este computador:

- **Conectar:** OpenRouter por login oficial (OAuth PKCE). Google Gemini, Groq e NVIDIA: a pessoa cria e copia a chave, e o ajudante a reconhece na área de transferência (só por 5 minutos, só no formato daquela IA), testa, guarda cifrada pelo Windows e limpa a área de transferência.
- **Troca automática:** tenta Gemini, Groq, OpenRouter e NVIDIA, pausando quem falhou ou chegou ao limite. Lista fechada de modelos gratuitos; no OpenRouter só `openrouter/free`.
- **Medidor:** quanto resta de cada uma, em geral por estimativa.

Cobrança: se a conta em um provedor tiver pagamento ativado por você, as regras desse provedor valem. Use contas sem cartão.

## O que continua sendo com a pessoa

Entrar ou criar a conta em cada provedor, aceitar os termos e clicar para criar e copiar a chave (ou autorizar, no OpenRouter). O uso gratuito tem limite, as regras mudam e o conteúdo pode ser usado pelos provedores: não envie dados de alunos, saúde, banco ou da empresa.

## Ainda não incluído

Automação de e-mail, criação de PowerPoint nativa, edição com Docker e tela própria de manutenção.

## Arquivos

| Pasta | Conteúdo |
|---|---|
| `pacote/` | Tudo o que vai dentro do ZIP, em texto aberto (`app/` é o ajudante) |
| `testes/` | Teste de ponta a ponta na nuvem |
| `ferramentas/` | Montagem do ZIP e do vídeo |

Montar o ZIP: `python ferramentas/gerar_zip.py`

Testes do ajudante: `python testes/test_dragao.py`

Gravar o vídeo (precisa das narrações em `ferramentas/voz/`, do Chrome, do Playwright e do PyAV): `python ferramentas/gravar_video.py`

A narração do vídeo é voz sintética do Google (Gemini TTS).

## Créditos

O Dragão Azul prepara o Goose, projeto livre (Apache 2.0) mantido por seus autores. Este pacote não é afiliado a eles. Licença deste pacote: MIT.
