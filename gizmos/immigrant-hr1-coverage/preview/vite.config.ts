// Standalone build of the draft page for the authors' artifact preview. Output goes to the session scratchpad
// (or PREVIEW_OUT); nothing here ships with the site.
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react-swc";
import path from "node:path";
import tailwind from "tailwindcss";
import autoprefixer from "autoprefixer";

const repo = path.resolve(__dirname, "../../..");
export default defineConfig({
  root: __dirname,
  base: "./",
  plugins: [react()],
  resolve: { alias: { "@": path.join(repo, "src") } },
  css: { postcss: { plugins: [tailwind({ config: path.join(repo, "tailwind.config.ts") }), autoprefixer()] } },
  build: { outDir: process.env.PREVIEW_OUT ?? path.join(__dirname, "dist"), emptyOutDir: true, assetsInlineLimit: 0 },
});
