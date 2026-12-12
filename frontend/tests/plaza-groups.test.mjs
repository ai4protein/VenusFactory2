import assert from 'node:assert/strict';
import test from 'node:test';
import { groupModels, inputLabel, outputLabel } from '../src/lib/plazaGroups.ts';

const model = (id, changes = {}) => ({
  id, source: 'platform', model_type: 'finetuned', adapter: 'function', visibility: 'public',
  category: 'function', training_dataset: 'Dataset A', input_kind: 'table',
  description: 'Property X', name: 'Dataset A · ' + id, backbone: { name: id }, ...changes,
});

test('variants keep catalog order and choose the first available option', () => {
  const a = model('a', { available: false }), b = model('b'), c = model('c');
  const groups = groupModels([a, model('other', { training_dataset: 'Dataset B' }), b, c, a]);
  assert.equal(groups.length, 2);
  assert.equal(groups[0].title, 'Dataset A');
  assert.equal(groups[0].model, b);
  assert.deepEqual(groups[0].variants, [a, b, c]);
  assert.equal(groupModels([a])[0].model.available, false);
});

test('separate endpoints, input formats, private models and pretrained tools cannot merge', () => {
  const rows = [model('a'), model('b', { description: 'Property Y' }),
    model('c', { input_kind: 'structure' }), model('d', { visibility: 'private' }),
    model('e', { source: 'community' }), model('f', { model_type: 'pretrained' }),
    model('g', { adapter: 'residue' }), model('h', { training_dataset: '' })];
  assert.deepEqual(groupModels([...rows, model('i', { source: 'scientist' }), model('j', { adapter: 'capability' })])
    .map(group => group.model), rows);
});

test('shape labels follow the accepted inputs and the actual card purpose', () => {
  assert.equal(inputLabel(model('a', { input_kind: 'structure' }), false), 'PDB');
  assert.equal(inputLabel(model('b', { standalone: true }), true), '文本检索');
  assert.equal(inputLabel(model('c', { input_format: 'SMILES' }), false), 'SMILES');
  assert.equal(inputLabel(model('d', { adapter: 'personal', features: ['column_1'] }), false), 'Table');
  assert.equal(outputLabel(model('e', { category: 'foundation' }), true), '微调模型');
  assert.equal(outputLabel(model('f', { category: 'evolution' }), false), 'Mutation scores');
});
