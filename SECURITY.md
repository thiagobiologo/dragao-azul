# Segurança

- O download vem só do endereço oficial do Goose, com versão fixada e SHA-256 conferido.
- Nada exige administrador. O instalador não desliga antivírus, firewall nem controle de conta.
- O ajudante escuta só em `127.0.0.1`, exige uma senha local, recusa pedidos com origem ou nome de outro site e não publica a porta na rede.
- As chaves de IA ficam em arquivo cifrado pelo Windows (DPAPI), ligado ao seu usuário. Programas rodando com o mesmo usuário ainda poderiam usá-las.
- A área de transferência só é lida depois que a pessoa clica em pegar a chave, por até 5 minutos; só é guardado o texto no formato da chave daquela IA.
- Os registros não guardam chaves nem conversas.
- O Goose age direto no Windows, sem isolamento. Por isso o instalador liga o modo `smart_approve`, que pede confirmação antes de alterações. A confirmação reduz o risco, não elimina.
- Páginas, documentos e e-mails podem conter ordens maliciosas. As instruções do Dragão Azul mandam ignorá-las, mas leia cada pedido de confirmação.
- `PEDIR-AJUDA` não lê arquivos de chaves e esconde o nome do usuário.
- O instalador não é assinado com certificado pago; o Windows pode mostrar um aviso.

Encontrou um problema? Abra uma *issue* sem colar chaves nem dados pessoais.
