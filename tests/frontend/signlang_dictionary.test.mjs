import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

import { filterEntries, parseReference } from "../../frontend/js/signlang_dictionary.js";

test("reference parser groups terms, notes and headings into searchable topics", () => {
  const entries = parseReference(
    "# Alphabet\n\nA — A / अ\nClosed fist.\nHandshape: thumb on side.\n\n" +
      "# Numbers\n\n1 — One\nIndex finger up.",
  );

  assert.equal(entries.length, 2);
  assert.equal(entries[0].term, "A");
  assert.equal(entries[0].section, "Alphabet & letters");
  assert.match(entries[0].description, /Closed fist/);
  assert.equal(entries[1].term, "1");
  assert.equal(entries[1].section, "Numbers");
});

test("supplied ISL notes include useful alphabet, numbers and vocabulary searches", async () => {
  const source = await readFile(
    new URL("../../frontend/data/signlang-reference.txt", import.meta.url),
    "utf8",
  );
  const entries = parseReference(source);

  assert.ok(entries.length > 300);
  assert.ok(filterEntries(entries, "Thank you").length > 0);
  assert.ok(filterEntries(entries, "Water").length > 0);
  assert.ok(filterEntries(entries, "एक").length > 0);
  assert.ok(filterEntries(entries, "Water", "Numbers").length === 0);
  assert.ok(entries.every((entry) => entry.term && entry.section && entry.id));
});
