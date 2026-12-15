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

## 7. Saída

`_atribuicoes.json`: por email, estado (`sugerida`, `triagem`,
`sem_candidatos`, `sem_classificacao`), pares usados e pesos, candidatos com
níveis, score e carga, pessoa escolhida e motivo. Não guarda texto do email.

## Exemplo (um par)

Ana nível 4 com três tickets; Bruno nível 3 com um; Carla nível 2 sem tickets.
Escolhe-se **Bruno**: Carla fica fora do grupo 3/4 e Bruno tem menos carga
que Ana. Com a mesma carga, escolhe-se Ana, pelo nível.

## Pendente

Afinar parâmetros com os resultados reais, decidir a escrita no Excel
(destino, conflitos, campos manuais) e validar a regra do ticket já existente.
