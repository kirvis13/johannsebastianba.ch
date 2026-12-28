import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { ChevronLeft, ChevronRight, Play } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import SEO from '../components/SEO';
import PassionMap from '../components/PassionMap';
import BachMap from '../components/BachMap';
import SceneView from '../components/SceneView';
import { PLACES, ROUTES, STOPS } from '../data/passionMap';
import { SCENE_VIEWS } from '../data/sceneViews';
import { BACH_PLACES } from '../data/bachMap';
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
    const [showSceneView, setShowSceneView] = useState(false);

    const [bachIndex, setBachIndex] = useState(null); // null = whole map

    const stop = STOPS.find((s) => String(s.id) === searchParams.get('scene')) || STOPS[0];
    const story = t('story_page.chapters').find((c) => c.id === stop.id);
    const text = t('map_page.stops')[stop.id - 1];
    const sceneText = stop.sceneView && t(`map_page.scene_views.${stop.sceneView}`);
    const inScene = Boolean(showSceneView && stop.sceneView && !showBachView);
    const onMap = !showBachView && !inScene;
    const legend = t('map_page.legend');
    const certainty = PLACES[stop.place].certainty;
    const listenChapter = indexChapters.find((c) => c.id === story.listen_link);

    const goTo = (id) => {
        if (id < 1 || id > STOPS.length) return;
        setShowOverview(false);
        setShowSceneView(false);
        setShowBachView(false);
        setSearchParams({ scene: String(id) }, { replace: true });
    };

    const bachPlace = BACH_PLACES[bachIndex];
    const bachTexts = t('map_page.bach.places');
    const stepBach = (step) => {
        const next = bachIndex === null ? (step > 0 ? 0 : -1) : bachIndex + step;
        if (BACH_PLACES[next]) setBachIndex(next);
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
                    <BachMap selected={bachIndex} onSelect={setBachIndex} />
                ) : inScene ? (
                    <SceneView view={stop.sceneView} />
                ) : (
                    <PassionMap stop={stop} showTradition={showTradition} showOverview={showOverview} showEvidence={showEvidence} onSelect={goTo} />
                )}
                <div className="absolute top-3 left-3 right-3 flex flex-wrap gap-2">
                    {!showBachView && stop.sceneView && toggle(sceneText.button, inScene, () => setShowSceneView((v) => !v))}
                    {onMap && toggle(t('map_page.toggle_overview'), showOverview, () => setShowOverview((v) => !v))}
                    {onMap && toggle(t('map_page.toggle_tradition'), showTradition, () => setShowTradition((v) => !v))}
                    {onMap && toggle(t('map_page.toggle_evidence'), showEvidence, () => setShowEvidence((v) => !v))}
                    {toggle(t('map_page.toggle_bach'), showBachView, () => { setBachIndex(null); setShowBachView((v) => !v); })}
                    {showBachView && bachPlace && toggle(t('map_page.bach.whole_map'), false, () => setBachIndex(null))}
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
                        <section aria-live="polite" className="space-y-4">
                            {bachPlace ? (
                                <>
                                    <div>
                                        <div className="text-sm italic font-serif text-mp-gold/80">{bachTexts[bachIndex].latin}</div>
                                        <h2 className="text-xl font-serif text-white mt-1">{bachIndex + 1}. {bachTexts[bachIndex].name}</h2>
                                        <div className={`text-sm mt-1 ${bachPlace.inMatthew ? 'text-mp-gold' : 'text-[#c6dcf4]'}`}>
                                            {t(bachPlace.inMatthew ? 'map_page.bach.in_matthew' : 'map_page.bach.not_in_matthew')}
                                        </div>
                                    </div>
                                    <p className="leading-relaxed text-neutral-300">{formatText(bachTexts[bachIndex].text)}</p>
                                    <div className="border-l-2 border-mp-gold/50 pl-4 text-sm leading-relaxed text-neutral-400">
                                        <strong className="block text-neutral-200 font-medium">{t('map_page.bach.now_label')}</strong>
                                        {formatText(bachTexts[bachIndex].now)}
                                    </div>
                                    <div className="flex items-center gap-2 pt-1">
                                        <button
                                            onClick={() => goTo(bachPlace.stop)}
                                            className="flex-1 px-4 py-2.5 rounded-full border border-mp-gold/40 bg-mp-gold/10 hover:bg-mp-gold/30 text-mp-gold text-sm transition-colors"
                                        >
                                            {t('map_page.bach.compare')}
                                        </button>
                                        <button onClick={() => stepBach(-1)} disabled={bachIndex === 0} aria-label={t('previous')} className="p-2.5 rounded-full border border-white/15 hover:border-mp-gold hover:text-mp-gold disabled:opacity-30 disabled:pointer-events-none">
                                            <ChevronLeft size={18} />
                                        </button>
                                        <button onClick={() => stepBach(1)} disabled={bachIndex === BACH_PLACES.length - 1} aria-label={t('next')} className="p-2.5 rounded-full border border-white/15 hover:border-mp-gold hover:text-mp-gold disabled:opacity-30 disabled:pointer-events-none">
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
                        <nav aria-label={t('map_page.bach.places_label')} className="border-t border-white/10 pt-5">
                            <h3 className="text-sm text-neutral-200 mb-2">{t('map_page.bach.places_label')}</h3>
                            <ol className="grid sm:grid-cols-2 gap-x-3">
                                {BACH_PLACES.map((place, i) => (
                                    <li key={place.key}>
                                        <button
                                            onClick={() => setBachIndex(i)}
                                            aria-current={i === bachIndex ? 'true' : undefined}
                                            className={`w-full flex items-start gap-2 py-1.5 text-left text-sm transition-colors hover:text-mp-gold ${i === bachIndex ? 'text-mp-gold' : 'text-neutral-400'}`}
                                        >
                                            <span className={`w-5 text-right flex-shrink-0 ${place.inMatthew ? 'text-mp-gold' : 'text-[#a9c8ea]'}`}>{i + 1}</span>
                                            {bachTexts[i].name}
                                        </button>
                                    </li>
                                ))}
                            </ol>
                            <p className="text-xs text-neutral-400 mt-3 leading-relaxed">{t('map_page.bach.legend')}</p>
                            <p className="text-xs text-neutral-400 mt-2">
                                {t('map_page.bach.credit')}{' '}
                                <a href="/images/map/adrichom-1584.webp" target="_blank" rel="noreferrer" className="underline hover:text-mp-gold">{t('map_page.bach.enlarge')}</a>
                            </p>
                        </nav>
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
                                    <button onClick={() => setShowSceneView(true)} className="block w-full overflow-hidden rounded-lg border border-white/15 hover:border-mp-gold transition-colors">
                                        <img src={SCENE_VIEWS[stop.sceneView].image} alt={sceneText.alt} width="1920" height="1080" loading="lazy" className="w-full h-auto" />
                                    </button>
                                )}
                                <figcaption className="text-xs leading-relaxed text-neutral-400">{sceneText.caption}</figcaption>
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
