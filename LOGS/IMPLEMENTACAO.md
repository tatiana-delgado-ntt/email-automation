# Email automation: estado e funcionamento

## 1. Objetivo e estado atual

Objetivo final, sem Power Automate:

```text
Ler emails no Outlook -> classificar com LLM -> validar em codigo
-> escolher responsavel por regras -> atualizar Excel -> guardar progresso
```

**Hoje existe um fluxo de teste manual para um email ficticio ou para todos
os JSON diretamente na pasta `data/Emails JSONs`.**

| Componente | Estado |
|---|---|
| Extrair catalogos dos Excel em cada execucao | Implementado e verificado localmente |
| Prompt v2: macrocategoria, modulo e ate tres pares dominio/competencia | Integrado no codigo e workflow locais |
| Validar a resposta (a triagem vem so do LLM) | Implementado com testes locais |
| Motivos de validacao detalhados e uma tentativa de correcao pelo LLM | Implementado localmente; por verificar numa nova corrida GitHub |
| Experiencias com o LLM usando a v2 | Duas corridas: v1 com 13 ok/4 erros; v2 com 12 ok/5 erros, em 17 emails cada |
| Ler automaticamente emails do Outlook | Por implementar; acesso automatico Graph aguarda IT |
| Atribuicao simulada (`src/atribuir.py`, sem escrever nos Excel) | Executada no GitHub: v2 com 3 sugestoes, 9 triagens e 5 sem classificacao |
| Escrever responsaveis no Excel | Por implementar |
| Agendamento e controlo de emails ja processados | Por implementar |

Os resultados da segunda corrida estao em
[Test All Emails v2](../output/Test%20All%20Emails%20v2/).
Os 9 casos de triagem foram sinalizados pelo LLM; os 5 sem classificacao
falharam a validacao (2 resumos com 13 palavras e 3 divergencias estruturais
cujo detalhe nao ficou identificado). As 3 sugestoes nao foram gravadas nos Excel.
Alteracoes locais so chegam a Action depois de disponibilizadas na branch usada.

## 2. O que acontece num run

Workflow: [Teste Copilot - emails](../.github/workflows/teste-copilot.yml).
Arranque manual no GitHub: **Actions -> Teste Copilot - emails -> Run workflow**.
Selecionar a branch e o campo **emails**: `pasta` (predefinido, todos os JSON
da pasta) ou `ficticio` (o exemplo isolado).
Ainda nao ha agendamento.

1. **Obter ficheiros da branch selecionada.**
   A Action descarrega os emails JSON, o email ficticio, os dois Excel, o prompt v2,
   o codigo, os testes e as dependencias. Nao le o computador local.

2. **Preparar Python e executar os testes dos extratores.**
   Instala `openpyxl` a partir de [requirements.txt](../requirements.txt).
   Se os testes falharem, o run para.

3. **Extrair novamente os catalogos dos Excel.**
   [extrair_catalogos.py](../src/extrair_catalogos.py) le:
   - [Tickets Table.xlsx](../data/Ficheiros%20Excel/Tickets%20Table.xlsx):
     macrocategorias e modulos da folha `Tabelas Auxiliares`.
   - [Matriz Skills.xlsx](../data/Ficheiros%20Excel/Matriz%20Skills.xlsx):
     pares da tabela `Skills`, atraves de
     [extrair_taxonomia.py](../src/extrair_taxonomia.py).

   Retira vazios/duplicados, preserva a grafia e valida as entradas.
   Atualmente sao **53 macrocategorias, 24 modulos e 49 pares**;
   as contagens nao estao fixadas no extrator.
   Gera `catalogos-classificacao.json` na pasta temporaria do runner.
   Falhas na extracao interrompem o run, sem fallback para um catalogo antigo.

4. **Preparar Node.js, instalar Copilot CLI e executar os testes JavaScript.**
   Os testes verificam a montagem do prompt e a validacao da resposta.
   Os testes Python e JavaScript nao chamam o LLM.

5. **Montar o pedido e chamar o LLM.**
   [classificar-email.mjs](../src/classificar-email.mjs) combina:

   ```text
   prompt v2 + macrocategorias + modulos + pares
   + assunto e corpo de um email JSON
   ```

   Usa o [prompt v2](../prompts/prompt-classificar-ticket-v2.txt).
   No modo `pasta`, percorre os JSON diretamente em
   [Emails JSONs](../data/Emails%20JSONs/), por nome, sem subpastas:
   **uma chamada inicial independente por ficheiro**, sequencialmente.
   Se a resposta falhar a validacao, pode haver uma segunda chamada de correcao.
   No modo `ficticio`, usa apenas
   [este email ficticio](../data/email-ficticio-action.json).
   O LLM recebe texto com os catalogos, nao os Excel, pessoas ou historico.
   A chamada usa o `GITHUB_TOKEN` da Action, nao o token Microsoft.

6. **Validar a resposta e preservar a triagem proposta pelo LLM.**
   O LLM propoe macrocategoria, modulo, ate tres pares com confianca/evidencia,
   ID, resumo, justificacao e `needs_triage`. Ja nao devolve `category`.
   O codigo verifica campos, tipos, valores permitidos, pares, duplicados,
   ordenacao, confiancas e tamanho do resumo.
   - Resposta estruturalmente invalida: o email fica com erro, e o JSON
     indica o motivo em `erro.motivo` (sem copiar o corpo do email).
     Antes de desistir, o script faz **uma unica chamada de correcao** ao LLM,
     com o pedido original, a resposta anterior e o primeiro problema de
     validacao identificado. Pede o JSON completo corrigido e valida-o novamente.
     Isto acontece dentro do script chamado pelo workflow, em ambos os modos;
     nao exige arrancar outro run nem um passo separado.
     Se corrigir, o email fica `ok`; se a segunda resposta tambem falhar,
     fica `erro`, com o motivo final. Nao ha terceira chamada.
     Falhas de entrada ou de chamada ao Copilot (incluindo timeout) nao
     desencadeiam esta correcao.
     No modo pasta, continua com os restantes e termina com estado de falha
     se pelo menos um email falhar. Falhas globais de extracao/testes param o run.
   - Macrocategoria e modulo podem ficar vazios (`""`), com confianca zero.
     As chaves continuam obrigatorias; a ausencia destes valores nao invalida
     a resposta nem impoe triagem por si so.
   - E obrigatorio devolver **entre um e tres pares** validos da taxonomia.
     Uma lista vazia faz falhar a validacao, mesmo com `needs_triage: true`.
   - `ticket_id` vazio e normal (pedido de ticket novo) e nao e erro nem triagem.
     `needs_triage` e a proposta do LLM, sem recalculo em codigo; a confianca
     e usada no passo seguinte, na atribuicao.
   - O prompt continua a pedir um resumo de **no maximo 12 palavras**;
     o codigo aceita **1 a 16** para dar folga. Nao corta nem altera o resumo.
     Um resumo com 17 ou mais palavras desencadeia a tentativa de correcao.
   - Erros indicam o campo/caminho, por exemplo `pares_candidatos[0].evidence`.
     Chaves em falta sao identificadas; chaves extra sao contadas e acompanhadas
     da lista de chaves permitidas, sem reproduzir nomes desconhecidos.
   - O LLM escolhe competencias para **encaminhar a investigacao**, sem precisar
     de diagnosticar a causa. Alternativas plausiveis ou competencias
     complementares nao implicam triagem por si so. O prompt reserva-a para
     pedidos incompreensiveis ou sem enquadramento minimamente sustentado.

   Confianca declarada nao e probabilidade de acerto.
   Validar o formato nao comprova a correcao semantica da classificacao.

7. **Simular a atribuicao (so no modo `pasta`).**
   [atribuir.py](../src/atribuir.py) le os resultados, a matriz de skills e os
   tickets (para contar carga e identificar IDs ja existentes), e escreve
   `_atribuicoes.json`. Nao escreve nos Excel.
   - Le uma vez a carga inicial: tickets com `Acao Equipa` = `Em analise`;
     acoes vazias nao contam.
   - Percorre os resultados por ordem do nome do ficheiro. A cada sugestao
     para um ID ausente dos tickets existentes, soma 1 a carga da pessoa em
     memoria; a proxima decisao ja usa esse valor. A carga no JSON e a
     considerada antes desse incremento.
   - O LLM nao conhece as pessoas, a carga nem as escolhas anteriores:
     classificar e atribuir sao passos distintos.
   - Sugestoes para tickets existentes sao informativas e nao aumentam a carga.
     Triagens e casos sem classificacao/candidatos tambem nao a aumentam.
   - A memoria nao persiste entre runs: uma nova execucao parte novamente dos
     Excel. Apenas o JSON das decisoes e disponibilizado no artifact.
   - A ordem dos ficheiros pode influenciar as escolhas. Ainda nao ha
     deduplicacao de mensagens do mesmo ticket ausente do Excel.
   Regras e parametros em [REGRAS-ATRIBUICAO.md](./REGRAS-ATRIBUICAO.md).

8. **Guardar o resultado para download.**
   O artifact **resultado-copilot** contem os catalogos usados e:
   - `resultados-finais.json`: lista consolidada com uma entrada por email,
     em ambos os modos. Inclui `ficheiro`, `estado`, `tentativas` e a
     classificacao final validada em `resultado`, apos eventual correcao.
     Nos casos sem resposta valida inclui `erro`, sem inventar classificacao
     nem guardar respostas brutas rejeitadas. Fica na raiz do artifact,
     fora de `resultados-emails/`, para nao ser processado pela atribuicao.
     Os ficheiros individuais continuam disponiveis.
   - Modo `pasta`: um ficheiro por email com `ficheiro`, `estado` e
     `resultado` ou `erro`, mais `_resumo.json` com contagens e estados,
     e a pasta `atribuicoes/` com `_atribuicoes.json`.
     Cada registo inclui `tentativas` com numero, estado e motivo de cada
     falha. Sem chamada ao LLM (erro de entrada), a lista fica vazia.
     `_resumo.json` e um nome reservado, nao pode ser um email de entrada.
   - Modo `ficticio`: `resultado-copilot.json`, com a resposta validada, e
     `resultado-copilot-tentativas.json`, com o estado e historico de tentativas.
     Se ambas falharem, apenas o historico e gerado.

   Retencao: **7 dias**. O upload e tentado mesmo com falhas, para permitir
   consultar os resultados parciais. Erros identificam a etapa sem copiar
   corpo, resposta bruta ou stderr do CLI para os logs.
   Nao ha commit nem escrita nos Excel; a atribuicao e apenas simulada.
   A pasta [output/](../output/) nao e usada pela Action (e onde guardas os downloads).

## 3. O que nao participa neste run

- As pastas de emails EML e Markdown em [data/](../data/) nao sao processadas.
  Apenas `Emails JSONs` participa quando se escolhe o modo `pasta`.
- [catalogos-classificacao.json](../data/catalogos-classificacao.json)
  em `data/` e so uma fotografia local para consulta; a Action gera o seu.
- [Skills equipa.xlsx](../data/Ficheiros%20Excel/Skills%20equipa.xlsx)
  nao e a matriz escolhida para este fluxo.
- O [prompt antigo](../prompts/prompt-classificar-ticket.txt) e referencia.
- Os documentos em [LOGS/](./) explicam o projeto; nao sao enviados ao LLM.
- [outlook-monitor.yml](../.github/workflows/outlook-monitor.yml) e separado:
  chama [check-outlook.py](../check-outlook.py), ainda vazio.
  Nao le emails nem chama o classificador.

## 4. Proximos passos

1. **Preparar a execucao remota da v2.**
   Disponibilizar codigo, emails JSON e os dois Excel nos caminhos esperados pelo runner,
   por um meio autorizado. Na ultima verificacao, a pasta dos Excel ainda
   nao estava versionada. O workflow atual espera-os na branch selecionada;
   nao descarrega automaticamente de SharePoint.
   Nao publicar dados internos sem autorizacao.

2. **Realizar experiencias controladas, apos autorizacao.**
   Escolher `pasta` para testar os JSON preparados, ou `ficticio` para um teste
   isolado. Rever sugestoes e erros. Cada JSON origina uma chamada inicial e,
   se a resposta for invalida, no maximo uma chamada adicional. Ambas podem
   consumir creditos; o limite do job e de 90 minutos (ate 2 minutos por chamada;
   17 emails podem precisar de 34 chamadas, ate 68 minutos so nas chamadas).
   Dados reais exigem autorizacao e anonimizacao.
   Nao confundir mais campos preenchidos com mais acertos.

3. **Ligar a leitura Outlook quando houver acesso Graph.**
   Configurar autenticacao automatica e permissoes limitadas a mailbox.
   Ler corpo completo, tratar paginacao/erros e guardar IDs/checkpoint.
   O login manual no Graph Explorer nao autentica a Action.

4. **Afinar a atribuicao e implementar a persistencia.**
   A atribuicao simulada ja existe (parametros em `src/atribuir.py`); falta
   analisar o `_atribuicoes.json` e afinar limiar, margens e o criterio de carga.
   Depois decidir a origem/destino atualizado dos Excel, testar numa copia,
   preservar campos manuais e detetar conflitos de edicao.

5. **Validar o fluxo completo antes de automatizar.**
   Garantir que emails repetidos nao duplicam tickets nem reatribuem
   responsaveis, e que falhas podem ser retomadas sem perder dados.
   So depois ativar agendamento, protecao contra escritas concorrentes,
   acompanhamento de falhas e controlo de custos.

## 5. Referencias de trabalho

- [Contrato v2](./CONTRATO-CLASSIFICACAO-V2.md): entradas, saida e limites.
- [Retomar analise](./RETOMAR-ANALISE.md): contexto e decisoes anteriores.
- [Testes locais](../test/), executados a partir da raiz do projeto:

  ```text
  python -m unittest discover -s test -p "test_*.py"
  node --test test/classificar-email.test.mjs
  ```
