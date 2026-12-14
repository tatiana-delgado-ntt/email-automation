# Retomar: avaliar classificacao com tickets historicos

## Atualizacao: preparacao da classificacao v2 (2026-12-14)

O cruzamento foi realizado em [ANALISE-CRUZAMENTO-TICKETS.md](./ANALISE-CRUZAMENTO-TICKETS.md):
2 dos 27 IDs extraidos dos nomes dos 58 emails constam na folha Tickets.
O plano seguinte passou a usar catalogos, sem historico nem frequencias.
Foram extraidos 53 macrocategorias, 24 modulos e 49 pares para
[catalogos-classificacao.json](./data/catalogos-classificacao.json).
O [prompt v2](./prompts/prompt-classificar-ticket-v2.txt) e o
[contrato preparado](./prompts/CONTRATO-CLASSIFICACAO-V2.md) removem category
e propoem macrocategoria, modulo e ate tres pares candidatos.
O passo 4 foi autorizado e implementado: codigo, testes e workflow usam a v2
e extraem os catalogos em cada execucao. O JSON em data e so uma fotografia,
nao uma entrada da Action. Os Excel em data/Ficheiros Excel ainda precisam
de ser disponibilizados no runner por um meio autorizado.
Nao se chamou o LLM nem se executaram experiencias.
As seccoes abaixo descrevem o teste anterior e o plano historico.

## Objetivo e estado

Automatizar email -> classificacao LLM -> atribuicao do ticket a uma pessoa por regras -> Excel, sem Power Automate. 
Projeto ativo: este repositorio `email-automation`.
Destino futuro: Actions a cada 5 minutos, Graph para leitura e Copilot CLI
para interpretar; o codigo escolhe o responsavel e atualiza o Excel.

Acesso automatico Graph aguarda IT (app registration/autorizacao limitada a
mailbox). Login manual no Graph Explorer funcionou, mas nao autentica a Action.
Por agora usamos emails em JSON. Ainda nao ha atribuicao de responsaveis,
leitura automatica da mailbox ou escrita no Excel de tickets.

## Teste ja realizado

- Workflow manual: [.github/workflows/teste-copilot.yml](./.github/workflows/teste-copilot.yml).
- [src/extrair_taxonomia.py](./src/extrair_taxonomia.py) le `data/Matriz Skills.xlsx`,
  folha e tabela `Skills`, colunas `Dominio` e `Competencia`.
  Extrai os pares unicos em cada execucao: a matriz analisada tinha **49**.
  Nao envia nomes/niveis ao LLM nem altera o Excel.
- [src/classificar-email.mjs](./src/classificar-email.mjs) junta a taxonomia,
  [o prompt existente](./prompts/prompt-classificar-ticket.txt) e
  [o email ficticio](./data/email-ficticio-action.json), chama Copilot CLI e
  valida as nove chaves da resposta, incluindo o par e `needs_triage`.
- Copilot em Actions funcionou com `GITHUB_TOKEN` e `copilot-requests: write`.
  Resultados disponibilizados como artifacts, nao gravados automaticamente no repo.
- Existem testes locais em `test/`; nao sao executados pelo workflow atual.

Email testado: uma conta criada em Dynamics nao chegou ao SAP; pede-se
investigacao da integracao. Ticket `S260701_000135`.

Resultado observado:

```json
{
  "category": "backend",
  "confidence": 0.8,
  "reason": "Falha de integração Dynamics-SAP indica problema de processamento em servidor, mas nenhum par da taxonomia cobre claramente integrações com SAP.",
  "needs_triage": true,
  "ticket_id": "S260701_000135",
  "summary": "Conta de teste criada em Dynamics não chegou ao SAP; investigar integração.",
  "dominio": "",
  "competencia": "",
  "confidence_par": 0
}
```

O fluxo executou; o LLM classificou a categoria, mas absteve-se de selecionar
o par. O prompt permite isso quando nao ha evidencia suficiente. A matriz nao
tem um par generico "Integracao Dynamics-SAP". Isso nao prova que nao exista
uma competencia adequada: falta verificar o conhecimento de routing da equipa.
Nao assumir que integracao equivale a plugins nem obrigar a escolher um par.
Separar falha de integracao do processo de uma possivel limitacao semantica.

## Proxima analise pretendida (ainda nao realizada)

**Hipotese da utilizadora:** os emails reais em `data/Emails Tickets/` podem
corresponder a tickets ja existentes e classificados em `data/Tickets Table.xlsx`.
Confirmar esta hipotese antes de alterar o prompt ou implementar atribuicao.

Inspecionar em modo de leitura a tabela de tickets no Excel "Tickets Table". O objetivo é perceber se os tickets da pasta "Emails Originais" existem já na tabela (usa o ticket id, que deve ser a primeira coluna, para verificar isso). Caso existam, o objetivo passa a ser entender qual a classificacao atribuida a cada pedido (podem haver varias colunas que sejam interessantes analisar aqui - dominio/competencia, macrotema, resumo, responsavel, estado). Depois devolve-me a informacao num documento simples mas estruturado.
1. Cruzar os IDs dos emails com os IDs na tabela. Distinguir emails iniciais,
   respostas e atualizacoes; varios emails podem pertencer ao mesmo ticket.
   Reportar correspondencias, ausencias, duplicados e classificacoes em falta.
2. Comparar o pedido original com a classificacao historica e os pares da
   matriz. Nao inferir dominio/competencia so pelo nome do responsavel.
   Classificacao historica pode ter erros ou refletir informacao posterior
   indisponivel no email; nao a tratar automaticamente como verdade.
3. Selecionar exemplos confirmados para avaliar o prompt atual: par esperado,
   par devolvido, abstencoes e necessidade de revisao. Primeiro usar o email
   como entrada e o historico apenas para avaliar, sem revelar a resposta ao LLM.
4. Se o historico mostrar regras de routing sustentadas, propor descricoes ou
   exemplos para a taxonomia, a validar pela equipa. Separar exemplos usados
   para melhorar o prompt dos tickets reservados para testar, por ID de ticket.
   Nao treinar um modelo nem alterar automaticamente a matriz.

Ja foram criados **vários JSONs reais**, com assunto e corpo completos em texto,
em `data/Emails JSONs/`.

Os JSONs foram comparados com os EML originais (normalizados apenas espacos e
quebras de linha). O workflow **ainda le apenas o email ficticio** e nao processa
esta pasta. A nova sessao pode comecar pelo cruzamento destes cinco IDs.

## Cuidados e referencias

- Fazer primeiro analise local, sem alterar Excel, publicar dados ou chamar LLM.
  Os emails/JSONs reais contem dados pessoais e internos: confirmar autorizacao
  e anonimizar antes de enviar ao GitHub/Copilot. Nao copiar o token do Graph Explorer.
- A classificacao LLM e a atribuicao sao etapas distintas. Regras futuras em
  [REGRAS-ATRIBUICAO.md](./REGRAS-ATRIBUICAO.md); guia geral em
  [IMPLEMENTACAO.md](./IMPLEMENTACAO.md).
- Existe tambem `data/Skills equipa.xlsx`, mas a fonte escolhida para a
  taxonomia deste fluxo e `data/Matriz Skills.xlsx`.
