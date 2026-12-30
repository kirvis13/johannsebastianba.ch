import React from 'react';
import { useLanguage } from '../context/LanguageContext';

const LoadError = ({ onRetry }) => {
    const { t } = useLanguage();
    return (
        <div role="alert" className="flex flex-col items-center justify-center gap-4 py-20 px-6 text-center text-gray-400">
            <p>{t('ui.load_error')}</p>
            <button
                onClick={onRetry}
                className="px-5 py-2 border border-mp-gold/50 text-mp-gold rounded hover:bg-mp-gold/10 transition-colors"
            >
                {t('ui.retry')}
            </button>
        </div>
    );
};

export default LoadError;
