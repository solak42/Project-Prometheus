import { useMemo } from "react";
import { GitBranch, X } from "lucide-react";
import type { FamilyTreeNode, FamilyTreeResponse, SpeciesConfig } from "../types/simulation";
import { LIFE_STAGE_LABELS } from "../utils/mapColors";

interface FamilyTreeModalProps {
  open: boolean;
  tree: FamilyTreeResponse | null;
  speciesMap: Record<string, SpeciesConfig>;
  onSelectCitizenId: (citizenId: string) => void;
  onClose: () => void;
}

const ROW_FOR_RELATION: Record<string, number> = {
  Grandmother: 0,
  Grandfather: 0,
  Mother: 1,
  Father: 1,
  Self: 2,
  Partner: 2,
  Sibling: 2,
  Child: 3,
  "Child's Partner": 3,
  Grandchild: 4,
};

export function FamilyTreeModal({
  open,
  tree,
  speciesMap,
  onSelectCitizenId,
  onClose,
}: FamilyTreeModalProps) {
  const layout = useMemo(() => {
    if (!tree || tree.nodes.length === 0) return null;

    const rows = new Map<number, FamilyTreeNode[]>();
    for (const node of tree.nodes) {
      const r = ROW_FOR_RELATION[node.relation_to_root] ?? 2;
      const list = rows.get(r) ?? [];
      list.push(node);
      rows.set(r, list);
    }

    const sortedRowKeys = Array.from(rows.keys()).sort((a, b) => a - b);
    const cardW = 152;
    const cardH = 66;
    const gapX = 24;
    const gapY = 44;

    const maxCols = Math.max(1, ...sortedRowKeys.map((k) => rows.get(k)!.length));
    const width = Math.max(580, maxCols * (cardW + gapX) + 48);
    const height = Math.max(260, sortedRowKeys.length * (cardH + gapY) + 48);

    const positions = new Map<string, { x: number; y: number; node: FamilyTreeNode }>();
    sortedRowKeys.forEach((rk, rowIdx) => {
      const list = rows.get(rk)!;
      const rowWidth = list.length * cardW + (list.length - 1) * gapX;
      const startX = (width - rowWidth) / 2;
      const y = 24 + rowIdx * (cardH + gapY);
      list.forEach((node, colIdx) => {
        positions.set(node.id, { x: startX + colIdx * (cardW + gapX), y, node });
      });
    });

    const edges: Array<{ x1: number; y1: number; x2: number; y2: number; kind: "parent" | "partner" }> = [];
    const partnerSeen = new Set<string>();

    for (const { x, y, node } of positions.values()) {
      for (const pid of [node.mother_id, node.father_id]) {
        if (pid && positions.has(pid)) {
          const p = positions.get(pid)!;
          edges.push({
            x1: p.x + cardW / 2,
            y1: p.y + cardH,
            x2: x + cardW / 2,
            y2: y,
            kind: "parent",
          });
        }
      }
      if (node.partner_id && positions.has(node.partner_id)) {
        const pairKey = [node.id, node.partner_id].sort().join(":");
        if (!partnerSeen.has(pairKey)) {
          partnerSeen.add(pairKey);
          const pt = positions.get(node.partner_id)!;
          edges.push({
            x1: x + cardW / 2,
            y1: y + cardH / 2,
            x2: pt.x + cardW / 2,
            y2: pt.y + cardH / 2,
            kind: "partner",
          });
        }
      }
    }

    return { width, height, cardW, cardH, positions: Array.from(positions.values()), edges };
  }, [tree]);

  if (!open || !tree) return null;

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Family Tree Viewer">
      <div className="modal-card modal-xl">
        <div className="modal-header">
          <GitBranch size={17} className="text-violet" />
          <h3>
            GENEALOGY TREE{" "}
            {tree.family_surname
              ? `— ${(tree.family_surname.startsWith("House ") ? tree.family_surname : `House ${tree.family_surname}`).toUpperCase()}`
              : ""}
          </h3>
          <span className="panel-tag mono-value" style={{ marginLeft: "auto" }}>
            {tree.nodes.length} RECORDED SOULS
          </span>
          <button type="button" className="hud-icon-btn" onClick={onClose} aria-label="Close">
            <X size={14} />
          </button>
        </div>

        <p className="modal-body" style={{ marginBottom: 8 }}>
          Click any living or archived historical ancestor/descendant node to inspect their Soul Status Window.
        </p>

        {layout ? (
          <div className="family-tree-canvas-wrap">
            <svg width={layout.width} height={layout.height} className="family-tree-svg">
              {layout.edges.map((e, i) => (
                <line
                  key={i}
                  x1={e.x1}
                  y1={e.y1}
                  x2={e.x2}
                  y2={e.y2}
                  stroke={e.kind === "partner" ? "#FBBF24" : "#38BDF8"}
                  strokeOpacity={e.kind === "partner" ? 0.8 : 0.45}
                  strokeWidth={e.kind === "partner" ? 2 : 1.5}
                  strokeDasharray={e.kind === "partner" ? "4 3" : undefined}
                />
              ))}

              {layout.positions.map(({ x, y, node }) => {
                const sp = speciesMap[node.species_id];
                const isRoot = node.id === tree.root_id;
                const isDead = node.life_status === "deceased";
                return (
                  <g
                    key={node.id}
                    transform={`translate(${x}, ${y})`}
                    style={{ cursor: "pointer" }}
                    onClick={() => {
                      onSelectCitizenId(node.id);
                      onClose();
                    }}
                  >
                    <rect
                      width={layout.cardW}
                      height={layout.cardH}
                      rx={6}
                      fill={isDead ? "#121722" : "#0D1522"}
                      stroke={isRoot ? "#FBBF24" : isDead ? "#475569" : "#22D3EE"}
                      strokeWidth={isRoot ? 2 : 1}
                    />
                    <circle cx={13} cy={17} r={4.5} fill={sp?.color ?? "#A78BFA"} />
                    <text x={23} y={20} fill="#E2E8F0" fontSize={11.5} fontWeight={600}>
                      {node.name.length > 15 ? `${node.name.slice(0, 14)}…` : node.name}
                    </text>
                    <text
                      x={10}
                      y={37}
                      fill="#94A3B8"
                      fontSize={9.5}
                      fontFamily="monospace"
                    >
                      {node.relation_to_root.toUpperCase()} · GEN {node.generation} · LV.{node.level}
                    </text>
                    <text
                      x={10}
                      y={53}
                      fill={isDead ? "#F59E0B" : "#34D399"}
                      fontSize={9.5}
                      fontFamily="monospace"
                    >
                      {isDead ? "DECEASED" : LIFE_STAGE_LABELS[node.life_stage].toUpperCase()} ·{" "}
                      {node.class_designation.slice(0, 11)}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>
        ) : (
          <div className="empty-box">No genealogy data available for this soul yet.</div>
        )}
      </div>
    </div>
  );
}
