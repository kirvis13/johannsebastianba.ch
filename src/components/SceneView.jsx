import React, { useRef } from 'react';
import { useLanguage } from '../context/LanguageContext';
import { SCENE_SIZE, SCENE_VIEWS } from '../data/sceneViews';
import { useSize } from '../utils/useCamera';

const [WIDTH, HEIGHT] = SCENE_SIZE;

/** Full-frame oblique view of a scene with place names. The image fills the frame, cropping the sides if needed. */
const SceneView = ({ view }) => {
    const { t } = useLanguage();
    const svgRef = useRef(null);
    const size = useSize(svgRef);
    const { image, labels } = SCENE_VIEWS[view];
    const text = t(`map_page.scene_views.${view}`);
    const px = 1 / Math.max(size.width / WIDTH, size.height / HEIGHT);
    const halfWidth = (size.width * px) / 2;

    return (
        <svg
            ref={svgRef}
            className="absolute inset-0 w-full h-full bg-[#070a14]"
            viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
            preserveAspectRatio="xMidYMid slice"
            role="img"
            aria-label={text.alt}
        >
            <image href={image} width={WIDTH} height={HEIGHT} />
            {Object.entries(labels)
                .filter(([, [x]]) => Math.abs(x - WIDTH / 2) < halfWidth - 45 * px) // cropped away on narrow screens
                .map(([key, [x, y]]) => (
                    <text
                        key={key} x={x} y={y} textAnchor="middle" className="font-serif"
                        fontSize={14 * px} fill="#ffe9b0" stroke="#05070d" strokeOpacity={0.8} strokeWidth={3.5 * px} paintOrder="stroke"
                    >
                        {text.labels[key]}
                    </text>
                ))}
        </svg>
    );
};

export default SceneView;
