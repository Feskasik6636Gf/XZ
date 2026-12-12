// CHECKER · CONTACTS, without rendering: every support is MEASURED, frame by frame, and gets PASS / FAIL with its worst number.
//  · TOUCH   : a hand (a ball of radius r) resting on a surface: gap ≤ maxGap (1 cm) and it never sinks in more than maxBite (3 mm).
//  · PLANTED : a foot that is on the ground sits on it (± tol) and does not slide while it stays planted (≤ maxSlide per frame).
//  · CLEAR   : two things that must not touch (bodies, props, the mast…) keep at least minAir between them.
// Measure the surface on the REAL shape (the same function or mesh the scene draws), never by eye: an anchor placed by hand is usually
// off by several cm, and that is exactly the hand that floats or the barrel that sinks into the rail in the final video.
// It only WARNS: it never moves anything. Units: metres.
import * as THREE from "three";

export type P3 = [number, number, number];
/** signed distance from a point to a surface (m): + outside, − inside */
export type Surface = (p: P3) => number;

// ---------- shapes (signed distance) ----------
/** horizontal plane at height y0 (a floor or a deck) */
export const plane = (y0 = 0): Surface => (p) => p[1] - y0;
export const sphere = (c: P3, r: number): Surface => (p) => Math.hypot(p[0] - c[0], p[1] - c[1], p[2] - c[2]) - r;
/** upright solid of revolution standing at `base` (barrel, post, column): radius r(h) at height h above the base, flat top at `top` */
export const lathe = (base: P3, top: number, radiusAt: (h: number) => number): Surface => (p) => {
  const h = p[1] - base[1], rho = Math.hypot(p[0] - base[0], p[2] - base[2]);
  if (h >= 0 && h <= top) { const side = rho - radiusAt(h), cap = Math.max(-h, h - top); return side > 0 ? side : Math.max(side, cap); }
  const y = h < 0 ? 0 : top, edge = radiusAt(y), off = Math.max(0, rho - edge); return Math.hypot(off, h < 0 ? h : h - top);
};
/** upright capsule (a character's body seen from above, a mast…): axis at (x, z) from y0 to y1, radius r */
export const capsuleY = (x: number, z: number, y0: number, y1: number, r: number): Surface => (p) => {
  const y = Math.min(y1, Math.max(y0, p[1])); return Math.hypot(p[0] - x, p[1] - y, p[2] - z) - r; };
/** air (m) between two upright capsules: horizontal distance minus both radii (if their heights overlap) */
export const capsuleAir = (a: { x: number; z: number; y0: number; y1: number; r: number }, b: { x: number; z: number; y0: number; y1: number; r: number }) =>
  a.y1 < b.y0 || b.y1 < a.y0 ? Infinity : Math.hypot(a.x - b.x, a.z - b.z) - a.r - b.r;

/** highest point of a set of meshes under (x, z), measured with a ray from above (for rails, roofs, uneven decks).
 *  `frame` = matrix of the local space you work in (e.g. the deck), so x/z/y are local; the meshes must have their world matrices updated. */
export function topByRay(meshes: THREE.Object3D[], x: number, z: number, frame = new THREE.Matrix4(), from = 50) {
  const inv = frame.clone().invert(), down = new THREE.Vector3(0, -1, 0).transformDirection(frame), rc = new THREE.Raycaster();
  rc.set(new THREE.Vector3(x, from, z).applyMatrix4(frame), down); const h = rc.intersectObjects(meshes, true)[0];
  return h ? h.point.clone().applyMatrix4(inv).y : null;
}

// ---------- what to check ----------
type Span = { from?: number; to?: number };
export type Touch = Span & { name: string; point: (F: number) => P3; radius?: number; surface: Surface; maxGap?: number; maxBite?: number };
export type Planted = Span & { name: string; foot: (F: number) => P3; ground?: number; tol?: number; maxSlide?: number };
export type Clear = Span & { name: string; air: (F: number) => number; minAir?: number };
export type ContactSpec = { frames: number; touches?: Touch[]; feet?: Planted[]; clear?: Clear[] };

const ok = (b: boolean) => (b ? "PASS" : "FAIL"), cm = (m: number) => `${(m * 100).toFixed(1)} cm`, mm = (m: number) => `${(m * 1000).toFixed(1)} mm`;
const span = (s: Span, N: number) => [s.from ?? 0, Math.min(N - 1, s.to ?? N - 1)];

export function checkContacts(spec: ContactSpec): { lines: string[]; pass: boolean } {
  const out: string[] = [], verdicts: boolean[] = [], N = spec.frames;
  for (const t of spec.touches ?? []) {
    const [a, b] = span(t, N), r = t.radius ?? 0, gapMax = t.maxGap ?? 0.01, biteMax = t.maxBite ?? 0.003;
    let worstGap = -Infinity, gapF = a, worstBite = 0, biteF = a;
    for (let F = a; F <= b; F++) { const d = t.surface(t.point(F)) - r; if (d > worstGap) { worstGap = d; gapF = F; } if (-d > worstBite) { worstBite = -d; biteF = F; } }
    const pass = worstGap <= gapMax && worstBite <= biteMax; verdicts.push(pass);
    out.push(`TOUCH ${t.name} (f${a}-${b}): widest gap ${cm(worstGap)} at f${gapF} (≤ ${cm(gapMax)}) · deepest bite ${mm(worstBite)} at f${biteF} (≤ ${mm(biteMax)}) → ${ok(pass)}`);
  }
  for (const p of spec.feet ?? []) {
    const [a, b] = span(p, N), g = p.ground ?? 0, tol = p.tol ?? 0.005, slideMax = p.maxSlide ?? 0.002;
    let sink = 0, sinkF = a, slide = 0, slideF = a, planted = 0, prev: P3 | null = null;
    for (let F = a; F <= b; F++) { const q = p.foot(F), dy = q[1] - g; if (-dy > sink) { sink = -dy; sinkF = F; }
      const on = Math.abs(dy) <= tol; if (on) planted++;
      if (on && prev) { const s = Math.hypot(q[0] - prev[0], q[2] - prev[2]); if (s > slide) { slide = s; slideF = F; } }
      prev = on ? q : null; }
    const pass = sink <= tol && slide <= slideMax; verdicts.push(pass);
    out.push(`PLANTED ${p.name} (f${a}-${b}): on the ground ${planted} f · fastest slide ${mm(slide)}/f at f${slideF} (≤ ${mm(slideMax)}) · sinks ${mm(sink)} at f${sinkF} (≤ ${mm(tol)}) → ${ok(pass)}`);
  }
  for (const c of spec.clear ?? []) {
    const [a, b] = span(c, N), min = c.minAir ?? 0.03; let worst = Infinity, wf = a;
    for (let F = a; F <= b; F++) { const d = c.air(F); if (d < worst) { worst = d; wf = F; } }
    const pass = worst >= min; verdicts.push(pass);
    out.push(`CLEAR ${c.name} (f${a}-${b}): least air ${Number.isFinite(worst) ? cm(worst) : "∞"} at f${wf} (≥ ${cm(min)}) → ${ok(pass)}`);
  }
  return { lines: out, pass: verdicts.every(Boolean) };
}
