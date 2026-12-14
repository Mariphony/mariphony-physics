import {
  Activity,
  Atom,
  AudioWaveform,
  Droplets,
  Waves,
} from 'lucide-react'
import { lazy, Suspense, useEffect, useState } from 'react'
import { Badge } from './components/ui/badge'
import { API_BASE_URL } from './lib/api'
import type { Workspace } from './types'

const TankCalibrator = lazy(() =>
  import('./components/workspaces/TankCalibrator').then((module) => ({
    default: module.TankCalibrator,
  })),
)
const ParticleMotion = lazy(() =>
  import('./components/workspaces/ParticleMotion').then((module) => ({
    default: module.ParticleMotion,
  })),
)
const Acidification = lazy(() =>
  import('./components/workspaces/Acidification').then((module) => ({
    default: module.Acidification,
  })),
)

const workspaces: {
  id: Workspace
  shortLabel: string
  icon: typeof Waves
}[] = [
  { id: 'tank', shortLabel: 'Tank modes', icon: Atom },
  { id: 'particle', shortLabel: 'Particle motion', icon: Activity },
  { id: 'acidification', shortLabel: 'Ocean acidification', icon: Droplets },
]

const workspaceInfo: Record<Workspace, { title: string; subtitle: string; index: string }> = {
  tank: {
    title: 'Tank artifact calibrator',
    subtitle: 'Map cavity modes before your next acoustic experiment.',
    index: '01 / CALIBRATION',
  },
  particle: {
    title: 'Particle motion explorer',
    subtitle: 'Resolve pressure and vector motion from near field to far field.',
    index: '02 / WAVE FIELD',
  },
  acidification: {
    title: 'Acidification acoustics',
    subtitle: 'Compare seawater absorption as ocean chemistry shifts.',
    index: '03 / OCEAN CHANGE',
  },
}

function App() {
  const [active, setActive] = useState<Workspace>('tank')
  const [apiOnline, setApiOnline] = useState(false)
  const info = workspaceInfo[active]

  useEffect(() => {
    let mounted = true
    const checkApi = async () => {
      try {
        const response = await fetch(`${API_BASE_URL}/health`)
        if (!response.ok) throw new Error(`Health check failed (${response.status})`)
        if (mounted) setApiOnline(true)
      } catch {
        if (mounted) setApiOnline(false)
      }
    }

    void checkApi()
    const interval = window.setInterval(() => void checkApi(), 10_000)
    return () => {
      mounted = false
      window.clearInterval(interval)
    }
  }, [])

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="#" aria-label="Mariphony workbench home">
          <span className="brand-mark"><AudioWaveform size={20} strokeWidth={1.8} /></span>
          <span className="brand-name">mariphony<span> / </span>physics</span>
        </a>
        <div className="topbar-divider" />
        <span className="topbar-context">OCEAN SOUND WORKBENCH</span>
        <nav className="workspace-nav" aria-label="Scientific workspaces" role="tablist">
          {workspaces.map(({ id, shortLabel, icon: Icon }) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={active === id}
              className={`nav-tab ${active === id ? 'nav-tab-active' : ''}`}
              onClick={() => setActive(id)}
            >
              <Icon size={15} strokeWidth={1.8} />
              <span>{shortLabel}</span>
            </button>
          ))}
        </nav>
        <div className="topbar-end">
          <Badge tone={apiOnline ? 'success' : 'amber'}>
            <span className={apiOnline ? 'status-dot' : 'status-dot status-dot-offline'} />
            {apiOnline ? 'API CONNECTED' : 'API OFFLINE'}
          </Badge>
        </div>
      </header>

      <main className="main-shell">
        <div className="workspace-intro">
          <div>
            <div className="eyebrow">{info.index}</div>
            <h1>{info.title}</h1>
            <p>{info.subtitle}</p>
          </div>
          <div className="intro-method">
            <Waves size={16} />
            <span>SI UNITS · SCIENTIFIC MODELS</span>
          </div>
        </div>

        <Suspense fallback={<div className="workspace-loading">Loading scientific workspace…</div>}>
          {active === 'tank' && <TankCalibrator />}
          {active === 'particle' && <ParticleMotion />}
          {active === 'acidification' && <Acidification />}
        </Suspense>
      </main>

      <footer className="app-footer">
        <span><span className="footer-led" /> MARIPHONY PHYSICS · 0.1.0</span>
        <span>MACKENZIE · FRANCOIS–GARRISON · KINSLER</span>
        <a href="http://127.0.0.1:8000/docs" target="_blank" rel="noreferrer">API REFERENCE ↗</a>
      </footer>
    </div>
  )
}

export default App
