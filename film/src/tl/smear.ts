// r7: drawn SMEAR in-betweens for the fastest motion (benchmark 9.3-9.5 / 0-8 s): the parts on the TRAILING edge of the body are dragged
// out along their path into elongated, slightly curved shapes in their own colours, with an ink edge and 2-3 speed lines.
// The shapes are depth-tested just behind the body (overlay.smear), so they only show where they stick out of the silhouette.
// Callers keep it to 1-2 frames. Never larger than the limb (caps in overlay.smear).
import * as THREE from 'three';
import type {Stage} from '../engine/stage';
import type {Char} from '../engine/char';
import type {SmearPart} from '../engine/overlay';

const PARTS: [string, string, number][] = [
	// bone, colour key, width (m) – a bit thinner than the part so the drag never reads wider than the limb
	['head', 'skin', 0.34], ['spine_03', 'top', 0.26], ['pelvis', 'bottom', 0.22],
	['hand_l', 'skin', 0.08], ['hand_r', 'skin', 0.08], ['foot_l', 'shoes', 0.1], ['foot_r', 'shoes', 0.1],
	['calf_l', 'bottom', 0.1], ['calf_r', 'bottom', 0.1],
];

/** drag the trailing parts back along `vel` (world m/s) over `dt` seconds. k 0..1 = strength. bend = world offset (m) at the tail (curve). */
export function smear(st: Stage, c: Char, vel: THREE.Vector3, k: number, o: {dt?: number; seed?: number; lines?: number; ball?: THREE.Vector3; ballR?: number; bend?: THREE.Vector3; maxParts?: number} = {}) {
	if (k <= 0.01 || vel.lengthSq() < 1e-4) return;
	const dt = o.dt ?? 0.07; const look: any = (c as any).look ?? {};
	const s = c.root.scale.y || 1;
	const pos: {p: THREE.Vector3; col: string; w: number}[] = [];
	for (const [bn, key, wm] of PARTS) {
		let p: THREE.Vector3 | null = null;
		if (bn === 'head') p = c.headPos(); else { const b = (c as any).bones?.[bn]; if (b) { p = new THREE.Vector3(); b.getWorldPosition(p); } }
		if (!p) continue;
		pos.push({p, col: look[key] ?? '#cccccc', w: wm * s * (bn === 'head' ? ((c as any).headScale ?? 1) : 1)});
	}
	if (o.ball) pos.push({p: o.ball.clone(), col: '#e8742c', w: (o.ballR ?? 0.12) * 1.6});
	if (!pos.length) return;
	// trailing edge: projection on the motion direction (world); keep the parts in the trailing 35% of the body span
	const d = vel.clone().normalize();
	const proj = pos.map((q) => q.p.dot(d));
	const mn = Math.min(...proj), mx = Math.max(...proj); const span = Math.max(0.05, mx - mn);
	const pick = pos.map((q, i) => ({q, v: proj[i]})).filter((x) => x.v <= mn + span * 0.35).sort((a, b) => a.v - b.v).slice(0, o.maxParts ?? 4);
	const bend = o.bend ?? new THREE.Vector3();
	const parts: SmearPart[] = pick.map(({q}, i) => {
		const L = dt * (0.85 + 0.3 * Math.sin(i * 2.3 + (o.seed ?? 0)));
		const pts: THREE.Vector3[] = [];
		for (let j = 0; j <= 4; j++) { const u = j / 4; pts.push(q.p.clone().addScaledVector(vel, -L * u).addScaledVector(bend, u * u)); }
		return {pts, w: q.w, col: q.col};
	});
	st.ov.smear(parts, k, {lines: o.lines ?? 3, seed: o.seed});
}

/** stretch along the motion for the smear frames: returns scale multipliers to feed to put(..., {s, wide}) style sq() helpers */
export const stretchK = (speed: number, max = 0.22) => Math.min(max, speed * 0.012);
