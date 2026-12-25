import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // During development, the page runs on port 5173 and the API on port 8000.
  server: { proxy: { "/api": "http://localhost:8000" } },
});
