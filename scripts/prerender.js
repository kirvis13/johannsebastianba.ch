/**
 * Prerenders every route to static HTML in dist/, plus 404.html and sitemap.xml.
 * Run after `vite build` via `npm run prerender`. Fails when any page fails, so a
 * broken page never goes live unnoticed.
 */

import { readFileSync, writeFileSync, mkdirSync } from 'fs';
import { join, dirname } from 'path';
import { fileURLToPath } from 'url';
import { titleToSlug } from '../src/utils/slugify.js';
import { launchBrowser } from './lib/browser.js';
import { startServer } from './lib/server.js';

const DIST_DIR = join(dirname(fileURLToPath(import.meta.url)), '../dist');
const SITE_URL = 'https://johannsebastianba.ch';
const CONCURRENCY = 4;
const NOT_FOUND = '/404';

function buildRoutes() {
    const { chapters } = JSON.parse(readFileSync(join(DIST_DIR, 'data/index.json'), 'utf-8'));
    const chapterRoutes = chapters.map(c => `/play/${titleToSlug(c.title)}`);
    return ['/', '/discover', '/story', '/map', '/about', '/concert', '/colophon', ...chapterRoutes, NOT_FOUND];
}

function outputPath(route) {
    if (route === '/') return join(DIST_DIR, 'index.html');
    if (route === NOT_FOUND) return join(DIST_DIR, '404.html');
    return join(DIST_DIR, route, 'index.html');
}

async function renderRoute(browser, baseUrl, route) {
    const page = await browser.newPage();
    const errors = [];
    try {
        page.on('pageerror', err => errors.push(err.message));

        // Only our own files: YouTube, fonts and analytics do not belong in the snapshot
        await page.setRequestInterception(true);
        page.on('request', request => {
            const isOwn = request.url().startsWith(baseUrl) || request.url().startsWith('data:');
            return isOwn ? request.continue() : request.abort();
        });

        await page.goto(`${baseUrl}${route}`, { waitUntil: 'load', timeout: 30000 });

        // The app has rendered once the head tags of this very route are in place
        const expected = route === NOT_FOUND
            ? 'meta[name="robots"][content="noindex"]'
            : `link[rel="canonical"][href="${SITE_URL}${route}"]`;
        await page.waitForFunction(
            (selector, needsLyrics) => document.querySelector(selector)
                && document.querySelector('#root h1, #root main, #root .whitespace-pre-line')
                && (!needsLyrics || document.querySelector('.whitespace-pre-line')),
            { timeout: 20000, polling: 50 },
            expected,
            route.startsWith('/play/') || route === '/concert',
        );

        if (errors.length) throw new Error(errors.join('; '));

        const html = (await page.content()).replaceAll(baseUrl, SITE_URL);
        const file = outputPath(route);
        mkdirSync(dirname(file), { recursive: true });
        writeFileSync(file, html, 'utf-8');
    } finally {
        await page.close();
    }
}

async function prerender() {
    // Every route starts from the untouched Vite output, not from another prerendered page
    const shell = readFileSync(join(DIST_DIR, 'index.html'), 'utf-8');
    if (!shell.includes('<div id="root"></div>')) {
        throw new Error('dist/index.html is already prerendered; run `vite build` first');
    }

    const server = await startServer(DIST_DIR, { shell });
    const browser = await launchBrowser();
    const queue = buildRoutes();
    const total = queue.length;
    const failures = [];

    const worker = async () => {
        for (let route = queue.shift(); route; route = queue.shift()) {
            try {
                await renderRoute(browser, server.url, route);
            } catch (err) {
                failures.push(`${route}: ${err.message}`);
            }
        }
    };

    try {
        await Promise.all(Array.from({ length: CONCURRENCY }, worker));
    } finally {
        await browser.close();
        server.close();
    }

    if (failures.length) {
        throw new Error(`${failures.length} of ${total} routes failed:\n${failures.join('\n')}`);
    }
    console.log(`✓ ${total} routes prerendered`);
    generateSitemap();
}

function generateSitemap() {
    const today = new Date().toISOString().split('T')[0];

    const staticPages = [
        { loc: '/', priority: '1.0', changefreq: 'monthly' },
        { loc: '/discover', priority: '0.9', changefreq: 'monthly' },
        { loc: '/story', priority: '0.9', changefreq: 'monthly' },
        { loc: '/map', priority: '0.9', changefreq: 'monthly' },
        { loc: '/about', priority: '0.7', changefreq: 'monthly' },
        { loc: '/colophon', priority: '0.5', changefreq: 'yearly' },
    ];

    const indexData = JSON.parse(readFileSync(join(DIST_DIR, 'data/index.json'), 'utf-8'));
    const chapterPages = indexData.chapters.map(c => ({
        loc: `/play/${titleToSlug(c.title)}`,
        priority: '0.8',
        changefreq: 'yearly',
    }));

    const allPages = [...staticPages, ...chapterPages];

    const xml = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${
        allPages.map(p =>
            `  <url>\n    <loc>${SITE_URL}${p.loc}</loc>\n    <lastmod>${today}</lastmod>\n    <changefreq>${p.changefreq}</changefreq>\n    <priority>${p.priority}</priority>\n  </url>`
        ).join('\n')
    }\n</urlset>\n`;

    writeFileSync(join(DIST_DIR, 'sitemap.xml'), xml, 'utf-8');
    console.log('✓ sitemap.xml generated');
}

prerender().catch((err) => {
    console.error('Prerender error:', err.message);
    process.exit(1);
});
