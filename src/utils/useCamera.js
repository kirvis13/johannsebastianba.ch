import { useEffect, useRef, useState } from 'react';

const FLIGHT_MS = 1600;
const ease = (k) => (k < 0.5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2);

/**
 * Animates an SVG camera { x, y, w, h } (centre + size) to the given target.
 * Jumps straight there when the visitor prefers reduced motion.
 */
export const useCamera = ({ x, y, w, h }) => {
    const [camera, setCamera] = useState({ x, y, w, h });
    const current = useRef(camera);

    useEffect(() => {
        const from = current.current;
        const duration = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : FLIGHT_MS;
        const start = performance.now();
        let frame;
        const tick = (now) => {
            const k = duration ? ease(Math.min(1, Math.max(0, now - start) / duration)) : 1;
            const mix = (a, b) => a + (b - a) * k;
            // Zoom is interpolated geometrically so it feels even at every distance
            const zoom = (a, b) => a * (b / a) ** k;
            current.current = { x: mix(from.x, x), y: mix(from.y, y), w: zoom(from.w, w), h: zoom(from.h, h) };
            setCamera(current.current);
            if (k < 1) frame = requestAnimationFrame(tick);
        };
        frame = requestAnimationFrame(tick);
        return () => cancelAnimationFrame(frame);
    }, [x, y, w, h]);

    return camera;
};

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
