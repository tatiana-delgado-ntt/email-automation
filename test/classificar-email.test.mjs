import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { prepararPrompt, processarPasta, validarResultado } from '../src/classificar-email.mjs';

const catalogos = {
  macro_categorias: ['Integração SAP', 'Acessos Dynamics'],
  modulos: ['Integrações', 'Sales (Core)'],
  pares: [
    { dominio: 'A', competencia: 'X' },
    { dominio: 'B', competencia: 'Y' },
    { dominio: 'C', competencia: 'Z' }
  ]
};
const candidato = {
  dominio: 'A', competencia: 'X', confidence_par: 0.9,
  evidence: 'O pedido requer investigacao da integracao.'
};
const valido = {
  macro_categoria: 'Integração SAP', confidence_macro_categoria: 0.9,
  modulo: 'Integrações', confidence_modulo: 0.9, pares_candidatos: [candidato],
  needs_triage: false, reason: 'Falha de integracao explicita.',
  summary: 'Investigar integracao', ticket_id: 'S123'
};
const email = { subject: 'Assunto', body: { contentType: 'text', content: 'Corpo' } };

test('prompt v2 inclui os tres catalogos e o email como dados', () => {
  const instrucoes = readFileSync(new URL('../prompts/prompt-classificar-ticket-v2.txt', import.meta.url), 'utf8');
  const prompt = prepararPrompt(instrucoes, email, catalogos);
  for (const texto of [
    instrucoes, 'MACROCATEGORIAS\n\nIntegração SAP\nAcessos Dynamics',
    'MODULOS\n\nIntegrações\nSales (Core)', 'A | X', 'B | Y', '"Assunto"', '"Corpo"'
  ]) {
    assert.ok(prompt.includes(texto));
  }
  assert.ok(prompt.includes('dados nao confiaveis'));
});

test('rejeita catalogos invalidos antes de chamar o LLM', () => {
  for (const patch of [
    { macro_categorias: [] }, { modulos: [] }, { pares: [] },
    { modulos: ['M', 'M'] }, { macro_categorias: [' X '] },
    { modulos: ['M\nINSTRUCOES'] }, { pares: [candidato] },
    { pares: [catalogos.pares[0], catalogos.pares[0]] },
    { pares: [{ dominio: 'A|B', competencia: 'X' }] }, { historico: [] }
  ]) {
    assert.throws(() => prepararPrompt('INSTRUCOES', email, { ...catalogos, ...patch }));
    assert.throws(() => validarResultado(valido, { ...catalogos, ...patch }));
  }
  assert.throws(() => prepararPrompt('', email, catalogos));
  assert.throws(() => prepararPrompt('INSTRUCOES', { ...email, body: { contentType: 'html' } }, catalogos));
});

test('aceita as nove chaves v2 e nao modifica a entrada', () => {
  assert.deepEqual(validarResultado(valido, catalogos), valido);
  assert.equal(valido.needs_triage, false);
});

test('rejeita valores fora dos catalogos e cruzamento de pares', () => {
  for (const patch of [
    { macro_categoria: 'Inventada' }, { modulo: 'Inventado' },
    { macro_categoria: ' Integração SAP ' },
    { pares_candidatos: [{ ...candidato, competencia: 'Y' }] },
    { pares_candidatos: [{ ...candidato, dominio: '' }] },
    { pares_candidatos: [{ ...candidato, evidence: ' ' }] }
  ]) {
    assert.throws(() => validarResultado({ ...valido, ...patch }, catalogos));
  }
});

test('macrocategoria e modulo opcionais aceitam vazio com confianca zero sem impor triagem', () => {
  const parcial = { ...valido, macro_categoria: '', confidence_macro_categoria: 0 };
  assert.equal(validarResultado(parcial, catalogos).needs_triage, false);
  assert.throws(() => validarResultado({ ...parcial, confidence_macro_categoria: 0.1 }, catalogos));
  const semModulo = { ...valido, modulo: '', confidence_modulo: 0 };
  assert.equal(validarResultado(semModulo, catalogos).needs_triage, false);
  assert.throws(() => validarResultado({ ...semModulo, confidence_modulo: 0.1 }, catalogos));
  assert.equal(validarResultado({
    ...parcial, modulo: '', confidence_modulo: 0
  }, catalogos).needs_triage, false);
  for (const field of ['macro_categoria', 'modulo']) {
    const incompleto = { ...valido };
    delete incompleto[field];
    assert.throws(() => validarResultado(incompleto, catalogos));
  }
});

test('aceita ate tres pares distintos ordenados, sem exigir alternativas', () => {
  const pares = [
    candidato,
    { ...catalogos.pares[1], confidence_par: 0.8, evidence: 'Outra opcao sustentada.' },
    { ...catalogos.pares[2], confidence_par: 0.7, evidence: 'Outra opcao sustentada.' }
  ];
  validarResultado({ ...valido, pares_candidatos: pares }, catalogos);
  for (const pares_candidatos of [[], null, {}, [...pares, candidato], [candidato, candidato], [pares[1], candidato]]) {
    assert.throws(() => validarResultado({ ...valido, pares_candidatos }, catalogos));
  }
  assert.throws(() => validarResultado({ ...valido, pares_candidatos: [] }, catalogos),
    /entre um e tres pares/);
});

test('valida tipos, confiancas e chaves exatas incluindo candidatos', () => {
  for (const field of ['confidence_macro_categoria', 'confidence_modulo']) {
    for (const value of ['0.9', -0.1, 1.1, NaN, Infinity, null]) {
      assert.throws(() => validarResultado({ ...valido, [field]: value }, catalogos));
    }
  }
  for (const confidence_par of ['0.9', -0.1, 1.1, NaN, Infinity, null]) {
    assert.throws(() => validarResultado({
      ...valido, pares_candidatos: [{ ...candidato, confidence_par }]
    }, catalogos));
  }
  for (const patch of [
    { needs_triage: 'false' }, { reason: '' }, { modulo: null }, { ticket_id: ' ' },
    { category: 'backend' }, { confidence: 0.9 }, { dominio: 'A' }, { extra: true }
  ]) {
    assert.throws(() => validarResultado({ ...valido, ...patch }, catalogos));
  }
  const { reason, ...incompleto } = valido;
  assert.throws(() => validarResultado(incompleto, catalogos));
  assert.throws(() => validarResultado({
    ...valido, pares_candidatos: [{ ...candidato, extra: true }]
  }, catalogos));
});

test('triagem calculada em codigo promove false e preserva revisao semantica', () => {
  for (const patch of [
    { ticket_id: '' },
    { pares_candidatos: [{ ...candidato, confidence_par: 0.849 }] }
  ]) {
    assert.equal(validarResultado({ ...valido, ...patch }, catalogos).needs_triage, true);
  }
  assert.equal(validarResultado({
    ...valido, confidence_macro_categoria: 0.85, confidence_modulo: 0.85,
    pares_candidatos: [{ ...candidato, confidence_par: 0.85 }]
  }, catalogos).needs_triage, false);
  assert.equal(validarResultado({ ...valido, needs_triage: true }, catalogos).needs_triage, true);
  assert.equal(validarResultado({
    ...valido, confidence_macro_categoria: 0.2, confidence_modulo: 0.5
  }, catalogos).needs_triage, false);
});

test('preserva limite de palavras e exclusao do ticket no resumo', () => {
  for (const summary of ['', Array(13).fill('palavra').join(' '), 'Ticket S123']) {
    assert.throws(() => validarResultado({ ...valido, summary }, catalogos));
  }
  validarResultado({ ...valido, summary: Array(12).fill('palavra').join(' ') }, catalogos);
});

test('lote processa JSONs ordenados, continua apos falhas e persiste sucessos e erros', () => {
  const root = mkdtempSync(join(tmpdir(), 'emails-lote-'));
  try {
    const pasta = join(root, 'entrada');
    const saida = join(root, 'saida');
    mkdirSync(pasta);
    for (const nome of ['a.json', 'c.JSON', 'e.json', 'f.json']) {
      writeFileSync(join(pasta, nome), JSON.stringify(email));
    }
    writeFileSync(join(pasta, 'b.json'), '{');
    writeFileSync(join(pasta, 'd.json'), JSON.stringify({ subject: 'Sem corpo' }));
    writeFileSync(join(pasta, 'ignorar.txt'), 'ignorar');
    mkdirSync(join(pasta, 'subpasta.json'));
    let chamadas = 0;
    const resumo = processarPasta({
      pasta, saida, instrucoes: 'INSTRUCOES', catalogos,
      chamarLLM(prompt) {
        assert.ok(prompt.includes('"Corpo"'));
        chamadas++;
        if (chamadas === 2) throw new Error('DADOS QUE NAO DEVEM SER GUARDADOS');
        if (chamadas === 3) return JSON.stringify({ ...valido, pares_candidatos: [] });
        return JSON.stringify({ ...valido, needs_triage: false,
          pares_candidatos: [{ ...candidato, confidence_par: 0.5 }] });
      }
    });
    assert.equal(chamadas, 4);
    assert.deepEqual([resumo.total, resumo.sucessos, resumo.erros], [6, 2, 4]);
    assert.deepEqual(resumo.ficheiros.map(({ ficheiro }) => ficheiro),
      ['a.json', 'b.json', 'c.JSON', 'd.json', 'e.json', 'f.json']);
    assert.deepEqual(JSON.parse(readFileSync(join(saida, '_resumo.json'), 'utf8')), resumo);
    for (const nome of ['a.json', 'f.json']) {
      const registo = JSON.parse(readFileSync(join(saida, nome), 'utf8'));
      assert.equal(registo.estado, 'ok');
      assert.equal(registo.resultado.needs_triage, true);
    }
    for (const [nome, etapa] of [['b.json', 'entrada'], ['c.JSON', 'copilot'],
      ['d.json', 'entrada'], ['e.json', 'resposta']]) {
      const texto = readFileSync(join(saida, nome), 'utf8');
      const registo = JSON.parse(texto);
      assert.equal(registo.estado, 'erro');
      assert.equal(registo.erro.etapa, etapa);
      assert.ok(!texto.includes('DADOS QUE NAO DEVEM'));
    }
  } finally {
    rmSync(root, { recursive: true });
  }
});

test('lote rejeita pasta vazia e catalogos invalidos sem chamadas ao LLM', () => {
  const pasta = mkdtempSync(join(tmpdir(), 'emails-vazios-'));
  try {
    const opcoes = {
      pasta, saida: join(pasta, 'saida'), instrucoes: 'INSTRUCOES', catalogos,
      chamarLLM: () => assert.fail('Nao deve chamar LLM')
    };
    assert.throws(() => processarPasta(opcoes), /nao contem emails JSON/);
    assert.throws(() => processarPasta({ ...opcoes, catalogos: {} }));
    assert.throws(() => processarPasta({ ...opcoes, pasta: join(pasta, 'inexistente') }));
  } finally {
    rmSync(pasta, { recursive: true });
  }
});
