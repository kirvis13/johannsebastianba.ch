import React, { useMemo, useRef } from 'react';
import { useLanguage } from '../context/LanguageContext';
import {
    DETAIL_RENDERS, LABELS, PLACES, ROUTES, SECOND_WALL, STOPS, STREETS, TERRAIN_SIZE,
    TRADITION_PLACES, TRADITION_ROUTES, VIEWS, project,
} from '../data/passionMap';
import { curvePath, linePath, streetPath } from '../utils/mapGeometry';
import { useCamera, useSize } from '../utils/useCamera';

const TOP_INSET = 48; // pixels covered by the toggle buttons on MapPage

const DASH = { probable: undefined, uncertain: '9 7', unknown: '1 8' };

const PassionMap = ({ stop, showTradition, showOverview, showEvidence, onSelect }) => {
    const { t } = useLanguage();
    const svgRef = useRef(null);
    const size = useSize(svgRef);

    const viewName = showOverview ? 'overview' : (showTradition && stop.traditionView) || stop.view;
    const view = VIEWS[viewName];
    const [x, y] = project(view.center);
    const camera = useCamera({ x, y, w: view.width, h: view.height });

    // Pixels per metre: text, lines and markers divide by this to keep a constant size on screen
    const scale = Math.min(size.width / camera.w, (size.height - TOP_INSET) / camera.h);
    const px = 1 / scale;
    const [viewWidth, viewHeight] = [size.width * px, size.height * px];

    const shapes = useMemo(() => ({
        secondWall: linePath(SECOND_WALL),
        routes: Object.fromEntries(Object.entries(ROUTES).map(([key, route]) => [key, streetPath(route.path)])),
        streets: STREETS.map(({ evidence, path }) => ({ evidence, d: streetPath(path) })),
        tradition: TRADITION_ROUTES.map(curvePath),
    }), []);

    const activePlaces = [stop.place, stop.extraPlace].filter(Boolean);
    const placeNames = t('map_page.places');
    const labels = t('map_page.labels');
    const traditionNames = t('map_page.tradition_places');

    const route = stop.route && ROUTES[stop.route];

    const textProps = (fontSize) => ({
        fontSize: fontSize * px,
        textAnchor: 'middle',
        stroke: '#0d0b08',
        strokeWidth: 3.5 * px,
        strokeLinejoin: 'round',
        paintOrder: 'stroke',
        pointerEvents: 'none',
    });

    return (
        <svg
            ref={svgRef}
            className="absolute inset-0 w-full h-full bg-[#15120d]"
            viewBox={`${camera.x - viewWidth / 2} ${camera.y - (viewHeight + TOP_INSET * px) / 2} ${viewWidth} ${viewHeight}`}
            preserveAspectRatio="xMidYMid meet"
            role="group"
            aria-label={t('map_page.map_label')}
        >
            <image href="/images/map/terrain.webp" width={TERRAIN_SIZE[0]} height={TERRAIN_SIZE[1]} preserveAspectRatio="none" />

            {DETAIL_RENDERS.filter(({ minScale }) => scale >= minScale).map(({ name, west, east, south, north }) => {
                const [left, top] = project([west, north]);
                const [right, bottom] = project([east, south]);
                return <image key={name} href={`/images/map/${name}.webp`} x={left} y={top} width={right - left} height={bottom - top} preserveAspectRatio="none" />;
            })}

            {/* Darken the surroundings slightly so route and markers stand out */}
            <rect width={TERRAIN_SIZE[0]} height={TERRAIN_SIZE[1]} fill="#120d06" opacity={0.16} pointerEvents="none" />

            <path d={shapes.secondWall} fill="none" stroke="#120d06" strokeOpacity={0.6} strokeWidth={4 * px} strokeDasharray={`${6 * px} ${5 * px}`} />
            <path d={shapes.secondWall} fill="none" stroke="#fff3cf" strokeWidth={2 * px} strokeDasharray={`${6 * px} ${5 * px}`} />

            {/* Which streets were excavated and which are our own guess */}
            {showEvidence && shapes.streets.map(({ evidence, d }) => (
                <g key={d} fill="none" strokeLinecap="round" pointerEvents="none">
                    <path d={d} stroke="#10140c" strokeOpacity={0.7} strokeWidth={6 * px} />
                    <path
                        d={d} strokeWidth={3 * px}
                        stroke={evidence === 'excavated' ? '#8fe08a' : '#f1e9d6'}
                        strokeDasharray={evidence === 'excavated' ? undefined : `${2 * px} ${6 * px}`}
                    />
                </g>
            ))}

            {LABELS.filter((l) => !(showTradition && l.hideWithTradition) && scale >= (l.minScale || 0) && scale <= (l.maxScale || Infinity)).map((l) => {
                const [x, y] = project(l.at);
                return (
                    <text
                        key={l.key} x={x} y={y} {...textProps(l.area ? 13 : 11.5)}
                        fill={l.area ? '#efe3c4' : '#d9cba6'}
                        fontFamily={l.area ? 'var(--font-serif)' : undefined}
                        fontStyle={l.area ? 'italic' : undefined}
                    >
                        {labels[l.key]}
                    </text>
                );
            })}

            {/* Later tradition */}
            {showTradition && (
                <g>
                    {shapes.tradition.map((d) => (
                        <path key={d} d={d} fill="none" stroke="#a9c8ea" strokeWidth={3 * px} strokeDasharray={`${7 * px} ${6 * px}`} strokeLinecap="round" />
                    ))}
                    {Object.entries(TRADITION_PLACES).map(([key, at]) => {
                        const [x, y] = project(at);
                        return (
                            <g key={key}>
                                <rect x={x - 5 * px} y={y - 5 * px} width={10 * px} height={10 * px} transform={`rotate(45 ${x} ${y})`} fill="#a9c8ea" stroke="#10202f" strokeWidth={1.5 * px} />
                                {scale > 0.4 && <text x={x} y={y + 21 * px} {...textProps(12)} fill="#c6dcf4">{traditionNames[key]}</text>}
                            </g>
                        );
                    })}
                </g>
            )}

            {/* Margin of error of the active places */}
            {activePlaces.map((key) => {
                const [x, y] = project(PLACES[key].at);
                return <circle key={key} cx={x} cy={y} r={PLACES[key].radius} fill="#D4AF37" fillOpacity={0.13} stroke="#D4AF37" strokeOpacity={0.55} strokeWidth={1.2 * px} strokeDasharray={`${3 * px} ${4 * px}`} />;
            })}

            {/* Only the active stage is drawn: outward and return routes overlap */}
            {route && (
                <g fill="none" strokeLinecap="round" strokeLinejoin="round">
                    <path d={shapes.routes[stop.route]} stroke="#120d06" strokeOpacity={0.7} strokeWidth={8 * px} />
                    <path d={shapes.routes[stop.route]} stroke="#ffd75e" strokeWidth={4 * px} strokeDasharray={DASH[route.line]?.split(' ').map((n) => n * px).join(' ')} />
                    <circle key={stop.route} r={5 * px} fill="#fff" stroke="#120d06" strokeWidth={1.5 * px} className="motion-reduce:hidden">
                        <animateMotion dur="7s" repeatCount="indefinite" path={shapes.routes[stop.route]} />
                    </circle>
                </g>
            )}

            {/* Places: inactive ones first so the active marker is always on top */}
            {Object.keys(PLACES)
                .sort((a, b) => activePlaces.includes(a) - activePlaces.includes(b))
                .map((key) => {
                    const [x, y] = project(PLACES[key].at);
                    const active = activePlaces.includes(key);
                    const scenes = STOPS.filter((s) => s.place === key || s.extraPlace === key).map((s) => s.id);
                    const select = () => onSelect(scenes[0]);
                    return (
                        <g
                            key={key}
                            role="button"
                            tabIndex={0}
                            aria-label={`${placeNames[key]} (${scenes.join(', ')})`}
                            aria-current={active ? 'step' : undefined}
                            className="cursor-pointer outline-none group"
                            onClick={select}
                            onKeyDown={(e) => {
                                if (e.key === 'Enter' || e.key === ' ') {
                                    e.preventDefault();
                                    select();
                                }
                            }}
                        >
                            <title>{placeNames[key]}</title>
                            <circle cx={x} cy={y} r={16 * px} fill="transparent" className="group-focus-visible:stroke-white" strokeWidth={2 * px} />
                            <circle cx={x} cy={y} r={(active ? 9 : 5) * px} fill={active ? '#D4AF37' : '#f3e6c0'} stroke="#120d06" strokeWidth={2 * px} />
                            {active && (
                                <text x={x} y={y - 17 * px} {...textProps(15)} fill="#ffe08a" fontFamily="var(--font-serif)">{placeNames[key]}</text>
                            )}
                        </g>
                    );
                })}
        </svg>
    );
};

export default PassionMap;
