# Guia de implementacao: Email -> Copilot CLI -> Excel

## Objetivo e limites

Implementar neste repositorio uma automacao sem Power Automate:

```text
GitHub Actions (a cada 5 minutos)
  -> Microsoft Graph: ler emails novos
  -> Copilot CLI: interpretar e devolver JSON
  -> Codigo: validar, aplicar regras e atualizar Excel
  -> Guardar estado de processamento e auditoria
```

Nesta primeira versao, o destino e o Excel de acompanhamento dos tickets.
Nao inclui criacao/atribuicao no Jira ou EasyVista, Azure Functions, Azure
OpenAI ou GitHub Models. O LLM interpreta; o codigo controla a escrita e a
escolha do responsavel.

Este guia concretiza a opcao Actions + Graph discutida em
`Alternativas-sem-PowerAutomate.md`, no diretorio Galp. Os planos anteriores
sao contexto historico, nao passos adicionais obrigatorios.

## 1. Preparar o projeto e confirmar os acessos

- **[done]** Abrir `email-automation` como workspace e confirmar o repositorio remoto
      privado onde a automacao vai correr.
- **[done]** Usar `.github/workflows` na raiz deste repositorio. Nao depender da pasta homonima no diretorio Galp.
- **[done]** Corrigir o esqueleto atual: o workflow ainda configura Gmail e chama um script inexistente; `check-outlook.py` esta vazio (este script sera tratado na seccao 2).
- **[done]** Confirmar mailbox/pasta a consultar, Excel de tickets, folhas/colunas e matriz de competencias. A matriz nao e o Excel de tickets.
- **[done]** Confirmar autorizacao para tratar os emails no GitHub/Copilot e definir retencao de dados. Comecar com exemplos anonimizados.
- **[done]** Copiar para este repositorio o prompt de `prompt-17-nov.txt`. As regras de negocio estao em [REGRAS-ATRIBUICAO.md](./REGRAS-ATRIBUICAO.md), sem os passos de Power Automate.
- **[done]** Disponibilizar a skill `copilot-github-actions` em  `.github/skills/copilot-github-actions/`, incluindo as referencias.

**Resultado:** projeto ativo unico e entradas/destino identificados.
A skill ajuda a construir o workflow; nao executa a automacao sozinha.

## 2. Ler emails com Microsoft Graph

- **[ticket]** Pedir uma app registration no Entra ID com acesso application
      `Mail.Read`, consentimento de administrador e restricao a mailbox
      pretendida, validada pelo administrador de Exchange.
- **[bloqueado - a aguardar IT]** Pedido enviado para criar a app registration
      e autorizar leitura apenas da mailbox pretendida. Sem acesso a
      App registrations no Entra (erro 401). O IT deve configurar o mecanismo
      aprovado, por exemplo Exchange Online RBAC for Applications com
      `Application Mail.Read`. Nao conceder `Mail.Read` global sem restricoes;
      uma atribuicao RBAC limitada nao restringe uma concessao global existente.
- **[ ]** Configurar autenticacao sem login humano. Preferir federacao OIDC
      GitHub -> Entra ID quando disponivel; para um prototipo com client
      secret, guardar o segredo em GitHub Actions Secrets e prever rotacao.
      Tenant ID, client ID e mailbox podem ficar em Actions Variables.
- **[ ]**  Implementar obtencao do token Microsoft e leitura de
      `/users/{mailbox}/...`, incluindo corpo completo, IDs e data do email. Nao usar apenas `bodyPreview`.
- **[ ]** Tratar paginacao, erros e throttling; definir a data inicial de leitura para nao importar inadvertidamente todo o historico.
- **[ ]** Definir estado persistente para cursor/checkpoint e IDs processados. "Nao lido" nao significa "nao processado".

**Teste:** uma execucao manual le emails de teste sem expor corpo ou tokens
nos logs. `Mail.ReadWrite` so e necessario se tambem se decidir alterar emails.

### Alternativa temporaria enquanto aguardamos o IT

**Estado:** login manual no Graph Explorer testado com sucesso (`200 OK`,
com emails em `value`). Isto confirma leitura delegada pela aplicacao do
Explorer; nao concede acesso ao GitHub Actions nem a uma aplicacao nossa.
A leitura automatica fica bloqueada, mas os testes do processamento podem
avancar com ficheiros JSON locais.

1. Enviar para a propria mailbox um email ficticio, sem dados pessoais ou
   confidenciais, com assunto `TESTE TRIAGEM` e um pedido de suporte de exemplo.
2. No [Graph Explorer](https://developer.microsoft.com/en-us/graph/graph-explorer),
   executar **GET**:

   ```text
   https://graph.microsoft.com/v1.0/me/mailFolders/inbox/messages?$filter=subject eq 'TESTE TRIAGEM'&$select=id,internetMessageId,subject,body,receivedDateTime
   ```

   Em **Request headers**, adicionar `Prefer` com o valor
   `outlook.body-content-type="text"` para pedir o corpo completo em texto.
3. Copiar apenas o objeto do email ficticio, dentro de `value`, para um
   ficheiro como `data/email-teste.json`. Nunca copiar o access token,
   credenciais ou emails reais para o repositorio.
4. Implementar uma entrada de teste que leia esse JSON e alimente o mesmo
   processamento previsto para os emails obtidos automaticamente:

   ```text
   JSON local -> Copilot CLI -> validacao -> regras -> copia de teste do Excel
   ```

5. Avancar com as seccoes 3 a 5 usando esta entrada. Se houver autorizacao
   e acesso ao Copilot em Actions, testar tambem por `workflow_dispatch` com
   dados ficticios; nao ativar ainda o agendamento nem escrever no Excel real.
6. Quando o IT concluir a configuracao, implementar a autenticacao e leitura
   Graph automatica, substituir a entrada de teste e validar o fluxo completo
   antes de ativar o cron da seccao 6.

**Limite:** esta alternativa e para desenvolvimento/testes, nao para polling
automatico. Nao guardar o token do Graph Explorer em GitHub Secrets nem
tentar reutilizar a sessao manual na Action.

## 3. Testar Copilot CLI isoladamente

### Primeiro teste manual no GitHub

O workflow [Teste Copilot - email ficticio](./.github/workflows/teste-copilot.yml)
le [um email ficticio](./data/email-ficticio-action.json) e a tabela `Skills`
da folha `Skills` de `data/Matriz Skills.xlsx`. Extrai pares unicos
`Dominio | Competencia` (sem nomes/niveis), retirando apenas espacos nas pontas
e preservando grafia e acentos. A matriz atual tem **49 pares unicos**.

O CLI recebe o [prompt existente](./prompts/prompt-classificar-ticket.txt),
a taxonomia e o assunto/corpo. A resposta e validada com as nove chaves do
prompt, pertença do par a taxonomia e coerencia de `needs_triage`. Um par vazio
com confianca zero e revisao e uma resposta valida; nao se exige que o LLM
encontre sempre correspondencia. Ainda nao atribui responsaveis nem altera Excel.

1. Rever e publicar o workflow, o email ficticio, `data/Matriz Skills.xlsx`,
   o prompt, `requirements.txt` e os scripts em `src/` na branch predefinida do
   repositorio remoto privado (commit e push). Nao e necessario publicar o
   Excel de tickets ou a outra matriz para este teste.
2. No GitHub, abrir **Actions -> Teste Copilot - email ficticio -> Run workflow**.
3. Selecionar a branch e confirmar **Run workflow**.
4. Se terminar com sucesso, abrir a execucao e descarregar o artifact
   **resultado-copilot**, que contem `resultado-copilot.json` (nove campos) e
   `taxonomia.json` (pares unicos enviados ao LLM).

O Excel e lido em Python com `openpyxl`; a chamada e validacao do CLI ficam em
`src/classificar-email.mjs`, em vez de codigo embutido no YAML. Apenas os pares
sao incluidos no prompt, nao as linhas de pessoas da matriz.

Testes locais, a partir da raiz deste repositorio:

```text
python -m unittest discover -s test -p "test_*.py"
node --test test/classificar-email.test.mjs
```

Nao sao necessarios secrets Microsoft nem PAT para este teste. Se surgir erro
de permissao/autenticacao Copilot, confirmar a politica da organizacao abaixo.
Se o workflow for recusado por `copilot-requests`, confirmar disponibilidade
desse mecanismo no GitHub da organizacao; nao substituir por permissoes amplas.
Execucoes manuais tambem podem consumir creditos Copilot e minutos Actions.
O timeout limita a duracao, nao e um teto de custo.

- **[ ]** Confirmar disponibilidade de Copilot CLI e politica
      "Allow use of Copilot CLI billed to the organization" na organizacao.
- **[ ]** Instalar uma versao recente do CLI no runner e usar o `GITHUB_TOKEN`
      temporario com `contents: read` e `copilot-requests: write`.
- **[ ]** Adaptar o prompt para receber assunto, corpo e taxonomia e devolver
      apenas JSON com ticket, resumo, classificacao e par dominio/competencia.
- **[ ]** Validar chaves, tipos, confiancas, tamanho do resumo e pertença do par
      a taxonomia. JSON invalido ou informacao insuficiente exige revisao,
      nao uma escrita automatica com valores inventados.
- **[ ]** Tratar o email como dados nao confiaveis: ferramentas explicitamente
      limitadas, sem acesso do agente aos segredos Graph nem poder livre de
      alterar/pushar ficheiros. Nao adotar `--yolo` como requisito.
- **[ ]** Definir limite de custo e chamar o CLI apenas quando houver emails novos.

**Teste:** exemplos anonimizados produzem o contrato JSON esperado; pedidos
ambiguos e tentativas de manipulacao nao provocam alteracoes automaticas.

O token Copilot e o token Microsoft sao independentes. Nao e necessario
configurar GitHub Models para esta abordagem.

## 4. Escolher e testar a persistencia do Excel

**Primeira opcao: SharePoint.**

- **[ ]** Confirmar site, biblioteca e ficheiro, e pedir permissoes application
      restritas ao recurso, por exemplo `Sites.Selected` com concessao
      explicita de escrita no site.
- **[ ]** Testar descarregar uma copia, edita-la com uma biblioteca adequada
      (por exemplo, `openpyxl`) e voltar a carregar o ficheiro via Graph.
- **[ ]** Nao pressupor que as APIs Excel de celulas/sessoes aceitam application
      permissions: operacoes como `workbook/createSession` nao as suportam.
- **[ ]** Verificar etiquetas de sensibilidade, locks e preservacao de formulas,
      tabelas e restantes funcionalidades do ficheiro.
- **[ ]** Proteger contra perda de edicoes humanas entre download e upload:
      detetar conflitos de versao e repetir/rever em vez de sobrescrever.

**Alternativa para o prototipo: Excel no repositorio privado.**

- **[ ]** Se SharePoint nao for autorizado/viavel, confirmar que o repo pode
      conter esses dados e o respetivo historico.
- **[ ]** Guardar alteracoes com commit/push e permissoes `contents: write`
      apenas no passo/job de persistencia; respeitar protecao de branches.
      Uma alteracao apenas no runner desaparece no fim da execucao.

**Teste:** editar uma copia de teste e verificar o resultado persistido
sem danificar conteudo existente. Escolher uma opcao antes de ligar o fluxo.

## 5. Implementar regras e ligar o processamento

- [ ] Identificar cada ticket pelo seu ID: criar linha se for novo; atualizar
      apenas os campos permitidos se ja existir, preservando dados manuais.
- [ ] Aplicar as regras de atribuicao em codigo: par dominio/competencia,
      candidatos de nivel 3/4 antes de nivel 2, menor carga, desempate por
      nivel e nome. Contar apenas tickets com Acao Equipa vazia ou
      "Em analise", conforme as regras acordadas.
- [ ] Preencher responsavel apenas para tickets novos; ausencia de candidatos
      ou baixa confianca deve ficar explicitamente assinalada para revisao.
- [ ] Guardar IDs processados/checkpoint apenas depois de persistir a
      atualizacao. A escrita deve ser idempotente mesmo se ocorrer falha
      entre guardar o Excel e guardar o estado.
- [ ] Registar decisao/estado de forma minima, sem corpo integral do email
      nos logs. Falhas tecnicas devem falhar a execucao e gerar aviso.

**Teste:** email repetido nao duplica linhas/comentarios; resposta ao mesmo
ticket preserva responsavel e campos manuais; falhas podem ser retomadas.

## 6. Ativar o agendamento

- [ ] Primeiro ligar tudo via `workflow_dispatch` e modo de simulacao,
      sem escrita no ficheiro real.
- [ ] Testar criacao, atualizacao, duplicados, JSON invalido, falta de
      candidatos, paginacao, conflito no Excel e falha de autenticacao.
- [ ] Configurar `schedule` com cron `*/5 * * * *` e manter execucao manual.
      O workflow tem de estar na branch predefinida.
- [ ] Impedir execucoes concorrentes de escrita com `concurrency`, sem
      cancelar uma execucao que esteja a persistir dados.
- [ ] Confirmar custos de Actions/Copilot e acompanhamento de falhas.
      Cinco minutos sao o intervalo minimo, nao uma garantia de pontualidade:
      Actions pode atrasar ou omitir execucoes; o checkpoint permite recuperar.

**Conclusao:** executar com emails de teste e confirmar o Excel e o estado
persistidos; so depois ativar a mailbox e o ficheiro reais.

## Referencias tecnicas

- [Copilot CLI em Actions: token, politica e ferramentas](https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli-in-actions)
- [Microsoft Graph: permissoes](https://learn.microsoft.com/en-us/graph/permissions-overview)
- [SharePoint: permissoes Selected](https://learn.microsoft.com/en-us/graph/permissions-selected-overview)
- [Graph: upload de ficheiros](https://learn.microsoft.com/en-us/graph/api/driveitem-put-content?view=graph-rest-1.0)
- [Excel: limitacoes de createSession](https://learn.microsoft.com/en-us/graph/api/workbook-createsession?view=graph-rest-1.0)
- [GitHub Actions: agendamento](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)
