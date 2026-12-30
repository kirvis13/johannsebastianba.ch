const KEY = 'playbackPosition';

/** Remembers where the viewer was in the performance, for this browser tab only. */
export const savePlaybackPosition = (seconds) => {
    try {
        window.sessionStorage.setItem(KEY, String(seconds));
    } catch {
        // sessionStorage unavailable (privacy mode)
    }
};

/** Last known position in seconds, or null when there is none. */
export const loadPlaybackPosition = () => {
    try {
        const stored = window.sessionStorage.getItem(KEY);
        const seconds = Number(stored);
        return stored !== null && Number.isFinite(seconds) ? seconds : null;
    } catch {
        return null;
    }
};
