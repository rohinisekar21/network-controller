import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development, forward /api calls to the controller so the browser only talks to one origin.
// In Docker, nginx does the same job (see nginx.conf.template).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": process.env.CONTROLLER_URL || "http://localhost:8000",
    },
  },
});
