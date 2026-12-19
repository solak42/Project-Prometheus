import type { ClimateHistoryPoint } from "../types/simulation";

interface ClimateChartProps {
  history: ClimateHistoryPoint[];
}

export function ClimateChart({ history }: ClimateChartProps) {
  if (history.length < 2) {
    return (
      <div className="chart-placeholder">
        Advance across a season boundary (90 ticks) to populate multi-season thermal &amp; moisture curves.
      </div>
    );
  }

  const width = 276;
  const height = 84;
  const padX = 8;
  const padY = 8;
  const plotW = width - padX * 2;
  const plotH = height - padY * 2;

  const toPolyline = (values: number[]) =>
    values
      .map((val, idx) => {
        const x = padX + (idx / Math.max(1, values.length - 1)) * plotW;
        const clamped = Math.max(0, Math.min(1, val));
        const y = padY + (1 - clamped) * plotH;
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");

  const northPts = toPolyline(history.map((h) => h.north_temperature));
  const southPts = toPolyline(history.map((h) => h.south_temperature));
  const eqPts = toPolyline(history.map((h) => h.equator_temperature));
  const moistPts = toPolyline(history.map((h) => h.mean_moisture));

  return (
    <div className="climate-chart-wrap">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="climate-svg"
        role="img"
        aria-label="Seasonal temperature and moisture telemetry chart"
      >
        <line x1={padX} y1={padY} x2={width - padX} y2={padY} className="chart-grid" />
        <line
          x1={padX}
          y1={padY + plotH * 0.5}
          x2={width - padX}
          y2={padY + plotH * 0.5}
          className="chart-grid"
        />
        <line
          x1={padX}
          y1={height - padY}
          x2={width - padX}
          y2={height - padY}
          className="chart-grid"
        />

        <polyline points={moistPts} fill="none" stroke="#22D3EE" strokeWidth="1.4" opacity="0.65" />
        <polyline points={eqPts} fill="none" stroke="#10B981" strokeWidth="1.4" strokeDasharray="3 2" />
        <polyline points={northPts} fill="none" stroke="#F59E0B" strokeWidth="1.8" />
        <polyline points={southPts} fill="none" stroke="#38BDF8" strokeWidth="1.8" />
      </svg>

      <div className="chart-legend mono-value">
        <span><i style={{ background: "#F59E0B" }} />N-Temp</span>
        <span><i style={{ background: "#38BDF8" }} />S-Temp</span>
        <span><i style={{ background: "#10B981" }} />Eq</span>
        <span><i style={{ background: "#22D3EE" }} />Moist</span>
      </div>
    </div>
  );
}
