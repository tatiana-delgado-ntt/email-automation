# Email automation: estado e funcionamento

## 1. Objetivo e estado atual

Objetivo final, sem Power Automate:

```text
Ler emails no Outlook -> classificar com LLM -> validar em codigo
-> escolher responsavel por regras -> atualizar Excel -> guardar progresso
```

**Hoje existe um fluxo de teste manual com um email ficticio.**

| Componente | Estado |
|---|---|
| Extrair catalogos dos Excel em cada execucao | Implementado e verificado localmente |
| Prompt v2: macrocategoria, modulo e ate tres pares dominio/competencia | Integrado no codigo e workflow locais |
| Validar a resposta e impor triagem em codigo | Implementado; 18 testes locais passaram |
| Experiencias com o LLM usando a v2 | Ainda nao realizadas |
| Ler automaticamente emails do Outlook | Por implementar; acesso automatico Graph aguarda IT |
| Escolher responsaveis e escrever no Excel | Por implementar |
| Agendamento e controlo de emails ja processados | Por implementar |

O teste anterior com Copilot em Actions funcionou com o contrato antigo.
Isso nao significa que a v2 ja tenha sido executada no GitHub.
Alteracoes locais so chegam a Action depois de disponibilizadas na branch usada.

## 2. O que acontece num run

Workflow: [Teste Copilot - email ficticio](../.github/workflows/teste-copilot.yml).
Arranque manual no GitHub: **Actions -> Teste Copilot - email ficticio -> Run workflow**.
Ainda nao ha agendamento.

1. **Obter ficheiros da branch selecionada.**
   A Action descarrega o email ficticio, os dois Excel, o prompt v2,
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
   + assunto e corpo de email-ficticio-action.json
   ```

   Usa o [prompt v2](../prompts/prompt-classificar-ticket-v2.txt) e apenas
   [este email ficticio](../data/email-ficticio-action.json).
   O LLM recebe texto com os catalogos, nao os Excel, pessoas ou historico.
   A chamada usa o `GITHUB_TOKEN` da Action, nao o token Microsoft.

6. **Validar a resposta e calcular a triagem final.**
   O LLM propoe macrocategoria, modulo, ate tres pares com confianca/evidencia,
   ID, resumo, justificacao e `needs_triage`. Ja nao devolve `category`.
   O codigo verifica campos, tipos, valores permitidos, pares, duplicados,
   ordenacao, confiancas e tamanho do resumo.
   - Resposta estruturalmente invalida: o run falha.
   - Macrocategoria e modulo podem ficar vazios (`""`), com confianca zero.
     As chaves continuam obrigatorias; a ausencia destes valores nao invalida
     a resposta nem impoe triagem por si so.
   - E obrigatorio devolver **entre um e tres pares** validos da taxonomia.
     Uma lista vazia faz falhar a validacao, mesmo com `needs_triage: true`.
   - Um par com baixa confianca e estruturalmente valido, mas exige triagem.
     O codigo impoe triagem se o ID estiver vazio ou a confianca do primeiro
     par for inferior a **0.85**, e nunca remove uma revisao pedida pelo LLM.

   O limiar e provisorio; confianca declarada nao e probabilidade de acerto.
   Validar o formato nao comprova a correcao semantica da classificacao.

7. **Guardar o resultado para download.**
   O artifact **resultado-copilot** contem `resultado-copilot.json`
   e `catalogos-classificacao.json`, com retencao de **7 dias**.
   Nao ha commit, atribuicao de responsavel ou escrita nos Excel.
   A pasta [output/](../output/) nao e usada.

## 3. O que nao participa neste run

- As pastas de emails reais em [data/](../data/) nao sao processadas.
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
   Disponibilizar codigo e os dois Excel nos caminhos esperados pelo runner,
   por um meio autorizado. Na ultima verificacao, a pasta dos Excel ainda
   nao estava versionada. O workflow atual espera-os na branch selecionada;
   nao descarrega automaticamente de SharePoint.
   Nao publicar dados internos sem autorizacao.

2. **Realizar experiencias controladas, apos autorizacao.**
   Comecar pelo email ficticio, rever sugestoes e abstencoes e so depois
   ampliar os casos. Dados reais exigem autorizacao e anonimizacao.
   Nao confundir mais campos preenchidos com mais acertos.

3. **Ligar a leitura Outlook quando houver acesso Graph.**
   Configurar autenticacao automatica e permissoes limitadas a mailbox.
   Ler corpo completo, tratar paginacao/erros e guardar IDs/checkpoint.
   O login manual no Graph Explorer nao autentica a Action.

4. **Definir e implementar atribuicao e persistencia.**
   As [regras de atribuicao](./REGRAS-ATRIBUICAO.md) pressupõem um unico par
   validado: falta definir como tratar as varias sugestoes da v2.
   Implementar selecao de candidatos, carga e desempates em codigo.
   Decidir a origem/destino atualizado dos Excel, testar numa copia,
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
