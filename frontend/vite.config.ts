import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwind from "@tailwindcss/vite";
export default defineConfig({
  plugins: [react(), tailwind()],
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          charts: ["recharts"],
          forms: ["react-hook-form", "zod", "@hookform/resolvers/zod"],
          routing: [
            "react-router-dom",
            "@tanstack/react-query",
            "@tanstack/react-table",
          ],
          animation: ["motion/react"],
        },
      },
    },
  },
  server: { proxy: { "/api": process.env.API_URL || "http://127.0.0.1:8712" } },
});
