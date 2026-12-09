# Terrenos externos e nova ocorrência de memória

Conferido no Ghidra em 5 de outubro de 2026, usando a cópia original do executável do RotWK carregada nesta sessão.

`KeepDeathKillsEverything` tem nome em `00C3121C`, entrada da tabela em `00C313E8` e deslocamento `0x3D` nos dados de CastleBehavior. `FUN_00799ACB` consulta esse campo quando não encontra o keep registrado ou encontra seu estado de morte. Se o campo está ativo, percorre os membros com callbacks e chama `FUN_0062BBAB(GameLogic, CastleBehavior.object)` em `00799B69`. Essa função remove o objeto e notifica seus módulos. Assim, o próprio objeto que contém a bandeira pode ser removido. A configuração da revisão 12 ativava essa opção nos três tipos de ponto neutro.

A revisão 13 coloca `KeepDeathKillsEverything = No` e `FadeTime = 1.0` nas bandeiras `FP_OutpostFlag0`, `FP_OutpostFlag1` e `FP_SettlementFlag`, nos dois jogos. Com o campo desativado, o mesmo ramo reconhece a morte do keep e passa a conferir os membros restantes antes de retornar que a base terminou. Isso conserva as condições nativas de desocupação; o código não garante que um posto possa ser conquistado enquanto os prédios do antigo dono continuam vivos. A fortaleza principal não foi alterada por essa correção.

Decompilação preservada em `castle-keep-death.c`. A investigação dinâmica permanece limitada: o jogo atual encontrou outra exceção em `0043396F`, com `EDX=0`, ao escrever a ligação de uma lista do alocador em `[EDX+0x0C]`. O dump completo `crash-completo-runtime.dmp` foi gravado com sucesso. Esse ponto está fora dos quatro hooks experimentais aplicados à sessão; isso não identifica a origem de uma possível corrupção anterior nem exclui influência desses hooks.

Não foi retomado nem desanexado o debugger nesta revisão. A sessão ficou interrompida após a primeira ocorrência da exceção no último registro consultado. Os atalhos v13 iniciam sessões normais e não carregam o debugger ou os hooks experimentais. Teste de estabilidade em partida permanece pendente.
