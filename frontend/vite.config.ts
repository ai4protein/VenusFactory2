import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  base: "/",
  server: {
    host: "0.0.0.0",
    port: 5173
  },
  build: {
    manifest: true,
    chunkSizeWarningLimit: 3000,
    rolldownOptions: {
      output: {
        codeSplitting: {
          includeDependenciesRecursively: false,
          // Keep Mol* on its natural dynamic import boundaries. Its modules depend on initialization order.
          groups: [
            { name: "react-vendor", test: /node_modules\/(react|react-dom|react-router|react-router-dom|scheduler)\// },
            {
              name: "shared-browser",
              test: /src\/lib\/(onlineQuota|modelPlatform)\.ts$/,
              includeDependenciesRecursively: true,
            },
          ],
        },
      },
    },
  },
});
