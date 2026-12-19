import { Award, GitBranch, Heart, TrendingUp, Users } from "lucide-react";
import type {
  LifeStageType,
  PopulationHistoryPoint,
  PopulationSummary,
  SpeciesConfig,
} from "../types/simulation";
import { LIFE_STAGE_LABELS, SKILL_RANK_COLORS } from "../utils/mapColors";

interface BloodlinesPanelProps {
  population: PopulationSummary;
  populationHistory: PopulationHistoryPoint[];
  speciesList: SpeciesConfig[];
}

const STAGE_ORDER: LifeStageType[] = [
  "infancy",
  "childhood",
  "adolescence",
  "adulthood",
  "elderhood",
];

const STAGE_COLORS: Record<LifeStageType, string> = {
  infancy: "#FDE047",
  childhood: "#34D399",
  adolescence: "#38BDF8",
  adulthood: "#A78BFA",
  elderhood: "#F59E0B",
};

export function BloodlinesPanel({
  population,
  populationHistory,
  speciesList,
}: BloodlinesPanelProps) {
  if (!population.awakened) {
    return (
      <div className="empty-box">
        No living lineages exist yet. Awaken the First Generation to observe families, generations,
        skills, and class awakenings emerge.
      </div>
    );
  }

  const sortedGens = Object.entries(population.generation_counts).sort(
    (a, b) => Number(a[0].replace("Gen ", "")) - Number(b[0].replace("Gen ", ""))
  );
  const sortedClasses = Object.entries(population.class_counts).sort((a, b) => b[1] - a[1]);
  const sortedSkills = Object.entries(population.skill_counts)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 8);

  return (
    <div className="bloodlines-panel">
      {/* Top KPI Cards */}
      <div className="bloodlines-kpi-grid mono-value">
        <div className="kpi-card">
          <span className="micro-label">LIVING / ARCHIVED</span>
          <span>
            <em className="text-emerald">{population.living}</em> /{" "}
            <em className="text-amber">{population.deceased}</em>
          </span>
        </div>
        <div className="kpi-card">
          <span className="micro-label">TOTAL BIRTHS</span>
          <span className="text-cyan">+{population.total_births}</span>
        </div>
        <div className="kpi-card">
          <span className="micro-label">ACTIVE FAMILIES</span>
          <span className="text-violet">{population.active_families}</span>
        </div>
        <div className="kpi-card">
          <span className="micro-label">MAX GENERATION</span>
          <span className="text-gold">GEN {population.max_generation}</span>
        </div>
        <div className="kpi-card">
          <span className="micro-label">AVG / MAX LEVEL</span>
          <span className="text-gold">
            {population.average_level.toFixed(1)} / LV.{population.highest_level}
          </span>
        </div>
        <div className="kpi-card">
          <span className="micro-label">TOP SKILL RANK</span>
          <span style={{ color: SKILL_RANK_COLORS[population.highest_skill_rank] ?? "#FBBF24" }}>
            RANK {population.highest_skill_rank}
          </span>
        </div>
      </div>

      {/* Population Growth Chart */}
      <div className="status-section">
        <div className="sub-section-title">
          <TrendingUp size={12} className="text-cyan" />
          <span>POPULATION GROWTH &amp; MORTALITY CURVE</span>
        </div>
        <PopulationGrowthChart history={populationHistory} />
      </div>

      {/* Life Stage Distribution */}
      <div className="status-section">
        <div className="sub-section-title">
          <Heart size={12} className="text-emerald" />
          <span>LIFE STAGE DISTRIBUTION</span>
        </div>
        <div className="species-bars">
          {STAGE_ORDER.map((stage) => {
            const cnt = population.life_stage_counts[stage] ?? 0;
            const pct = population.living > 0 ? (cnt / population.living) * 100 : 0;
            return (
              <div key={stage} className="species-bar-row">
                <span className="species-bar-name">
                  <span className="species-dot" style={{ backgroundColor: STAGE_COLORS[stage] }} />
                  {LIFE_STAGE_LABELS[stage]}
                </span>
                <div className="meter-track">
                  <div
                    className="meter-fill"
                    style={{ width: `${pct}%`, backgroundColor: STAGE_COLORS[stage] }}
                  />
                </div>
                <span className="mono-value species-bar-val">
                  {cnt} <em className="muted">({pct.toFixed(0)}%)</em>
                </span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Generation Distribution */}
      <div className="status-section">
        <div className="sub-section-title">
          <GitBranch size={12} className="text-gold" />
          <span>GENERATION BREAKDOWN</span>
        </div>
        <div className="affinity-chips mono-value">
          {sortedGens.map(([genLabel, cnt]) => (
            <span key={genLabel} className="affinity-chip top">
              {genLabel.toUpperCase()}: {cnt}
            </span>
          ))}
        </div>
      </div>

      {/* Species Distribution */}
      <div className="status-section">
        <div className="sub-section-title">
          <Users size={12} className="text-violet" />
          <span>SPECIES DEMOGRAPHICS</span>
        </div>
        <div className="species-bars">
          {speciesList.map((sp) => {
            const alive = population.species_living[sp.id] ?? 0;
            const dead = population.species_deceased[sp.id] ?? 0;
            if (alive === 0 && dead === 0) return null;
            const pct = population.living > 0 ? (alive / population.living) * 100 : 0;
            return (
              <div key={sp.id} className="species-bar-row">
                <span className="species-bar-name">
                  <span className="species-dot" style={{ backgroundColor: sp.color }} />
                  {sp.name}
                </span>
                <div className="meter-track">
                  <div className="meter-fill" style={{ width: `${pct}%`, backgroundColor: sp.color }} />
                </div>
                <span className="mono-value species-bar-val">
                  {alive}
                  {dead > 0 && <em className="muted"> (-{dead})</em>}
                </span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Class & Skill Distribution */}
      <div className="status-section">
        <div className="sub-section-title">
          <Award size={12} className="text-gold" />
          <span>AWAKENED CLASSES</span>
        </div>
        <div className="affinity-chips mono-value">
          {sortedClasses.map(([cls, cnt]) => (
            <span key={cls} className={`affinity-chip ${cls !== "Unawakened" ? "gold" : ""}`}>
              {cls.toUpperCase()}: {cnt}
            </span>
          ))}
        </div>
      </div>

      {sortedSkills.length > 0 && (
        <div className="status-section">
          <div className="sub-section-title">
            <span>ACTIVE SKILL PROFICIENCIES</span>
          </div>
          <div className="species-bars">
            {sortedSkills.map(([skillName, cnt]) => {
              const pct = population.living > 0 ? (cnt / population.living) * 100 : 0;
              return (
                <div key={skillName} className="species-bar-row">
                  <span className="species-bar-name">{skillName}</span>
                  <div className="meter-track">
                    <div className="meter-fill" style={{ width: `${pct}%`, backgroundColor: "#22D3EE" }} />
                  </div>
                  <span className="mono-value species-bar-val">{cnt}</span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

function PopulationGrowthChart({ history }: { history: PopulationHistoryPoint[] }) {
  if (history.length < 2) {
    return (
      <div className="empty-box" style={{ padding: 10 }}>
        Advance through seasonal cycles (90 ticks) or run Chronicle Mode to plot generational curves.
      </div>
    );
  }

  const w = 290;
  const h = 92;
  const pad = 10;
  const maxVal = Math.max(10, ...history.map((p) => Math.max(p.living, p.deceased, p.births)));

  const toPoints = (getter: (p: PopulationHistoryPoint) => number) =>
    history
      .map((p, idx) => {
        const x = pad + (idx / Math.max(1, history.length - 1)) * (w - pad * 2);
        const y = h - pad - (getter(p) / maxVal) * (h - pad * 2);
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");

  return (
    <div className="chart-box">
      <svg viewBox={`0 0 ${w} ${h}`} className="climate-svg">
        <line x1={pad} y1={h - pad} x2={w - pad} y2={h - pad} stroke="rgba(148,163,184,0.2)" />
        <polyline fill="none" stroke="#10B981" strokeWidth={2} points={toPoints((p) => p.living)} />
        <polyline fill="none" stroke="#22D3EE" strokeWidth={1.6} points={toPoints((p) => p.births)} />
        <polyline
          fill="none"
          stroke="#F59E0B"
          strokeWidth={1.4}
          strokeDasharray="3 2"
          points={toPoints((p) => p.deceased)}
        />
      </svg>
      <div className="chart-legend mono-value">
        <span className="text-emerald">● Living</span>
        <span className="text-cyan">● Births</span>
        <span className="text-amber">┄ Deceased</span>
      </div>
    </div>
  );
}
