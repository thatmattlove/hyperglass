/// <reference types="vitest" />

import path from 'node:path';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./vitest.setup.ts'],
    // Some tests import the app's modules themselves, and the first import of Chakra UI
    // v3 in a test file can take more than the default 5 s when every worker starts at
    // once.
    testTimeout: 15_000,
    coverage: {
      provider: 'v8',
      reporter: ['text', 'cobertura', 'json-summary'],
      reportsDirectory: './coverage',
      // Count every source file, not only those a test happens to load, so the
      // number does not move when a test starts importing another module.
      include: [
        'components/**/*.{ts,tsx}',
        'context/**/*.{ts,tsx}',
        'elements/**/*.{ts,tsx}',
        'hooks/**/*.{ts,tsx}',
        'pages/**/*.{ts,tsx}',
        'types/**/*.ts',
        'util/**/*.{ts,tsx}',
      ],
      exclude: ['**/*.test.{ts,tsx}', '**/*.d.ts', '__tests__/**'],
    },
  },
  resolve: {
    alias: {
      '~': path.resolve(__dirname, './'),
    },
  },
});
