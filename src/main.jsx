import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import './index.css'
import App from './App.jsx'
import { preloadCurrentRoute } from './preload'
import { LanguageProvider } from './context/LanguageContext'
import { HelmetProvider } from 'react-helmet-async'
import { SpeedInsights } from '@vercel/speed-insights/react'
import { Analytics } from '@vercel/analytics/react'

const rootElement = document.getElementById('root')

const app = (
  <StrictMode>
    <LanguageProvider>
      <HelmetProvider>
        <BrowserRouter>
          <App />
          <SpeedInsights />
          <Analytics />
        </BrowserRouter>
      </HelmetProvider>
    </LanguageProvider>
  </StrictMode>
)

// The prerendered HTML is a browser snapshot for crawlers and first paint, not
// React server markup, so it is replaced rather than hydrated.
preloadCurrentRoute(window.location.pathname).then(() => {
  createRoot(rootElement).render(app)
})
