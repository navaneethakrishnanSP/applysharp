const { defineConfig } = require('@playwright/test')

// PYTHON can point at a virtual environment, e.g. .venv/Scripts/python.exe
const python = process.env.PYTHON || 'python'

module.exports = defineConfig({
  testDir: 'e2e',
  workers: 1,
  reporter: [['list']],
  use: { baseURL: 'http://127.0.0.1:4812', trace: 'retain-on-failure' },
  webServer: [
    { command: 'node e2e/mock-gemini.js', port: 4811 },
    {
      command: `"${python}" -m uvicorn app.main:build --factory --app-dir backend --port 4812 --log-level warning`,
      port: 4812,
      env: {
        GEMINI_API_KEY: 'e2e-key',
        GEMINI_BASE_URL: 'http://127.0.0.1:4811/v1beta',
        APP_PASSWORD: 'pässword',
        TAVILY_API_KEY: '',
        ANALYSES_PER_HOUR: '50',
        ANALYSES_PER_DAY: '50',
        STATIC_DIR: 'frontend/out',
      },
    },
  ],
})
