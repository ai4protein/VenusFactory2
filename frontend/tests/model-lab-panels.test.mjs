import test from 'node:test';
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
import { readFileSync } from 'node:fs';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import ts from 'typescript-compiler-api';

// The regular Node test loader strips .ts types but does not handle JSX.
const source = new URL('../src/components/ModelLabPanels.tsx', import.meta.url);
const loader = registerHooks({
  load(url, context, next) {
    if (url !== source.href) return next(url, context);
    const compilerOptions = { jsx: ts.JsxEmit.ReactJSX, module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2020 };
    const { outputText } = ts.transpileModule(readFileSync(source, 'utf8'), { fileName: source.pathname, compilerOptions });
    return { format: 'module', shortCircuit: true, source: outputText };
  },
});
const { ModelLabHeader, ModelLabProgress, ModelLabLogs, ModelLabActions, SavedModelPicker } = await import(source.href);
loader.deregister();
const render = (component, props, child) => renderToStaticMarkup(createElement(component, props, child));

test('status and readonly notice are independent, including while cancellation is pending', () => {
  const header = { lang: 'zh', title: '评估', subtitle: '', running: false, cancelling: false, statusText: '' };
  assert.doesNotMatch(render(ModelLabHeader, header), /role="status"/);
  const html = render(ModelLabHeader, { ...header, cancelling: true, readonlyMessage: '只读', statusText: '排队中' });
  assert.match(html, /正在取消…/);
  assert.match(html, /只读/);
  assert.doesNotMatch(html, /排队中/);
});

test('only readonly missing endpoints are suppressed and extra progress details survive', () => {
  const props = { lang: 'en', progress: 0.427, statusText: '', commandPreview: '', readonly: true, error: 'Not Found' };
  const html = render(ModelLabProgress, props, 'Epoch 1');
  assert.doesNotMatch(html, /error-box/);
  assert.match(html, /aria-valuenow="43"/);
  assert.match(html, /Epoch 1/);
  assert.match(render(ModelLabProgress, { ...props, readonly: false }), /Not Found/);
  assert.match(render(ModelLabProgress, { ...props, error: 'Disconnected' }), /Disconnected/);
  assert.match(render(ModelLabLogs, { lang: 'en', logs: ['<tag>'] }), /&lt;tag&gt;/);
});

test('saved checkpoint value uses its path and disabled actions leave cancel available', () => {
  const picker = render(SavedModelPicker, {
    lang: 'en', folder: 'ckpt', folders: ['ckpt'], models: [{ path: 'one/model', label: 'First' }], model: 'one/model',
  });
  assert.match(picker, /value="one\/model" selected="">First/);
  const actions = render(ModelLabActions, { lang: 'en', disabled: true, startLabel: 'Start' }, createElement('button', null, 'Abort'));
  assert.equal(actions.match(/disabled=""/g)?.length, 2);
  assert.match(actions, /<button>Abort<\/button>/);
});
