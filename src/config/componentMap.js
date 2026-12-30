import { lazyPage } from './lazyPage';

export const componentMap = {
    HomePageV4: lazyPage(() => import('../pages/HomePageV4')),
    DiscoverPage: lazyPage(() => import('../pages/DiscoverPage')),
    StoryTimeline: lazyPage(() => import('../pages/StoryTimeline')),
    MapPage: lazyPage(() => import('../pages/MapPage')),
    PlayerPage: lazyPage(() => import('../pages/PlayerPage')),
    AboutPage: lazyPage(() => import('../pages/AboutPage')),
    AboutProjectPage: lazyPage(() => import('../pages/AboutProjectPage')),
    ConcertPage: lazyPage(() => import('../pages/ConcertPage')),
    NotFoundPage: lazyPage(() => import('../pages/NotFoundPage')),
};
