import { defineConfig } from 'cf/config'

export default defineConfig({
  worker: {
    name: 'nisearth',
    compatibilityDate: '2026-12-08',
    assets: {
      notFoundHandling: 'single-page-application',
    },
    observability: {
      enabled: true,
      traces: {
        enabled: true,
      },
    },
  },
})
