# Publicar o mod no Workshop do All in One Launcher

O launcher consulta o catálogo do BFME Workshop no serviço de `bfmeladder.com`. Os arquivos dos pacotes são distribuídos pelo domínio `workshop-files.bfmeladder.com`. Essa integração está documentada no [código oficial do WorkshopKit](https://github.com/MarcellVokk/BfmeFoundationProject/blob/master/src/BfmeFoundationProject_WorkshopKit/Logic/BfmeWorkshopManager.cs).

A ferramenta oficial para criar pacotes e publicá-los é o **Workshop Studio**, disponível na seção “Other Tools” da [página oficial de downloads](https://bfmeladder.com/download). A [documentação do projeto](https://github.com/MarcellVokk/BfmeFoundationProject#projects) informa que qualquer pessoa pode enviar conteúdo usando o Workshop Studio ou a API pública. O [WorkshopKit](https://github.com/MarcellVokk/BfmeFoundationProject/tree/master/src/BfmeFoundationProject_WorkshopKit) inclui autenticação e administração das próprias entradas.

Para este mod, a preparação deve separar BFME2 e RotWK, cadastrar os arquivos de cada versão, informar o jogo, versão do pacote, descrição, autoria e as dependências adequadas. É necessário conferir o mecanismo de ativação do pacote no Studio para conservar o uso de `-mod`, os mapas e os demais arquivos do patch base. A configuração atual do BFME2 foi construída com a instalação 1.06 como base; somente os valores de renda solicitados foram conferidos com a fonte 1.09. Não declarar compatibilidade completa com 1.09 antes de validar essa combinação.

Não foi feito login, upload nem publicação nesta sessão. Nenhum arquivo precisa ser enviado ao ModDB ou a outro serviço apenas para aparecer nesse catálogo: o caminho oficial é cadastrar e enviar o pacote ao próprio BFME Workshop pelo Studio/API.

O mod permanece experimental. O crash do RotWK registrado às 19:50:57 de 5 de outubro de 2026 repetiu o acesso inválido em `00AEFD00`, dentro da interpretação de ações da interface APT. A estabilidade não foi confirmada. Recomenda-se resolver a falha e validar os dois jogos antes de disponibilizar uma versão pública.
