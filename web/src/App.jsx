import { lazy, Suspense, useEffect, useState } from 'react';
import { Splash, Tabs } from './components/ui';

const GlobalLive = lazy(() => import('./GlobalLive').then(m => ({ default: m.GlobalLive })));
const UsReplay = lazy(() => import('./UsReplay').then(m => ({ default: m.UsReplay })));

const initialMode = () => (new URLSearchParams(window.location.search).get('mode') === 'us' ? 'us' : 'global');

export function App() {
  const [mode, setMode] = useState(initialMode);
  useEffect(() => {
    const url = new URL(window.location.href);
    if (mode === 'global') url.searchParams.delete('mode'); else url.searchParams.set('mode', mode);
    window.history.replaceState(null, '', url);
  }, [mode]);
  const tabs = <Tabs mode={mode} onMode={setMode} />;
  return (
    <Suspense fallback={<Splash tabs={tabs}><div className="text-sm text-[var(--color-muted)]">Loading…</div></Splash>}>
      {mode === 'global' ? <GlobalLive tabs={tabs} /> : <UsReplay tabs={tabs} />}
    </Suspense>
  );
}
