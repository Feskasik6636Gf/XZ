import * as THREE from 'three';
import {rnd, clamp, lerp} from '../core';

/* Hand-drawn effect primitives (2D, screen px) in the benchmark's language:
 *  - cumulus masses: overlapping circular lobes painted bottom-up, each casting a crisp shade band on the lobes under it,
 *    a two-tone form shadow on the lower right, a thin rim highlight on the top left, an ink outline heavier on the shadow side;
 *  - shards: angular flat plates with a darker side plane and an ink outline (rock / asphalt / glass with white glints);
 *  - tapered strokes (sparks, streaks, cracks). */

type Ctx = CanvasRenderingContext2D;
export type Lobe = {x: number; y: number; r: number};
export type MassStyle = {L: string; M: string; D: string; hi: string; ink: string; lw: number; glow?: string | null; inkA?: number; formK?: number};

export const easeBack = (t: number, s = 1.6) => { t = clamp(t) - 1; return t * t * ((s + 1) * t + s) + 1; };
export function mixHex(a: string, b: string, t: number) { const ca = new THREE.Color(a), cb = new THREE.Color(b); ca.lerp(cb, clamp(t)); return '#' + ca.getHexString(); }
export function luma(h: string) { const c = new THREE.Color(h); return c.r * 0.299 + c.g * 0.587 + c.b * 0.114; }

/** lobes of one billowing mass. life 0..1: billows out (0–0.3), holds, breaks up and thins (0.55–1). boil = 12 fps step index. */
export function massLobes(cx: number, cy: number, R: number, life: number, seed: number, boil: number,
	o: {n?: number; squash?: number; flat?: number; rise?: number; spread?: number} = {}): {lobes: Lobe[]; holes: Lobe[]} {
	const sq = o.squash ?? 0.85, flat = o.flat ?? 0;
	const n = o.n ?? clamp(Math.round(7 + R / 22), 6, 22);
	const lobes: Lobe[] = [], holes: Lobe[] = [];
	cy -= life * R * (o.rise ?? 0.15);
	const add = (i: number, ang: number, dist: number, r: number, birth: number) => {
		const sd = seed * 1.37 + i * 7.13;
		const gi = clamp((life - birth) / 0.22);
		if (gi <= 0) return;
		const g = easeBack(gi, 1.3);
		const dt = 0.5 + rnd(sd + 3.3) * 0.38; const die = clamp((life - dt) / 0.3);
		let x = cx + Math.cos(ang) * dist * (0.35 + 0.65 * Math.min(1, g)) * (1 + die * 0.35 * (o.spread ?? 1));
		let y = cy + Math.sin(ang) * dist * sq * (0.35 + 0.65 * Math.min(1, g)) - die * R * 0.22;
		let rr = r * g * Math.pow(1 - die, 0.8);
		// hand-drawn boil: each 12 fps drawing re-traces the lobe a little differently
		x += (rnd(sd + boil * 13.1) - 0.5) * 0.06 * r; y += (rnd(sd + boil * 17.7 + 5) - 0.5) * 0.06 * r; rr *= 1 + (rnd(sd + boil * 11.3 + 9) - 0.5) * 0.07;
		if (flat > 0 && y + rr * 0.6 > cy + R * 0.3 * sq) { const lim = cy + R * 0.3 * sq; y = lerp(y, Math.min(y, lim - rr * 0.35), flat); }
		if (rr > 0.6) lobes.push({x, y, r: rr});
	};
	// big body lobes (centre), silhouette ring, small bubbles on the upper edge
	const m = Math.max(2, Math.round(n * 0.45));
	for (let i = 0; i < m; i++) add(100 + i, rnd(seed + i * 2.1) * Math.PI * 2, R * 0.3 * Math.sqrt(rnd(seed + i * 3.7)), R * (0.4 + rnd(seed + i * 5.3) * 0.14), 0.02 * i);
	for (let i = 0; i < n; i++) {
		const a = (i / n) * Math.PI * 2 + (rnd(seed + i) - 0.5) * 0.5;
		const low = Math.sin(a) > 0.3;
		add(i, a, R * (0.52 + rnd(seed + i * 3) * 0.16), R * (low ? 0.28 : 0.27 + rnd(seed + i * 5) * 0.17), 0.03 + rnd(seed + i * 9) * 0.1);
	}
	if (R > 14) {
		const k = Math.max(2, Math.round(n * 0.45));
		for (let i = 0; i < k; i++) add(200 + i, -Math.PI * (0.08 + 0.84 * rnd(seed + i * 4.4)), R * (0.74 + rnd(seed + i * 6.6) * 0.12), R * (0.09 + rnd(seed + i * 8.8) * 0.08), 0.1 + rnd(seed + i * 1.9) * 0.12);
	}
	// breaking up: holes open inside the mass
	if (life > 0.55 && R > 10) {
		const k = 3 + Math.floor(rnd(seed + 77) * 3);
		for (let i = 0; i < k; i++) {
			const hr = R * (0.14 + rnd(seed + i * 3.9) * 0.14) * clamp((life - 0.58 - rnd(seed + i * 2.2) * 0.15) / 0.28);
			const ha = rnd(seed + i * 5.5) * Math.PI * 2, hd = R * (0.62 + rnd(seed + i * 7.7) * 0.3);
			if (hr > 0.5) holes.push({x: cx + Math.cos(ha) * hd, y: cy + Math.sin(ha) * hd * sq - life * R * 0.2, r: hr * 1.3});
		}
	}
	return {lobes, holes};
}

const circ = (g: Ctx, l: Lobe, dx = 0, dy = 0, k = 1, add = 0) => { g.moveTo(l.x + dx + l.r * k + add, l.y + dy); g.arc(l.x + dx, l.y + dy, Math.max(0.1, l.r * k + add), 0, Math.PI * 2); };

/** paint a mass into g (scratch, the region is clear). t = temp canvas ctx of the same size. bb = region to work in */
export function drawMass(g: Ctx, t: Ctx, L: Lobe[], holes: Lobe[], st: MassStyle, bb: number[], R: number, cx: number, cy: number, seed: number) {
	if (!L.length) return;
	const [x0, y0, x1, y1] = bb.map(Math.round); const w = x1 - x0, h = y1 - y0; if (w <= 0 || h <= 0) return;
	const lobes = [...L].sort((a, b) => (b.y + b.r * 0.35) - (a.y + a.r * 0.35));   // bottom first: upper lobes overlap and shade the ones below
	const lw = st.lw;
	g.save();
	g.lineCap = 'round'; g.lineJoin = 'round';
	let first = true;
	for (let i = 0; i < lobes.length; i++) {
		const l = lobes[i];
		if (!first) {   // the new lobe casts a crisp shade band onto the mass under it
			g.globalCompositeOperation = 'source-atop'; g.fillStyle = st.M; g.beginPath(); circ(g, l, l.r * 0.06, l.r * 0.3, 1.0); g.fill();
		}
		g.globalCompositeOperation = 'source-over'; g.fillStyle = st.L; g.beginPath(); circ(g, l); g.fill();
		// a drawn line along part of the lobe's lower edge (covered later where other lobes overlap)
		if (lw > 0.8 && l.r > 7 && rnd(seed + i * 3.3) > 0.72) {
			const a0 = (0.05 + rnd(seed + i * 5.1) * 0.2) * Math.PI, a1 = a0 + (0.22 + rnd(seed + i * 6.7) * 0.3) * Math.PI;
			g.globalAlpha = st.inkA ?? 0.85; g.strokeStyle = st.ink; g.lineWidth = Math.max(0.8, lw * (0.3 + rnd(seed + i) * 0.25));
			g.beginPath(); g.arc(l.x, l.y, l.r - g.lineWidth * 0.5, a0, a1); g.stroke(); g.globalAlpha = 1;
		}
		first = false;
	}
	// two-tone form shadow of the whole mass (lower right), crisp scalloped terminator
	const sx = -0.08 * R, sy = -0.2 * R * (st.formK ?? 1);
	t.save(); t.setTransform(1, 0, 0, 1, 0, 0); t.clearRect(x0, y0, w, h);
	t.fillStyle = st.D; t.beginPath(); for (const l of lobes) circ(t, l); t.fill();
	t.globalCompositeOperation = 'destination-out'; t.beginPath(); for (const l of lobes) circ(t, l, sx, sy, 1.02); t.fill();
	t.restore();
	g.globalCompositeOperation = 'source-atop'; g.globalAlpha = 0.9; g.drawImage(t.canvas, x0, y0, w, h, x0, y0, w, h); g.globalAlpha = 1;
	// rim highlight: thin crescents on the upper-left edge
	t.save(); t.setTransform(1, 0, 0, 1, 0, 0); t.clearRect(x0, y0, w, h);
	t.fillStyle = st.hi; t.beginPath(); for (const l of lobes) if (l.y < cy + R * 0.1) circ(t, l); t.fill();
	t.globalCompositeOperation = 'destination-out'; t.beginPath(); for (const l of lobes) circ(t, l, R * 0.03 + 0.8, R * 0.055 + 1.2, 1.0); t.fill();
	t.restore();
	g.globalCompositeOperation = 'source-atop'; g.globalAlpha = 0.95; g.drawImage(t.canvas, x0, y0, w, h, x0, y0, w, h); g.globalAlpha = 1;
	if (st.glow) {   // warm hot core (explosions)
		const gr = g.createRadialGradient(cx, cy + R * 0.1, 0, cx, cy + R * 0.1, R * 0.85);
		gr.addColorStop(0, st.glow); gr.addColorStop(0.55, st.glow + '99'); gr.addColorStop(1, st.glow + '00');
		g.globalCompositeOperation = 'source-atop'; g.fillStyle = gr; g.fillRect(x0, y0, w, h);
	}
	// ink outline behind the mass: offset down-right so it is heavier on the shadow side, nearly gone on the lit side
	if (lw > 0) {
		g.globalCompositeOperation = 'destination-over'; g.fillStyle = st.ink; g.globalAlpha = st.inkA ?? 1;
		g.beginPath(); for (let i = 0; i < lobes.length; i++) { const l = lobes[i]; circ(g, l, lw * 0.35, lw * 0.6, 1, lw * (0.75 + rnd(seed + i * 9.1) * 0.5)); } g.fill();
		g.globalAlpha = 1;
	}
	// holes of a breaking mass, with a thin drawn rim
	if (holes.length) {
		g.globalCompositeOperation = 'destination-out'; g.beginPath(); for (const l of holes) circ(g, l); g.fill();
	}
	g.restore();
}

/** tapered filled stroke along a polyline: width w0 at the start, w1 at the end */
export function taper(g: Ctx, pts: number[][], w0: number, w1: number) {
	if (pts.length < 2) return;
	const L: number[][] = [], Rr: number[][] = [];
	for (let i = 0; i < pts.length; i++) {
		const a = pts[Math.max(0, i - 1)], b = pts[Math.min(pts.length - 1, i + 1)];
		const dx = b[0] - a[0], dy = b[1] - a[1], d = Math.hypot(dx, dy) || 1; const nx = -dy / d, ny = dx / d;
		const w = lerp(w0, w1, i / (pts.length - 1)) / 2;
		L.push([pts[i][0] + nx * w, pts[i][1] + ny * w]); Rr.push([pts[i][0] - nx * w, pts[i][1] - ny * w]);
	}
	g.beginPath(); g.moveTo(L[0][0], L[0][1]); for (const p of L) g.lineTo(p[0], p[1]); for (let i = Rr.length - 1; i >= 0; i--) g.lineTo(Rr[i][0], Rr[i][1]); g.closePath(); g.fill();
}

export type ShardStyle = {face: string; side: string; ink: string; glass?: boolean; lw?: number; edge?: string};
/** a tumbling flat shard / slab. (x,y) centre px, s = size px, rot = in-plane angle, spin = tumble angle (foreshortening + side plane),
 *  vx,vy = screen velocity px per drawing (smear when fast) */
export function drawShard(g: Ctx, x: number, y: number, s: number, rot: number, spin: number, seed: number, st: ShardStyle, vx = 0, vy = 0) {
	// r7: drawn 2D chips, not 3D gems: a thin side band only, size capped (the thick bevelled side read as grey 3D rocks)
	if (!st.glass) s = Math.min(s, 30);
	const k = 3 + Math.floor(rnd(seed) * 3), asp = 0.45 + rnd(seed + 1) * 0.55;
	const fs = Math.cos(spin), thick = s * (st.glass ? 0.07 : 0.1) * Math.abs(Math.sin(spin)) + s * (st.glass ? 0.02 : 0.03);
	const cr = Math.cos(rot), sr = Math.sin(rot);
	const P: number[][] = [];
	for (let j = 0; j < k; j++) {
		const a = (j / k) * Math.PI * 2 + (rnd(seed + j * 3.1) - 0.5) * (Math.PI / k) * 0.9;
		const rr = s * (0.55 + rnd(seed + j * 5.7) * 0.5);
		let px = Math.cos(a) * rr, py = Math.sin(a) * rr * asp;
		px *= Math.max(0.12, Math.abs(fs));   // foreshortening of the tumble
		P.push([x + px * cr - py * sr, y + px * sr + py * cr]);
	}
	const ox = -sr * thick * Math.sign(Math.sin(spin) || 1), oy = cr * thick * Math.sign(Math.sin(spin) || 1) + thick * 0.3;
	const Q = P.map(([px, py]) => [px + ox, py + oy]);
	const sp = Math.hypot(vx, vy);
	g.save(); g.lineJoin = 'round'; g.lineCap = 'round';
	if (sp > s * 1.4) {   // smear: one soft tapered streak of the shard colour back along its path + a thin speed line
		const L = Math.min(sp * 0.9, s * 3.2), ux = vx / sp, uy = vy / sp;
		g.globalAlpha = 0.32; g.fillStyle = st.glass ? '#ffffff' : st.face;
		taper(g, [[x - ux * L, y - uy * L], [x - ux * L * 0.4, y - uy * L * 0.4], [x, y]], 0.5, s * 0.9);
		g.globalAlpha = 0.5; g.strokeStyle = st.glass ? '#ffffff' : st.edge ?? st.face; g.lineWidth = 1;
		g.beginPath(); g.moveTo(x - ux * L * 1.05 - uy * s * 0.3, y - uy * L * 1.05 + ux * s * 0.3); g.lineTo(x - ux * s * 0.9 - uy * s * 0.3, y - uy * s * 0.9 + ux * s * 0.3); g.stroke();
		g.globalAlpha = 1;
	}
	const poly = (A: number[][]) => { g.beginPath(); A.forEach(([px, py], j) => (j ? g.lineTo(px, py) : g.moveTo(px, py))); g.closePath(); };
	const lw = st.lw ?? Math.max(1, Math.min(3, s * 0.12));
	// side plane (thickness) behind the face
	g.fillStyle = st.side;
	poly(Q); g.fill();
	for (let j = 0; j < k; j++) { const a = P[j], b = P[(j + 1) % k], c = Q[(j + 1) % k], d = Q[j]; g.beginPath(); g.moveTo(a[0], a[1]); g.lineTo(b[0], b[1]); g.lineTo(c[0], c[1]); g.lineTo(d[0], d[1]); g.closePath(); g.fill(); }
	// outline of the whole silhouette (side + face)
	g.strokeStyle = st.ink; g.lineWidth = lw;
	poly(Q); g.stroke();
	for (let j = 0; j < k; j++) { const a = P[j], d = Q[j]; g.beginPath(); g.moveTo(a[0], a[1]); g.lineTo(d[0], d[1]); g.stroke(); }
	// face
	const back = fs < 0;
	g.fillStyle = back ? mixHex(st.face, st.side, 0.5) : st.face; g.globalAlpha = st.glass ? 0.82 : 1; poly(P); g.fill(); g.globalAlpha = 1;
	g.lineWidth = lw * 0.9; poly(P); g.stroke();
	if (st.glass) {   // white glints on one or two edges + an inner reflection line
		g.strokeStyle = '#ffffff'; g.lineWidth = Math.max(1, lw * 1.2);
		const j = Math.floor(rnd(seed + 7) * k); const a = P[j], b = P[(j + 1) % k];
		g.beginPath(); g.moveTo(lerp(a[0], b[0], 0.12), lerp(a[1], b[1], 0.12)); g.lineTo(lerp(a[0], b[0], 0.88), lerp(a[1], b[1], 0.88)); g.stroke();
		if (s > 9) { const c = P[(j + 2) % k]; g.lineWidth = Math.max(0.8, lw * 0.7); g.globalAlpha = 0.85; g.beginPath(); g.moveTo(lerp(a[0], c[0], 0.3), lerp(a[1], c[1], 0.3)); g.lineTo(lerp(b[0], c[0], 0.3), lerp(b[1], c[1], 0.3)); g.stroke(); g.globalAlpha = 1; }
	} else if (st.edge && s > 5) {   // lit top edge of a rock / asphalt slab
		g.strokeStyle = st.edge; g.lineWidth = Math.max(1, lw * 0.9);
		let best = 0, by = 1e9; for (let j = 0; j < k; j++) { const my = (P[j][1] + P[(j + 1) % k][1]) / 2; if (my < by) { by = my; best = j; } }
		const a = P[best], b = P[(best + 1) % k];
		g.beginPath(); g.moveTo(lerp(a[0], b[0], 0.15), lerp(a[1], b[1], 0.15) + lw); g.lineTo(lerp(a[0], b[0], 0.85), lerp(a[1], b[1], 0.85) + lw); g.stroke();
	}
	g.restore();
	let mx = 0; for (const p of Q) mx = Math.max(mx, Math.hypot(p[0] - x, p[1] - y));
	return mx + lw * 2 + (sp > s * 1.4 ? Math.min(sp * 1.0, s * 3.6) : 0);
}

/** irregular burst star (muzzle flash / hit spark): spikes of varied length, hot core, thin ink, optional thin rays */
export function drawStar(g: Ctx, cx: number, cy: number, r: number, seed: number, o: {fill?: string; core?: string; ink?: string; points?: number; lw?: number; rays?: number; rayC?: string} = {}) {
	const k = o.points ?? 8 + Math.floor(rnd(seed) * 4);
	g.save(); g.lineJoin = 'miter'; g.miterLimit = 6;
	if (o.rays) {
		g.strokeStyle = o.rayC ?? '#ffffff'; g.lineCap = 'round';
		for (let i = 0; i < o.rays; i++) {
			const a = rnd(seed + i * 4.7) * Math.PI * 2, L = r * (1.6 + rnd(seed + i * 2.9) * 2.4);
			g.lineWidth = Math.max(1, r * 0.035 * (0.6 + rnd(seed + i) * 0.8)); g.globalAlpha = 0.9;
			g.beginPath(); g.moveTo(cx + Math.cos(a) * r * 0.25, cy + Math.sin(a) * r * 0.25); g.lineTo(cx + Math.cos(a) * L, cy + Math.sin(a) * L); g.stroke();
		}
		g.globalAlpha = 1;
	}
	const pts: number[][] = [];
	for (let i = 0; i < k * 2; i++) {
		const a = (i / (k * 2)) * Math.PI * 2 + seed * 0.7 + (rnd(seed + i * 1.3) - 0.5) * 0.25;
		const rr = i % 2 ? r * (0.22 + rnd(seed + i * 3) * 0.12) : r * (0.55 + rnd(seed + i * 5) * 0.65);
		pts.push([cx + Math.cos(a) * rr, cy + Math.sin(a) * rr]);
	}
	g.beginPath(); pts.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.closePath();
	g.fillStyle = o.fill ?? '#ffd76a'; g.fill();
	if ((o.lw ?? 1) > 0) { g.lineWidth = o.lw ?? Math.max(1.2, r * 0.05); g.strokeStyle = o.ink ?? '#3a2a1c'; g.stroke(); }
	// hot core: the same star scaled down
	g.beginPath(); pts.forEach(([x, y], i) => { const X = cx + (x - cx) * 0.5, Y = cy + (y - cy) * 0.5; i ? g.lineTo(X, Y) : g.moveTo(X, Y); }); g.closePath();
	g.fillStyle = o.core ?? '#fffbea'; g.fill();
	g.restore();
}
