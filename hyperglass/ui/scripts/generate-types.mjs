// Generate `types/generated.ts` from `types/schema.json`, the JSON schema of the
// backend models the UI receives. `python .tests/ui-types/generate.py`, run from
// the repository root, writes the schema and then runs this script.

import { readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { compile } from 'json-schema-to-typescript';

const ui = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

export const SCHEMA_FILE = path.join(ui, 'types', 'schema.json');
export const TYPES_FILE = path.join(ui, 'types', 'generated.ts');

const BANNER = `/**
 * Generated from types/schema.json by scripts/generate-types.mjs. Do not edit.
 * Run \`python .tests/ui-types/generate.py\` from the repository root to update it.
 */`;

/** Return the contents of `types/generated.ts` for the committed schema. */
export async function generateTypes() {
  const schema = JSON.parse(await readFile(SCHEMA_FILE, 'utf8'));
  return compile(schema, 'UISchema', {
    additionalProperties: false,
    bannerComment: BANNER,
    unknownAny: true,
    style: {
      printWidth: 100,
      singleQuote: true,
      trailingComma: 'all',
      semi: true,
      bracketSpacing: true,
      arrowParens: 'avoid',
    },
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  await writeFile(TYPES_FILE, await generateTypes());
  process.stdout.write(`Wrote ${path.relative(ui, TYPES_FILE)}\n`);
}
