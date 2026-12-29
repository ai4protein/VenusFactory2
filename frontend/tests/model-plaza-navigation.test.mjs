import { test } from 'node:test';
import assert from 'node:assert/strict';
import { initialProteinModel, modelPlazaRoute, modelPlazaSection, modelWorkspaceRoute } from '../src/lib/modelPlazaNavigation.ts';

test('training and experimental models share one plaza section in both languages', () => {
  assert.equal(modelPlazaSection('/en/models'), '');
  assert.equal(modelPlazaSection('/zh/models/'), '');
  assert.equal(modelPlazaSection('/en/models/new'), 'training');
  assert.equal(modelPlazaSection('/zh/models/training'), 'training');
  assert.equal(modelPlazaSection('/en/models/leaderboards'), 'leaderboards');
});
test('the training tab and job source agree on shared URLs with trailing slashes', () => {
  for (const lang of ['en', 'zh']) {
    for (const suffix of ['', '/', '//']) {
      assert.deepEqual(modelPlazaRoute('/' + lang + '/models/new' + suffix), { section: 'training', tabular: true });
      assert.deepEqual(modelPlazaRoute('/' + lang + '/models/training' + suffix), { section: 'training', tabular: false });
      assert.deepEqual(modelPlazaRoute('/' + lang + '/models' + suffix), { section: '', tabular: false });
    }
  }
  assert.deepEqual(modelPlazaRoute('/en/Models/New/'), { section: 'training', tabular: true });
  assert.equal(modelPlazaRoute('/en/models/archive/new').tabular, false);
});
test('foundation cards carry the chosen model into training; old routes remain inside the plaza', () => {
  const path = modelWorkspaceRoute({ name: 'ESM2-8M · Backbone', category: 'foundation' });
  const url = new URL(path, 'http://localhost');
  assert.equal(url.pathname, '/models/training');
  assert.equal(url.searchParams.get('plm'), 'ESM2-8M');
  assert.equal(modelWorkspaceRoute({ name: 'Saved model', route: '/custom-model/predict?model=a%2Fb' }), '/models/predict?model=a%2Fb');
});
test('deep links cannot select a model excluded by online training policy', () => {
  const allowed = { 'ESM2-8M': 'facebook/esm2_t6_8M_UR50D' };
  assert.equal(initialProteinModel('ESM2-650M', allowed), 'ESM2-8M');
  assert.equal(initialProteinModel('ESM2-8M', allowed), 'ESM2-8M');
  assert.equal(initialProteinModel('constructor', allowed), 'ESM2-8M');
  assert.equal(initialProteinModel(null, {}), '');
});
