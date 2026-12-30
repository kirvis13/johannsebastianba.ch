import React from 'react';
import { Link } from 'react-router-dom';
import { getChapters } from '../utils/chapterData';
import { MOVEMENT_REFERENCE, findMovement } from '../utils/movements';
import { titleToSlug } from '../utils/slugify';

const linkClass = 'text-mp-gold underline decoration-mp-gold/40 underline-offset-4 hover:decoration-mp-gold transition-colors';

/** Text in which references such as "nr. 37" lead to that movement; `onSelect` replaces the page link. */
const MovementLinks = ({ text, onSelect }) => text.split(MOVEMENT_REFERENCE).map((part, i) => {
    const chapter = i % 2 === 1 && findMovement(getChapters(), part);
    if (!chapter) return part;
    return onSelect
        ? <button key={i} type="button" onClick={() => onSelect(chapter)} title={chapter.title} className={linkClass}>{part}</button>
        : <Link key={i} to={`/play/${titleToSlug(chapter.title)}`} title={chapter.title} className={linkClass}>{part}</Link>;
});

export default MovementLinks;
