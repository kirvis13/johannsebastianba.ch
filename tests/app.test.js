// Browser tests against the production build in dist/ (run `npm run build` first).
// YouTube is replaced by a fake player that, like the real one, reports the old
// position for a moment after a jump and lands slightly before the target.
import test, { after, before } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { launchBrowser } from '../scripts/lib/browser.js';
import { startServer } from '../scripts/lib/server.js';

const DIST = fileURLToPath(new URL('../dist', import.meta.url));
const FAKE_YOUTUBE = `
window.jumps = [];
class Player {
    constructor(element, options) {
        this.time = 0; this.state = -1;
        window.player = this;
        setTimeout(() => {
            options.events.onReady({ target: this });
            this.ready = true;
        }, 300);
        setInterval(() => { if (this.state === 1) this.time += 0.1; }, 100);
    }
    addEventListener() {}
    removeEventListener() {}
    getIframe() { return document.createElement('iframe'); }
    getCurrentTime() { return this.time; }
    getPlayerState() { return this.state; }
    playVideo() { this.state = 1; }
    pauseVideo() { this.state = 2; }
    cueVideoById({ startSeconds }) { window.jumps.push(startSeconds); this.time = startSeconds - 0.5; this.state = 5; }
    seekTo(time) { window.jumps.push(time); setTimeout(() => { this.time = time - 0.5; }, 400); }
    destroy() {}
}
window.YT = { Player, loaded: 1, ready: f => f() };
window.onYouTubeIframeAPIReady?.();
`;

let server, browser;

before(async () => {
    assert.ok(existsSync(`${DIST}/404.html`), 'run `npm run build` first');
    server = await startServer(DIST);
    browser = await launchBrowser();
});
after(async () => {
    await browser?.close();
    server?.close();
});

async function open(t, path, { language, intercept, viewport } = {}) {
    const context = await browser.createBrowserContext();
    t.after(() => context.close());
    const page = await context.newPage();
    if (viewport) await page.setViewport(viewport);
    page.errors = [];
    page.on('pageerror', err => page.errors.push(err.message));
    await page.setRequestInterception(true);
    page.on('request', request => {
        const url = request.url();
        if (url.includes('youtube.com/iframe_api')) {
            return request.respond({ contentType: 'application/javascript', body: FAKE_YOUTUBE });
        }
        if (!url.startsWith(server.url)) return request.abort();
        return intercept?.(request) || request.continue();
    });
    if (language) await page.evaluateOnNewDocument(l => localStorage.setItem('language', l), language);
    page.status = (await page.goto(server.url + path)).status();
    return page;
}

const slug = page => new URL(page.url()).pathname.split('/').pop();
const heading = page => page.$eval('h1', el => el.innerText);
const text = page => page.$eval('#root', el => el.innerText);
const ready = page => page.waitForFunction(() => window.player?.ready, { timeout: 10000 });
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const play = page => page.evaluate(() => window.player.playVideo());
const lastJump = page => page.evaluate(() => window.jumps.at(-1));
const clickLink = (page, name) => page.evaluate(n => [...document.querySelectorAll('nav a')].find(a => a.innerText.toLowerCase() === n).click(), name);

test('browser', { concurrency: 4 }, async t => {
    await Promise.all([
        t.test('a deep link starts at its own chapter', async t => {
            const page = await open(t, '/play/erbarme-dich-mein-gott');
            await ready(page);
            assert.equal(await lastJump(page), 5232);
            await play(page);
            await sleep(1500);
            assert.equal(slug(page), 'erbarme-dich-mein-gott');
            await page.evaluate(() => { window.player.time = 5556; });
            await sleep(600);
            assert.equal(slug(page), 'bin-ich-gleich-von-dir-gewichen', 'advances with the video');
        }),

        t.test('returning resumes where the viewer left off', async t => {
            const page = await open(t, '/play/erbarme-dich-mein-gott');
            const leaveAt = async time => {
                await ready(page);
                await play(page);
                await sleep(1500);
                await page.evaluate(time => { window.player.time = time; }, time);
                await sleep(500);
            };
            // The address changes before the next page has loaded; the player closes only then
            const leftPlayer = path => page.waitForFunction(
                p => location.pathname === p && !document.querySelector('[title="Next chapter"]'), {}, path);
            const assertResumed = async time => {
                await ready(page);
                assert.equal(slug(page), 'erbarme-dich-mein-gott');
                assert.ok(Math.abs(await lastJump(page) - time) < 2, `resumed at ${await lastJump(page)}`);
            };
            await leaveAt(5300);
            // The page stays, so forget the old player before waiting for the new one
            await page.evaluate(() => { window.player = null; });
            await clickLink(page, 'story');
            await leftPlayer('/story');
            await page.goBack();
            await assertResumed(5300);
            await page.evaluate(() => { window.player = null; });
            await clickLink(page, 'about bach');
            await leftPlayer('/about');
            await clickLink(page, 'experience');
            await assertResumed(5300);
        }),

        t.test('title and text always belong together', async t => {
            const page = await open(t, '/play/kommt-ihr-toechter', {
                intercept: request => {
                    if (!request.url().includes('part_02.json')) return false;
                    setTimeout(() => request.continue(), 1200);
                    return true;
                },
            });
            await ready(page);
            for (let i = 0; i < 2; i++) {
                await page.click('[title="Next chapter"]');
                await sleep(150);
            }
            await sleep(1800);
            assert.equal(await heading(page), 'Herzliebster Jesu');
            const lyrics = await text(page);
            assert.match(lyrics, /was hast du verbrochen/);
            assert.doesNotMatch(lyrics, /diese Rede vollendet hatte, sprach/);
        }),

        t.test('concert mode shows texts and splits at part 2', async t => {
            const page = await open(t, '/concert', { language: 'nl', viewport: { width: 390, height: 800 } });
            await page.waitForFunction(() => document.querySelector('#root').innerText.includes('helft mir klagen'));
            await page.click('[aria-label="Alle hoofdstukken"]');
            assert.match(await text(page), /DEEL 2\s+30\s+Ach, nun ist mein Jesus hin/);
            await page.evaluate(() => [...document.querySelectorAll('button')].find(b => b.innerText.includes('Erbarme dich')).click());
            await page.waitForFunction(() => document.querySelector('#root').innerText.includes('um meiner Zähren willen'));
        }),

        t.test('pages render without errors', async t => {
            for (const path of ['/', '/discover', '/story', '/about', '/colophon', '/play/buss-und-reu']) {
                const page = await open(t, path, { language: 'fr' });
                await page.waitForFunction(() => document.documentElement.lang === 'fr');
                assert.deepEqual(page.errors, [], path);
                assert.doesNotMatch(await text(page), /\bui\.\w+|not_found\./, path);
            }
        }),

        t.test('unknown pages get a 404 page', async t => {
            for (const path of ['/bestaat-niet', '/play/bestaat-niet']) {
                const page = await open(t, path);
                await page.waitForFunction(() => document.querySelector('h1')?.innerText === 'Page not found');
                assert.equal(page.status, 404);
                assert.ok(await page.$('meta[name="robots"][content="noindex"]'));
            }
        }),

        t.test('the map plays a 360 degree walk there and back', async t => {
            const videos = [];
            const page = await open(t, '/map?scene=10', {
                viewport: { width: 1280, height: 800 },
                intercept: request => { if (request.url().endsWith('.mp4')) videos.push(new URL(request.url()).pathname); },
            });
            await page.waitForSelector('aside figure button');
            assert.deepEqual(videos, [], 'the video loads only when the walk is opened');
            await page.click('aside figure button');
            const at = min => page.waitForFunction(m => Number(document.querySelector('input[type="range"]')?.value) > m, { timeout: 25000 }, min);
            const press = text => page.evaluate(label => [...document.querySelectorAll('button')].find(b => b.innerText === label).click(), text);
            await page.waitForSelector('input[type="range"]');
            await press('Walk');
            await at(0.1);
            await press('Walk back');
            await page.waitForFunction(() => Number(document.querySelector('input[type="range"]').value) < 0.05, { timeout: 25000 });
            assert.deepEqual(videos, ['/videos/walk-street-there.mp4', '/videos/walk-street-back.mp4']);
            assert.match(page.url(), /scene=10$/);
            assert.deepEqual(page.errors, []);
        }),

        t.test('a failed download can be retried', async t => {
            let fail = true;
            const page = await open(t, '/concert', {
                intercept: request => fail && request.url().includes('/data/') && (request.abort(), true),
            });
            await page.waitForSelector('[role="alert"] button');
            fail = false;
            await page.click('[role="alert"] button');
            await page.waitForFunction(() => document.querySelector('#root').innerText.includes('helft mir klagen'));
        }),
    ]);
});

test('every prerendered page has its own head tags', () => {
    const { chapters } = JSON.parse(readFileSync(`${DIST}/data/index.json`, 'utf-8'));
    const sitemap = readFileSync(`${DIST}/sitemap.xml`, 'utf-8');
    const urls = [...sitemap.matchAll(/<loc>(.*?)<\/loc>/g)].map(m => new URL(m[1]));
    assert.equal(urls.length, chapters.length + 6);
    for (const { href, pathname } of urls) {
        const html = readFileSync(`${DIST}${pathname}/index.html`, 'utf-8');
        assert.deepEqual([...html.matchAll(/rel="canonical" href="([^"]*)"/g)].map(m => m[1]), [href], pathname);
        assert.equal(html.match(/<meta name="description"/g)?.length, 1, pathname);
    }
});
