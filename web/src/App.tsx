import { useEffect, useState } from 'react'
import { BrowserRouter, Link, NavLink, Route, Routes } from 'react-router-dom'
import { Moon, Sun } from 'lucide-react'
import { Flap } from './components/Flap'
import { AnalysesPage } from './pages/Analyses'
import { NewAnalysisPage } from './pages/NewAnalysis'
import { AnalysisPage } from './pages/Analysis'
import { ComparePage } from './pages/Compare'

type Theme = 'light' | 'dark'

function initialTheme(): Theme {
  try {
    const saved = localStorage.getItem('vigie.theme')
    if (saved === 'light' || saved === 'dark') return saved
  } catch { /* stockage indisponible */ }
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(initialTheme)
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    try { localStorage.setItem('vigie.theme', theme) } catch { /* sans gravité */ }
  }, [theme])
  const next = theme === 'dark' ? 'light' : 'dark'
  return (
    <button className="theme-toggle" onClick={() => setTheme(next)} aria-label={next === 'dark' ? 'Passer en mode sombre' : 'Passer en mode clair'}>
      {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
    </button>
  )
}

function NotFound() {
  return (
    <main className="page">
      <h1 className="page-title">Page introuvable</h1>
      <p><Link to="/">Revenir au tableau des analyses</Link></p>
    </main>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <header className="topbar">
        <div className="topbar-inner">
          <Link to="/" className="brand" aria-label="Vigie, tableau des analyses">
            <Flap value="Vigie" size="sm" label="Vigie" />
          </Link>
          <nav className="nav" aria-label="Navigation principale">
            <NavLink to="/" end>Analyses</NavLink>
            <NavLink to="/nouvelle">Nouvelle<span className="hide-sm"> analyse</span></NavLink>
            <NavLink to="/comparer">Comparer</NavLink>
          </nav>
          <ThemeToggle />
        </div>
      </header>
      <Routes>
        <Route path="/" element={<AnalysesPage />} />
        <Route path="/nouvelle" element={<NewAnalysisPage />} />
        <Route path="/analyses/:id" element={<AnalysisPage />} />
        <Route path="/comparer" element={<ComparePage />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </BrowserRouter>
  )
}
