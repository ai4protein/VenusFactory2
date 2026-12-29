import { test } from 'node:test';
import assert from 'node:assert/strict';
import { controlledDialogEvents } from '../src/lib/controlledDialog.ts';

test('a queued close from a previous opening leaves the new dialog open', () => {
  let dismissed = 0;
  const dialog = { open: false };
  const events = controlledDialogEvents(() => { dismissed++; });
  const deferred = { currentTarget: dialog };
  dialog.open = true;
  events.onClose(deferred);
  assert.equal(dismissed, 0);
  dialog.open = false;
  events.onClose({ currentTarget: dialog });
  assert.equal(dismissed, 1);
});

test('Escape dismisses through the owner before the native close event', () => {
  const calls = [];
  const events = controlledDialogEvents(() => calls.push('dismiss'));
  events.onCancel({ preventDefault: () => calls.push('prevent') });
  assert.deepEqual(calls, ['prevent', 'dismiss']);
});

test('only a backdrop click dismisses the dialog', () => {
  let dismissed = 0;
  const dialog = { open: true };
  const events = controlledDialogEvents(() => { dismissed++; });
  events.onClick({ target: {}, currentTarget: dialog });
  assert.equal(dismissed, 0);
  events.onClick({ target: dialog, currentTarget: dialog });
  assert.equal(dismissed, 1);
});
