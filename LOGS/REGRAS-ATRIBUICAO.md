# Regras de atribuição de tickets

Regras implementadas, em modo simulação (não escrevem nos Excel), em
[atribuir.py](../src/atribuir.py). Os parâmetros estão como constantes no
topo desse ficheiro, comentados.

O LLM interpreta o pedido (até três pares Domínio | Competência com confiança);
o código aplica as regras abaixo e escolhe a pessoa.

## Entradas

- Resultado da classificação v2 (pares candidatos, `needs_triage`, `ticket_id`).
- Matriz de competências (`Matriz Skills.xlsx`): domínio, competência, pessoa, nível.
- `Tickets Table.xlsx`: **Ticket**, **Responsável** e **Ação Equipa**.

## 1. Quando não atribuir

- `needs_triage` = true (proposta do LLM): estado `triagem`.
- Confiança do 1.º par < **0,3** (`LIMIAR_CONFIANCA`): estado `triagem`.
- Ninguém com nível 2 ou superior no 1.º par: estado `sem_candidatos`
  (validação manual).
- Um `ticket_id` vazio **não** impede a atribuição: é um ticket novo.

## 2. Pares usados

Usa-se o 1.º par e os pares seguintes cuja confiança esteja a no máximo
**0,15** do 1.º (`MARGEM_PARES`). Cada par recebe o peso
`confiança / soma das confianças dos pares usados` (os pesos somam 1).

## 3. Candidatos

Pessoas da matriz no **1.º par**, com nível **3 ou 4**; só se não existir
ninguém, nível **2**. Uma pessoa com várias linhas conta uma vez, com o nível
mais alto. Linhas sem nome são ignoradas.

## 4. Carga atual

Número de tickets cujo **Responsável** é a pessoa e cuja **Ação Equipa** é
`Em análise` (`ACOES_ATIVAS`). Tickets com a ação vazia ou com outra ação
(pendente, reclassificado, transferido...) não contam. Na simulação, a carga
sobe em memória a cada atribuição sugerida a um ticket novo.

### Como evolui a carga durante uma simulação

1. O LLM classifica os emails; não recebe pessoas, cargas ou decisões de atribuição.
2. No início do passo de atribuição, o código lê a carga dos Excel uma vez.
3. Percorre os resultados sequencialmente, por ordem do nome do ficheiro
   (não por data, prioridade ou ordem de chegada).
4. Escolhe uma pessoa com a carga disponível nesse momento e regista essa
   carga na decisão. Se o estado for `sugerida` e o ID não constar dos tickets
   existentes, soma 1 à carga dessa pessoa num dicionário em memória.
5. A decisão seguinte usa essa carga atualizada. Triagem, ausência de
   classificação/candidatos e sugestões para tickets existentes não a aumentam.

Exemplo da corrida v2: Helena começa com carga 0 e é sugerida para
`Pedido-analise-I260313_000399.json`. A carga em memória passa para 1.
Quando se avalia `S260701_000253.json`, Marta ainda tem carga 0 e é escolhida.
O LLM não participa nesta atualização; é o código que simula a distribuição.

Não há escrita na `Tickets Table`. A carga simulada perde-se quando o processo
termina; um novo run volta a ler os Excel, sem recuperar as sugestões anteriores.
O JSON conserva as decisões e a carga considerada para cada uma, não constitui
um registo de atribuições reais. Mudar a ordem dos ficheiros pode mudar as escolhas.
Ainda não existe controlo de duplicados no lote: mensagens do mesmo ticket
ausente do Excel podem gerar várias sugestões e incrementos.

## 5. Escolha do responsável

- **Um só par usado:** menor carga; depois maior nível; depois nome (ordem alfabética).
- **Vários pares usados:** calcula-se, por candidato,
  `score = Σ (peso_i × nível_i)` (nível 0 se não tiver o par).
  Entram na escolha os candidatos com score a no máximo **0,5** do melhor
  (`MARGEM_SCORE`); entre eles, menor carga, depois maior score, depois nome.

## 6. Tickets já existentes

Se o `ticket_id` já existe na `Tickets Table`, o **Responsável é preservado**:
a decisão fica registada como informativa (`ticket_existente`), sem reatribuir
e sem aumentar a carga.

## 6b. Emails duplicados (mesma execução)

O classificador calcula um hash SHA-256 do assunto e corpo normalizados
(minúsculas, espaços colapsados). Só o hash é guardado, nunca o texto. O 2.º email
igual fica com estado `duplicado` (`duplicado_de` indica o ficheiro original), não
chama o LLM e, na atribuição, não gera nova sugestão nem aumenta a carga.
Não deteta duplicados entre execuções diferentes.

## 7. Saída

`_atribuicoes.json`: por email, estado (`sugerida`, `triagem`,
`sem_candidatos`, `sem_classificacao`, `duplicado`), pares usados e pesos, candidatos com
níveis, score e carga, pessoa escolhida e motivo. Não guarda texto do email.

## Exemplo (um par)

Ana nível 4 com três tickets; Bruno nível 3 com um; Carla nível 2 sem tickets.
Escolhe-se **Bruno**: Carla fica fora do grupo 3/4 e Bruno tem menos carga
que Ana. Com a mesma carga, escolhe-se Ana, pelo nível.

## 8. Escrita na Tickets Table (`src/atualizar_tickets.py`)

Escreve numa **cópia** (artefacto `tickets-atualizado/`); o Excel do repositório não é alterado.
Resumo em `_alteracoes-excel.json` (sem texto de emails).

- **A – email sem `ticket_id`:** nova linha no fim da tabela. `Ticket` = `I<AAMMDD>_<nº da última linha + 1>`
  (ex.: `I261103_900010`): copia o prefixo do ticket anterior (o último da tabela com o padrão
  `…_9NNNNN`) e soma 1 ao número; se esse ID já existir, avança. Não usa a data de hoje nem a do email.
  `Data Receção` **não é preenchida por agora** (é uma fórmula que lê a data do ID, que aqui seria a do
  ticket anterior). Rever quando houver leitura do Outlook (`COLUNAS_NAO_PREENCHIDAS` em
  `atualizar_tickets.py`). Preenche `Macro Categoria2`
  e `Módulo` (se o LLM os indicou), `Responsável` e, havendo responsável, `Ação Equipa` = "Em análise".
- **B1 – `ticket_id` que não existe na tabela:** igual ao A, com o ID do email.
- **B2 – `ticket_id` que já existe:** só `Comentário`: acrescenta ao texto existente o assunto e o corpo do
  email, com data/hora UTC, e pinta a célula de **laranja**.
- **Sem atribuição** (triagem ou sem candidatos): `Responsável` fica vazio, a **vermelho**, com nota a explicar o motivo.
- **Não escreve:** duplicados e emails sem classificação válida (ficam só em `_alteracoes-excel.json`).
- Limitações: o openpyxl não preserva as ligações Power Query (`connections.xml`) nem as vistas
  nomeadas do Excel; por isso a cópia serve para revisão, não para substituir o original sem verificar.
- `Ação Equipa` fica vazia quando não há atribuição; com atribuição é "Em análise", por isso as linhas novas
  contam para a carga nas execuções seguintes (se a tabela atualizada for a usada como entrada).

## Pendente

Afinar parâmetros com os resultados reais e validar a regra do ticket já existente.
