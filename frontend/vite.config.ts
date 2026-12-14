/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// `npm run build` writes dist/, which FastAPI serves at the API's address.
// `npm run dev` proxies /api to a running `uv run serve` for hot reload.
// `npm test` runs vitest; the shared test helpers live in src/test/.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: { "/api": "http://127.0.0.1:8000" },
    // The landing page and its tests import ../docs/*.md?raw. Vite only
    // serves ?raw files inside fs.allow, so on a cold cache it can refuse
    // them ("Denied ID"). Paths are relative to this folder; "." keeps the
    // default (this folder is its own workspace root).
    fs: { allow: [".", "../docs"] },
  },
  test: {
    environment: "happy-dom",
    include: ["src/**/*.test.{ts,tsx}"],
  },
});
