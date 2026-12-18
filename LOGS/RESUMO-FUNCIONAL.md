# Triagem de emails — visão funcional

## O que já está implementado

```text
Email de teste (JSON)
        ↓
Classificação do pedido com LLM
        ↓
Validação da resposta e dos valores permitidos
        ↓
Triagem ou sugestão de responsável
        ↓
Atualização da Tickets Table numa cópia do Excel + ficheiros de resultado
```

O fluxo é executado manualmente no GitHub Actions. Pode processar um email de
teste ou um conjunto de emails preparados em JSON. **Ainda não está ligado à
caixa de correio Outlook.**

### O que a IA propõe

| Informação | Como é usada |
|---|---|
| Macro categoria e módulo | Enquadramento do pedido, escolhidos a partir dos catálogos do Excel |
| Domínio + competência | Entre 1 e 3 pares que identificam áreas de conhecimento relevantes para investigar o pedido |
| Confiança do par | Valor entre `0` e `1` para cada par; indica suporte na evidência, não uma garantia |
| Triagem | Sinaliza pedidos incompreensíveis ou sem enquadramento minimamente sustentado |
| Ticket | Identificador existente, quando está claramente indicado no email |

A resposta é validada antes de avançar. Se estiver num formato inválido, é
permitida **uma tentativa de correção** pela IA; se continuar inválida, fica
registada para revisão.

### O que significa «Domínio + Competência»?

É um **par único**, retirado da mesma linha da matriz de competências:

```text
Domínio       = área de conhecimento
Competência   = especialidade dentro dessa área
Par           = combinação que identifica a skill a procurar na matriz
```

Por exemplo, num cenário fictício, «Aplicações | Gestão de acessos» seria uma
skill específica. Não se pode combinar um domínio de uma linha com a
competência de outra: só são válidos os pares que já existem na taxonomia e na
matriz.

A IA propõe **de 1 a 3 pares**, ordenados por relevância:

- **1.º par:** melhor correspondência com o pedido; é a referência principal
  para procurar pessoas com a competência adequada.
- **2.º e 3.º pares (se existirem):** outras competências sustentadas pelo
  email — alternativas ou complementares — que podem ajudar a comparar
  candidatos. Não são obrigatórios nem servem para preencher uma lista.

Estes pares **não são** a macro categoria nem o módulo. Categoria e módulo
descrevem o tipo de pedido; o par Domínio + Competência indica que conhecimento
da equipa pode ajudar a investigá-lo. A IA sugere as skills a procurar, não
escolhe pessoas.

### Como é sugerido um responsável

1. Se a IA pedir triagem, ou se a confiança do **1.º par** for **inferior a
   `0,30`**, o caso segue para revisão manual.
2. A lista inicial de pessoas vem da matriz para o **1.º par**: primeiro são
   consideradas pessoas com nível **3 ou 4**; se não houver, pessoas com nível
   **2**. Sem ninguém de nível 2 ou superior nesse par, não há sugestão de
   responsável.
3. O **2.º e 3.º pares** só entram na comparação se a respetiva confiança ficar
   até **`0,15`** abaixo da do 1.º par. Assim, pares com suporte próximo podem
   contribuir para o score da pessoa; os seus pesos são proporcionais às
   confianças usadas.
4. A carga é o número de tickets com ação **«Em análise»**. Na comparação com
   vários pares, entram candidatos cujo score esteja até **`0,5`** do melhor;
   dentro dessa margem, é preferida a menor carga. Com um só par, desempata-se
   pela menor carga e depois pelo nível da competência.

Estes valores são parâmetros de uma primeira versão e podem ser afinados com a
revisão dos resultados.

### Resultado no Excel

O processo prepara uma **cópia** da tabela para revisão; não altera o Excel
original. Um email associado a um ticket existente acrescenta informação ao
comentário, sem mudar o responsável. Para um ticket novo, prepara uma nova
linha e, quando há sugestão, preenche o responsável. Casos sem atribuição ficam
assinalados para revisão. Os resultados também ficam disponíveis como ficheiros
para consulta.

## Próximo passo — deteção real de emails

```text
⏱️ A cada 5 minutos
        ↓
📥 Consultar a caixa Outlook e detetar mensagens novas
        ↓
🛡️ Evitar reprocessar mensagens já tratadas
        ↓
🔁 Reutilizar o fluxo de classificação e triagem acima
        ↓
📋 Rever resultados e, mais tarde, decidir a atualização definitiva do Excel
```

Para ativar esta etapa, falta ligar o monitor a uma caixa Outlook através do
Microsoft Graph, com as permissões aprovadas, configurar a execução de 5 em 5
minutos e guardar um identificador de progresso para não tratar a mesma
mensagem repetidamente. **O monitor atual ainda não deteta nem processa emails
reais.**
