// Runtime configuration. Defaults match the production deployment; override with EXPO_PUBLIC_* env vars at build time.
export const API_BASE = (process.env.EXPO_PUBLIC_API_BASE_URL || "https://huntx-ai-api.onrender.com").replace(/\/+$/, "");
export const AUTH_URL = process.env.EXPO_PUBLIC_AUTH_URL || "https://huntx-ai-visual-preview.onrender.com/auth.html";
