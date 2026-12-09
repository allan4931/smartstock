import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

const root = ".";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, root, "VITE_");

  if (mode === "production") {
    const apiUrl = env.VITE_API_URL;
    if (!apiUrl) {
      throw new Error("VITE_API_URL must be set to the production API origin.");
    }

    let parsedApiUrl: URL;
    try {
      parsedApiUrl = new URL(apiUrl);
    } catch {
      throw new Error("VITE_API_URL must be an absolute HTTPS API origin.");
    }

    if (
      parsedApiUrl.protocol !== "https:" ||
      parsedApiUrl.username ||
      parsedApiUrl.password ||
      parsedApiUrl.pathname !== "/" ||
      parsedApiUrl.search ||
      parsedApiUrl.hash
    ) {
      throw new Error("VITE_API_URL must be an absolute HTTPS API origin without a path.");
    }
  }

  return {
    root,
    plugins: [react()],
    build: {
      rollupOptions: {
        input: {
          index: "index.html",
          "legacy/app": "legacy/app.html",
          "legacy/landing-v2": "legacy/landing-v2.html",
        },
      },
    },
  };
});
