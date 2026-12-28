import React, { useRef } from 'react';
import { useLanguage } from '../context/LanguageContext';
import { BACH_MAP_SIZE, BACH_PLACES, BACH_ROUTE } from '../data/bachMap';
import { smoothPath } from '../utils/mapGeometry';
import { useCamera, useSize } from '../utils/useCamera';

const TOP_INSET = 48; // pixels covered by the toggle buttons on MapPage
const [WIDTH, HEIGHT] = BACH_MAP_SIZE;
const ROUTE = smoothPath(BACH_ROUTE);
const WHOLE_MAP = { x: WIDTH / 2, y: HEIGHT / 2, w: WIDTH, h: HEIGHT };

/** Adrichem's map of 1584 with numbered, clickable explanations. selected = index or null. */
const BachMap = ({ selected, onSelect }) => {
    const { t } = useLanguage();
    const svgRef = useRef(null);
    const size = useSize(svgRef);
    const place = BACH_PLACES[selected];
    const w = place && (place.width || 340);
    const h = w * 0.7;
    // Keep the view within the map for places near the edge
    const clamp = (value, half, max) => Math.min(max - half, Math.max(half, value));
    const camera = useCamera(place ? { x: clamp(place.at[0], w / 2, WIDTH), y: clamp(place.at[1], h / 2, HEIGHT), w, h } : WHOLE_MAP);
    const texts = t('map_page.bach.places');

    const px = 1 / Math.min(size.width / camera.w, (size.height - TOP_INSET) / camera.h);
    const [viewWidth, viewHeight] = [size.width * px, size.height * px];
    const radius = size.width < 600 ? 8.5 : 12;
    // Zoomed in, the marker moves off the drawing it points at
    const lift = place ? Math.min(1, WIDTH / camera.w - 1) : 0;

    return (
        <svg
            ref={svgRef}
            className="absolute inset-0 w-full h-full bg-[#15120d]"
            viewBox={`${camera.x - viewWidth / 2} ${camera.y - (viewHeight + TOP_INSET * px) / 2} ${viewWidth} ${viewHeight}`}
            role="group"
            aria-label={t('map_page.bach.alt')}
        >
            <image href="/images/map/adrichom-1584.webp" width={WIDTH} height={HEIGHT} />

            <g fill="none" strokeLinecap="round" strokeLinejoin="round" pointerEvents="none">
                <path d={ROUTE} stroke="#2b0d08" strokeOpacity={0.55} strokeWidth={6 * px} />
                <path d={ROUTE} stroke="#ffd75e" strokeWidth={3 * px} strokeDasharray={`${7 * px} ${6 * px}`} />
            </g>

            {BACH_PLACES.map(({ key, at: [x, y], inMatthew }, i) => {
                const active = i === selected;
                const cy = y - (active ? lift * 48 : 0);
                return (
                    <g
                        key={key}
                        role="button"
                        tabIndex={0}
                        aria-label={`${i + 1}. ${texts[i].name}`}
                        aria-current={active ? 'true' : undefined}
                        className="cursor-pointer outline-none group"
                        onClick={() => onSelect(i)}
                        onKeyDown={(e) => {
                            if (e.key === 'Enter' || e.key === ' ') {
                                e.preventDefault();
                                onSelect(i);
                            }
                        }}
                    >
                        <title>{texts[i].name}</title>
                        <circle cx={x} cy={cy} r={(radius + 5) * px} fill="transparent" className="group-focus-visible:stroke-white" strokeWidth={2 * px} />
                        <circle
                            cx={x} cy={cy} r={radius * px}
                            fill={active ? '#D4AF37' : '#1a1510'}
                            stroke={inMatthew ? '#ffe08a' : '#a9c8ea'}
                            strokeWidth={2 * px}
                        />
                        <text
                            x={x} y={cy} dy="0.35em" textAnchor="middle" pointerEvents="none"
                            fontSize={radius * 1.1 * px} fontWeight="600"
                            fill={active ? '#1a1510' : inMatthew ? '#ffe9b0' : '#d6e6f8'}
                        >
                            {i + 1}
                        </text>
                    </g>
                );
            })}
        </svg>
    );
};

export default BachMap;
