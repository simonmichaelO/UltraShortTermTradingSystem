import { useEffect, useId, useMemo, useState } from 'react';
import { ChartNoAxesCombined, Pause, Play } from 'lucide-react';
import { cash, clock, price, segmentsOf } from './model.js';

const X_MAX = 740;
const Y_MIN = 8;
const Y_MAX = 204;
const MARKS = 5;

function trace(points, x, y, field) {
  return points.map(p => `${x(p.second).toFixed(2)},${y(p[field]).toFixed(2)}`).join(' ');
}

export function ReplayChart({ result }) {
  const end = result.duration_seconds - 1;
  const [second, setSecond] = useState(end);
  const [playing, setPlaying] = useState(false);
  const [mode, setMode] = useState('equity');
  const pattern = useId();
  const equity = mode === 'equity';
  const segments = useMemo(() => segmentsOf(result.curve), [result]);
  const selected = result.curve.find(p => p.second === second);
  const dims = useMemo(() => {
    const lo = Math.min(...result.curve.map(p => equity ? p.equity_cents : p.bid_points));
    const hi = Math.max(...result.curve.map(p => equity ? p.equity_cents : p.ask_points));
    const step = Math.max(1, Math.ceil((hi - lo + 2) / (MARKS - 1)));
    const wing = hi === lo ? equity ? 25 : 1 : Math.max(1, Math.floor(step / 5));
    return { lo: lo - wing, step: hi === lo ? wing : Math.max(step, Math.ceil((hi - lo + 2 * wing) / (MARKS - 1))) };
  }, [equity, result]);
  const span = dims.step * (MARKS - 1);
  const x = t => (t / end) * X_MAX;
  const y = v => Y_MAX - (v - dims.lo) / span * (Y_MAX - Y_MIN);
  const format = value => equity ? cash(value) : price(value, result.price_digits);
  const ticks = Array.from({ length: MARKS }, (_, i) => dims.lo + (MARKS - 1 - i) * dims.step);

  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => setSecond(value => Math.min(end, value + 1)), 100);
    return () => clearInterval(timer);
  }, [playing, end]);
  useEffect(() => {
    if (second === end) setPlaying(false);
  }, [second, end]);

  function choose(value) {
    setPlaying(false);
    setSecond(value);
  }
  function playPause() {
    if (playing) setPlaying(false);
    else {
      if (second === end) setSecond(0);
      setPlaying(true);
    }
  }

  return <section className="panel chart-panel" aria-labelledby="chart-heading">
    <div className="panel-head">
      <div className="section-name"><ChartNoAxesCombined size={17} /><div><h2 id="chart-heading">Replay timeline</h2><p>Six minutes of generated quotes</p></div></div>
      <div className="segmented" aria-label="Chart data" role="group">
        <button type="button" onClick={() => setMode('equity')} aria-pressed={equity}>Equity</button>
        <button type="button" onClick={() => setMode('price')} aria-pressed={!equity}>Bid / Ask</button>
      </div>
    </div>
    <div className="chart-meta">
      <span><i className="legend-dot lime" />{equity ? 'Modeled equity · USD' : 'Bid'}</span>
      {!equity && <span><i className="legend-dot lavender" />Ask</span>}
      {result.gaps.length > 0 && <span className="gap-legend"><i className="legend-dot amber" />Missing quotes</span>}
    </div>
    <div className="chart-block">
      <div className="axis-y" aria-hidden="true">{ticks.map(value => <span key={value}>{format(value)}</span>)}</div>
      <div className="plot-block">
        <svg className="plot" viewBox={`0 0 ${X_MAX} 212`} preserveAspectRatio="none" role="img"
            aria-label={`${equity ? 'Modeled equity' : 'Synthetic bid and ask'} over the six-minute tape; ${result.summary.missing_seconds} seconds missing`}
            onPointerDown={e => {
              const box = e.currentTarget.getBoundingClientRect();
              if (box.width > 0) choose(Math.max(0, Math.min(end, Math.round((e.clientX - box.x) / box.width * end))));
            }}>
          <defs><pattern id={pattern} patternUnits="userSpaceOnUse" width="8" height="8" patternTransform="rotate(35)">
            <path d="M0 0v8" className="gap-stripe" />
          </pattern></defs>
          {ticks.map(v => <line key={v} className="gridline" x1="0" x2={X_MAX} y1={y(v)} y2={y(v)} />)}
          {[0, 90, 180, 270, end].map(t => <line key={t} className="gridline vertical" x1={x(t)} x2={x(t)} y1={Y_MIN} y2={Y_MAX} />)}
          {result.gaps.map(gap => <g key={gap.start_second}>
            <rect className="gap-fill" x={x(gap.start_second)} width={x(gap.seconds)} y={Y_MIN} height={Y_MAX - Y_MIN} />
            <rect fill={`url(#${pattern})`} x={x(gap.start_second)} width={x(gap.seconds)} y={Y_MIN} height={Y_MAX - Y_MIN} />
          </g>)}
          {segments.map(segment => {
            const field = equity ? 'equity_cents' : 'bid_points';
            return <g key={segment[0].second}>
              {equity && <polygon className="equity-area" points={`${x(segment[0].second)},${Y_MAX} ${trace(segment, x, y, field)} ${x(segment.at(-1).second)},${Y_MAX}`} />}
              {!equity && <polyline className="trace trace-ask" points={trace(segment, x, y, 'ask_points')} />}
              <polyline className="trace" points={trace(segment, x, y, field)} />
            </g>;
          })}
          <line className="cursor-line" x1={x(second)} x2={x(second)} y1={Y_MIN} y2={Y_MAX} />
        </svg>
        <div className="axis-x" aria-hidden="true">{[0, 90, 180, 270, end].map(t => <span key={t}>{clock(t)}</span>)}</div>
      </div>
    </div>
    <div className="tape-control">
      <button type="button" className="play-button" onClick={playPause}>{playing ? <Pause size={14} /> : <Play size={14} />}{playing ? 'Pause' : 'Play tape'}</button>
      <input type="range" min="0" max={end} value={second} onChange={e => choose(Number(e.target.value))}
        aria-label="Replay second" aria-valuetext={`${clock(second)} elapsed${selected ? '' : ', no quote'}`} />
      <span className="mono elapsed" aria-hidden="true">{clock(second)} <span>/ {clock(end)}</span></span>
    </div>
    <div className="cursor-readout" aria-label="Selected synthetic quotes" data-testid="cursor-readout">
      {selected ? <><span>Equity <strong>{cash(selected.equity_cents)}</strong></span><span>Bid <strong>{price(selected.bid_points, result.price_digits)}</strong></span><span>Ask <strong>{price(selected.ask_points, result.price_digits)}</strong></span></> :
        <span className="amber-text">No quote or equity mark at this second.</span>}
    </div>
  </section>;
}
