import { useNavigate } from 'react-router-dom';
import { useUIStore } from '../hooks/useUIStore';

export function Settings() {
  const navigate = useNavigate();
  const { reducedMotion, toggleReducedMotion, dividerPosition, setDividerPosition } = useUIStore();

  return (
    <div className="settings glass-card" style={{
      maxWidth: '600px',
      margin: 'var(--space-8) auto',
      padding: 'var(--space-8)',
    }}>
      <header style={{ marginBottom: 'var(--space-8)' }}>
        <button
          onClick={() => navigate('/')}
          className="btn btn-ghost btn-icon"
          style={{ marginBottom: 'var(--space-4)' }}
          aria-label="Back to library"
        >
          ←
        </button>
        <h1 style={{ fontSize: '2rem', fontWeight: 700 }}>Settings</h1>
        <p style={{ color: 'var(--text-secondary)', marginTop: 'var(--space-2)' }}>
          Customize your DocuMind experience
        </p>
      </header>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-8)' }}>
        {/* Accessibility */}
        <section>
          <h2 style={{ fontSize: '1.125rem', fontWeight: 600, marginBottom: 'var(--space-4)', display: 'flex', alignItems: 'center', gap: 'var(--space-2)' }}>
            ♿ Accessibility
          </h2>

          <div className="setting-item glass" style={{
            padding: 'var(--space-4)',
            borderRadius: 'var(--radius-md)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
          }}>
            <div>
              <h3 style={{ fontWeight: 500 }}>Reduce Motion</h3>
              <p style={{ fontSize: '0.875rem', color: 'var(--text-secondary)', marginTop: '2px' }}>
                Disable animations and transitions. Overrides system preference.
              </p>
            </div>
            <label className="toggle-switch" style={{ position: 'relative', width: '56px', height: '32px' }}>
              <input
                type="checkbox"
                checked={reducedMotion}
                onChange={toggleReducedMotion}
                style={{ position: 'absolute', opacity: 0, width: 0, height: 0 }}
              />
              <span className="toggle-slider" style={{
                position: 'absolute',
                inset: 0,
                background: reducedMotion ? 'var(--accent-cyan)' : 'var(--glass-border)',
                borderRadius: 'var(--radius-full)',
                transition: 'background var(--transition-fast)',
                cursor: 'pointer',
              }}>
                <span style={{
                  position: 'absolute',
                  top: '3px',
                  left: reducedMotion ? '27px' : '3px',
                  width: '26px',
                  height: '26px',
                  background: 'white',
                  borderRadius: '50%',
                  boxShadow: 'var(--shadow-sm)',
                  transition: reducedMotion ? 'none' : 'left var(--transition-fast)',
                }} />
              </span>
            </label>
          </div>
        </section>

        {/* Interface */}
        <section>
          <h2 style={{ fontSize: '1.125rem', fontWeight: 600, marginBottom: 'var(--space-4)', display: 'flex', alignItems: 'center', gap: 'var(--space-2)' }}>
            🎨 Interface
          </h2>

          <div className="setting-item glass" style={{
            padding: 'var(--space-4)',
            borderRadius: 'var(--radius-md)',
          }}>
            <h3 style={{ fontWeight: 500, marginBottom: 'var(--space-3)' }}>Tutor Panel Width</h3>
            <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-4)' }}>
              <input
                type="range"
                min={20}
                max={80}
                value={dividerPosition}
                onChange={(e) => setDividerPosition(parseInt(e.target.value))}
                style={{ flex: 1, accentColor: 'var(--accent-cyan)' }}
              />
              <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--text-secondary)', minWidth: '50px' }}>
                {dividerPosition}%
              </span>
            </div>
            <p style={{ fontSize: '0.8125rem', color: 'var(--text-muted)', marginTop: 'var(--space-2)' }}>
              Drag the divider in the workspace to adjust, or use this slider.
            </p>
          </div>
        </section>

        {/* About */}
        <section>
          <h2 style={{ fontSize: '1.125rem', fontWeight: 600, marginBottom: 'var(--space-4)', display: 'flex', alignItems: 'center', gap: 'var(--space-2)' }}>
            ℹ️ About
          </h2>

          <div className="setting-item glass" style={{
            padding: 'var(--space-4)',
            borderRadius: 'var(--radius-md)',
          }}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 'var(--space-4)' }}>
              <div>
                <h4 style={{ fontWeight: 500, marginBottom: 'var(--space-2)', color: 'var(--text-secondary)' }}>Version</h4>
                <p style={{ fontFamily: 'var(--font-mono)' }}>1.0.0 (V1)</p>
              </div>
              <div>
                <h4 style={{ fontWeight: 500, marginBottom: 'var(--space-2)', color: 'var(--text-secondary)' }}>Architecture</h4>
                <p style={{ fontFamily: 'var(--font-mono)' }}>Local-first, single-user</p>
              </div>
              <div>
                <h4 style={{ fontWeight: 500, marginBottom: 'var(--space-2)', color: 'var(--text-secondary)' }}>Backend</h4>
                <p style={{ fontFamily: 'var(--font-mono)' }}>FastAPI + Python 3.11+</p>
              </div>
              <div>
                <h4 style={{ fontWeight: 500, marginBottom: 'var(--space-2)', color: 'var(--text-secondary)' }}>Frontend</h4>
                <p style={{ fontFamily: 'var(--font-mono)' }}>React 18 + Vite</p>
              </div>
            </div>
          </div>
        </section>

        {/* Known Limitations */}
        <section>
          <h2 style={{ fontSize: '1.125rem', fontWeight: 600, marginBottom: 'var(--space-4)', display: 'flex', alignItems: 'center', gap: 'var(--space-2)' }}>
            ⚠️ Known Limitations (V1)
          </h2>

          <div className="setting-item glass" style={{
            padding: 'var(--space-4)',
            borderRadius: 'var(--radius-md)',
          }}>
            <ul style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-2)', paddingLeft: 'var(--space-6)' }}>
              <li>No OCR for scanned PDFs — pages with low text layer are flagged</li>
              <li>No Chrome extension or third-party viewer integration</li>
              <li>No authentication — single-user local app only</li>
              <li>No flashcards, equation solver, voice, or multi-user features</li>
              <li>No cloud deployment configuration</li>
              <li>Highlight anchoring may shift slightly on re-render</li>
            </ul>
          </div>
        </section>

        {/* Keyboard Shortcuts */}
        <section>
          <h2 style={{ fontSize: '1.125rem', fontWeight: 600, marginBottom: 'var(--space-4)', display: 'flex', alignItems: 'center', gap: 'var(--space-2)' }}>
            ⌨️ Keyboard Shortcuts
          </h2>

          <div className="setting-item glass" style={{
            padding: 'var(--space-4)',
            borderRadius: 'var(--radius-md)',
          }}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 'var(--space-3)' }}>
              <Shortcut k="/" d="Focus search" />
              <Shortcut k="Ctrl+K" d="Focus tutor input" />
              <Shortcut k="Esc" d="Close toolbar/dropdown" />
              <Shortcut k="←/→" d="Previous/next page" />
              <Shortcut k="E" d="Explain selection" />
              <Shortcut k="A" d="Ask about selection" />
              <Shortcut k="L" d="Elaborate selection" />
              <Shortcut k="H" d="Highlight selection" />
              <Shortcut k="N" d="Add note to selection" />
              <Shortcut k="C" d="Copy selection" />
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}

function Shortcut({ k, d }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-3)', padding: 'var(--space-2)', background: 'var(--bg-base)', borderRadius: 'var(--radius-sm)' }}>
      <kbd style={{
        fontFamily: 'var(--font-mono)',
        fontSize: '0.75rem',
        padding: '2px 8px',
        background: 'var(--glass-bg)',
        border: '1px solid var(--glass-border)',
        borderRadius: 'var(--radius-sm)',
        color: 'var(--accent-cyan)',
      }}>
        {k}
      </kbd>
      <span style={{ fontSize: '0.875rem', color: 'var(--text-secondary)' }}>{d}</span>
    </div>
  );
}