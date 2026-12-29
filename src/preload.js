import { matchPath } from 'react-router-dom';
import { componentMap } from './config/componentMap';
import { projectConfig } from './config/project';
import { loadChapters, loadDetails } from './utils/chapterData';
import { titleToSlug } from './utils/slugify';

/**
 * Loads the code and data of the current URL before the first render, so the
 * prerendered page stays visible until the app can replace it in one go.
 * Failures are left to the app, which shows its own error state.
 */
export const preloadCurrentRoute = async (pathname) => {
    let slug;
    const route = projectConfig.routes.find(r => {
        const match = matchPath('/' + r.path.replace(/^\//, ''), pathname);
        slug = match?.params.chapterSlug;
        return match;
    });

    const loadData = async () => {
        const chapters = await loadChapters();
        const chapter = slug
            ? chapters.find(c => titleToSlug(c.title) === slug)
            : route?.id === 'concert' && chapters[0];
        if (chapter) await loadDetails(chapter.id);
    };

    await Promise.allSettled([
        componentMap[route?.component ?? 'NotFoundPage'].preload(),
        loadData(),
    ]);
};
