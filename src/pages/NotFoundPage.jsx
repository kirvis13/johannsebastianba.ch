import React from 'react';
import { Link } from 'react-router-dom';
import { useLanguage } from '../context/LanguageContext';
import SEO from '../components/SEO';

const NotFoundPage = () => {
    const { t } = useLanguage();
    return (
        <div className="min-h-full flex flex-col items-center justify-center gap-6 p-6 text-center">
            <SEO title={t('not_found.title')} description={t('not_found.text')} noindex />
            <h1 className="text-3xl md:text-4xl font-serif text-mp-gold">{t('not_found.title')}</h1>
            <p className="text-neutral-400 max-w-md">{t('not_found.text')}</p>
            <div className="flex flex-wrap justify-center gap-6 text-mp-gold">
                <Link to="/" className="underline underline-offset-4 hover:text-white">{t('not_found.home')}</Link>
                <Link to="/play/kommt-ihr-toechter" className="underline underline-offset-4 hover:text-white">{t('not_found.start')}</Link>
            </div>
        </div>
    );
};

export default NotFoundPage;
