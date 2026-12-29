import React, { useState, useEffect, useRef, useCallback, Suspense } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';

import Layout from './components/Layout';
import LoadError from './components/LoadError';
import { projectConfig } from './config/project';
import { componentMap } from './config/componentMap';
import { getChapters, loadChapters } from './utils/chapterData';
import { titleToSlug } from './utils/slugify';

const { ConcertPage, NotFoundPage } = componentMap;

// The chapter in the URL, or the first one
const initialChapter = (chapters) => {
  const slug = window.location.pathname.match(/^\/play\/([^/]+)/)?.[1];
  return chapters.find(c => titleToSlug(c.title) === slug) ?? chapters[0] ?? null;
};

function App() {
  const [chapters, setChapters] = useState(() => getChapters() ?? []);
  const [currentChapter, setCurrentChapter] = useState(() => initialChapter(getChapters() ?? []));
  const [loadFailed, setLoadFailed] = useState(false);
  const videoPlayerRef = useRef(null);

  // Normally preloaded in main.jsx; this covers a failed preload and retries
  const fetchChapters = useCallback(() => {
    loadChapters()
      .then(data => {
        setChapters(data);
        setCurrentChapter(current => current ?? initialChapter(data));
        setLoadFailed(false);
      })
      .catch(error => {
        console.error('Error loading chapters:', error);
        setLoadFailed(true);
      });
  }, []);

  useEffect(() => {
    if (chapters.length === 0) fetchChapters();
  }, [chapters.length, fetchChapters]);

  return (
    <Suspense fallback={<div className="min-h-screen bg-black flex items-center justify-center text-amber-500">Loading...</div>}>
      <Routes>
        <Route path="/" element={<Layout currentChapter={currentChapter} />}>
          <Route path="play" element={<Navigate to="/play/kommt-ihr-toechter" replace />} />
          {projectConfig.routes.filter(r => r.id !== 'concert').map(route => {
            const Component = componentMap[route.component];
            const isIndex = route.path === '/';

            return (
              <Route
                key={route.id}
                path={isIndex ? undefined : route.path}
                index={isIndex}
                element={
                  loadFailed && route.id === 'player'
                    ? <LoadError onRetry={fetchChapters} />
                    : <Component
                      chapters={chapters}
                      currentChapter={currentChapter}
                      setCurrentChapter={setCurrentChapter}
                      videoPlayerRef={videoPlayerRef}
                    />
                }
              />
            );
          })}
          <Route path="*" element={<NotFoundPage />} />
        </Route>

        {/* Standalone Route for Concert Mode (No Layout) */}
        <Route
          path="/concert"
          element={
            loadFailed
              ? <LoadError onRetry={fetchChapters} />
              : <ConcertPage
                chapters={chapters}
                currentChapter={currentChapter}
                setCurrentChapter={setCurrentChapter}
              />
          }
        />
      </Routes>
    </Suspense>
  );
}

export default App;
