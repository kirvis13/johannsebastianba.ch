/** Matches references such as "nr. 37", "no. 4c" and "n° 10" (split keeps the match). */
export const MOVEMENT_REFERENCE = /(\b(?:nr\.|no\.|n°)\s?\d+[a-e]?(?![\w]))/gi;

/** Finds the chapter for a reference; "no. 4c" is part of the chapter numbered "4c-e". */
export const findMovement = (chapters, reference) => {
    const [, number, letter] = reference.match(/(\d+)([a-e]?)$/i) ?? [];
    return chapters?.find(({ nba_no }) => {
        const [, n, from = '', to = from] = nba_no.match(/^(\d+)([a-e])?(?:-([a-e]))?$/) ?? [];
        return n === number && (!letter || (from <= letter && letter <= to));
    });
};
