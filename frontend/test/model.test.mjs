// Unit tests for the pure helpers in src/model.ts. Run with `npm test` (Node strips the types).
import assert from "node:assert/strict";
import { test } from "node:test";

// Rollup replaces this constant when it builds the bundle.
globalThis.__CARD_VERSION__ = "test";
const { buttonDisabled, hassChanged, remoteEntities } = await import("../src/model.ts");

const ents = {
  light: "light.clock",
  ldr: "switch.ldr",
  buttons: { brighter: "button.brighter", darker: "button.darker", time: "button.time" },
};

function hass(states) {
  return { states, entities: {}, devices: {}, language: "en" };
}

test("a button key is disabled without an entity or while the entity is unavailable", () => {
  const h = hass({
    "button.brighter": { entity_id: "button.brighter", state: "unavailable", attributes: {} },
    "button.darker": { entity_id: "button.darker", state: "unknown", attributes: {} },
  });
  assert.equal(buttonDisabled(h, undefined), true);
  assert.equal(buttonDisabled(h, "button.brighter"), true);
  assert.equal(buttonDisabled(h, "button.darker"), false);
});

test("the remote card watches the brighter and darker buttons", () => {
  const ids = remoteEntities(ents);
  assert.ok(ids.includes("button.brighter"));
  assert.ok(ids.includes("button.darker"));
  assert.ok(ids.includes("light.clock"));
  assert.ok(ids.includes("switch.ldr"));
  const before = hass({ "button.darker": { entity_id: "button.darker", state: "unknown", attributes: {} } });
  const after = hass({ "button.darker": { entity_id: "button.darker", state: "unavailable", attributes: {} } });
  assert.equal(hassChanged(before, after, ids), true);
  assert.equal(hassChanged(before, { ...before }, ids), false);
});
