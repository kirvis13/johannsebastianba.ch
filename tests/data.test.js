import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { titleToSlug } from '../src/utils/slugify.js';
import { parseLyrics } from '../src/utils/parseLyrics.js';
import { MOVEMENT_REFERENCE, findMovement } from '../src/utils/movements.js';
import en from '../src/translations/en.js';
import nl from '../src/translations/nl.js';
import fr from '../src/translations/fr.js';

const DATA = new URL('../public/data/', import.meta.url);
const readJson = path => JSON.parse(readFileSync(new URL(path, DATA), 'utf-8'));
const { chapters } = readJson('index.json');
const LANGUAGES = ['en', 'nl', 'fr'];

// "36a-b" -> 36.01, so numbers can be compared in order
const nbaOrder = nba => {
    const [, number, letter] = nba.match(/^(\d+)([a-e]?)(-[b-e])?$/) ?? assert.fail(`Unexpected NBA number "${nba}"`);
    return Number(number) + (letter ? letter.charCodeAt(0) - 96 : 0) / 100;
};

test('chapters are complete and in order', () => {
    assert.equal(chapters.length, 80);
    assert.equal(new Set(chapters.map(c => titleToSlug(c.title))).size, 80, 'slugs must be unique');
    chapters.forEach((chapter, i) => {
        assert.equal(chapter.volgorde, i + 1, chapter.id);
        LANGUAGES.forEach(l => assert.ok(chapter.scene_label[l], `${chapter.id}: scene_label.${l}`));
        if (i === 0) return;
        const previous = chapters[i - 1];
        assert.ok(chapter.start > previous.start, `${chapter.id}: start must increase`);
        assert.ok(nbaOrder(chapter.nba_no) >= nbaOrder(previous.nba_no), `${chapter.id}: NBA ${chapter.nba_no} after ${previous.nba_no}`);
    });
});

test('well-known movements have the right NBA number', () => {
    const nba = title => chapters.find(c => c.title.startsWith(title))?.nba_no;
    assert.equal(nba('Ach, nun ist mein Jesus hin'), '30'); // start of part 2
    assert.equal(nba('Erbarme dich'), '39');
    assert.equal(nba('O Haupt voll Blut'), '54');
    assert.equal(nba('Wir setzen uns'), '68');
});

test('every chapter has one details file with lyrics in all languages', () => {
    const files = readdirSync(new URL('details/', DATA)).sort();
    assert.deepEqual(files, chapters.map(c => `${c.id}.json`).sort());
    for (const chapter of chapters) {
        const details = readJson(`details/${chapter.id}.json`);
        if (details.nba_no) assert.equal(details.nba_no, chapter.nba_no, chapter.id);
        ['de', ...LANGUAGES].forEach(l => assert.ok(details.content[l]?.lyrics?.trim(), `${chapter.id}: ${l} lyrics`));
    }
});

test('all interface languages have the same keys', () => {
    const keys = (value, path = '') => value && typeof value === 'object'
        ? Object.entries(value).flatMap(([k, v]) => keys(v, `${path}.${k}`))
        : [path];
    const english = keys(en).sort();
    assert.deepEqual(keys(nl).sort(), english);
    assert.deepEqual(keys(fr).sort(), english);
});

test('all translations follow the German lyrics speaker by speaker', () => {
    for (const { id } of chapters) {
        const { content } = readJson(`details/${id}.json`);
        const speakers = l => parseLyrics(content[l].lyrics).map(s => Boolean(s.speaker));
        LANGUAGES.forEach(l => assert.deepEqual(speakers(l), speakers('de'), `${id}: ${l}`));
    }
});

test('all translations have the same number of lines as the German lyrics', () => {
    for (const { id } of chapters) {
        const { content } = readJson(`details/${id}.json`);
        const lines = l => parseLyrics(content[l].lyrics).map(s => s.content.trim().split('\n').length);
        LANGUAGES.forEach(l => assert.deepEqual(lines(l), lines('de'), `${id}: ${l}`));
    }
});

test('texts refer to movements by the NBA number shown in the app', () => {
    // "Part 1" and "Part 2" are the halves of the Passion; higher numbers would be file numbers
    const fileNumber = /\b(deel|part|partie|teil)[ _](?!0?[12]\b)\d+/i;
    for (const { id } of chapters) {
        const { content } = readJson(`details/${id}.json`);
        assert.doesNotMatch(JSON.stringify(content), fileNumber, id);
    }
});

test('references to movements lead to an existing chapter', () => {
    const title = reference => findMovement(chapters, reference)?.title;
    assert.match(title('nr. 10'), /^Ich bin's/);
    assert.match(title('no. 37'), /^Wer hat dich/);
    assert.match(title('No. 4c'), /^Da nun Jesus/);
    for (const { id } of chapters) {
        const text = JSON.stringify(readJson(`details/${id}.json`).content);
        for (const [reference] of text.matchAll(MOVEMENT_REFERENCE)) assert.ok(title(reference), `${id}: ${reference}`);
    }
});
