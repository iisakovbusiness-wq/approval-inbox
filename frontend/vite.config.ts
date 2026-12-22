import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { proxy: { "/api": "http://127.0.0.1:8080" } }, // started by docker compose up
  test: { environment: "jsdom", setupFiles: "src/test/setup.ts", testTimeout: 20_000 },
});
