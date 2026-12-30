import { useCallback, useEffect, useRef, useState } from 'react';

const FLIGHT_MS = 1600;
const ease = (k) => (k < 0.5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2);

/**
 * SVG camera { x, y, w, h } (centre + size) that flies to the given target.
 * Jumps straight there when the visitor prefers reduced motion.
 * Returns the camera and move(next, ms): next is a camera or a function of the current one.
 */
export const useMovableCamera = ({ x, y, w, h }) => {
    const [camera, setCamera] = useState({ x, y, w, h });
    const current = useRef(camera);
    const frame = useRef(0);

    const move = useCallback((next, ms = 0) => {
        cancelAnimationFrame(frame.current);
        const from = current.current;
        const to = typeof next === 'function' ? next(from) : next;
        const duration = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : ms;
        const start = performance.now();
        const tick = (now) => {
            const k = duration ? ease(Math.min(1, Math.max(0, now - start) / duration)) : 1;
            const mix = (a, b) => a + (b - a) * k;
            // Zoom is interpolated geometrically so it feels even at every distance
            const zoom = (a, b) => a * (b / a) ** k;
            current.current = { x: mix(from.x, to.x), y: mix(from.y, to.y), w: zoom(from.w, to.w), h: zoom(from.h, to.h) };
            setCamera(current.current);
            if (k < 1) frame.current = requestAnimationFrame(tick);
        };
        if (duration) frame.current = requestAnimationFrame(tick);
        else tick(start);
    }, []);

    useEffect(() => {
        move({ x, y, w, h }, FLIGHT_MS);
        return () => cancelAnimationFrame(frame.current);
    }, [move, x, y, w, h]);

    return [camera, move];
};

export const useCamera = (target) => useMovableCamera(target)[0];

/** Tracks the rendered size of an element in CSS pixels. */
export const useSize = (ref) => {
    const [size, setSize] = useState({ width: 1000, height: 700 });
    useEffect(() => {
        const observer = new ResizeObserver(([entry]) => {
            const { width, height } = entry.contentRect;
            if (width && height) setSize({ width, height });
        });
        observer.observe(ref.current);
        return () => observer.disconnect();
    }, [ref]);
    return size;
};
