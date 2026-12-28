import React, { useEffect, useMemo, useRef, useState } from 'react';
import { useLanguage } from '../context/LanguageContext';
import {
    BUILDINGS, FIRST_WALL, LABELS, PALACE_GROUNDS, PLACES, QUARRY, ROUTES, SECOND_WALL, SILOAM_POOL,
    STEPPED_STREET, STOPS, TEMPLE_MOUNT, TERRAIN_SIZE, TRADITION_PLACES, TRADITION_ROUTES, VIEWS, project,
} from '../data/passionMap';
import { curvePath, housesPath, linePath } from '../utils/mapGeometry';

const FLIGHT_MS = 1600;
const TOP_INSET = 48; // pixels covered by the toggle buttons on MapPage
const ease = (k) => (k < 0.5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2);

const toCamera = (view) => {
    const [x, y] = project(view.center);
    return { x, y, w: view.width, h: view.height };
};

/** Animates the camera to a view; jumps straight there when the visitor prefers reduced motion. */
const useCamera = (view) => {
    const [camera, setCamera] = useState(() => toCamera(view));
    const current = useRef(camera);

    useEffect(() => {
        const from = current.current;
        const to = toCamera(view);
        const duration = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : FLIGHT_MS;
        const start = performance.now();
        let frame;
        const tick = (now) => {
            const k = duration ? ease(Math.min(1, Math.max(0, now - start) / duration)) : 1;
            const mix = (a, b) => a + (b - a) * k;
            // Zoom is interpolated geometrically so it feels even at every distance
            const zoom = (a, b) => a * (b / a) ** k;
            current.current = { x: mix(from.x, to.x), y: mix(from.y, to.y), w: zoom(from.w, to.w), h: zoom(from.h, to.h) };
            setCamera(current.current);
            if (k < 1) frame = requestAnimationFrame(tick);
        };
        frame = requestAnimationFrame(tick);
        return () => cancelAnimationFrame(frame);
    }, [view]);

    return camera;
};

const DASH = { probable: undefined, uncertain: '9 7', unknown: '1 8' };

const PassionMap = ({ stop, showTradition, showOverview, onSelect }) => {
    const { t } = useLanguage();
    const svgRef = useRef(null);
    const [size, setSize] = useState({ width: 1000, height: 700 });

    useEffect(() => {
        const observer = new ResizeObserver(([entry]) => {
            const { width, height } = entry.contentRect;
            if (width && height) setSize({ width, height });
        });
        observer.observe(svgRef.current);
        return () => observer.disconnect();
    }, []);

    const viewName = showOverview ? 'overview' : (showTradition && stop.traditionView) || stop.view;
    const camera = useCamera(VIEWS[viewName]);

    // Pixels per metre: text, lines and markers divide by this to keep a constant size on screen
    const scale = Math.min(size.width / camera.w, (size.height - TOP_INSET) / camera.h);
    const px = 1 / scale;
    const [viewWidth, viewHeight] = [size.width * px, size.height * px];

    const shapes = useMemo(() => ({
        houses: housesPath(),
        firstWall: linePath(FIRST_WALL),
        secondWall: linePath(SECOND_WALL),
        templeMount: linePath(TEMPLE_MOUNT, true),
        buildings: BUILDINGS.map((shape) => linePath(shape, true)).join(''),
        palace: linePath(PALACE_GROUNDS, true),
        pool: linePath(SILOAM_POOL, true),
        street: linePath(STEPPED_STREET),
        quarry: linePath(QUARRY, true),
        routes: Object.fromEntries(Object.entries(ROUTES).map(([key, route]) => [key, curvePath(route.path)])),
        tradition: TRADITION_ROUTES.map(curvePath),
    }), []);

    const activePlaces = [stop.place, stop.extraPlace].filter(Boolean);
    const placeNames = t('map_page.places');
    const labels = t('map_page.labels');
    const traditionNames = t('map_page.tradition_places');

    const route = stop.route && ROUTES[stop.route];
    const cityOpacity = Math.min(1, Math.max(0.35, scale * 1.6));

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

            {/* City */}
            <path d={shapes.quarry} fill="#d9c79a" fillOpacity={0.28} stroke="#e8d9b0" strokeOpacity={0.5} strokeWidth={px} strokeDasharray={`${3 * px} ${3 * px}`} />
            <path d={shapes.houses} fill="#d8c49a" stroke="#4a3c24" strokeWidth={1.2} opacity={cityOpacity * 0.55} />
            <path d={shapes.street} fill="none" stroke="#efe2bf" strokeWidth={9} opacity={cityOpacity} />
            <path d={shapes.palace} fill="#7d8a52" fillOpacity={0.75} stroke="#efe2bf" strokeWidth={2.5} />
            <path d={shapes.templeMount} fill="#e9dcb9" stroke="#fff6dc" strokeWidth={4} />
            <path d={shapes.buildings} fill="#fff4d6" stroke="#7a6232" strokeWidth={2.5} />
            <path d={shapes.pool} fill="#5f8a94" stroke="#efe2bf" strokeWidth={2.5} />
            <path d={shapes.firstWall} fill="none" stroke="#3a2e1b" strokeWidth={Math.max(9, 4 * px)} strokeLinejoin="round" />
            <path d={shapes.firstWall} fill="none" stroke="#f0e0b4" strokeWidth={Math.max(5, 2 * px)} strokeLinejoin="round" />
            <path d={shapes.secondWall} fill="none" stroke="#f0e0b4" strokeWidth={Math.max(4, 1.8 * px)} strokeDasharray={`${6 * px} ${5 * px}`} />

            {/* Darken the surroundings slightly so route and markers stand out */}
            <rect width={TERRAIN_SIZE[0]} height={TERRAIN_SIZE[1]} fill="#120d06" opacity={0.3} pointerEvents="none" />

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
