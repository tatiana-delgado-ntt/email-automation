# Classificacao v2: catalogos e contrato preparado

## Estado e limites

Passos 1 a 4 implementados localmente em 2026-12-14:

- [Catalogos extraidos](../data/catalogos-classificacao.json).
- [Novo prompt](../prompts/prompt-classificar-ticket-v2.txt).
- O classificador, os testes e o workflow usam a v2. O
  [prompt anterior](../prompts/prompt-classificar-ticket.txt) fica como referencia,
  nao e lido pela Action.
- Nao foram feitas chamadas ao LLM, atribuicoes ou escritas nos Excel.
- A v2 remove `category`; nao usa historico, frequencias ou um mapeamento
  inferido entre macrocategorias e competencias.

## Fontes e extracao

| Campo JSON | Fonte | Valores unicos |
|---|---|---:|
| `macro_categorias` | `Tickets Table.xlsx`, folha `Tabelas Auxiliares`, W2:W54 | 53 |
| `modulos` | Mesma folha, S2:S25 | 24 |
| `pares` | `Matriz Skills.xlsx`, folha e tabela `Skills`, colunas `Dominio` e `Competencia` | 49 |

Os dois ficheiros fonte estao em `data/Ficheiros Excel/`. Os cabecalhos sao
`Macro Categorias` em W1 e `Módulo` em S1; nao sao valores permitidos.
As colunas S e W foram percorridas ate ao fim da folha para confirmar que
nao havia outros valores preenchidos. A tabela `Skills` ocupa A1:D687.

Foram excluidos vazios e duplicados, retirando apenas espacos nas pontas.
Grafia, acentos e maiusculas foram preservados. Nas duas listas, preservou-se
a ordem da folha; nos pares, reutilizou-se a extracao ordenada existente.
Nao se extrairam nomes, niveis ou registos de tickets.

As contagens anteriores de 54 macrocategorias e 25 modulos incluiam cabecalhos.
Existe `Integração SAP` entre as macrocategorias: isso nao demonstra que
exista um par equivalente na matriz ou qual seja a competencia necessaria.

O JSON em `data/` e apenas uma fotografia local para consulta. A Action nao o
le nem o usa como fallback: executa [extrair_catalogos.py](../src/extrair_catalogos.py)
em cada corrida e gera `catalogos-classificacao.json` em `RUNNER_TEMP`.
Os cabecalhos sao localizados na primeira linha; as colunas correspondentes
sao percorridas ate ao fim da folha, sem limitar a extracao aos intervalos
atuais. Folhas/cabecalhos ausentes ou duplicados, listas vazias, formulas e
valores nao textuais ou com quebras de linha fazem falhar o passo.
A extracao de pares reutiliza o extrator da tabela `Skills`.

## Entrada prevista

A aplicacao fornece cinco seccoes ao prompt:

1. `MACROCATEGORIAS`: valores de `macro_categorias`, um por linha.
2. `MODULOS`: valores de `modulos`, um por linha.
3. `TAXONOMIA`: pares de `pares`, como `Dominio | Competencia`, um por linha.
4. `ASSUNTO`: string JSON.
5. `CORPO`: string JSON.

Os catalogos devem ser validados antes da chamada; catalogos ausentes ou
invalidos sao erros de entrada, nao motivos para simular uma classificacao.
O LLM nao precisa de acesso aos ficheiros Excel.

## Saida prevista

Exemplo estrutural com campos opcionais vazios, nao resultado de uma chamada.
Os marcadores de dominio/competencia devem ser substituidos por um par real:

```json
{
  "macro_categoria": "",
  "confidence_macro_categoria": 0,
  "modulo": "",
  "confidence_modulo": 0,
  "pares_candidatos": [
    {
      "dominio": "<dominio de um par real>",
      "competencia": "<competencia do mesmo par>",
      "confidence_par": 0.5,
      "evidence": "Proposta incerta que exige revisao da adequacao ao pedido."
    }
  ],
  "needs_triage": true,
  "ticket_id": "",
  "tipo_pedido": "pedido",
  "summary": "Informação insuficiente para identificar o pedido.",
  "reason": "Sem macrocategoria ou módulo sustentados; par proposto exige revisão."
}
```

Um candidato tem exatamente esta forma:

```text
{
  "dominio": "<valor exato da taxonomia>",
  "competencia": "<valor exato do mesmo par>",
  "confidence_par": <numero entre 0 e 1>,
  "evidence": "<evidencia breve em PT-PT>"
}
```

- Sao exatamente dez chaves de topo. `tipo_pedido` e obrigatorio e so aceita
  `"incidente"` ou `"pedido"`; define o prefixo `I`/`S` dos tickets novos.
- As listas de candidatos exigem entre um e tres pares distintos e sustentados.
  Lista vazia e erro de validacao, mesmo com triagem sinalizada.
- A ordem indica adequacao decrescente, com confianca nao crescente.
- Macrocategoria e modulo sao opcionais: as chaves devem existir, mas podem
  conter `""`, com confianca zero. A ausencia ou baixa confianca destes
  campos nao impoe triagem por si so. O par continua obrigatorio.
- Nao se inventam pares nem alternativas para completar a lista. Com pouca
  evidencia, propoe-se o par mais plausivel da taxonomia com confianca baixa;
  sem enquadramento minimamente sustentado, sinaliza-se triagem.
- As confiancas nao sao probabilidades calibradas.
- Nao ha limiar de triagem na validacao: a confianca e usada na atribuicao
  (limiar 0.3 em `src/atribuir.py`), nao para forcar `needs_triage`.
- O objetivo e encaminhar a investigacao, nao diagnosticar a causa.
  Alternativas plausiveis e competencias complementares nao exigem triagem
  por si so; o prompt reserva-a para pedidos incompreensiveis ou sem
  enquadramento minimamente sustentado na taxonomia.
  O uso de varios pares na atribuicao esta descrito em REGRAS-ATRIBUICAO.md.

## Integracao e limites da validacao

O codigo valida os tres catalogos antes de chamar o CLI e valida a resposta:
chaves e tipos exatos, valores permitidos, confiancas finitas entre 0 e 1,
pares exatos, sem duplicados e em ordem nao crescente, evidencia nao vazia
e limite do resumo. Campos vazios exigem confianca zero.
O prompt pede no maximo 12 palavras no resumo; a validacao aceita de 1 a 16,
sem cortar ou modificar o texto. Os erros de validacao incluem campo/caminho;
campos em falta sao enumerados e os extras sao contados sem expor os seus nomes.

`needs_triage` e a proposta do LLM, sem recalculo em codigo: um `ticket_id`
vazio (pedido de ticket novo) ou confianca baixa nao impoem triagem.
Uma lista vazia e rejeitada pela validacao.
Ambiguidade, complementaridade e suporte semantico nao sao comprovados por
esta validacao estrutural; continuam sujeitos a revisao e experiencias.

A Action executa os testes locais antes da interpretacao, usa o prompt v2
e disponibiliza o resultado e os catalogos extraidos como artifacts.
Nao guarda o historico nem envia os ficheiros Excel ao LLM.

O campo `emails` no arranque manual permite escolher `pasta` (predefinido,
todos os JSON diretamente em `data/Emails JSONs`) ou `ficticio`.
O modo pasta chama o LLM inicialmente uma vez por ficheiro, sequencialmente.
Se o JSON ou contrato forem invalidos, o script pede uma unica correcao,
enviando o pedido original, a resposta anterior como dados nao confiaveis e o
primeiro problema de validacao encontrado. A resposta corrigida e novamente
validada; nao ha terceira chamada. Falhas de entrada ou do CLI nao sao repetidas.
O mesmo mecanismo aplica-se ao modo ficticio.

Cada ficheiro do artifact envolve a resposta do contrato em
`{ficheiro, estado, resultado, tentativas}`, ou
`{ficheiro, estado, erro, tentativas}` quando falha.
Cada tentativa regista numero, estado e erro seguro quando aplicavel;
nao guarda a resposta bruta. `erro` representa a falha final, enquanto
`tentativas` preserva tambem a falha inicial, mesmo que a correcao resulte.
Erros de entrada ficam com `tentativas: []`. O contrato enviado ao LLM nao muda.
No modo ficticio, a resposta validada mantem o formato anterior; o estado e o
historico ficam num artifact separado, `resultado-copilot-tentativas.json`.
Em ambos os modos, `resultados-finais.json` na raiz do artifact consolida
uma entrada por email com ficheiro, estado, tentativas e resultado final
validado (apos eventual correcao), ou erro quando nao ha resposta valida.
Nao inclui respostas brutas rejeitadas nem substitui os ficheiros individuais.
O lote continua apos erros individuais, guarda `_resumo.json` e devolve
codigo de saida de falha se algum email falhar. O upload de resultados
parciais e tentado mesmo nesse caso. Erros globais nao sao ignorados.

Os dois Excel devem estar disponiveis nos caminhos de `data/Ficheiros Excel/`
no runner. Atualmente essa pasta ainda nao esta versionada; nao foi feito
commit ou push de dados. Antes de correr remotamente, disponibilizar as
fontes por um mecanismo autorizado. Se forem copias no repositorio, so as
versoes publicadas na branch selecionada serao lidas; alterar um ficheiro
local ou em SharePoint nao o atualiza automaticamente no runner.

## Pendente: experiencias, apenas apos autorizacao

Realizar experiencias controladas, sem escrita no Excel nem
atribuicao automatica. Dados reais requerem autorizacao e anonimizacao
antes de serem enviados ao Copilot.
