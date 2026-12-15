# Cruzamento de IDs dos emails com a tabela de tickets

## Resultado

Foram analisados localmente os nomes dos **58 ficheiros** em `data/Emails Originais`, dos quais foram extraídos **27 IDs de ticket distintos**. A comparação foi feita com o campo `Ticket` da folha `Tickets` em `data/Ficheiros Excel/Tickets Table.xlsx`.

| Resultado | IDs |
|---|---|
| Encontrados na tabela (2) | `S260702_000006`, `S260727_000517` |
| Não encontrados na tabela (25) | `I260313_000399`, `I260630_000493`, `I260630_000514`, `I260630_000555`, `I260701_000169`, `I260701_000185`, `I260701_000206`, `I260701_000246`, `I260701_000251`, `I260701_000374`, `I260701_000406`, `I260701_000412`, `S260615_000366`, `S260625_000385`, `S260629_000520`, `S260701_000083`, `S260701_000135`, `S260701_000156`, `S260701_000231`, `S260701_000253`, `S260701_000263`, `S260701_000343`, `S260701_000378`, `S260701_000428`, `S260706_000190` |

Os dois IDs encontrados aparecem uma vez cada: `S260702_000006` na linha 46 e `S260727_000517` na linha 263 da folha `Tickets`.

## Método e observações

- Os IDs foram extraídos dos **nomes dos ficheiros**, sem ler nem enviar o conteúdo dos emails.
- Na folha `Tickets`, as colunas A e B estão vazias; o cabeçalho `Ticket` está na coluna C. A comparação foi feita com essa coluna, não com a primeira coluna física da folha.
- A folha tem 2.192 valores preenchidos em `Ticket` e 2.169 valores distintos. Há, portanto, IDs repetidos na tabela em geral, mas nenhum dos dois IDs encontrados está repetido.
- A comparação verifica apenas a existência do ID. Não analisa domínio, competência, macrotema, responsável nem se a classificação histórica é adequada.

## Conclusão

Só **2 dos 27 IDs** identificados nos nomes dos emails têm correspondência na tabela consultada. Assim, há apenas dois casos neste cruzamento para prosseguir para comparação com a classificação histórica; os outros 25 não devem ser tratados como exemplos históricos confirmados com base nesta tabela.
