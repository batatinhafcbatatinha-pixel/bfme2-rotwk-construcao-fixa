# Captura completa do crash e correção experimental

Data: 05/10/2026. RotWK acompanhado desde 14:32, partida em Woody End iniciada às 14:34. O crash reapareceu por volta de 14:56.

## Evidência

O debugger interrompeu o processo 19336 na primeira ocorrência do acesso inválido, antes do tratamento do jogo. Instrução `00AF0209: mov eax,[esi+4]`, com `ESI=ECX=00003000`. Chamador `00AFA8A1`, dentro da execução de ações APT `00AFA850`.

A primeira tentativa de captura automática falhou por sintaxe do comando do CDB. O processo permaneceu parado. Uma captura adicional não invasiva salvou com sucesso `crash-completo-partida.dmp`, com 1.319.850.379 bytes; `recuperacao-captura.log` confirma a gravação. O contexto da thread 19544 preserva os mesmos registradores da falha.

Estrutura da fila circular APT em `050023CC`:

| Campo | Valor |
|---|---|
| Início do buffer | `05024E44` |
| Cabeça | `05024E44` |
| Cauda | `05024E8C` |
| Cursor em execução | `05024E2C` |
| Capacidade | 512 ações |
| Tamanho de uma ação | 24 bytes |

O cursor estava **uma ação antes do buffer**. Os dados nesse endereço eram `[1, 0, 17F2A718, 1, 3009, 3000]`, e o motor tratou o último campo como um objeto APT. As ações dentro do buffer possuem ponteiros de objeto válidos, como `06A31464` e `06A32C24`.

O código em `00AFAC1A` compara a cauda anterior com a atual e reduz o cursor quando a cauda fica numericamente menor. Como o buffer é circular, uma cauda menor também pode ocorrer em um avanço com retorno ao início. O resultado inválido encontrado no dump é compatível com esse ajuste. O dump sozinho não registra todas as alterações anteriores da fila; essa reconstrução deve ser validada no teste real.

## Experimento de correção

Hook em `00AFAC21`: antes do ajuste regressivo, calcula o próximo cursor. Se esse ajuste o colocaria antes da alocação, mantém o avanço circular normal. Nos demais casos, executa os bytes originais. Não suprime genericamente acessos inválidos e não modifica a função que sofreu o crash.

O comportamento inválido do código original foi reproduzido em emulação x86; a alteração passou em 6.656 casos de avanço, remoção válida e retorno circular. Isso verifica limites e instruções, mas não comprova ainda que todas as ações da interface mantêm a ordem correta em uma partida.

## Habilidades no botão direito

O mesmo executável experimental inverte os eventos esquerdo/direito dentro de três rotinas de comandos da partida somente quando há um poder selecionado: `SPECIAL_POWER` (24), `SPECIAL_POWER_FROM_COMMAND_CENTER` (32), `SPELL_BOOK` (38).

Passou em 5.859 casos emulados, incluindo comandos comuns, estado sem seleção, argumento `this`, retorno, limpeza da pilha e restauração do evento compartilhado. O objetivo é confirmar com o direito e cancelar com o esquerdo. É necessário testar poderes em terreno/unidades, magia do livro, cancelamento e seleção/movimento normais dentro do jogo.

## Arquivos e reversão

- Original preservado: `E:\RotWK\lotrbfme2ep1.exe`, SHA-256 `98A2D6BC1E965EEB764DF65194D433E8AEDEBFA6139EECB12F3D6923ECE25456`.
- Cópia experimental: `E:\RotWK\lotrbfme2ep1-rightskills-experimental.exe`, SHA-256 `8C8628CDD01FA0D20E63101F9E811D09E5A62BDAE1FC36F61808B143256A062E`.
- Cópia de análise, manifestos, instruções e testes: subdiretório `habilidades-direito-experimental` deste diagnóstico.
- O teste usa o mod `RotWK\FixedPlots-EXPERIMENTAL-v12.big`. Não altera o pacote.
- Voltar ao atalho original do jogo usa o executável preservado.

**Estado: correções experimentais preparadas e verificadas em emulação; validação em partida ainda pendente.**

## Atualização do teste ao vivo — 15:29

A cópia renomeada falhou na inicialização antes de criar a janela, em uma rotina de `msvcr71.dll`, diferente do crash APT observado na partida. O jogo original foi iniciado e os reparos foram aplicados **somente na memória** do processo 13088. O executável original no disco permanece intacto.

Após uma tentativa de alocação fixa malsucedida e ajustes no transporte dos comandos, o debugger alocou a região `01070000`. `runtime-direct.log` confirma os bytes do código carregado e os saltos `0081F8D8 -> 01070000` e `00AFAC21 -> 01070457`, além da aplicação dos outros dois hooks de mouse. A partida foi retomada com captura de exceções ativa.

Esta sessão possui os reparos experimentais ativos. Fechar o jogo descarta as mudanças em memória. Ainda falta validar habilidades, cancelamento e estabilidade da interface durante a partida.
