# Dragão Azul

Uma assistente de inteligência artificial no seu computador com Windows, instalada com dois cliques, para quem não entende de informática.

**Guia com vídeo:** https://thiagobiologo.github.io/dragao-azul/

> Versão 0.1, em teste. A instalação, a repetição e a remoção são testadas automaticamente em um Windows de servidor na nuvem, e as telas do programa até colar a chave são fotografadas ali. A conversa com a inteligência artificial e o uso em um PC doméstico ainda precisam ser confirmados.

## O que o instalador faz

1. Confere o computador (só leitura).
2. Baixa o [Goose](https://github.com/aaif-goose/goose) 1.61.1 do endereço oficial e confere a assinatura SHA-256.
3. Instala só para o seu usuário, sem senha de administrador.
4. Liga o modo que pergunta antes de alterar arquivos, desliga a telemetria em uma instalação nova, coloca instruções em português e três habilidades (documentos, e-mail e plano de aula).
5. Cria o atalho **Dragão Azul** e a pasta `Documentos\Dragao Azul`.

Nada que já exista é substituído.

## O que continua sendo com a pessoa

Criar a própria chave gratuita de IA ([Google AI Studio](https://aistudio.google.com/apikey)), aceitar os termos e colar a chave no programa. O uso gratuito tem limite e as regras do provedor podem mudar. O Google pode usar o conteúdo do plano gratuito para melhorar os produtos: não envie dados de alunos, saúde, banco ou da empresa.

## Ainda não incluído

Troca automática entre várias IAs, medidor de uso, automação de e-mail, edição com Docker e tela própria de manutenção.

## Arquivos

| Pasta | Conteúdo |
|---|---|
| `pacote/` | Tudo o que vai dentro do ZIP, em texto aberto |
| `testes/` | Teste de ponta a ponta na nuvem |
| `ferramentas/` | Montagem do ZIP e do vídeo |

Montar o ZIP: `python ferramentas/gerar_zip.py`

Gravar o vídeo (precisa das narrações em `ferramentas/voz/`, do Chrome, do Playwright e do PyAV): `python ferramentas/gravar_video.py`

A narração do vídeo é voz sintética do Google (Gemini TTS).

## Créditos

O Dragão Azul prepara o Goose, projeto livre (Apache 2.0) mantido por seus autores. Este pacote não é afiliado a eles. Licença deste pacote: MIT.
