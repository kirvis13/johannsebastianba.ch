import { createElement, lazy, useState } from 'react';

/**
 * React.lazy with a preload(). A preloaded page renders immediately, without
 * flashing the Suspense fallback.
 */
export const lazyPage = (load) => {
    let loaded = null;
    const preload = async () => {
        const module = await load();
        loaded = module.default;
        return module;
    };
    const LazyComponent = lazy(preload);
    const Page = (props) => {
        // Fixed per mount: switching component type later would remount the page
        const [component] = useState(() => ({ type: loaded ?? LazyComponent }));
        return createElement(component.type, props);
    };
    Page.preload = preload;
    return Page;
};
