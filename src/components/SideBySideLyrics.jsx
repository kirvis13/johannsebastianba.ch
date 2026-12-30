import React from 'react';

const toLines = (segment) => segment?.content?.trim().split('\n') ?? [];

const Column = ({ segment, lines, hasSpeaker, rows, className }) => (
    <div className="grid grid-rows-subgrid" style={{ gridRow: `span ${rows}` }}>
        {hasSpeaker && (
            <div className="text-mp-gold uppercase text-xs tracking-widest font-bold opacity-80 mb-2">
                {segment?.speaker}
            </div>
        )}
        {lines.map((line, i) => (
            <div key={i} className={className}>{line.trim() || '\u00a0'}</div>
        ))}
    </div>
);

/**
 * German text and translation next to each other. Both columns share their rows (subgrid),
 * so a line stays level with its translation when one of the two wraps.
 */
const SideBySideLyrics = ({ german, localized, germanClass, localizedClass }) => (
    <div className="space-y-4">
        {german.map((germanSegment, i) => {
            const localizedSegment = localized[i];
            const germanLines = toLines(germanSegment);
            const localizedLines = toLines(localizedSegment);
            const hasSpeaker = Boolean(germanSegment.speaker || localizedSegment?.speaker);
            const rows = Math.max(germanLines.length, localizedLines.length) + (hasSpeaker ? 1 : 0);
            return (
                <div key={i} className="grid grid-cols-2 gap-x-8">
                    <Column segment={germanSegment} lines={germanLines} hasSpeaker={hasSpeaker} rows={rows} className={germanClass} />
                    <Column segment={localizedSegment} lines={localizedLines} hasSpeaker={hasSpeaker} rows={rows} className={localizedClass} />
                </div>
            );
        })}
    </div>
);

export default SideBySideLyrics;
