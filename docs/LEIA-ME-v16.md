# Construção fixa — revisão 16

Os atalhos **Testar BFME2**, **Testar RotWK** e **Testar RotWK - Botao direito** carregam a revisão 16. Uma partida que já estava aberta continua usando o pacote anterior. Para avaliar esta revisão, feche o jogo, abra pelo atalho desta pasta e comece uma partida nova.

## Mudanças

- Os castelos especiais de Isengard, Minas Tirith e Dol Guldur recebem seis terrenos de construção da facção do jogador. A aparência do castelo original é preservada.
- A neblina atmosférica foi desativada nos 46 mapas BFME2 e 303 mapas RotWK convertidos, para evitar o efeito esbranquiçado com o zoom ampliado. A iluminação original e a névoa de guerra permanecem.
- As bandeiras dos assentamentos e postos livres recebem visibilidade permanente e prioridade de estrutura no radar. O alcance de exploração continua zero: a alteração procura mostrar o ponto neutro sem revelar o terreno ao redor.
- Foram preservados o bloqueio contra construções sobrepostas, a renda fixa e os menus de heróis dos postos. As referências de módulos renomeados pelos mapas também foram corrigidas no RotWK.

## Validação e limites

Os dois arquivos BIG foram conferidos contra seus arquivos de origem. As bases especiais contêm um castelo e seis terrenos; os demais blocos desses mapas foram preservados. O teste visual dos terrenos, dos marcadores no minimapa e da iluminação ainda está pendente. Estas mudanças são candidatas, não uma confirmação de funcionamento em partida.

O BFME2 foi construído sobre os dados instalados do patch 1.06; somente os valores econômicos foram conferidos com 1.09v3. Compatibilidade integral com 1.09 não foi validada. O RotWK usa os dados 2.02 instalados. Uso experimental em Skirmish local.

O ZIP BFME2 preparado para envio é `publicacao-v16/BFME1-Construction-BFME2-v16-update1.zip`. Nada foi enviado ou publicado.

