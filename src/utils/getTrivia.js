/**
 * All trivia of a chapter as { category, fact, source } with plain text facts.
 * Chapters keep them in `content.trivia` (one fact per language) or `content.<language>.trivia`.
 * Facts missing in the chosen language are shown in Dutch or English, unless `fallback` is false.
 */
export const getTrivia = (details, language, { fallback = true } = {}) => {
    const content = details?.content;
    if (!content) return [];
    const inLanguage = fact => typeof fact === 'object'
        ? fact[language] || (fallback && (fact.nl || fact.en))
        : fact;
    return [content.trivia, (content[language] || content.nl)?.trivia]
        .flatMap(items => items ?? [])
        .map(item => ({ ...item, fact: inLanguage(item.fact) }))
        .filter(item => item.fact);
};
