import React, { useCallback, useEffect, useRef } from 'react';
import { Maximize, Minus, Plus } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { BACH_MAP_SIZE, BACH_PLACES, BACH_ROUTES, LAYER_COLORS } from '../data/bachMap';
import { useMovableCamera, useSize } from '../utils/useCamera';

const [WIDTH, HEIGHT] = BACH_MAP_SIZE;
const ROUTES = BACH_ROUTES.map((points) => `M${points.map((p) => p.join(' ')).join('L')}`);
const WHOLE_MAP = { x: WIDTH / 2, y: HEIGHT / 2, w: WIDTH, h: HEIGHT };
const CLOSE_UP = { w: 1150, h: 805 };
const MIN_WIDTH = 420;
const DRAG_START = 6; // pixels of movement before a tap becomes a drag

/** Seutter's map of c. 1730 with clickable points; drag, pinch or scroll to explore. selected = index or null. */
const BachMap = ({ selected, layers, onSelect }) => {
    const { t } = useLanguage();
    const frameRef = useRef(null);
    const size = useSize(frameRef);
    const topInset = size.width < 600 ? 92 : 48; // covered by the toggle buttons on MapPage
    const place = BACH_PLACES[selected];
    const texts = t('map_page.bach.places');

    const scaleOf = useCallback(
        (c) => 1 / Math.min(size.width / c.w, (size.height - topInset) / c.h),
        [size.width, size.height, topInset],
    );
    /** Keeps the frame filled with map where possible. */
    const clamp = useCallback((c) => {
        const next = { ...c };
        const px = scaleOf(next);
        const within = (value, half, max) => (half * 2 >= max ? max / 2 : Math.min(max - half, Math.max(half, value)));
        next.x = within(c.x, (size.width * px) / 2, WIDTH);
        next.y = within(c.y, ((size.height - topInset) * px) / 2, HEIGHT);
        return next;
    }, [scaleOf, size.width, size.height, topInset]);

    const [camera, move] = useMovableCamera(place ? clamp({ x: place.at[0], y: place.at[1], ...CLOSE_UP }) : WHOLE_MAP);

    /** Zooms by a factor while the point under the cursor (relative to the frame) stays where it is. */
    const zoom = useCallback((factor, cx = size.width / 2, cy = (size.height + topInset) / 2, ms = 0) => move((c) => {
        const w = Math.min(WIDTH, Math.max(MIN_WIDTH, c.w / factor));
        const next = { ...c, w, h: c.h * (w / c.w) };
        const shift = scaleOf(c) - scaleOf(next);
        next.x += (cx - size.width / 2) * shift;
        next.y += (cy - (size.height + topInset) / 2) * shift;
        return clamp(next);
    }, ms), [move, clamp, scaleOf, size.width, size.height, topInset]);

    const pointers = useRef(new Map());
    const dragged = useRef(false);
    const pinch = useRef(0);

    const onPointerDown = (e) => {
        if (pointers.current.size === 0) dragged.current = false;
        pointers.current.set(e.pointerId, [e.clientX, e.clientY]);
        pinch.current = 0;
    };
    const onPointerMove = (e) => {
        const last = pointers.current.get(e.pointerId);
        if (!last) return;
        const [dx, dy] = [e.clientX - last[0], e.clientY - last[1]];
        const single = pointers.current.size === 1;
        if (single && !dragged.current && Math.hypot(dx, dy) < DRAG_START) return;
        if (!dragged.current) {
            dragged.current = true;
            pointers.current.forEach((_, id) => frameRef.current.setPointerCapture(id));
        }
        pointers.current.set(e.pointerId, [e.clientX, e.clientY]);
        if (single) {
            move((c) => clamp({ ...c, x: c.x - dx * scaleOf(c), y: c.y - dy * scaleOf(c) }));
        } else {
            const [a, b] = [...pointers.current.values()];
            const distance = Math.hypot(a[0] - b[0], a[1] - b[1]);
            const box = frameRef.current.getBoundingClientRect();
            if (pinch.current) zoom(distance / pinch.current, (a[0] + b[0]) / 2 - box.left, (a[1] + b[1]) / 2 - box.top);
            pinch.current = distance;
        }
    };
    const onPointerEnd = (e) => {
        pointers.current.delete(e.pointerId);
        pinch.current = 0;
    };

    // React attaches wheel listeners as passive, which would let the page scroll along
    useEffect(() => {
        const frame = frameRef.current;
        const onWheel = (e) => {
            e.preventDefault();
            const box = frame.getBoundingClientRect();
            zoom(Math.exp(-e.deltaY * 0.0015), e.clientX - box.left, e.clientY - box.top);
        };
        frame.addEventListener('wheel', onWheel, { passive: false });
        return () => frame.removeEventListener('wheel', onWheel);
    }, [zoom]);

    const showWhole = () => {
        onSelect(null);
        move(WHOLE_MAP, 700);
    };

    const px = scaleOf(camera);
    const [viewWidth, viewHeight] = [size.width * px, size.height * px];
    const radius = size.width < 600 ? 11 : 13;
    const points = BACH_PLACES.map((p, i) => ({ ...p, i })).filter((p) => p.layer === 'matthew' || layers[p.layer] || p.i === selected);
    points.sort((a, b) => (a.i === selected) - (b.i === selected)); // the selected point is drawn on top

    const control = 'w-9 h-9 place-items-center rounded-full border border-white/20 bg-mp-darker/85 text-neutral-200 hover:border-mp-gold hover:text-mp-gold transition-colors';

    return (
        <>
            <svg
                ref={frameRef}
                className="absolute inset-0 w-full h-full bg-[#15120d] touch-none select-none cursor-grab active:cursor-grabbing"
                viewBox={`${camera.x - viewWidth / 2} ${camera.y - (viewHeight + topInset * px) / 2} ${viewWidth} ${viewHeight}`}
                role="group"
                aria-label={t('map_page.bach.alt')}
                onPointerDown={onPointerDown}
                onPointerMove={onPointerMove}
                onPointerUp={onPointerEnd}
                onPointerCancel={onPointerEnd}
            >
                <image href="/images/map/seutter-1730.webp" width={WIDTH} height={HEIGHT} />

                {layers.route && (
                    <g fill="none" strokeLinecap="round" strokeLinejoin="round" pointerEvents="none">
                        {ROUTES.map((d) => <path key={d} d={d} stroke="#14110a" strokeOpacity={0.7} strokeWidth={6 * px} />)}
                        {ROUTES.map((d) => <path key={d} d={d} stroke={LAYER_COLORS.matthew} strokeWidth={3 * px} strokeDasharray={`${8 * px} ${6 * px}`} />)}
                    </g>
                )}

                {points.map(({ i, layer, mark, at: [x, y] }) => {
                    const active = i === selected;
                    const r = (layer === 'matthew' ? radius : radius - 2) * (active ? 1.25 : 1) * px;
                    const shape = {
                        fill: active ? LAYER_COLORS[layer] : '#14110a', stroke: active ? '#14110a' : LAYER_COLORS[layer], strokeWidth: 2 * px,
                    };
                    const label = `${layer === 'matthew' ? `${mark}. ` : ''}${texts[i].name}`;
                    return (
                        <g
                            key={i}
                            role="button"
                            tabIndex={0}
                            aria-label={label}
                            aria-current={active ? 'true' : undefined}
                            className="cursor-pointer outline-none group"
                            onClick={() => !dragged.current && onSelect(i)}
                            onKeyDown={(e) => {
                                if (e.key === 'Enter' || e.key === ' ') {
                                    e.preventDefault();
                                    onSelect(i);
                                }
                            }}
                        >
                            <title>{label}</title>
                            <circle cx={x} cy={y} r={(radius + 7) * px} fill="transparent" className="group-focus-visible:stroke-white" strokeWidth={2 * px} />
                            {layer === 'wrong'
                                ? <rect x={x - r} y={y - r} width={2 * r} height={2 * r} rx={4 * px} {...shape} />
                                : <circle cx={x} cy={y} r={r} {...shape} />}
                            <text
                                x={x} y={y} dy="0.35em" textAnchor="middle" pointerEvents="none"
                                fontSize={radius * 1.05 * px} fontWeight="600" fill={active ? '#14110a' : '#fff'}
                            >
                                {mark}
                            </text>
                        </g>
                    );
                })}
            </svg>
            {/* Beside the toggles of MapPage, so no point is ever covered. On phones: pinch to zoom. */}
            <div className="absolute z-10 top-2 right-3 flex gap-2">
                <button onClick={() => zoom(1.5, undefined, undefined, 300)} aria-label={t('map_page.bach.zoom_in')} className={`${control} hidden sm:grid`}><Plus size={18} /></button>
                <button onClick={() => zoom(1 / 1.5, undefined, undefined, 300)} aria-label={t('map_page.bach.zoom_out')} className={`${control} hidden sm:grid`}><Minus size={18} /></button>
                <button onClick={showWhole} aria-label={t('map_page.bach.whole_map')} title={t('map_page.bach.whole_map')} className={`${control} grid`}><Maximize size={16} /></button>
            </div>
        </>
    );
};

export default BachMap;
