/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";

// Politique de sécurité du site publié : seules les ressources du site lui-même
// sont autorisées (protection contre l'injection de scripts). Ajoutée uniquement
// à la compilation, car le mode développement de Vite injecte du code dans la page.
const POLITIQUE_SECURITE = [
  "default-src 'self'",
  "img-src 'self' data:",
  "style-src 'self'",
  "script-src 'self'",
  "connect-src 'self'",
  "manifest-src 'self'",
  "worker-src 'self'",
  "base-uri 'self'",
  "form-action 'none'",
].join("; ");

const securite = (): Plugin => ({
  name: "politique-securite",
  apply: "build",
  transformIndexHtml: () => [
    {
      tag: "meta",
      attrs: { "http-equiv": "Content-Security-Policy", content: POLITIQUE_SECURITE },
      injectTo: "head-prepend",
    },
  ],
});

export default defineConfig({
  // Chemins relatifs : le site marche aussi bien en local que sur
  // https://<utilisateur>.github.io/<depot>/
  base: "./",
  plugins: [react(), tailwindcss(), securite()],
  test: {
    environment: "node",
  },
});
