import puppeteer from 'puppeteer-core';

// On Vercel, @sparticuz/chromium bundles all required shared libraries. Elsewhere use
// PUPPETEER_EXECUTABLE_PATH, or the Chrome that puppeteer downloaded.
export async function launchBrowser() {
    if (process.env.VERCEL) {
        const chromium = (await import('@sparticuz/chromium')).default;
        return puppeteer.launch({
            args: chromium.args,
            executablePath: await chromium.executablePath(),
            headless: chromium.headless,
        });
    }
    const executablePath = process.env.PUPPETEER_EXECUTABLE_PATH
        || (await import('puppeteer')).executablePath();
    return puppeteer.launch({
        // SwiftShader: WebGL without a graphics card, for the 360 degree walks
        args: ['--no-sandbox', '--disable-setuid-sandbox', '--enable-unsafe-swiftshader'],
        executablePath,
        headless: true,
    });
}
