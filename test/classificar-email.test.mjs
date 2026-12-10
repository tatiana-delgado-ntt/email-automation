import assert from 'node:assert/strict';
import test from 'node:test';
import { prepararPrompt, validarResultado } from '../src/classificar-email.mjs';

const taxonomia = [
  { dominio: 'A', competencia: 'X' },
  { dominio: 'B', competencia: 'Y' }
];
const valido = {
  category: 'backend', competencia: 'X', confidence: 0.9, confidence_par: 0.9,
  dominio: 'A', needs_triage: false, reason: 'Falha de integracao explicita.',
  summary: 'Investigar integracao', ticket_id: 'S123'
};

test('prompt inclui instrucoes existentes, pares e email como dados', () => {
  const prompt = prepararPrompt('INSTRUCOES DE TESTE', {
    subject: 'Assunto', body: { contentType: 'text', content: 'Corpo' }
  }, taxonomia);
  for (const texto of ['INSTRUCOES DE TESTE', 'A | X', 'B | Y', '"Assunto"', '"Corpo"']) {
    assert.ok(prompt.includes(texto));
  }
});

test('aceita as nove chaves e par exato', () => {
  assert.deepEqual(validarResultado(valido, taxonomia), valido);
});

test('rejeita cruzamento de pares de linhas diferentes', () => {
  assert.throws(() => validarResultado({ ...valido, competencia: 'Y' }, taxonomia));
});

test('sem correspondencia e valido apenas com confianca zero e revisao', () => {
  const semPar = { ...valido, dominio: '', competencia: '', confidence_par: 0, needs_triage: true };
  validarResultado(semPar, taxonomia);
  assert.throws(() => validarResultado({ ...semPar, confidence_par: 0.1 }, taxonomia));
  assert.throws(() => validarResultado({ ...semPar, needs_triage: false }, taxonomia));
});

test('valida tipos, categorias, chaves e regras de triagem', () => {
  for (const patch of [
    { confidence: '0.9' }, { confidence_par: 1.1 }, { category: 'inventada' },
    { needs_triage: 'false' }, { confidence: 0.8 }, { category: 'mixed' },
    { ticket_id: '' }, { extra: true }, { competencia: '' }
  ]) {
    assert.throws(() => validarResultado({ ...valido, ...patch }, taxonomia));
  }
  validarResultado({ ...valido, confidence: 0.85, confidence_par: 0.85 }, taxonomia);
  validarResultado({ ...valido, category: 'unclear', needs_triage: true }, taxonomia);
});

test('preserva limite de palavras e exclusao do ticket no resumo', () => {
  for (const summary of ['', Array(13).fill('palavra').join(' '), 'Ticket S123']) {
    assert.throws(() => validarResultado({ ...valido, summary }, taxonomia));
  }
  validarResultado({ ...valido, summary: Array(12).fill('palavra').join(' ') }, taxonomia);
});
