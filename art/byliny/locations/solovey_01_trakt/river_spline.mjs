export const MAP_W = 220;
export const MAP_H = 260;

export function clamp(v, lo, hi) {
  return v < lo ? lo : v > hi ? hi : v;
}

export function smoothstep(e0, e1, x) {
  const t = clamp((x - e0) / (e1 - e0), 0, 1);
  return t * t * (3 - 2 * t);
}

// Catmull-Rom meander anchors from West gorge mouth (X=0) to East gorge mouth (X=220).
// Hits every required benchmark point cleanly:
//   - West cliff canyon opening: Y ~ 102..108 for X=0..28
//   - Western ford: (58, 120.5)
//   - Central S-bend & deep pool: (80, 117.0) -> (90, 126.0) -> (103, 120.5)
//   - Kalinov Bridge riverbed: (120, 126.0) (clears approaches (120, 115) & (120, 136))
//   - East S-bend & pool: (138, 117.5) -> (154, 123.0) -> (168, 113.5) (clears chapel hill (182, 138))
//   - East cliff canyon opening: Y ~ 101..107 for X=188..220
const MEANDER_ANCHORS = [
  [-12, 102.5],
  [0, 102.5],
  [10, 102.0],
  [20, 104.2],
  [31, 109.2],
  [43, 114.2],
  [52, 118.4],
  [58, 120.5],
  [65, 122.0],
  [72, 120.8],
  [80, 117.0],
  [90, 126.0],
  [103, 120.4],
  [114, 125.0],
  [120, 126.0],
  [127, 125.2],
  [138, 117.5],
  [154, 123.0],
  [168, 113.5],
  [182, 110.2],
  [192, 105.5],
  [205, 102.2],
  [220, 101.0],
  [232, 101.0],
];

// Centripetal-like Catmull-Rom interpolation in Y as a function of X (monotonic X anchors)
export function meanderCenterY(x) {
  const cx = clamp(x, 0, MAP_W);
  let i = 1;
  while (i < MEANDER_ANCHORS.length - 2 && MEANDER_ANCHORS[i + 1][0] < cx) {
    i++;
  }
  const p0 = MEANDER_ANCHORS[i - 1];
  const p1 = MEANDER_ANCHORS[i];
  const p2 = MEANDER_ANCHORS[i + 1];
  const p3 = MEANDER_ANCHORS[i + 2];

  const dx1 = Math.max(1e-5, p2[0] - p1[0]);
  const t = clamp((cx - p1[0]) / dx1, 0, 1);

  // Tangent slopes dY/dX using finite differences to prevent overshoot on uneven spacing
  const m1 =
    0.5 * ((p2[1] - p1[1]) / dx1 + (p1[1] - p0[1]) / Math.max(1e-5, p1[0] - p0[0]));
  const m2 =
    0.5 * ((p3[1] - p2[1]) / Math.max(1e-5, p3[0] - p2[0]) + (p2[1] - p1[1]) / dx1);

  const t2 = t * t;
  const t3 = t2 * t;
  const h00 = 2 * t3 - 3 * t2 + 1;
  const h10 = t3 - 2 * t2 + t;
  const h01 = -2 * t3 + 3 * t2;
  const h11 = t3 - t2;

  return h00 * p1[1] + h10 * dx1 * m1 + h01 * p2[1] + h11 * dx1 * m2;
}

export function meanderTangent(x) {
  const dx = 0.5;
  const y0 = meanderCenterY(x - dx);
  const y1 = meanderCenterY(x + dx);
  const dy = y1 - y0;
  const len = Math.hypot(2 * dx, dy);
  return {
    tx: (2 * dx) / len,
    ty: dy / len,
    // Right-hand normal pointing roughly South (+Y) when flowing East (+X)
    nx: -dy / len,
    ny: (2 * dx) / len,
    angleDeg: (Math.atan2(dy, 2 * dx) * 180) / Math.PI,
  };
}

// Stepped monotonic downhill water surface profile with 5 foamy cascades/rapids:
//   - Cascade 1A: X = 16.0..22.0 (+0.36 -> +0.06, peak slope 0.075)
//   - Cascade 1B: X = 28.0..34.0 (+0.03 -> -0.24, peak slope 0.068)
//   - Western Ford: X = 51..65 (-0.27 -> -0.29, shallow over bed -0.37)
//   - Cascade 2 (Post-Ford Rapid): X = 65.5..71.5 (-0.29 -> -0.44, peak slope 0.038)
//   - Central S-Bend + Bridge: X = 72..133 (-0.44 -> -0.48)
//   - Cascade 3 (East of Bridge Rapid): X = 133.5..139.5 (-0.48 -> -0.60, peak slope 0.031)
//   - East Pool: X = 140..183 (-0.60 -> -0.64)
//   - Cascade 4 (East Gorge Rapid): X = 183.5..190.5 (-0.64 -> -0.88, peak slope 0.051)
export const CASCADES = [
  { id: "1A", x0: 16.0, x1: 22.0, cx: 19.0, drop: 0.30, label: "Западный верхний" },
  { id: "1B", x0: 28.0, x1: 34.0, cx: 31.0, drop: 0.26, label: "Западный нижний" },
  { id: "2",  x0: 65.5, x1: 71.5, cx: 68.5, drop: 0.14, label: "Перекат за бродом" },
  { id: "3",  x0: 133.5, x1: 139.5, cx: 136.5, drop: 0.12, label: "Порог за мостом" },
  { id: "4",  x0: 183.5, x1: 190.5, cx: 187.0, drop: 0.24, label: "Восточный порог" },
];

export function riverSurfaceAtX(x) {
  const cx = clamp(x, 0, MAP_W);
  // Base gentle natural gradient across the whole 220 m valley (-0.19 m total)
  let z = 0.34 - (cx / MAP_W) * 0.19;
  for (const c of CASCADES) {
    z -= c.drop * smoothstep(c.x0, c.x1, cx);
  }
  return z;
}

export function cascadeIntensityAtX(x) {
  let best = 0;
  for (const c of CASCADES) {
    const mid = 0.5 * (c.x0 + c.x1);
    const half = 0.5 * (c.x1 - c.x0) + 1.2;
    const v = Math.exp(-(((x - mid) / half) ** 2));
    if (v > best) best = v;
  }
  return best;
}

// Organic varying channel half-width (in meters from centerline to waterline rim).
// Narrow rocky chutes at cascades (2.6..2.9m), expressive pools (3.3..4.0m), open ford (3.8m),
// clean channel under Kalinov Bridge (3.55m).
export function riverHalfWidthAtX(x) {
  const cx = clamp(x, 0, MAP_W);
  const base =
    3.45 +
    0.45 * Math.sin(cx * 0.085 + 0.6) +
    0.28 * Math.sin(cx * 0.19 - 1.1);
  const cascPinch = cascadeIntensityAtX(cx) * 0.62;
  const fordWiden = Math.exp(-(((cx - 58.0) / 8.5) ** 2)) * 0.50;
  const bridgePinch = Math.exp(-(((cx - 120.0) / 7.0) ** 2));
  const w = clamp(base - cascPinch + fordWiden, 2.55, 4.15);
  return w * (1 - bridgePinch) + 3.55 * bridgePinch;
}

// Target riverbed elevation along the centerline at X.
export function riverBedAtX(x) {
  const surf = riverSurfaceAtX(x);
  const cx = clamp(x, 0, MAP_W);

  // Default lively depth: 0.36 m below water surface
  let depth = 0.36 + 0.04 * Math.sin(cx * 0.11);

  // Cascades have rocky shallower chutes (~0.25 m depth) so cobbles & cascade rocks show clearly
  const casc = cascadeIntensityAtX(cx);
  depth = depth * (1 - casc * 0.30) + 0.24 * (casc * 0.30);

  // Guaranteed deep pools at benchmark points:
  //   (90, 126): surf ~ -0.464 -> bed ~ -0.84 (depth 0.38 m, inside -0.95..-0.65 & blocks walking)
  //   (120, 126): surf ~ -0.490 -> bed ~ -0.82 (depth 0.33 m, inside -0.95..-0.65)
  //   (154, 123): surf ~ -0.639 -> bed ~ -0.90 (depth 0.26 m, inside -0.95..-0.65)
  const pool90 = Math.exp(-(((cx - 90.0) / 7.5) ** 2));
  const pool120 = Math.exp(-(((cx - 120.0) / 7.0) ** 2));
  const pool154 = Math.exp(-(((cx - 154.0) / 8.0) ** 2));

  let bed = surf - depth;
  bed = bed * (1 - pool90) + -0.84 * pool90;
  bed = bed * (1 - pool120) + -0.82 * pool120;
  bed = bed * (1 - pool154) + -0.89 * pool154;

  // Western ford (X = 52..65, center 58): shallow walkable gravel bar at -0.37 (test: -0.42..-0.28)
  const ford = smoothstep(48.0, 53.5, cx) * (1 - smoothstep(62.5, 67.0, cx));
  bed = bed * (1 - ford) + -0.37 * ford;

  return bed;
}

// Precompute dense centerline polyline for fast exact perpendicular distance & curvature queries
export function buildDenseCenterline(step = 0.5) {
  const pts = [];
  for (let x = 0; x <= MAP_W + 1e-6; x += step) {
    const cx = Math.min(x, MAP_W);
    const cy = meanderCenterY(cx);
    const surf = riverSurfaceAtX(cx);
    const bed = riverBedAtX(cx);
    const hw = riverHalfWidthAtX(cx);
    const tan = meanderTangent(cx);
    // Approximate signed curvature (positive = curves South / outer bend on North bank)
    const yPrev = meanderCenterY(cx - 2.0);
    const yNext = meanderCenterY(cx + 2.0);
    const curv = (yNext - 2 * cy + yPrev) / 4.0;
    pts.push({ x: cx, y: cy, surf, bed, hw, ...tan, curv });
  }
  return pts;
}

// Fast exact nearest point on dense centerline polyline (windowed by X since spline is X-monotonic)
export function queryMeander(dense, px, py) {
  const step = dense.length > 1 ? dense[1].x - dense[0].x : 0.5;
  const approxIdx = clamp(Math.round(px / step), 0, dense.length - 1);
  const win = Math.ceil(16 / step);
  const i0 = Math.max(0, approxIdx - win);
  const i1 = Math.min(dense.length - 2, approxIdx + win);

  let bestD2 = Infinity;
  let bestInfo = null;

  for (let i = i0; i <= i1; i++) {
    const a = dense[i];
    const b = dense[i + 1];
    const vx = b.x - a.x;
    const vy = b.y - a.y;
    const l2 = vx * vx + vy * vy;
    const t = l2 > 0 ? clamp(((px - a.x) * vx + (py - a.y) * vy) / l2, 0, 1) : 0;
    const cx = a.x + vx * t;
    const cy = a.y + vy * t;
    const dx = px - cx;
    const dy = py - cy;
    const d2 = dx * dx + dy * dy;
    if (d2 < bestD2) {
      bestD2 = d2;
      const len = Math.sqrt(l2) || 1;
      // Signed cross-river distance: positive = South bank (+Y side), negative = North bank (-Y side)
      const signed = (dx * -vy + dy * vx) / len;
      bestInfo = {
        dist: Math.sqrt(d2),
        signed,
        cx,
        cy,
        surf: a.surf + (b.surf - a.surf) * t,
        bed: a.bed + (b.bed - a.bed) * t,
        hw: a.hw + (b.hw - a.hw) * t,
        curv: a.curv + (b.curv - a.curv) * t,
        tx: vx / len,
        ty: vy / len,
      };
    }
  }
  return bestInfo;
}
