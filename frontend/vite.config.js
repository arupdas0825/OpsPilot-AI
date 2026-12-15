import { defineConfig } from "vite";
import tailwindcss from "@tailwindcss/vite";
export default defineConfig({
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("/recharts/") || id.includes("/d3-")) return "charts";
        },
      },
    },
  },
  plugins: [tailwindcss()],
  server: { proxy: { "/api": { target: "http://127.0.0.1:8000", ws: true } } },
});
