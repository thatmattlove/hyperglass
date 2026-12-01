// @vitest-environment node
import { readFile } from 'node:fs/promises';
import { describe, expect, it } from 'vitest';
import { generateTypes, TYPES_FILE } from '../scripts/generate-types.mjs';

describe('generated types', () => {
  it('match the committed schema', async () => {
    const committed = await readFile(TYPES_FILE, 'utf8');
    // On failure, run `python .tests/ui-types/generate.py` from the repository root.
    expect(committed).toBe(await generateTypes());
  });
});
