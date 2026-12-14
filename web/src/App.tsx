import { lazy, Suspense, useEffect, useState } from 'react'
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

const tabs: { id: Workspace; label: string }[] = [
  { id: 'tank', label: 'Tank Calibrator' },
  { id: 'particle', label: 'Particle Motion' },
  { id: 'acidification', label: 'Acidification' },
]

function App() {
  const [active, setActive] = useState<Workspace>('tank')
  const [apiOnline, setApiOnline] = useState(false)

  useEffect(() => {
    let mounted = true
    const checkApi = async () => {
      try {
        const response = await fetch(`${API_BASE_URL}/health`)
        if (mounted) setApiOnline(response.ok)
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
        <div className="wordmark">
          MARIPHONY <span>PHYSICS</span>
        </div>

        <nav className="tabbar" aria-label="Workspaces" role="tablist">
          {tabs.map(({ id, label }) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={active === id}
              className="tab"
              onClick={() => setActive(id)}
            >
              {label}
            </button>
          ))}
        </nav>

        <div className={`status ${apiOnline ? 'status-online' : ''}`} role="status">
          <span className="status-dot" />
          <span>{apiOnline ? 'API online' : 'API offline'}</span>
        </div>
      </header>

      <main className="app-body">
        <Suspense
          fallback={
            <div className="state">
              <span className="spinner" />
              <span>Loading workspace</span>
            </div>
          }
        >
          {active === 'tank' && <TankCalibrator />}
          {active === 'particle' && <ParticleMotion />}
          {active === 'acidification' && <Acidification />}
        </Suspense>
      </main>
    </div>
  )
}

export default App
