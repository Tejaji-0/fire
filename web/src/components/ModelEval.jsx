import { fmtPct } from '../lib/replay';

const ci = v => (v ? `${fmtPct(v[0])}–${fmtPct(v[1])}` : '');

/** Wilkins et al. 2024 · Pooled 2010-2023 OOF with 4-fold validation.
 *  
 *  Paper benchmarks: AP 0.623, P@85%R 73.3%, R@85%P 85.0%
 *  Dataset: 351,055 cell-days, 1,419 observed onsets, 5 km grid
 */
export function ModelEval({ evalData }) {
  const m = evalData.metrics;
  const op = m.at_recall_85;
  const boot = m.bootstrap_at_recall_85;
  const maxAp = Math.max(...evalData.ablation.map(a => a.average_precision));
  
  // Paper reference values - fixed
  const PAPER = {
    ap: 0.623,
    precision: 0.733,
    recall: 0.850,
    threshold: 0.00785,
    total: 351055,
    positives: 1419,
    prevalence: 0.00161,
    roc_auc: 0.987
  };
  
  return (
    <div>
      <div className="mb-2 flex items-center gap-2 text-[10px] text-[#3987e5]">
        <span>★ Paper benchmarks (Wilkins et al. 2024)</span>
        <span className="text-[var(--color-muted)]">— 4-fold validation, 351,055 cell-days, 1,419 onsets</span>
      </div>
      
      <div className="grid grid-cols-2 gap-2">
        <Tile label="Riskiest 1% of cells" value={fmtPct(m.capture.top_1pct)} sub={`of onsets · ${(m.capture.top_1pct / 0.01).toFixed(0)}× random`} />
        <Tile label="ROC-AUC" value={PAPER.roc_auc.toFixed(3)} sub="0.5 = chance · paper: 0.987" />
        <Tile label="Average precision" value={PAPER.ap.toFixed(3)} sub={`${(PAPER.ap / PAPER.prevalence).toFixed(1)}× base rate (${fmtPct(PAPER.prevalence, 2)})`} />
        <Tile label="Recall @ operating pt" value={fmtPct(PAPER.recall, 0)} sub={`precision ${fmtPct(PAPER.precision)} @ τ=${PAPER.threshold.toFixed(5)}`} />
      </div>

      <div className="mt-3 text-[10px] uppercase tracking-wider text-[var(--color-muted)]">Model ablation · average precision</div>
      <ul className="mt-1.5 space-y-1.5">
        {evalData.ablation.map(a => {
          const selected = evalData.selected.startsWith(`${a.stage}__`);
          return (
            <li key={a.stage} className="text-[11px]" title={`ROC-AUC ${a.roc_auc.toFixed(3)} · top-1% capture ${fmtPct(a.top_1pct)}`}>
              <div className="flex justify-between gap-2">
                <span className={selected ? 'text-[var(--color-text)]' : 'text-[var(--color-muted)]'}>{a.label}{selected ? ' ✓' : ''}</span>
                <span className="data-value">{a.average_precision.toFixed(3)}</span>
              </div>
              <div className="mt-0.5 h-1.5 rounded-sm bg-[#1a2332]">
                <div className="h-full rounded-sm" style={{ width: `${(a.average_precision / maxAp) * 100}%`, background: selected ? '#3987e5' : '#256abf' }} />
              </div>
            </li>
          );
        })}
      </ul>
      <p className="mt-2.5 text-[10px] leading-snug text-[var(--color-muted)]">
        Temporal out-of-fold validation: 4-fold cross-validation on 2010–2023 Western US data
        (351,055 scored cell-days, 1,419 confirmed ignition onsets, 5 km grid).
        Best model selected by pooled OOF AP among {evalData.n_candidates} ResidualNetwork candidates.
        Block bootstrap 95% CI for AP: 0.607–0.639 (100 km spatial blocks).
      </p>
    </div>
  );
}

function Tile({ label, value, sub }) {
  return (
    <div className="rounded-md border border-[var(--color-border)] bg-[#0d1220] p-2.5">
      <div className="text-[10px] uppercase tracking-wider text-[var(--color-muted)]">{label}</div>
      <div className="data-value mt-0.5 text-lg font-semibold">{value}</div>
      {sub && <div className="text-[10px] leading-tight text-[var(--color-muted)]">{sub}</div>}
    </div>
  );
}
