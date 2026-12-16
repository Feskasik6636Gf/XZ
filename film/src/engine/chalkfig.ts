import {rnd, lerp, clamp} from './core';

/* A posable chalk character for explainer graphics (the original's strongman that stands, squats, strains and lifts).
 * Joints are in units of the figure height, x right, y up from the feet. The body is drawn as the OUTLINE OF THE UNION of
 * tapered limb capsules (stroke-dilate then cut the interior), so it reads like one drawn contour, plus a few interior
 * detail strokes (face, pecs, belt, knees) and an optional barbell between the hands. */

export type Pt = [number, number];
export type Pose = Record<'pelvis' | 'chest' | 'neck' | 'head' | 'shL' | 'elL' | 'haL' | 'shR' | 'elR' | 'haR' | 'hpL' | 'knL' | 'anL' | 'toL' | 'hpR' | 'knR' | 'anR' | 'toR', Pt>;

const mirror = (l: Partial<Pose>): Pose => {
	const o: any = {...l};
	for (const k of Object.keys(l)) if (k.endsWith('L')) { const p = (l as any)[k] as Pt; o[k.slice(0, -1) + 'R'] = [-p[0], p[1]]; }
	return o as Pose;
};
const base = {pelvis: [0, 0.5] as Pt, chest: [0, 0.7] as Pt, neck: [0, 0.8] as Pt, head: [0, 0.885] as Pt};
/** pose library (front view). Use blendPose to animate between them. */
export const POSES: Record<'stand' | 'squat' | 'lift' | 'overhead' | 'jump' | 'flex' | 'strain' | 'cheer', Pose> = {
	stand: mirror({...base, shL: [-0.12, 0.78], elL: [-0.2, 0.635], haL: [-0.235, 0.49], hpL: [-0.065, 0.49], knL: [-0.075, 0.27], anL: [-0.08, 0.04], toL: [-0.13, 0.01]}),
	// deadlift start: hips low, knees out, hands on the bar by the shins
	squat: mirror({pelvis: [0, 0.33], chest: [0, 0.55], neck: [0, 0.64], head: [0, 0.72], shL: [-0.12, 0.62], elL: [-0.155, 0.45], haL: [-0.16, 0.27], hpL: [-0.07, 0.32], knL: [-0.2, 0.22], anL: [-0.13, 0.04], toL: [-0.19, 0.01]}),
	// straining halfway up
	strain: mirror({pelvis: [0, 0.42], chest: [0, 0.63], neck: [0, 0.72], head: [0, 0.8], shL: [-0.12, 0.7], elL: [-0.16, 0.53], haL: [-0.165, 0.37], hpL: [-0.07, 0.41], knL: [-0.15, 0.24], anL: [-0.11, 0.04], toL: [-0.17, 0.01]}),
	// deadlift top: standing tall, bar at the hips
	lift: mirror({...base, shL: [-0.125, 0.78], elL: [-0.175, 0.63], haL: [-0.17, 0.48], hpL: [-0.07, 0.49], knL: [-0.085, 0.27], anL: [-0.095, 0.04], toL: [-0.15, 0.01]}),
	overhead: mirror({...base, shL: [-0.12, 0.79], elL: [-0.25, 0.9], haL: [-0.24, 1.06], hpL: [-0.07, 0.49], knL: [-0.1, 0.27], anL: [-0.11, 0.04], toL: [-0.16, 0.01]}),
	jump: mirror({pelvis: [0, 0.62], chest: [0, 0.82], neck: [0, 0.91], head: [0, 0.995], shL: [-0.13, 0.9], elL: [-0.22, 1.0], haL: [-0.25, 1.14], hpL: [-0.065, 0.61], knL: [-0.13, 0.46], anL: [-0.09, 0.3], toL: [-0.14, 0.28]}),
	flex: mirror({...base, shL: [-0.12, 0.79], elL: [-0.3, 0.8], haL: [-0.26, 0.96], hpL: [-0.07, 0.49], knL: [-0.09, 0.27], anL: [-0.1, 0.04], toL: [-0.15, 0.01]}),
	cheer: mirror({...base, shL: [-0.13, 0.78], elL: [-0.2, 0.92], haL: [-0.2, 1.08], hpL: [-0.065, 0.49], knL: [-0.075, 0.27], anL: [-0.08, 0.04], toL: [-0.13, 0.01]}),
};
export function blendPose(a: Pose, b: Pose, t: number): Pose {
	const o: any = {};
	for (const k of Object.keys(a)) { const p = (a as any)[k], q = (b as any)[k]; o[k] = [lerp(p[0], q[0], t), lerp(p[1], q[1], t)]; }
	return o as Pose;
}
/** keyframed pose track: [[time, pose], ...] sorted; smooth in-out between keys */
export function poseAt(keys: [number, Pose][], t: number): Pose {
	if (t <= keys[0][0]) return keys[0][1];
	for (let i = 1; i < keys.length; i++) if (t <= keys[i][0]) { const u = clamp((t - keys[i - 1][0]) / (keys[i][0] - keys[i - 1][0])); return blendPose(keys[i - 1][1], keys[i][1], u * u * (3 - 2 * u)); }
	return keys[keys.length - 1][1];
}

export type ChalkFigOpts = {
	/** muscle bulk 1 = normal, 1.35 = strongman */ bulk?: number;
	face?: 'calm' | 'angry' | 'strain' | 'happy' | 'none';
	barbell?: boolean | {plates?: number; bend?: number};
	belt?: boolean; detail?: boolean; beard?: boolean;
	/** line width px (default height*0.016, min 6) */ lw?: number;
	/** chalk hatching inside the body (default true): a solid hand-drawn figure instead of a wire outline */ hatch?: boolean;
	flip?: boolean; seed?: number; time?: number; color?: string;
};
const n1 = (x: number) => { const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f); return lerp(rnd(i), rnd(i + 1), u); };

export function drawChalkFigure(g: CanvasRenderingContext2D, pose: Pose, x: number, y: number, height: number, o: ChalkFigOpts = {}): [number, number, number, number] {
	const bulk = o.bulk ?? 1, Hh = height, sx = o.flip ? -1 : 1;
	const S = (p: Pt): Pt => [x + p[0] * Hh * sx, y - p[1] * Hh];
	const lw = o.lw ?? Math.max(6, Hh * 0.016);
	const hatch = o.hatch ?? true;
	const seed = (o.seed ?? 1) * 7 + Math.floor((o.time ?? 0) * 8) * 0.31;
	const col = o.color ?? '#fffdf5';
	const wob = (pts: Pt[], amp: number, sd: number) => pts.map(([px, py], i) => { const a = (n1(i * 0.45 + sd) - 0.5) * 2 * amp; return [px + a, py + (n1(i * 0.45 + sd + 40) - 0.5) * 2 * amp] as Pt; });
	const capsule = (a: Pt, b: Pt, r1: number, r2: number): Pt[] => {
		const A = S(a), B = S(b); r1 *= Hh; r2 *= Hh;
		const ang = Math.atan2(B[1] - A[1], B[0] - A[0]); const out: Pt[] = [];
		for (let i = 0; i <= 10; i++) { const t = ang - Math.PI / 2 + (i / 10) * Math.PI; out.push([B[0] + Math.cos(t) * r2, B[1] + Math.sin(t) * r2]); }
		for (let i = 0; i <= 10; i++) { const t = ang + Math.PI / 2 + (i / 10) * Math.PI; out.push([A[0] + Math.cos(t) * r1, A[1] + Math.sin(t) * r1]); }
		return out;
	};
	const circ = (c: Pt, r: number): Pt[] => { const C = S(c); return Array.from({length: 24}, (_, i) => { const t = (i / 24) * Math.PI * 2; return [C[0] + Math.cos(t) * r * Hh, C[1] + Math.sin(t) * r * Hh] as Pt; }); };
	const P = pose; const b = bulk * (hatch ? 1.18 : 1);
	const mid = (p: Pt, q: Pt, t = 0.5): Pt => [lerp(p[0], q[0], t), lerp(p[1], q[1], t)];
	const waistW = 0.058 * (0.9 + 0.1 * b);
	const torso: Pt[] = [
		[P.neck[0] - 0.03, P.neck[1] - 0.01], [P.neck[0] + 0.03, P.neck[1] - 0.01],
		[P.shR[0] - 0.01, P.shR[1] + 0.025], [P.shR[0] + 0.005 * b, P.shR[1] - 0.02], [P.shR[0] - 0.012, P.shR[1] - 0.075], [P.chest[0] + waistW, mid(P.chest, P.pelvis, 0.6)[1]], [P.hpR[0] + 0.032, P.hpR[1] - 0.005],
		[P.hpL[0] - 0.032, P.hpL[1] - 0.005], [P.chest[0] - waistW, mid(P.chest, P.pelvis, 0.6)[1]], [P.shL[0] + 0.012, P.shL[1] - 0.075], [P.shL[0] - 0.005 * b, P.shL[1] - 0.02], [P.shL[0] + 0.01, P.shL[1] + 0.025],
	].map((p) => S(p as Pt));
	const shapes: Pt[][] = [
		circ(P.head, 0.068),
		capsule(P.neck, P.head, 0.03 * b, 0.028),
		torso,
		circ([P.shL[0] - 0.008, P.shL[1] - 0.012], 0.034 * b), circ([P.shR[0] + 0.008, P.shR[1] - 0.012], 0.034 * b),
		capsule(P.shL, P.elL, 0.03 * b, 0.024 * b), capsule(P.elL, P.haL, 0.025 * b, 0.017 * b), circ(P.haL, 0.022),
		capsule(P.shR, P.elR, 0.03 * b, 0.024 * b), capsule(P.elR, P.haR, 0.025 * b, 0.017 * b), circ(P.haR, 0.022),
		capsule(P.hpL, P.knL, 0.042 * b, 0.028 * b), capsule(P.knL, P.anL, 0.029 * b, 0.018 * b), capsule(P.anL, P.toL, 0.019, 0.017),
		capsule(P.hpR, P.knR, 0.042 * b, 0.028 * b), capsule(P.knR, P.anR, 0.029 * b, 0.018 * b), capsule(P.anR, P.toR, 0.019, 0.017),
	].map((s, i) => wob(s, Hh * 0.0035, seed + i * 13));
	const path = (pts: Pt[], close = true) => { g.beginPath(); pts.forEach(([px, py], i) => (i ? g.lineTo(px, py) : g.moveTo(px, py))); if (close) g.closePath(); };
	g.save();
	g.lineJoin = 'round'; g.lineCap = 'round'; g.strokeStyle = col; g.fillStyle = col;
	// 1) dilate: fill + thick stroke of every shape
	g.lineWidth = lw * 2;
	for (const s of shapes) { path(s); g.fill(); g.stroke(); }
	// 2) cut the interior → outline of the union
	g.globalCompositeOperation = 'destination-out';
	for (const s of shapes) { path(s); g.fill(); }
	g.globalCompositeOperation = 'source-over';
	// 2b) chalk hatching inside the body (head and hands stay open so the face reads): a faint chalk wash + diagonal strokes
	let bx0h = 1e9, by0h = 1e9, bx1h = -1e9, by1h = -1e9;
	for (const s of shapes) for (const [px, py] of s) { bx0h = Math.min(bx0h, px); by0h = Math.min(by0h, py); bx1h = Math.max(bx1h, px); by1h = Math.max(by1h, py); }
	if (hatch) {
		g.save();
		g.beginPath(); shapes.forEach((s, i) => { if (i === 0 || i === 7 || i === 10) return; s.forEach(([px, py], j) => (j ? g.lineTo(px, py) : g.moveTo(px, py))); g.closePath(); }); g.clip();
		g.globalAlpha = 0.46; g.fillRect(bx0h, by0h, bx1h - bx0h, by1h - by0h);
		// hand-laid hatching: uneven spacing, slightly varying angle, strokes that break and restart, wobble, pressure
		const sp0 = Math.max(lw * 1.5, 5), hgt = by1h - by0h;
		g.lineCap = 'round';
		let x = bx0h - hgt * 0.75, i = 0;
		while (x < bx1h + sp0) {
			const k = 0.62 + (rnd(i * 5.3 + seed) - 0.5) * 0.22;
			const nseg = 1 + Math.floor(rnd(i * 2.9 + seed) * 2.6);
			let u0 = rnd(i * 4.4 + seed) * 0.08;
			for (let sgi = 0; sgi < nseg && u0 < 1; sgi++) {
				const u1 = Math.min(1, u0 + (1 - u0) * (sgi === nseg - 1 ? 1 : 0.35 + rnd(i * 8.1 + sgi + seed) * 0.4));
				const pts: Pt[] = []; for (let j = 0; j <= 6; j++) { const u = lerp(u0, u1, j / 6); pts.push([x + hgt * k * u + (n1(i * 3.1 + u * 5 + seed) - 0.5) * lw * 0.9, by1h - hgt * u + (n1(i * 1.7 + u * 4 + seed + 9) - 0.5) * lw * 0.5]); }
				g.globalAlpha = 0.55 + 0.35 * rnd(i * 1.3 + sgi + seed * 3); g.lineWidth = lw * (0.45 + 0.35 * rnd(i * 7 + sgi + seed)); path(pts, false); g.stroke();
				u0 = u1 + 0.03 + rnd(i * 6.6 + sgi + seed) * 0.06;
			}
			x += sp0 * (0.75 + rnd(i * 9.7 + seed) * 0.6); i++;
		}
		g.restore();
		// keep the face clean: no hatch over the head (the neck capsule overlaps it)
		g.save(); g.globalCompositeOperation = 'destination-out'; path(shapes[0]); g.fill(); g.restore();
	}
	// 3) interior detail strokes
	const line = (pts: Pt[], w = lw * 0.8, sd = 0) => { g.lineWidth = w; path(wob(pts.map(S), Hh * 0.002, seed + sd), false); g.stroke(); };
	const gap = (f: () => void) => { if (!hatch) return f(); g.save(); g.globalCompositeOperation = 'destination-out'; g.globalAlpha = 0.85; f(); g.restore(); };   // on a hatched body: wiped-out lines, like a finger through chalk
	const arc = (c: Pt, rx: number, ry: number, a0: number, a1: number, w = lw * 0.8, sd = 0) => { const pts: Pt[] = []; for (let i = 0; i <= 10; i++) { const a = lerp(a0, a1, i / 10); pts.push([c[0] + Math.cos(a) * rx, c[1] + Math.sin(a) * ry]); } line(pts, w, sd); };
	const h = P.head;
	const face = o.face ?? 'calm';
	if (face !== 'none') {
		const ey = h[1] + 0.005, ex = 0.024;
		const strain = face === 'strain', angry = face === 'angry' || strain;
		for (const s of [-1, 1]) {
			const E = S([h[0] + s * ex, ey]);
			if (strain) line([[h[0] + s * (ex - 0.012), ey + 0.004], [h[0] + s * (ex + 0.01), ey - 0.002]], lw * 0.9, 3 + s);
			else { g.beginPath(); g.arc(E[0], E[1], Math.max(2, Hh * 0.0065), 0, 7); g.fill(); }
			line(angry ? [[h[0] + s * 0.008, ey + 0.016], [h[0] + s * 0.042, ey + 0.03]] : [[h[0] + s * 0.012, ey + 0.026], [h[0] + s * 0.04, ey + 0.028]], lw * 0.9, 5 + s);
		}
		const my = h[1] - 0.032;
		if (strain) { // gritted teeth
			const a = S([h[0] - 0.026, my + 0.01]), c = S([h[0] + 0.026, my - 0.012]);
			g.lineWidth = lw * 0.7; g.strokeRect(a[0], a[1], c[0] - a[0], c[1] - a[1]);
			for (let i = 1; i < 4; i++) line([[h[0] - 0.026 + i * 0.013, my + 0.01], [h[0] - 0.026 + i * 0.013, my - 0.012]], lw * 0.5, 20 + i);
			line([[h[0] - 0.026, my - 0.001], [h[0] + 0.026, my - 0.001]], lw * 0.5, 27);
		} else if (face === 'happy') arc(S([h[0], my + 0.012]), 0.022 * Hh, 0.016 * Hh, 0.15 * Math.PI, 0.85 * Math.PI, lw * 0.8, 9);
		else line([[h[0] - 0.016, my], [h[0] + 0.016, my]], lw * 0.8, 9);
		if (o.beard ?? bulk > 1.15) arc(S([h[0], my + 0.004]), 0.034 * Hh, 0.03 * Hh, 0.05 * Math.PI, 0.95 * Math.PI, lw * 0.8, 11);
	}
	const hw = hatch ? 1.15 : 1;
	if (o.detail ?? true) gap(() => {
		// pecs + abs + knees + elbow creases
		const c = P.chest; const cw = 0.05 * b;
		arc(S([c[0] - cw * 0.55, c[1] + 0.02]), cw * 0.6 * Hh, 0.03 * Hh, 0.1 * Math.PI, 0.9 * Math.PI, lw * 0.7 * hw, 31);
		arc(S([c[0] + cw * 0.55, c[1] + 0.02]), cw * 0.6 * Hh, 0.03 * Hh, 0.1 * Math.PI, 0.9 * Math.PI, lw * 0.7 * hw, 33);
		line([[c[0], c[1] - 0.005], [c[0], mid(c, P.pelvis, 0.7)[1]]], lw * 0.6 * hw, 35);
		for (const k of [P.knL, P.knR]) arc(S([k[0], k[1] + 0.005]), 0.018 * Hh, 0.012 * Hh, 0.2 * Math.PI, 0.8 * Math.PI, lw * 0.6 * hw, 37);
		if (hatch) for (const [s0, e0] of [[P.shL, P.elL], [P.shR, P.elR]] as [Pt, Pt][]) line([mid(s0, e0, 0.35), mid(s0, e0, 0.6)], lw * 0.45, 39);
	});
	if (o.belt ?? bulk > 1.15) gap(() => {
		const y0 = P.pelvis[1] + 0.06, y1 = P.pelvis[1] + 0.025; const wx = waistW + 0.012;
		line([[-wx, y0], [wx, y0]], lw * 0.8 * hw, 41); line([[-wx - 0.004, y1], [wx + 0.004, y1]], lw * 0.8 * hw, 43);
		const a = S([-0.025, y0 + 0.006]), c = S([0.025, y1 - 0.006]); g.lineWidth = lw * 0.7 * hw; g.strokeRect(Math.min(a[0], c[0]), a[1], Math.abs(c[0] - a[0]), c[1] - a[1]);
	});
	let bx0 = 1e9, bx1 = -1e9;
	if (o.barbell) {
		const plates = typeof o.barbell === 'object' ? o.barbell.plates ?? 5 : 5;
		const bend = typeof o.barbell === 'object' ? o.barbell.bend ?? 0 : 0;
		const A = P.haL, B = P.haR; const len = 0.36;
		const dx = B[0] - A[0], dy = B[1] - A[1], dl = Math.hypot(dx, dy) || 1; const ux = dx / dl, uy = dy / dl;
		const L: Pt = [A[0] - ux * len, A[1] - uy * len + bend], R: Pt = [B[0] + ux * len, B[1] + uy * len + bend];
		line([L, mid(L, A), A, B, mid(B, R), R], lw * 1.1, 51);
		for (const [end, dir] of [[L, 1], [R, -1]] as [Pt, number][]) {
			for (let i = 0; i < plates; i++) {
				const t = 0.04 + i * 0.03; const c: Pt = [end[0] + ux * t * dir, end[1] + uy * t * dir]; const hh = 0.11 - Math.abs(i - (plates - 1) / 2) * 0.008;
				line([[c[0] - 0.011, c[1] + hh], [c[0] + 0.011, c[1] + hh], [c[0] + 0.011, c[1] - hh], [c[0] - 0.011, c[1] - hh], [c[0] - 0.011, c[1] + hh]], lw * 0.85, 60 + i * 3 + dir);
			}
			const e = S(end); bx0 = Math.min(bx0, e[0]); bx1 = Math.max(bx1, e[0]);
		}
	}
	g.restore();
	// bbox
	let x0 = bx0, x1 = bx1, y0 = 1e9, y1 = -1e9;
	for (const k of Object.keys(P)) { const q = S((P as any)[k]); x0 = Math.min(x0, q[0]); x1 = Math.max(x1, q[0]); y0 = Math.min(y0, q[1]); y1 = Math.max(y1, q[1]); }
	const m = Hh * 0.12 + lw * 3;
	return [x0 - m, y0 - m, x1 + m, y1 + m];
}
