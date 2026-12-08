export default defineNuxtConfig({
  compatibilityDate: "2026-10-01",
  devtools: { enabled: false },
  ssr: false,
  css: ["~/assets/main.css"],
  app: {
    head: {
      title: "CompanyScout · Company research",
      meta: [
        {
          name: "description",
          content: "Evidence-led company research for Germany.",
        },
      ],
    },
  },
  nitro: {
    routeRules: {
      "/api/**": {
        proxy: (process.env.BACKEND_URL || "http://api:8000") + "/api/**",
      },
    },
  },
});
