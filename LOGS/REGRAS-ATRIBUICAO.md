# Regras de atribuição de tickets

Regras de negócio para implementar em código, sem dependência de Power
Automate. Este documento não significa que a atribuição já esteja implementada.

A classificação v2 devolve até três pares candidatos, não uma decisão de
atribuição. Estas regras continuam a pressupor um único par validado; não
aplicar a lista como se todas as competências fossem obrigatórias nem escolher
automaticamente uma pessoa a partir dela. A integração da atribuição fica
pendente de definição e validação.

## Entradas

- Par **Domínio | Competência** identificado pelo LLM e validado na taxonomia.
- Matriz de competências com domínio, competência, pessoa e nível.
- Excel de tickets com **Ticket**, **Responsável** e **Ação Equipa**.

O LLM interpreta o pedido; o código aplica as regras abaixo e escolhe a pessoa.

## 1. Identificar candidatos

Para um ticket novo:

1. Procurar na matriz o par exato **Domínio | Competência**.
2. Excluir linhas sem nome de pessoa, incluindo nomes só com espaços.
3. Considerar as pessoas com nível **3 ou 4**.
4. Apenas se esse grupo estiver vazio, considerar pessoas com nível **2**.

Uma pessoa com várias linhas na matriz não deve ser contada como vários
candidatos. Usar o nível mais alto dessa pessoa no par selecionado.

## 2. Calcular a carga atual

Para cada candidato, contar os tickets cujo **Responsável** corresponde à
pessoa e cuja **Ação Equipa**:

- Está vazia; ou
- É `Em análise`.

Qualquer outra ação fica excluída: por exemplo, pendente, reclassificado,
reencaminhado ou transferido. Ler todos os tickets necessários para a contagem,
não apenas os primeiros resultados.

Por agora, não usar o número de competências diferentes da pessoa, histórico
de tickets fechados ou SLA como fatores adicionais de seleção.

## 3. Escolher o responsável

Ordenar os candidatos por:

1. **Menor carga atual**.
2. Em caso de empate, **maior nível** no par selecionado.
3. Se persistir o empate, **nome por ordem alfabética**, com ordenação
   determinística definida na implementação.

Escolher o primeiro candidato. A preferência por níveis 3/4 é aplicada antes
de comparar cargas: uma pessoa de nível 2 não entra na comparação enquanto
existirem candidatos de nível 3/4.

## 4. Atualizar o Excel

- **Ticket novo:** preencher **Responsável** com a pessoa escolhida.
- **Ticket já existente:** preservar **Responsável**, mesmo que esteja vazio;
  um novo email não deve desencadear reatribuição automática.
- **Sem candidatos:** deixar **Responsável** vazio e indicar no comentário
  que é necessária validação manual.
- **Par ausente, inválido ou classificação sinalizada para revisão:** não
  forçar atribuição; encaminhar para validação conforme o contrato do prompt.

Registar o par usado, a pessoa escolhida e a carga/nível que justificaram a
decisão, sem guardar dados desnecessários do email.

## Exemplo

No mesmo par, Ana tem nível 4 e três tickets; Bruno tem nível 3 e um ticket;
Carla tem nível 2 e nenhum ticket. Escolher **Bruno**: Carla não entra no grupo
principal e Bruno tem menor carga do que Ana.

Se Ana e Bruno tiverem a mesma carga, escolher **Ana**, pelo nível mais alto.
