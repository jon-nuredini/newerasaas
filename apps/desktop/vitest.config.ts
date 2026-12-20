import { defineConfig } from 'vitest/config';

export default defineConfig({
  envPrefix: 'VITE_',
  test: {
    environment: 'jsdom',
    include: ['src/**/*.test.{ts,tsx}'],
    clearMocks: true,
    restoreMocks: true,
    unstubGlobals: true,
  },
});
