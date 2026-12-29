/** Loads chapter data once per visit. Failed requests are not cached, so they can be retried. */
const fetchJson = async (url) => {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`${url}: HTTP ${response.status}`);
    return response.json();
};

let chapters = null;
const details = new Map();
const pending = new Map();

export const getChapters = () => chapters;

export const loadChapters = async () => {
    chapters ??= (await fetchJson('/data/index.json')).chapters;
    return chapters;
};

export const getDetails = (id) => details.get(id) ?? null;

export const loadDetails = (id) => {
    if (details.has(id)) return Promise.resolve(details.get(id));
    if (!pending.has(id)) {
        const request = fetchJson(`/data/details/${id}.json`)
            .then(data => {
                details.set(id, data);
                return data;
            })
            .finally(() => pending.delete(id));
        pending.set(id, request);
    }
    return pending.get(id);
};
