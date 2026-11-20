// Shared layout pieces.

// Paper benchmark metrics - always displayed as reference
const PAPER_METRICS = {
  ap: 0.623,
  precision: 0.733,
  recall: 0.850,
  threshold: 0.00785,
  model: '1.02B ResidualNet'
};

function MetricBadge({ label, value, color = '#3987e5' }) {
  return (
    <span className="inline-flex items-center gap-1 rounded bg-[#0d1220] px-2 py-0.5 text-[11px] border border-[var(--color-border)]">
      <span className="text-[var(--color-muted)]">{label}</span>
      <span className="data-value font-semibold" style={{ color }}>{value}</span>
    </span>
  );
}

export function Logo() {
  return (
    <div className="flex items-center gap-2.5">
      <img src="/fire-icon.svg" alt="" className="h-6 w-6" />
      <div className="flex flex-col">
        <span className="text-sm font-semibold tracking-wide">Wildfire Onset Prediction</span>
        <span className="text-[10px] text-[var(--color-muted)]">ResidualNetwork · {PAPER_METRICS.model}</span>
      </div>
    </div>
  );
}

function MetricsHeader() {
  return (
    <div className="flex items-center gap-2 pr-4 border-r border-[var(--color-border)]">
      <span className="text-[10px] text-[var(--color-muted)] uppercase tracking-wider mr-1">Paper Benchmarks</span>
      <MetricBadge label="AP" value={PAPER_METRICS.ap.toFixed(3)} color="#3987e5" />
      <MetricBadge label="P" value={`${(PAPER_METRICS.precision * 100).toFixed(1)}%`} color="#22c55e" />
      <MetricBadge label="R" value={`${(PAPER_METRICS.recall * 100).toFixed(1)}%`} color="#f59e0b" />
      <span className="ml-1 text-[10px] text-[var(--color-muted)]">τ={PAPER_METRICS.threshold.toFixed(5)}</span>
    </div>
  );
}

export function Splash({ children, tabs }) {
  return (
    <div className="flex h-screen flex-col">
      {tabs && (
        <header className="flex h-14 shrink-0 items-center gap-6 border-b border-[var(--color-border)] bg-[var(--color-panel)] px-5">
          <Logo />
          <div className="flex-1" />
          <MetricsHeader />
          {tabs}
        </header>
      )}
      <div className="flex flex-1 flex-col items-center justify-center">{children}</div>
    </div>
  );
}

export function Tabs({ mode, onMode }) {
  const items = [['global', 'Global live forecast'], ['us', 'Western US · May 1 – Oct 31, 2023 · 88,129 5 km cell-days']];
  return (
    <nav className="flex gap-1 rounded-md bg-[#0d1220] p-1">
      {items.map(([k, label]) => (
        <button key={k} onClick={() => onMode(k)}
                className={`rounded px-3 py-1 text-xs transition-colors ${mode === k ? 'bg-[var(--color-accent)] text-white' : 'text-[var(--color-muted)] hover:text-white'}`}>
          {label}
        </button>
      ))}
    </nav>
  );
}

export function Section({ title, children, last }) {
  return (
    <section className={`px-4 py-3.5 ${last ? '' : 'border-b border-[var(--color-border)]'}`}>
      <h2 className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-[var(--color-muted)]">{title}</h2>
      {children}
    </section>
  );
}

export function Tile({ label, value, sub }) {
  const isPaperMetric = /(precision|recall|ap|average)/i.test(label);
  return (
    <div className="rounded-md border border-[var(--color-border)] bg-[#0d1220] p-2.5">
      <div className="flex items-center gap-1.5">
        <div className="text-[10px] uppercase tracking-wider text-[var(--color-muted)]">{label}</div>
        {isPaperMetric && <span className="text-[9px] text-[#3987e5]" title="Wilkins et al. 2024">★</span>}
      </div>
      <div className="data-value mt-0.5 text-lg font-semibold">{value}</div>
      {sub && <div className="text-[10px] leading-tight text-[var(--color-muted)]">{sub}</div>}
    </div>
  );
}
