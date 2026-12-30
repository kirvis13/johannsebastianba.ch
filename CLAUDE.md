# CLAUDE.md — Matthäus-Passion Unraveled

Immersive audiovisual web experience for Bach's St. Matthew Passion (BWV 244). Users watch the Nederlandse Bachvereniging performance with synchronized lyrics, musical analysis, theological context, and trivia.

## Commands

```bash
npm run dev        # Local dev server at http://localhost:5173
npm run build      # Production build → dist/ + puppeteer prerender of all routes
npm run prerender  # Prerender only (requires an existing dist/; set PUPPETEER_EXECUTABLE_PATH if no downloaded Chrome)
npm run lint       # ESLint
npm test           # Data checks + browser tests (needs a finished `npm run build`)
npm run test:data  # Data checks only, no build needed
npm run preview    # Preview production build locally
```

CI (`.github/workflows/ci.yml`) runs lint, the full build including prerender, and the tests on every PR.

## Tech Stack

- **React 19** + **Vite 7**
- **Tailwind CSS 4** (utility-first, no config file — uses CSS-native setup via PostCSS)
- **React Router DOM 7** (client-side routing)
- **React Context API** (global state: language, persisted in localStorage)
- **Lucide React** (icons)
- **react-helmet-async** (SEO/meta tags)
- **YouTube Embed API** via `react-youtube` + custom sync wrapper
- **Vercel** (deployment; `@vercel/analytics` + `@vercel/speed-insights` are installed)
- **puppeteer** (devDependency; `scripts/prerender.js` renders every route plus `404.html` to static HTML after `vite build`, then regenerates `sitemap.xml`; the build fails if any route fails)

Tests use Node's built-in runner (`node --test`) and puppeteer with a fake YouTube player. Data files are fetched with native `fetch` (no HTTP client dependency).

## Project Structure

```
src/
├── App.jsx                  # Root: router + providers
├── main.jsx                 # Entry point (preloads the route, then replaces the prerendered HTML)
├── preload.js               # Loads code + data of the current URL before first render
├── translations/
│   ├── index.js             # Re-exports { translations } combining all languages
│   ├── en.js                # English UI text
│   ├── nl.js                # Dutch UI text
│   ├── fr.js                # French UI text
│   └── de.js                # German UI text, partial (not selectable in the UI)
├── context/
│   └── LanguageContext.jsx  # Language state + t() function (persists choice to localStorage)
├── config/
│   ├── project.js           # Route definitions + nav labels + SITE_URL
│   ├── componentMap.js      # Lazy-loaded page components
│   └── lazyPage.js          # React.lazy with preload()
├── data/
│   └── glossary.js          # Musical term definitions (EN, NL)
├── components/              # Reusable UI components
│   ├── DetailsPanel.jsx     # Lyrics / interpretation / trivia display
│   ├── InterpretationPanel.jsx
│   ├── PlayerHeader.jsx     # Navigation bar
│   ├── VideoPlayer.jsx      # YouTube sync wrapper (polls playback time at 250ms)
│   ├── MiniPlayer.jsx       # Fragment player used on DiscoverPage
│   ├── Layout.jsx
│   ├── SEO.jsx
│   ├── SideBySideLyrics.jsx # German and translation, line by line on shared rows
│   ├── MovementLinks.jsx    # Turns "nr. 37" in texts into a link to that movement
│   ├── LoadError.jsx        # Error message with retry button
│   └── SourceModal.jsx
├── pages/
│   ├── HomePageV4.jsx
│   ├── PlayerPage.jsx       # Main player with sync (slug URLs: /play/<title-slug>)
│   ├── DiscoverPage.jsx     # Musical structures explained
│   ├── StoryTimeline.jsx    # Passion story timeline
│   ├── ConcertPage.jsx      # Distraction-free mode
│   ├── AboutPage.jsx        # About Bach
│   ├── AboutProjectPage.jsx # Colophon
│   └── NotFoundPage.jsx     # 404 (also prerendered to 404.html)
└── utils/
    ├── textFormatter.jsx    # Markdown-like text rendering (**bold**, *italic*)
    ├── chapterData.js       # Cached loading of index.json and details
    ├── useChapterDetails.js # Hook: texts for one chapter, with error + retry
    ├── playbackPosition.js  # Remembers the video position per browser tab
    ├── chapterType.js       # Chapter type → translation/glossary key
    ├── movements.js         # Finds the chapter for a reference such as "no. 4c"
    ├── getTrivia.js         # All trivia of a chapter in one language
    ├── parseLyrics.js       # Splits lyrics into { speaker, content } segments
    └── slugify.js           # titleToSlug — single source of truth, also used by scripts/prerender.js

tests/                       # data.test.js + app.test.js (browser)

assets-src/                  # Source artwork, not served

scripts/
├── lib/                     # Browser launch + static server, shared with tests/
├── prerender.js             # Post-build static HTML prerender + sitemap generation
└── compare-translations.js  # One-off EN-lyrics comparison against scripts/fb-reference.txt

public/
├── data/
│   ├── index.json           # Index of all chapters (metadata + timestamps)
│   └── details/             # 80 JSON files (part_01.json … part_80.json)
├── images/                  # WebP optimized assets
└── videos/                  # hero.mp4 homepage background
```

## Internationalization (i18n)

### How it works

- `LanguageContext.jsx` holds language state (default: `'en'`, persisted to localStorage)
- `t('key.nested')` resolves dot-notation paths into `translations[language]`
- Falls back to the key string if a translation is missing
- `toggleLanguage()` cycles through `en → nl → fr`
- All components access translations via `const { t, language, setLanguage } = useLanguage()`

### Current languages

| Code | Language | Coverage |
|------|----------|----------|
| `en` | English  | Full UI; `modern` missing in 12 chapters, trivia in 25 |
| `nl` | Dutch    | Full (UI + content) |
| `fr` | French   | Full UI; content has lyrics only (interpretation, modern and trivia fall back to Dutch or are hidden) |
| `de` | German   | Partial UI file; content has original lyrics only. Not selectable in the UI. |

### Where text lives

**UI text** → `src/translations/`
One file per language (`en.js`, `nl.js`, `fr.js`, `de.js`), combined in `index.js`. Sections per language file:
- Navigation, labels, buttons
- `anatomy` — "Anatomy of a Masterpiece" scroll section (5 stages)
- `intro_page` — intro/guide page content
- `story_page` — story timeline chapters (12 scenes, 2 parts)
- `guide_page` — listening guide (forms, halo, O Haupt variations)
- `discover_page` — discovery sections (ritual, soundscape, building blocks, hidden codes)

**Content data** → `public/data/`

`index.json` — array of chapter objects:
```json
{
  "id": "part_01",
  "volgorde": 1,
  "nba_no": "...",
  "title": "Kommt, ihr Töchter",   // always German
  "type": "Chorus",                 // Chorus | Recitativo | Aria | Choral | ...
  "subtype": "Full",
  "scene_label": { "nl": "...", "en": "...", "fr": "..." },
  "speaker": "Chorus I & II",
  "start": 0                        // timestamp in seconds
}
```

`public/data/details/part_XX.json` — one file per chapter:
```json
{
  "id": "part_01",
  "title": "...",
  "type": "Chorus",
  "subtype": "Full",
  "scene_label": { "nl": "...", "en": "...", "fr": "..." },
  "speaker": "...",
  "source": "...",
  "content": {
    "de": { "lyrics": "..." },
    "nl": {
      "lyrics": "...",
      "modern": "...",
      "interpretation": "...",
      "trivia": [{ "category": "muzikaal", "fact": "..." }]
    },
    "en": { "lyrics": "...", "modern": "...", "interpretation": "...", "trivia": [] },
    "fr": { "lyrics": "...", "modern": "...", "interpretation": "...", "trivia": [] },
    "original_source": null
  }
}
```

The Dutch lyrics are the translation by Ria van Hengel (eduardvanhengel.nl): free for non-commercial use with attribution, credited in the colophon. Do not edit her wording. Speakers must follow the German lyrics segment by segment, because the app shows them side by side. Within a segment every translation needs the same line breaks as the German, because each line shares a row with its translation. In texts, refer to movements by NBA number (`nr. 37`), never by file number; the app turns these into links.

Note: `de` only has `lyrics`. `nl` has the most complete content (trivia, interpretation).

**Glossary** → `src/data/glossary.js`
Five terms (chorus, chorale, recitative, arioso, aria) with `nl`, `en` and `fr` definitions.

**Route labels** → `src/config/project.js`
Each route has a `label: { en, nl, fr, ... }` object — add new languages here too.

## Adding a New Language

To add a language (e.g. Spanish `es`):

1. **`src/translations/es.js`** — create new file with `export default { ... }` (~225 lines), then import it in `src/translations/index.js`
2. **`public/data/details/part_*.json`** — add `"es"` block to `content` in all 80 files (~38,000 words; scriptable)
3. **`public/data/index.json`** — add `es` to each `scene_label` object (~400 words)
4. **`src/data/glossary.js`** — add `es` to each term (~100 words)
5. **`src/config/project.js`** — add `es` label to each route
6. **`src/context/LanguageContext.jsx`** — add `es` to `AVAILABLE_LANGUAGES`
7. **`src/components/SEO.jsx`** — add the locale to the `og:locale` map

Total translatable content: ~43,500 words. LLM translation is suitable for all content except lyrics, where a style review is recommended.

## Content Types & Musical Terms

- **Chorus** — large-scale choral movement
- **Recitative** — narrative singing (Evangelist tells the story)
- **Arioso** — accompanied recitative on free poetry (Picander), not Bible text; usually leads into an aria
- **Aria** — reflective solo moment, often with single instrument
- **Chorale** — Lutheran hymn, congregation voice
- Subtypes: Full, Secco, Solo, Accompagnato, Congregational, Turba

## Key Patterns

- No global CSS framework config — Tailwind 4 uses `@import "tailwindcss"` directly in CSS
- Lazy loading via `React.lazy()` + `componentMap.js` (import pages through the map — a direct static import defeats code splitting)
- The prerendered HTML is a browser snapshot, not React server markup: never use `hydrateRoot` on it
- `nba_no` follows the Neue Bach-Ausgabe; one number can cover two chapters. Part 2 starts at NBA 30
- Caching rules and the `/play` redirect live in `vercel.json`
- SEO handled per-page via `<SEO />` component (react-helmet-async)
- Video sync driven by YouTube player timestamps matched against `index.json` `start` values; chapter URLs auto-advance while playing
- Chapter URLs use `titleToSlug` from `src/utils/slugify.js` — prerender and app must stay in sync, so never duplicate this function
- `textFormatter.jsx` renders markdown-style bold/italic in translation strings (uses `**bold**`, `*italic*`)
