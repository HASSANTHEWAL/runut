import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

// Dev: the browser talks only to Vite (127.0.0.1:5173); /api is passed on to
// the FastAPI server on 127.0.0.1:8000. Production: FastAPI serves dist/.
export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
  build: {
    outDir: "dist",
    sourcemap: false,
    // Never inline fonts as data: URIs: the server's CSP allows fonts from 'self' only.
    assetsInlineLimit: (file) => (/\.woff2?$/.test(file) ? false : undefined),
  },
  test: { environment: "jsdom" },
});
