# Fixes permanentes do RotWK

Instalados em 5 de outubro de 2026 no **E:\RotWK\lotrbfme2ep1.exe**. Os poderes com alvo usam o botão direito e o interpretador APT inclui a proteção contra o cursor avançar para antes do buffer de ações.

**Testar RotWK.lnk** e **Testar RotWK - Botao direito.lnk** abrem diretamente esse executável com o pacote v16. Não usam debugger, Python nem aplicação de reparos em memória. Qualquer abertura que use esse mesmo executável carrega os fixes. O `game.dat` e o executável BFME2 não foram alterados; um launcher que use outro motor não recebe esses fixes automaticamente.

O arquivo original está preservado em **E:\RotWK\lotrbfme2ep1.original-fixedplots-20261005.bak**. Para restaurar, feche o jogo e execute `diagnostico-20261005/Instalar-fixes-RotWK.ps1 -Restaurar`. O script confere os hashes antes e depois e recusa sobrescrever uma versão diferente.

O patch mantém os 11.345.920 bytes e todos os cabeçalhos PE do original. Grava 1.142 bytes no preenchimento vazio após a última função de `.text`, a partir de BCF700, e muda somente os quatro pontos de desvio. O código é o mesmo que foi aplicado na sessão em que o usuário terminou uma partida inteira sem crash; os saltos foram realocados e verificados.

Verificação da instalação: backup e arquivo instalado conferidos por SHA256; abertura direta na pasta do jogo concluída; partida carregada; quatro desvios e todo o código adicional lidos da memória e comparados com o arquivo; `CheckRemoteDebuggerPresent` confirmou ausência de debugger. Foram feitas 2.088 comparações de instruções em quatro endereços e dois modos. A partida completa relatada pelo usuário foi com o iniciador anterior de memória, não com esta gravação permanente; esta última ainda precisa de mais partidas para avaliar estabilidade ampla.

A cópia original sem alterações e a cópia com fixes falharam da mesma forma quando executadas fora da pasta do jogo. A instalação na pasta original abriu corretamente. A antiga experiência que adicionava uma seção PE não foi instalada.

Registros: `diagnostico-20261005/permanente-rotwk/manifest.json`, `installation.json`, `memory-verification.json` e `diagnostico-20261005/no-debugger-playtest.json`. Se uma atualização substituir o executável, o patch gravado nesse arquivo também será substituído; o instalador verifica a versão antes de reaplicar.
