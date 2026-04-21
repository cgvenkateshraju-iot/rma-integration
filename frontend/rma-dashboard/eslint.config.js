import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// ✅ This enables JSX syntax parsing
export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 5173,
    open: true,
    historyApiFallback: true,
  },
});
