import { useCallback, useEffect, useState } from 'react';
import { getDetails, loadDetails } from './chapterData';

/** Texts for one chapter. Never returns the texts of another chapter while loading. */
export const useChapterDetails = (id) => {
    const [result, setResult] = useState({ id: null, failed: false });
    const [attempt, setAttempt] = useState(0);

    useEffect(() => {
        if (!id) return;
        let cancelled = false;
        loadDetails(id)
            .then(() => { if (!cancelled) setResult({ id, failed: false }); })
            .catch(error => {
                console.error(error);
                if (!cancelled) setResult({ id, failed: true });
            });
        return () => { cancelled = true; };
    }, [id, attempt]);

    const retry = useCallback(() => {
        setResult({ id: null, failed: false });
        setAttempt(n => n + 1);
    }, []);

    return {
        details: id ? getDetails(id) : null,
        failed: result.id === id && result.failed,
        retry,
    };
};
