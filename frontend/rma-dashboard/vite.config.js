// vite.config.js
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "localhost",   // ensures consistent WS host
    port: 5173,
    open: true,

    // ✅ Proper SPA fallback for React Router deep links
    fs: {
      strict: false,
    },
    historyApiFallback: true, // keep if using plugin, but Vite handles fallback automatically

    // ✅ Stable HMR connection even with proxy or Docker restarts
    hmr: {
      protocol: "ws",     // use "wss" for HTTPS
      host: "localhost",
      port: 5173,
      clientPort: 5173,
    },

    // ✅ Optional for WSL/Docker environments
    watch: {
      usePolling: true,
    },
  },

  // ✅ Fix for cross-platform file path resolution
  resolve: {
    alias: {
      "@": "/src",
    },
  },
});
