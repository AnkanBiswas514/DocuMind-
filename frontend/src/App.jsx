import { Routes, Route, Navigate } from 'react-router-dom';
import { Library } from './components/Library';
import { Workspace } from './components/Workspace';
import { Settings } from './components/Settings';
import { useUIStore } from './hooks/useUIStore';

function App() {
  const { reducedMotion } = useUIStore();

  return (
    <div className="app" data-reduced-motion={reducedMotion ? 'true' : 'false'}>
      <div className="ambient-bg" aria-hidden="true" />
      <Routes>
        <Route path="/" element={<Library />} />
        <Route path="/read/:documentId" element={<Workspace />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </div>
  );
}

export default App;