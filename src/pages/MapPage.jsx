import React, { useEffect, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { ChevronLeft, ChevronRight, Footprints, Play } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import SEO from '../components/SEO';
import PassionMap from '../components/PassionMap';
import BachMap from '../components/BachMap';
import SceneView from '../components/SceneView';
import WalkView from '../components/WalkView';
import { PLACES, ROUTES, STOPS } from '../data/passionMap';
import { SCENE_VIEWS } from '../data/sceneViews';
import { WALKS } from '../data/walks';
import { BACH_PLACES, LAYER_COLORS, LEGEND_QUOTES } from '../data/bachMap';
import { SITE_URL } from '../config/project';
import { formatText } from '../utils/textFormatter';
import { titleToSlug } from '../utils/slugify';

const LegendLine = ({ dash, color = '#ffd75e' }) => (
    <svg width="34" height="8" aria-hidden="true" className="flex-shrink-0">
        <line x1="3" y1="4" x2="31" y2="4" stroke={color} strokeWidth="3" strokeLinecap="round" strokeDasharray={dash} />
    </svg>
);

const MapPage = ({ chapters: indexChapters = [] }) => {
    const { t } = useLanguage();
    const navigate = useNavigate();
    const [searchParams, setSearchParams] = useSearchParams();
    const [showTradition, setShowTradition] = useState(false);
    const [showEvidence, setShowEvidence] = useState(false);
    const [showOverview, setShowOverview] = useState(false);
    const [showBachView, setShowBachView] = useState(false);
    const [sceneMode, setSceneMode] = useState(null); // null = map, 'still' = oblique image, 'walk' = 360 degree video

    const [bachIndex, setBachIndex] = useState(null); // null = whole map
    const bachTextRef = useRef(null);
    const [bachLayers, setBachLayers] = useState({ route: true, other: false, wrong: false });

    const stop = STOPS.find((s) => String(s.id) === searchParams.get('scene')) || STOPS[0];
    const story = t('story_page.chapters').find((c) => c.id === stop.id);
    const text = t('map_page.stops')[stop.id - 1];
    const sceneText = stop.sceneView && t(`map_page.scene_views.${stop.sceneView}`);
    const walkText = stop.walk && t(`map_page.walks.${stop.walk}`);
    const inScene = Boolean(sceneMode === 'still' && stop.sceneView && !showBachView);
    const inWalk = Boolean(sceneMode === 'walk' && stop.walk && !showBachView);
    const onMap = !showBachView && !inScene && !inWalk;
    const legend = t('map_page.legend');
    const certainty = PLACES[stop.place].certainty;
    const listenChapter = indexChapters.find((c) => c.id === story.listen_link);

    const goTo = (id) => {
        if (id < 1 || id > STOPS.length) return;
        setShowOverview(false);
        setSceneMode(null);
        setShowBachView(false);
        setSearchParams({ scene: String(id) }, { replace: true });
    };

    const bachPlace = BACH_PLACES[bachIndex];
    const bachText = bachPlace && t('map_page.bach.places')[bachIndex];
    /** Selects a point on Seutter's map; the twelve scenes keep the map of the year 30 on the same stop. */
    const selectBach = (index) => {
        setBachIndex(index);
        const layer = BACH_PLACES[index]?.layer;
        if (layer === 'matthew') setSearchParams({ scene: String(index + 1) }, { replace: true });
        else if (layer) setBachLayers((layers) => ({ ...layers, [layer]: true }));
    };
    const toggleLayer = (layer) => {
        if (bachPlace?.layer === layer) setBachIndex(null);
        setBachLayers((layers) => ({ ...layers, [layer]: !layers[layer] }));
    };
    const bachNeighbour = (step) => {
        if (!bachPlace) return step > 0 ? 0 : -1;
        return BACH_PLACES[bachIndex + step]?.layer === bachPlace.layer ? bachIndex + step : -1;
    };
    const stepBach = (step) => {
        const next = bachNeighbour(step);
        if (next >= 0) selectBach(next);
    };
    const toggleBach = () => {
        // Opens on the scene the visitor is following, or on the introduction
        setBachIndex(searchParams.has('scene') ? stop.id - 1 : null);
        setShowBachView((v) => !v);
    };

    useEffect(() => {
        const onKey = (e) => {
            if (e.altKey || e.ctrlKey || e.metaKey) return;
            const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
            if (!step) return;
            if (showBachView) stepBach(step);
            else goTo(stop.id + step);
        };
        window.addEventListener('keydown', onKey);
        return () => window.removeEventListener('keydown', onKey);
    });

    const toggle = (label, pressed, onClick) => (
        <button
            onClick={onClick}
            aria-pressed={pressed}
            className={`px-3 py-1.5 rounded-full border text-xs transition-colors backdrop-blur-sm ${pressed
                ? 'bg-mp-gold text-mp-darker border-mp-gold font-medium'
                : 'bg-mp-darker/80 text-neutral-200 border-white/20 hover:border-mp-gold hover:text-mp-gold'}`}
        >
            {label}
        </button>
    );

    return (
        <div className="lg:h-full lg:flex bg-mp-darker text-neutral-200">
            <SEO
                title="Map of the Passion - Jerusalem around the year 30"
                description="Follow the Passion story of Matthew 26-27 on an interactive map of Jerusalem around the year 30, scene by scene, with Bach's music."
                image="/images/story/story_10.webp"
                schema={{
                    "@context": "https://schema.org",
                    "@type": "BreadcrumbList",
                    "itemListElement": [
                        { "@type": "ListItem", "position": 1, "name": "Home", "item": `${SITE_URL}/` },
                        { "@type": "ListItem", "position": 2, "name": "Map", "item": `${SITE_URL}/map` }
                    ]
                }}
            />

            {/* Map */}
            <div className="sticky top-0 z-10 h-[46vh] lg:relative lg:h-full lg:flex-1 min-w-0 overflow-hidden border-b lg:border-b-0 lg:border-r border-white/10">
                {showBachView ? (
                    <BachMap selected={bachIndex} layers={bachLayers} onSelect={selectBach} />
                ) : inScene ? (
                    <SceneView view={stop.sceneView} />
                ) : inWalk ? (
                    <WalkView walk={stop.walk} />
                ) : (
                    <PassionMap stop={stop} showTradition={showTradition} showOverview={showOverview} showEvidence={showEvidence} onSelect={goTo} />
                )}
                <div className={`absolute top-3 left-3 flex flex-wrap gap-2 ${showBachView ? 'right-14 sm:right-40' : 'right-3'}`}>
                    {!showBachView && stop.sceneView && toggle(sceneText.button, inScene, () => setSceneMode(inScene ? null : 'still'))}
                    {!showBachView && stop.walk && toggle(t('map_page.walk_player.open'), inWalk, () => setSceneMode(inWalk ? null : 'walk'))}
                    {onMap && toggle(t('map_page.toggle_overview'), showOverview, () => setShowOverview((v) => !v))}
                    {onMap && toggle(t('map_page.toggle_tradition'), showTradition, () => setShowTradition((v) => !v))}
                    {onMap && toggle(t('map_page.toggle_evidence'), showEvidence, () => setShowEvidence((v) => !v))}
                    {toggle(t('map_page.toggle_bach'), showBachView, toggleBach)}
                    {showBachView && toggle(t('map_page.bach.route'), bachLayers.route, () => toggleLayer('route'))}
                    {showBachView && toggle(t('map_page.bach.layers.other'), bachLayers.other, () => toggleLayer('other'))}
                    {showBachView && toggle(t('map_page.bach.layers.wrong'), bachLayers.wrong, () => toggleLayer('wrong'))}
                </div>
            </div>

            {/* Panel */}
            <aside className="lg:w-[400px] xl:w-[440px] flex-shrink-0 lg:overflow-y-auto px-6 py-6 space-y-6">
                <header>
                    <h1 className="text-2xl font-serif text-mp-gold">{t('map_page.title')}</h1>
                    <p className="text-sm text-neutral-400 mt-2 leading-relaxed">{t('map_page.intro')}</p>
                </header>

                {!showBachView && <nav aria-label={t('map_page.scenes_label')} className="grid grid-cols-6 gap-1.5">
                    {STOPS.map((s) => (
                        <button
                            key={s.id}
                            onClick={() => goTo(s.id)}
                            aria-current={s.id === stop.id ? 'step' : undefined}
                            aria-label={t('story_page.chapters').find((c) => c.id === s.id).title}
                            className={`h-9 rounded border text-sm font-serif transition-colors ${s.id === stop.id
                                ? 'bg-mp-gold border-mp-gold text-mp-darker font-bold'
                                : 'border-white/15 text-neutral-400 hover:border-mp-gold hover:text-mp-gold'}`}
                        >
                            {s.id}
                        </button>
                    ))}
                </nav>}

                {showBachView ? (
                    <>
                        <section ref={bachTextRef} aria-live="polite" className="space-y-4 scroll-mt-[calc(46vh+1rem)] lg:scroll-mt-6">
                            {bachPlace ? (
                                <>
                                    <div>
                                        <div className="text-sm" style={{ color: LAYER_COLORS[bachPlace.layer] }}>{t(`map_page.bach.layers.${bachPlace.layer}`)}</div>
                                        <h2 className="text-xl font-serif text-white mt-1">{bachPlace.layer === 'matthew' && `${bachPlace.mark}. `}{bachText.name}</h2>
                                        <div className="text-sm text-neutral-400 mt-1">
                                            {bachText.source || `${t('map_page.gospel')} ${stop.verses}`}, {t('map_page.bach.number').replace('{n}', bachPlace.number)}
                                        </div>
                                    </div>
                                    {bachText.quote && (
                                        <blockquote>
                                            <p lang="de" className="font-serif italic text-lg leading-snug text-neutral-100">„{LEGEND_QUOTES[bachIndex]}“</p>
                                            <p className="text-sm text-neutral-400 mt-1.5">{bachText.quote}</p>
                                        </blockquote>
                                    )}
                                    <p className="leading-relaxed text-neutral-300">{formatText(bachText.text)}</p>
                                    {bachText.now && (
                                        <div className="border-l-2 border-mp-gold/50 pl-4 text-sm leading-relaxed text-neutral-400">
                                            <strong className="block text-neutral-200 font-medium">{t('map_page.bach.now_label')}</strong>
                                            {formatText(bachText.now)}
                                        </div>
                                    )}
                                    <div className="flex items-center gap-2 pt-1">
                                        <button
                                            onClick={() => goTo(stop.id)}
                                            className="flex-1 px-4 py-2.5 rounded-full border border-mp-gold/40 bg-mp-gold/10 hover:bg-mp-gold/30 text-mp-gold text-sm transition-colors"
                                        >
                                            {t('map_page.bach.compare')}
                                        </button>
                                        <button onClick={() => stepBach(-1)} disabled={bachNeighbour(-1) < 0} aria-label={t('previous')} className="p-2.5 rounded-full border border-white/15 hover:border-mp-gold hover:text-mp-gold disabled:opacity-30 disabled:pointer-events-none">
                                            <ChevronLeft size={18} />
                                        </button>
                                        <button onClick={() => stepBach(1)} disabled={bachNeighbour(1) < 0} aria-label={t('next')} className="p-2.5 rounded-full border border-white/15 hover:border-mp-gold hover:text-mp-gold disabled:opacity-30 disabled:pointer-events-none">
                                            <ChevronRight size={18} />
                                        </button>
                                    </div>
                                </>
                            ) : (
                                <>
                                    <h2 className="text-xl font-serif text-mp-gold">{t('map_page.bach.title')}</h2>
                                    <p className="leading-relaxed text-neutral-300 whitespace-pre-line">{formatText(t('map_page.bach.text'))}</p>
                                </>
                            )}
                        </section>
                        {['matthew', 'other', 'wrong'].map((layer) => (
                            <nav key={layer} aria-label={t(`map_page.bach.layers.${layer}`)} className="border-t border-white/10 pt-5">
                                <h3 className="text-sm text-neutral-200 mb-2">{t(`map_page.bach.layers.${layer}`)}</h3>
                                <ul className="grid sm:grid-cols-2 gap-x-3">
                                    {BACH_PLACES.map((place, i) => place.layer === layer && (
                                        <li key={place.at.join()}>
                                            <button
                                                onClick={() => {
                                                    selectBach(i);
                                                    bachTextRef.current.scrollIntoView();
                                                }}
                                                aria-current={i === bachIndex ? 'true' : undefined}
                                                className={`w-full flex items-start gap-2 py-1.5 text-left text-sm transition-colors hover:text-mp-gold ${i === bachIndex ? 'text-mp-gold' : 'text-neutral-400'}`}
                                            >
                                                <span className="w-5 text-right flex-shrink-0" style={{ color: LAYER_COLORS[layer] }}>{place.mark}</span>
                                                {t('map_page.bach.places')[i].name}
                                            </button>
                                        </li>
                                    ))}
                                </ul>
                            </nav>
                        ))}
                        <div className="border-t border-white/10 pt-5 text-xs text-neutral-400 leading-relaxed space-y-3">
                            <p>{t('map_page.bach.route_note')}</p>
                            <p><strong className="block text-neutral-200 font-medium">{t('map_page.bach.language_title')}</strong>{t('map_page.bach.language_note')}</p>
                            <p>
                                {t('map_page.bach.credit')}{' '}
                                <a href="https://www.loc.gov/item/2010587005/" target="_blank" rel="noreferrer" className="underline hover:text-mp-gold">{t('map_page.bach.source_link')}</a>{' · '}
                                <a href="/images/map/seutter-1730.webp" target="_blank" rel="noreferrer" className="underline hover:text-mp-gold">{t('map_page.bach.enlarge')}</a>
                            </p>
                        </div>
                    </>
                ) : (
                    <section aria-live="polite" className="space-y-4">
                        <div>
                            <div className="text-sm italic font-serif text-mp-gold/80">{story.time_context}</div>
                            <h2 className="text-xl font-serif text-white mt-1">{story.title}</h2>
                            <div className="text-sm text-neutral-400 mt-1">{t('map_page.gospel')} {stop.verses}</div>
                        </div>
                        <p className="leading-relaxed text-neutral-300">{formatText(text.text)}</p>
                        <div className="border-l-2 border-mp-gold/50 pl-4 text-sm leading-relaxed text-neutral-400">
                            <strong className="block text-neutral-200 font-medium">{t(`map_page.certainty.${certainty}`)}</strong>
                            {text.why}
                        </div>
                        {sceneText && (
                            <figure className="space-y-2">
                                {!inScene && (
                                    <button onClick={() => setSceneMode('still')} className="block w-full overflow-hidden rounded-lg border border-white/15 hover:border-mp-gold transition-colors">
                                        <img src={SCENE_VIEWS[stop.sceneView].image} alt={sceneText.alt} width="1920" height="1080" loading="lazy" className="w-full h-auto" />
                                    </button>
                                )}
                                <figcaption className="text-xs leading-relaxed text-neutral-400">{sceneText.caption}</figcaption>
                            </figure>
                        )}
                        {walkText && (
                            <figure className="space-y-2">
                                {!inWalk && (
                                    <button onClick={() => setSceneMode('walk')} className="group relative block w-full overflow-hidden rounded-lg border border-white/15 hover:border-mp-gold transition-colors">
                                        <img src={WALKS[stop.walk].poster} alt={walkText.alt} width="960" height="540" loading="lazy" className="w-full h-auto" />
                                        <span className="absolute left-3 bottom-3 inline-flex items-center gap-2 px-4 py-2 rounded-full bg-mp-darker/85 border border-mp-gold/60 text-mp-gold text-sm group-hover:bg-mp-gold group-hover:text-mp-darker transition-colors">
                                            <Footprints size={16} />
                                            {t('map_page.walk_player.open')}
                                        </span>
                                    </button>
                                )}
                                <figcaption className="text-xs leading-relaxed text-neutral-400">{walkText.caption} {t('map_page.walk_player.size')}</figcaption>
                            </figure>
                        )}
                        {showTradition && text.tradition && (
                            <div className="border-l-2 border-[#a9c8ea]/60 pl-4 text-sm leading-relaxed text-neutral-400">
                                <strong className="block text-[#c6dcf4] font-medium">{t('map_page.tradition_label')}</strong>
                                {text.tradition}
                            </div>
                        )}
                        <div className="flex items-center gap-2 pt-1">
                            <button
                                onClick={() => listenChapter && navigate(`/play/${titleToSlug(listenChapter.title)}`)}
                                className="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-full border border-mp-gold/40 bg-mp-gold/10 hover:bg-mp-gold/30 text-mp-gold text-sm transition-colors"
                            >
                                <Play size={15} className="fill-current" />
                                {t('story_page.listen_button')}
                            </button>
                            <button onClick={() => goTo(stop.id - 1)} disabled={stop.id === 1} aria-label={t('previous')} className="p-2.5 rounded-full border border-white/15 hover:border-mp-gold hover:text-mp-gold disabled:opacity-30 disabled:pointer-events-none">
                                <ChevronLeft size={18} />
                            </button>
                            <button onClick={() => goTo(stop.id + 1)} disabled={stop.id === STOPS.length} aria-label={t('next')} className="p-2.5 rounded-full border border-white/15 hover:border-mp-gold hover:text-mp-gold disabled:opacity-30 disabled:pointer-events-none">
                                <ChevronRight size={18} />
                            </button>
                        </div>
                    </section>
                )}

                <section className="border-t border-white/10 pt-5 text-xs text-neutral-400 space-y-2">
                    {!showBachView && (
                        <>
                            <div className="flex items-center gap-3"><LegendLine />{legend.probable}</div>
                            <div className="flex items-center gap-3"><LegendLine dash="7 6" />{legend.uncertain}</div>
                            {ROUTES[stop.route]?.line === 'unknown' && <div className="flex items-center gap-3"><LegendLine dash="1 7" />{legend.unknown}</div>}
                            {showTradition && <div className="flex items-center gap-3"><LegendLine dash="7 6" color="#a9c8ea" />{legend.tradition}</div>}
                            <div className="flex items-center gap-3">
                                <span className="w-[34px] flex justify-center flex-shrink-0"><span className="w-5 h-5 rounded-full border border-dashed border-mp-gold/70 bg-mp-gold/15" /></span>
                                {legend.zone}
                            </div>
                            {showEvidence && (
                                <>
                                    <div className="flex items-center gap-3"><LegendLine color="#8fe08a" />{legend.excavated}</div>
                                    <div className="flex items-center gap-3"><LegendLine dash="2 6" color="#f1e9d6" />{legend.assumed}</div>
                                </>
                            )}
                            <p className="leading-relaxed pt-2">{legend.disclaimer}</p>
                        </>
                    )}
                    <details className="pt-1">
                        <summary className="cursor-pointer hover:text-mp-gold">{t('map_page.sources_title')}</summary>
                        <ul className="list-disc pl-4 mt-2 space-y-1.5 leading-relaxed">
                            {t('map_page.sources').map((source) => <li key={source}>{source}</li>)}
                            <li>
                                Produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018
                                provided under COPERNICUS by the European Union and ESA; all rights reserved. The organisations in charge
                                of the Copernicus programme by law or by delegation do not incur any liability for any use of the
                                Copernicus WorldDEM-30.
                            </li>
                            <li>
                                <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer" className="underline hover:text-mp-gold">© OpenStreetMap contributors</a> (ODbL)
                            </li>
                        </ul>
                    </details>
                </section>
            </aside>
        </div>
    );
};

export default MapPage;
