/** Groups the detailed chapter types (e.g. "Recitativo_Chorus") under the key used in translations and glossary. */
export const getTypeKey = (type) => {
    const name = type?.toLowerCase() ?? '';
    if (name.includes('arioso')) return 'arioso';
    if (name.includes('recitativ')) return 'recitative';
    if (name.includes('choral')) return 'chorale';
    if (name.includes('aria')) return 'aria';
    return 'chorus';
};
