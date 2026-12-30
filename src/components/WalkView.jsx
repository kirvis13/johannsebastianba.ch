import React, { useEffect, useRef, useState } from 'react';
import { Play, Square, Undo2 } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { WALKS } from '../data/walks';
import { createWalkPlayer } from '../utils/walkPlayer';

const BUTTON = 'inline-flex items-center gap-2 min-h-11 px-4 rounded-full border text-sm transition-colors backdrop-blur-sm disabled:opacity-40 disabled:pointer-events-none';

/** Twelve metres through a scene as 360 degree video: drag to look around, walk there and back. */
const WalkView = ({ walk }) => {
    const { t } = useLanguage();
    const viewRef = useRef(null);
    const canvasRef = useRef(null);
    const thereRef = useRef(null);
    const backRef = useRef(null);
    const playerRef = useRef(null);
    const [{ place, moving, status, percent }, setState] = useState({ place: 0, moving: null, status: 'loading', percent: 0 });

    useEffect(() => {
        const player = createWalkPlayer({
            view: viewRef.current,
            canvas: canvasRef.current,
            videos: { there: thereRef.current, back: backRef.current },
            walk: WALKS[walk],
            onChange: setState,
        });
        playerRef.current = player;
        return () => player.destroy();
    }, [walk]);

    const onViewKey = (e) => {
        const action = {
            ArrowLeft: () => playerRef.current.look(-6, 0),
            ArrowRight: () => playerRef.current.look(6, 0),
            ArrowUp: () => playerRef.current.look(0, 6),
            ArrowDown: () => playerRef.current.look(0, -6),
            ' ': () => playerRef.current.walk('there'),
        }[e.key];
        if (!action) return;
        e.preventDefault();
        action();
    };
    // Arrow keys in here look around or move the slider, they do not change the scene on the map page
    const keepKeys = (e) => e.key.startsWith('Arrow') && e.stopPropagation();

    const unsupported = status === 'unsupported';
    const message = status && t(`map_page.walk_player.${status}`).replace('{n}', percent);

    return (
        <div className="absolute inset-0 bg-[#070a14]" onKeyDown={keepKeys}>
            <div
                ref={viewRef}
                tabIndex={0}
                role="application"
                aria-label={`${t(`map_page.walks.${walk}.alt`)} ${t('map_page.walk_player.keys')}`}
                onKeyDown={onViewKey}
                className="absolute inset-0 overflow-hidden touch-none select-none cursor-grab active:cursor-grabbing focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-mp-gold"
            >
                <canvas ref={canvasRef} className="block w-full h-full" />
                {/* Not display:none: some browsers then stop decoding */}
                <video ref={thereRef} muted playsInline preload="auto" aria-hidden="true" tabIndex={-1} className="absolute w-0.5 h-0.5 opacity-0 pointer-events-none" />
                <video ref={backRef} muted playsInline preload="auto" aria-hidden="true" tabIndex={-1} className="absolute w-0.5 h-0.5 opacity-0 pointer-events-none" />
            </div>
            <div className="absolute inset-x-0 bottom-0 p-3 pt-10 space-y-2 bg-gradient-to-t from-black/70 to-transparent pointer-events-none">
                <p role="status" className="text-sm text-white">{message || (!moving && place < 0.01 && t('map_page.walk_player.hint'))}</p>
                {!unsupported && (
                    <div className="flex flex-wrap items-center gap-2 pointer-events-auto">
                        <button
                            onClick={() => playerRef.current.walk('there')}
                            disabled={moving !== 'there' && place > 0.99}
                            className={`${BUTTON} bg-mp-gold border-mp-gold text-mp-darker font-medium`}
                        >
                            {moving === 'there' ? <Square size={14} className="fill-current" /> : <Play size={14} className="fill-current" />}
                            {t(moving === 'there' ? 'map_page.walk_player.stop' : 'map_page.walk_player.there')}
                        </button>
                        <button
                            onClick={() => playerRef.current.walk('back')}
                            disabled={moving !== 'back' && place < 0.01}
                            className={`${BUTTON} bg-mp-darker/80 border-white/30 text-neutral-100 hover:border-mp-gold hover:text-mp-gold`}
                        >
                            {moving === 'back' ? <Square size={14} className="fill-current" /> : <Undo2 size={14} />}
                            {t(moving === 'back' ? 'map_page.walk_player.stop' : 'map_page.walk_player.back')}
                        </button>
                        <input
                            type="range" min="0" max="1" step="0.004" value={place}
                            onChange={(e) => playerRef.current.seek(Number(e.target.value))}
                            aria-label={t('map_page.walk_player.place')}
                            className="flex-1 min-w-24 max-w-sm h-11 accent-mp-gold"
                        />
                    </div>
                )}
            </div>
        </div>
    );
};

export default WalkView;
