# Construção Fixa (estilo BFME1) para BFME2 e RotWK — v16

Mod **experimental** que leva a construção em terrenos fixos, no estilo de *A Batalha pela Terra-média* 1, ao *BFME2* e ao *Rise of the Witch-king*, para Skirmish local.

- **BFME2**: feito sobre os dados do patch 1.06. Os valores de renda foram conferidos com o 1.09v3, mas a compatibilidade completa com o 1.09 não foi validada.
- **RotWK**: feito sobre os dados do 2.02.

## Downloads

Os pacotes prontos (`.big` e `.zip`) ficam na aba **Releases**. Os mapas convertidos (`.map`, cerca de 1,7 GB) não estão no repositório. Eles são distribuídos só dentro do `.big`.

## O que muda

- Terrenos fixos para fortaleza, postos avançados e assentamentos (`bases/FP_*`) em todas as facções, incluindo Angmar no RotWK.
- Os castelos especiais de Isengard, Minas Tirith e Dol Guldur recebem seis terrenos da facção do jogador.
- A neblina atmosférica foi desativada nos 46 mapas do BFME2 e nos 303 do RotWK convertidos.
- As bandeiras dos assentamentos e postos livres ficam sempre visíveis no radar.
- Renda fixa, bloqueio contra construções sobrepostas e menus de heróis dos postos foram preservados.

Detalhes por mapa estão em [docs/MAPAS-v6.md](docs/MAPAS-v6.md).

## Correções opcionais de interface

| Pasta | O que faz |
|---|---|
| `patches/rotwk/` | `RotWK-Fixes.ps1` aplica no `lotrbfme2ep1.exe` **do próprio usuário** os poderes com botão direito e uma proteção contra um crash do interpretador APT. Os hashes são conferidos antes e depois, e há como restaurar. Veja [docs/FIXES-PERMANENTES-ROTWK.md](docs/FIXES-PERMANENTES-ROTWK.md). |
| `patches/bfme2-mouse/` | Iniciador que ativa os poderes com botão direito no BFME2 aplicando o patch em memória. O executável não é alterado. |
| `patches/build/` | Scripts que geraram esses patches (referência). |

Nenhum executável do jogo é distribuído aqui: os patches só funcionam sobre uma instalação original.

## Estrutura

```
BFME2/, RotWK/
  source-v16/data/ini/   INIs alterados
  source-v16/bases/      bases FP_* (.bse)
  source-v16/maps/*/     map.ini de cada mapa convertido
  manifest-v16.json      conteúdo do .big com hashes
tools/
  lib/                   leitura e escrita de .map/.big do SAGE (sage_map, build_prototype…)
  revisions/             scripts de cada revisão (histórico; não refazem tudo do zero)
  preparar-distribuicao-v16.py, auditar-modulos-mapas.py
patches/                 correções de interface (veja acima)
docs/                    diagnósticos, notas de mapas e publicação
```

## Instalação

1. Baixe o `.big` do jogo desejado na aba Releases.
2. Inicie o jogo com `-mod "C:\caminho\FixedPlots-EXPERIMENTAL-v16.big"`.
3. Comece uma partida nova de Skirmish.

## Status

Experimental. A estabilidade em partidas longas não foi confirmada, principalmente no RotWK.

*The Battle for Middle-earth* é marca da Electronic Arts. Este é um mod de fã, sem relação com a EA.
