// Browser-development defaults. The packaged desktop launcher serves an
// in-memory replacement with the real loopback API address and preferences.
window.__ACADEMIC_CONFIG__ = {
  apiBaseUrl: "http://127.0.0.1:8080",
  mode: "browser",
  bootstrapRequired: false,
  preferences: { theme: "light", density: "normal" },
};
