import React, { useState } from 'react';
import { getTypeKey } from '../utils/chapterType';
import { useLanguage } from '../context/LanguageContext';
import { Info, HelpCircle, List } from 'lucide-react';
import { glossary } from '../data/glossary';

const TYPE_COLORS = {
    arioso: 'text-mp-blue border-mp-blue',
    recitative: 'text-mp-red border-mp-red',
    chorale: 'text-mp-green border-mp-green',
    aria: 'text-mp-blue border-mp-blue',
    chorus: 'text-mp-gold border-mp-gold',
};

// Icon and `sources` translation key: where the text comes from
const SOURCES = {
    arioso: ['✍️', 'poetry'],
    recitative: ['📖', 'bible'],
    chorale: ['⛪', 'hymn'],
    aria: ['✍️', 'poetry'],
    chorus: ['👥', 'choir'],
};

const PlayerHeader = ({ currentChapter, details, onSourceClick, onPrevClick, onNextClick, onOpenChapters }) => {
    const { language, t } = useLanguage();
    const [showTooltip, setShowTooltip] = useState(false);

    if (!currentChapter) return null;

    const hasSourceData = details?.content?.original_source;

    // Data extraction
    const sceneLabel = currentChapter.scene_label?.[language];
    const speaker = currentChapter.speaker;
    const nbaNo = currentChapter.nba_no || currentChapter.id.replace('part_', '');
    const typeKey = getTypeKey(currentChapter.type);
    const glossaryText = glossary[typeKey][language];
    const typeLabel = t(`types.${typeKey}`);
    const typeColor = TYPE_COLORS[typeKey];
    const [sourceIcon, sourceKey] = SOURCES[typeKey];

    return (
        <header className="border-b border-mp-gold/30 pb-6 mb-8 relative z-20">
            {/* 1. SCENE LABEL (Eyebrow) */}
            {sceneLabel && (
                <div className="text-yellow-500/80 text-xs font-bold uppercase tracking-widest mb-2">
                    {sceneLabel}
                </div>
            )}

            {/* Main Title */}
            <h1 className="text-3xl font-serif text-mp-gold mb-4 tracking-wide font-light">
                {currentChapter?.title || details?.title || "Matthäus-Passion"}
            </h1>

            {/* Metadata Row */}
            <div className="flex flex-wrap items-center gap-4 md:gap-6 text-sm">

                {/* 2. SUBTYPE BADGE (with Glyph/Color) */}
                <div
                    className="relative group"
                    onMouseEnter={() => setShowTooltip(true)}
                    onMouseLeave={() => setShowTooltip(false)}
                    onClick={() => setShowTooltip(!showTooltip)}
                >
                    <div className={`flex items-center space-x-2 border px-3 py-1 rounded ${typeColor} bg-opacity-10 cursor-help hover:bg-white/5 transition-colors`}>
                        <span className="uppercase tracking-widest text-xs font-semibold">
                            {typeLabel}
                        </span>
                        {glossaryText && <HelpCircle size={12} className="opacity-50" />}
                    </div>

                    {/* Tooltip */}
                    {showTooltip && glossaryText && (
                        <div className="absolute top-full left-0 mt-2 w-64 p-3 bg-mp-darker border border-gray-700 rounded shadow-xl z-50 text-xs text-gray-300 leading-relaxed animate-fadeIn">
                            {glossaryText}
                            <div className="absolute -top-1 left-4 w-2 h-2 bg-mp-darker border-l border-t border-gray-700 transform rotate-45"></div>
                        </div>
                    )}
                </div>

                {/* 3. SPEAKER / INSTRUMENTATION */}
                {speaker && (
                    <div className="hidden md:flex items-center text-gray-400 font-serif italic">
                        <span className="text-mp-gold/50 mr-2">•</span>
                        {speaker}
                    </div>
                )}

                <div className="hidden md:block text-gray-600">|</div>

                {/* 4. NBA NUMBER */}
                <span className="text-gray-500 font-mono text-xs">
                    No. {nbaNo}
                </span>

                {/* Source Link */}
                <button
                    onClick={onSourceClick}
                    disabled={!hasSourceData}
                    className={`flex items-center space-x-2 group ${hasSourceData ? 'cursor-pointer hover:text-white transition-colors' : 'cursor-default text-gray-500'}`}
                >
                    <span
                        role="img"
                        aria-label={t(`sources.${sourceKey}`)}
                        title={t(`sources.${sourceKey}`)}
                        className="text-gray-400 group-hover:text-white transition-colors"
                    >
                        {sourceIcon}
                    </span>
                    {hasSourceData && (
                        <Info size={14} className="text-mp-gold opacity-50 group-hover:opacity-100 transition-opacity" />
                    )}
                </button>

                {/* Navigation controls */}
                <div className="flex items-center gap-1 ml-auto">
                    <button
                        onClick={onPrevClick}
                        className="p-1.5 bg-mp-dark border border-mp-darker hover:bg-mp-gold hover:text-mp-dark text-gray-400 rounded transition-colors"
                        title={t('ui.previous_chapter')}
                    >
                        &lt;
                    </button>
                    <button
                        onClick={onNextClick}
                        className="p-1.5 bg-mp-dark border border-mp-darker hover:bg-mp-gold hover:text-mp-dark text-gray-400 rounded transition-colors"
                        title={t('ui.next_chapter')}
                    >
                        &gt;
                    </button>
                    {onOpenChapters && (
                        <button
                            onClick={onOpenChapters}
                            className="p-1.5 bg-mp-dark border border-mp-darker hover:bg-mp-gold hover:text-mp-dark text-gray-400 rounded transition-colors ml-1"
                            title={t('ui.all_chapters')}
                            aria-label={t('ui.all_chapters')}
                        >
                            <List size={14} />
                        </button>
                    )}
                </div>
            </div>
        </header>
    );
};

export default PlayerHeader;
