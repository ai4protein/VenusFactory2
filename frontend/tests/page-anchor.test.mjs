import assert from "node:assert/strict";
import test from "node:test";
import { focusPageAnchor } from "../src/lib/usePageAnchor.ts";

function destination() {
  const link = {}, navigation = {}, body = {}, activity = [];
  const target = {
    ownerDocument: { body, activeElement: navigation },
    contains(element) { return element === link; },
    tabIndex: -1,
    hasAttribute(key) { return key === "tabindex"; },
    scrollIntoView(options) { activity.push(["scroll", options]); },
    focus(options) { activity.push(["focus", options]); },
  };
  return { target, navigation, link, body, activity };
}

test("a fragment reveals its destination when focus stays on the navigation link", () => {
  const { target, navigation, activity } = destination();
  focusPageAnchor(target, navigation);
  assert.deepEqual(activity, [["scroll", { block: "start" }], ["focus", { preventScroll: true }]]);
});

test("focus that enters the directory before the next frame stays on the link", () => {
  const { target, link, navigation, activity } = destination();
  target.ownerDocument.activeElement = link;
  focusPageAnchor(target, navigation);
  focusPageAnchor(target, link);
  assert.deepEqual(activity, []);
});

test("subsequent keyboard navigation takes priority even outside the directory", () => {
  const { target, navigation, activity } = destination();
  target.ownerDocument.activeElement = {};
  focusPageAnchor(target, navigation);
  assert.deepEqual(activity, []);
});

test("a link removed on route change still reveals a plain anchor without focusing it", () => {
  const { target, navigation, body, activity } = destination();
  target.ownerDocument.activeElement = body;
  target.hasAttribute = () => false;
  focusPageAnchor(target, navigation);
  assert.deepEqual(activity, [["scroll", { block: "start" }]]);
});
