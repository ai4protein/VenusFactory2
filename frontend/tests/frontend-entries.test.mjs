import assert from 'node:assert/strict';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import ts from 'typescript-compiler-api';

test('app entry imports every source module, including lazy routes', () => {
  const root = fileURLToPath(new URL('../', import.meta.url));
  const config = ts.readConfigFile(path.join(root, 'tsconfig.json'), ts.sys.readFile);
  const { options, fileNames } = ts.parseJsonConfigFileContent(config.config, ts.sys, root);
  const app = ts.createProgram([path.join(root, 'src/main.tsx')], options);
  const unused = fileNames.filter(file => !file.endsWith('.d.ts') && !app.getSourceFile(file));
  assert.deepEqual(unused.map(file => path.relative(root, file)), []);
});
