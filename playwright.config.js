const { defineConfig, devices } = require('@playwright/test');

module.exports = defineConfig({
    testDir: './tests',
    fullyParallel: false,
    workers: 1,
    reporter: [
        ['list'],
        ['html', { outputFolder: 'playwright-report', open: 'never' }]
    ],
    use: {
        baseURL: 'http://127.0.0.1:5500',
        trace: 'retain-on-failure',
        screenshot: 'only-on-failure'
    },
    projects: [
        {
            name: 'chromium',
            use: { ...devices['Desktop Chrome'] }
        },
        {
            name: 'mobile-chrome',
            use: { ...devices['Pixel 7'] }
        }
    ],
    webServer: {
        command: 'python -m http.server 5500',
        url: 'http://127.0.0.1:5500',
        reuseExistingServer: !process.env.CI,
        timeout: 30000
    }
});
