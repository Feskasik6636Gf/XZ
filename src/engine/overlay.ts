import * as THREE from 'three';
import {W, H, rnd, clamp, lerp, Pipeline} from './core';
import {Pose, drawChalkFigure, ChalkFigOpts} from './chalkfig';
import {DepthBuf, DW, DH} from './fx/depth';
import {massLobes, drawMass, drawShard, drawStar, taper, mixHex, luma, MassStyle, ShardStyle} from './fx/ink';
import './fx';

/* 2D layer drawn over the 3D frame.
 * Chalk kit: textured variable-pressure strokes with draw-on tip dust, chalk text, acting chalk figures, burst-into-dust.
 * FX kit (round 5): hand-drawn effects in the benchmark's language — cumulus masses of scalloped lobes (two-tone + rim light + ink),
 * angular shards with side planes and smears, tapered sparks / streaks / cracks, drawn stars and splashes, animated on twos (12 fps).
 *
 * Depth-tested compositing: every drawing call made during a shot is recorded (also raw `ov.ctx` calls, in order) and replayed
 * right after the 3D frame is rendered. World-space effects then read the scene depth (fx/depth.ts) and are hidden per pixel
 * where a character / wall / prop is nearer than the effect; floors never hide effects. Screen-space calls (cloud(x,y,...))
 * find their depth from the matching st.ov.P() projection made in the same frame, or draw on top as before.
 * Every effect is a pure function of (position, time since start, scale, seed) so any frame renders on its own. */

// ---------- small helpers ----------
const n1 = (x: number) => { const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f); return lerp(rnd(i), rnd(i + 1), u); };
type Pt = [number, number];
function resample(P: Pt[], step: number) {
	const out: {x: number; y: number; s: number; nx: number; ny: number}[] = [];
	let s = 0;
	for (let i = 1; i < P.length; i++) {
		const [ax, ay] = P[i - 1], [bx, by] = P[i]; const d = Math.hypot(bx - ax, by - ay); if (d < 1e-6) continue;
		const nx = -(by - ay) / d, ny = (bx - ax) / d;
		const n = Math.max(1, Math.ceil(d / step));
		for (let j = out.length ? 1 : 0; j <= n; j++) { const t = j / n; out.push({x: ax + (bx - ax) * t, y: ay + (by - ay) * t, s: s + d * t, nx, ny}); }
		s += d;
	}
	return {pts: out, len: s};
}
let GRAIN: CanvasPattern | null = null, GRAINC: HTMLCanvasElement | null = null;
function grainCanvas() {
	if (GRAINC) return GRAINC;
	const S = 256, c = document.createElement('canvas'); c.width = c.height = S; const g = c.getContext('2d')!;
	const id = g.createImageData(S, S);
	for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
		const i = y * S + x;
		const f = rnd(i * 1.37 + 3.1);
		const big = (n1(x * 0.11 + Math.floor(y * 0.11) * 37.3) + n1(y * 0.13 + 91.7 + Math.floor(x * 0.13) * 11.1)) * 0.5;
		let a = f > 0.7 ? (f - 0.7) / 0.3 : 0; a = Math.max(a, clamp((big - 0.62) * 3.2)) ;
		id.data[i * 4] = id.data[i * 4 + 1] = id.data[i * 4 + 2] = 0; id.data[i * 4 + 3] = Math.round(a * 255);
	}
	g.putImageData(id, 0, 0); GRAINC = c; return c;
}
/** deep-ish copy of call arguments so later mutation by the caller (reused vectors / arrays) does not change a recorded call */
const cl = (v: any, d = 0): any => v instanceof THREE.Vector3 ? v.clone() : Array.isArray(v) ? (d < 3 ? v.map((x) => cl(x, d + 1)) : v)
	: v && typeof v === 'object' && v.constructor === Object && d < 3 ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, cl(x, d + 1)])) : v;

/** effect palettes per mood: L lit, M shade band, D form shadow, hi rim light, ink, sh = shadow tint for caller colours */
const PAL: Record<string, {L: string; M: string; D: string; hi: string; ink: string; sh: string; rock: string}> = {
	sunset: {L: '#fbf0e4', M: '#dcc6c8', D: '#a690ad', hi: '#fffaf0', ink: '#3a2b44', sh: '#6b5a92', rock: '#6a5868'},
	overcast: {L: '#eef0f2', M: '#c4cad5', D: '#959db2', hi: '#ffffff', ink: '#2b2e3e', sh: '#5d6884', rock: '#5f6474'},
	day: {L: '#f7f6f1', M: '#cfd2dc', D: '#9fa4bb', hi: '#ffffff', ink: '#2e2a3a', sh: '#62698f', rock: '#655e6e'},
	room: {L: '#f6eee3', M: '#d2c3b9', D: '#9a8b97', hi: '#fff8ec', ink: '#2e2430', sh: '#5c4f66', rock: '#62545e'},
};

export type ChalkOpts = {w?: number; color?: string; close?: boolean; alpha?: number; seed?: number; wob?: number;
	/** 0..1 dissolve into dust */ burst?: number; /** grain strength 0..1 (default .55) */ grain?: number; /** dust at the drawing tip (default true) */ tipDust?: boolean; /** pressure variation 0..1 */ pressure?: number; /** taper ends */ taper?: boolean};
export type CloudOpts = {seed?: number; color?: string; shade?: string; ink?: string; lw?: number; lobes?: number; alpha?: number; squash?: number; outline?: boolean;
	/** view depth (m) of the cloud for depth-tested compositing (default: from the matching P() call, else on top) */ depth?: number;
	/** warm hot core colour (explosions) */ glow?: string; /** 0..1 flatten the bottom (ground dust) */ flat?: number; /** shadow colour (default per mood) */ dark?: string};

/** methods recorded during a shot and replayed after the 3D render */
const DEFER = ['chalk', 'circle', 'text', 'chalkText', 'chalkFigure', 'chalkShape', 'speed', 'streaks', 'wind', 'impact', 'star', 'ring', 'shock', 'crack', 'debris', 'sparks',
	'cloud', 'puffs', 'dust', 'smoke', 'splash', 'burst', 'sweat', 'shockMarks', 'anger', 'flash', 'bars', 'smear'] as const;
/** one body part of a drawn smear: world path from the part (pts[0]) back to the tail (last), width (m), fill colour */
export type SmearPart = {pts: THREE.Vector3[]; w: number; col: string};
const IMMEDIATE = new Set(['measureText', 'createLinearGradient', 'createRadialGradient', 'createConicGradient', 'createPattern', 'getImageData', 'isPointInPath', 'isPointInStroke', 'getTransform', 'getLineDash', 'createImageData', 'getContextAttributes']);

export class Overlay {
	static last: Overlay | null = null;
	/** drawing context for shots: calls are recorded in order with the effect calls and replayed after the 3D render */
	ctx: CanvasRenderingContext2D;
	/** the real 2D context (internal) */
	rc: CanvasRenderingContext2D;
	cam!: THREE.PerspectiveCamera;
	time = 0;
	/** global legibility scale for text (chalk labels were too small) */
	textScale = 1.15;
	/** global width scale for chalk lines */
	chalkScale = 1.25;
	/** mood of the last rendered frame (effect palette) */
	mood = 'sunset';
	/** scene depth of the last rendered frame */
	depth = new DepthBuf();
	private sc: HTMLCanvasElement; private sg: CanvasRenderingContext2D;
	private tc: HTMLCanvasElement; private tg: CanvasRenderingContext2D;
	private mc: HTMLCanvasElement; private mg: CanvasRenderingContext2D; private mdata: ImageData;
	private q: (() => void)[] = [];
	private rec = false;
	private pmap: number[] = [];
	constructor(public canvas: HTMLCanvasElement) {
		canvas.width = W; canvas.height = H;
		this.rc = canvas.getContext('2d')!;
		const mk = () => { const c = document.createElement('canvas'); c.width = W; c.height = H; return c; };
		this.sc = mk(); this.sg = this.sc.getContext('2d', {willReadFrequently: true})!;
		this.tc = mk(); this.tg = this.tc.getContext('2d')!;
		this.mc = document.createElement('canvas'); this.mc.width = DW; this.mc.height = DH; this.mg = this.mc.getContext('2d')!;
		this.mdata = this.mg.createImageData(DW, DH);
		const real = this.rc, self = this;
		this.ctx = new Proxy(real, {
			get(t, p) {
				const v = Reflect.get(t, p, t);
				if (typeof v !== 'function') return v;
				if (!self.rec || IMMEDIATE.has(p as string)) return v.bind(t);
				return (...a: any[]) => { self.q.push(() => v.apply(t, a)); };
			},
			set(t, p, v) { if (self.rec) self.q.push(() => { (t as any)[p] = v; }); (t as any)[p] = v; return true; },
		});
		for (const name of DEFER) {
			const orig = (Overlay.prototype as any)[name] as (...a: any[]) => any;
			(this as any)[name] = (...a: any[]) => { if (this.rec) { const args = a.map((x) => cl(x)); this.q.push(() => orig.apply(this, args)); return; } return orig.apply(this, a); };
		}
		Overlay.last = this;
	}
	begin(cam: THREE.PerspectiveCamera, time: number) {
		this.cam = cam; this.time = time;
		this.q.length = 0; this.pmap.length = 0; this.rec = true;
		this.resetCtx();
		this.rc.clearRect(0, 0, W, H);
	}
	/** reset the drawing state; hard = also clear the canvas (ctx.reset()) */
	private resetCtx(hard = true) {
		const c = this.rc as any;
		if (hard && typeof c.reset === 'function') c.reset();
		c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = 1; c.globalCompositeOperation = 'source-over'; c.filter = 'none';
	}
	/** called by the pipeline right after the 3D frame: read the scene depth, replay the recorded drawing */
	afterRender(pipe: Pipeline, cam: THREE.PerspectiveCamera) {
		if (!this.rec) return;
		this.rec = false;
		this.cam = cam; cam.updateMatrixWorld();
		this.mood = (pipe as any).mood ?? 'sunset';
		this.depth.read(pipe, cam);
		this.resetCtx(); this.rc.clearRect(0, 0, W, H);
		// r7b: the scratch layer must start empty every frame — strokes that spilled outside a compose() box stayed in it and were later
		// revealed as stepped white rectangles by the next effect's compose box (7.2-7.4 s)
		{ const g = this.sg; g.save(); g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = 'source-over'; g.clearRect(0, 0, W, H); g.restore(); }
		const q = this.q.splice(0);
		for (const f of q) { try { f(); } catch (e) { console.error('overlay replay', e); } }
		this.resetCtx(false);
		if ((globalThis as any).__ovProbe) {   // debug: depth/colour readback status
			const c = this.depth.colorAt(W / 2, H / 2, 40) ?? '#ff00ff', g = this.rc;
			g.fillStyle = c; g.fillRect(20, 20, 120, 120); g.fillStyle = '#000'; g.font = '28px sans-serif';
			g.fillText('col ' + this.depth.colValid + ' z ' + this.depth.valid + ' ' + c + ' zc=' + (this.depthAt(W / 2, H / 2, 4) ?? -1).toFixed(2), 160, 60);
		}
	}
	/** world → screen px; z<0 means behind camera */
	P(v: THREE.Vector3): [number, number, number] {
		const p = v.clone().project(this.cam);
		const r: [number, number, number] = [(p.x * 0.5 + 0.5) * W, (-p.y * 0.5 + 0.5) * H, p.z < 1 ? 1 : -1];
		if (r[2] > 0 && this.pmap.length < 30000) this.pmap.push(r[0], r[1], this.vz(v));
		return r;
	}
	/** view depth (m along the camera axis) of a world point */
	vz(v: THREE.Vector3) { return -v.clone().applyMatrix4(this.cam.matrixWorldInverse).z; }
	/** px per metre at a world point */
	scaleAt(v: THREE.Vector3) {
		const a = this.P(v), b = this.P(v.clone().add(new THREE.Vector3(0, 1, 0)));
		return Math.hypot(a[0] - b[0], a[1] - b[1]);
	}
	private kpx() { return H / (2 * Math.tan((this.cam.fov * Math.PI) / 360)); }
	/** depth of a screen point drawn this frame (from the P() calls), or null */
	private depthAt(x: number, y: number, tol: number) {
		const m = this.pmap; let best = tol * tol, z: number | null = null;
		for (let i = 0; i < m.length; i += 3) { const dx = m[i] - x, dy = m[i + 1] - y, d = dx * dx + dy * dy; if (d <= best) { best = d; z = m[i + 2]; } }
		return z;
	}
	private boil() { return Math.floor(this.time * 8); }
	/** 12 fps drawing index (effects are animated on twos) */
	private step() { return Math.floor(this.time * 12 + 1e-4); }
	private pal() { return PAL[this.mood] ?? PAL.sunset; }
	private grain() { if (!GRAIN) GRAIN = this.sg.createPattern(grainCanvas(), 'repeat'); return GRAIN!; }
	/** composite the scratch region onto the overlay; with a depth d (m) the pixels hidden by nearer scene geometry are cut out first */
	private compose(x0: number, y0: number, x1: number, y1: number, d: number | null, alpha = 1) {
		x0 = Math.max(0, Math.floor(x0)); y0 = Math.max(0, Math.floor(y0)); x1 = Math.min(W, Math.ceil(x1)); y1 = Math.min(H, Math.ceil(y1));
		const w = x1 - x0, h = y1 - y0; if (w <= 0 || h <= 0) return;
		const g = this.sg;
		if (d !== null && this.depth.valid) {
			const m = this.depth.mask(x0, y0, x1, y1, d, this.mdata);
			if (m) {
				this.mg.putImageData(this.mdata, 0, 0, 0, 0, m.hw, m.hh);
				g.save(); g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = 'destination-out'; g.imageSmoothingEnabled = true;
				g.drawImage(this.mc, 0, 0, m.hw, m.hh, m.hx * 2, m.hy * 2, m.hw * 2, m.hh * 2); g.restore();
			}
		}
		const c = this.rc; c.save(); c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = clamp(alpha); c.drawImage(this.sc, x0, y0, w, h, x0, y0, w, h); c.restore();
		g.save(); g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, W, H); g.restore();   // r7b: whole layer (spills outside the box must not survive)
	}
	/** composite the scratch layer region onto the overlay with chalk grain and a faint dust halo */
	private flush(x0: number, y0: number, x1: number, y1: number, o: {alpha?: number; grain?: number; glow?: number} = {}) {
		x0 = Math.max(0, Math.floor(x0)); y0 = Math.max(0, Math.floor(y0)); x1 = Math.min(W, Math.ceil(x1)); y1 = Math.min(H, Math.ceil(y1));
		const w = x1 - x0, h = y1 - y0; if (w <= 0 || h <= 0) return;
		const g = this.sg, c = this.rc;
		const gr = o.grain ?? 0.55;
		if (gr > 0) { g.save(); g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = 'destination-out'; g.globalAlpha = gr; g.fillStyle = this.grain(); g.fillRect(x0, y0, w, h); g.restore(); }
		c.save(); c.setTransform(1, 0, 0, 1, 0, 0);
		const a = o.alpha ?? 1, glow = o.glow ?? 0.3;
		if (glow > 0) { c.globalAlpha = a * glow; c.filter = 'blur(5px)'; c.drawImage(this.sc, x0, y0, w, h, x0, y0, w, h); c.filter = 'none'; }
		c.globalAlpha = a; c.drawImage(this.sc, x0, y0, w, h, x0, y0, w, h);
		c.restore();
		g.save(); g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, W, H); g.restore();   // r7b: whole layer (spills outside the box must not survive)
	}

	// =====================================================================  CHALK
	/** variable-pressure chalk stroke into ctx g; returns tip, bbox */
	private stroke(g: CanvasRenderingContext2D, P: Pt[], upto: number, o: ChalkOpts, w: number, seed: number) {
		const {pts, len} = resample(P, 3);
		const lim = len * upto;
		const wob = o.wob ?? 1.4, pres = o.pressure ?? 0.35, taper = o.taper ?? true;
		let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9, tip: Pt = [pts[0]?.x ?? 0, pts[0]?.y ?? 0], tipN: Pt = [0, 1];
		g.lineCap = 'round'; g.lineJoin = 'round'; g.strokeStyle = o.color ?? '#fffdf5';
		for (let pass = 0; pass < 2; pass++) {
			const sd = seed * 7.3 + pass * 31.7;
			const off = pass ? w * 0.22 : 0;
			g.globalAlpha = pass ? 0.55 : 1;
			let px = 0, py = 0;
			for (let i = 0; i < pts.length; i++) {
				const q = pts[i]; if (q.s > lim) break;
				const j = (n1(q.s * 0.018 + sd) - 0.5) * 2 * wob + (n1(q.s * 0.09 + sd * 2) - 0.5) * wob * 0.6;
				const x = q.x + q.nx * (j + off), y = q.y + q.ny * (j + off * 0.6);
				if (i > 0) {
					let ww = w * (1 - pres * 0.5 + pres * n1(q.s * 0.011 + sd * 3)) * (pass ? 0.55 : 1);
					if (taper) ww *= Math.min(1, 0.45 + Math.min(q.s, len - q.s) / 22);
					g.lineWidth = Math.max(0.8, ww);
					g.beginPath(); g.moveTo(px, py); g.lineTo(x, y); g.stroke();
				}
				px = x; py = y;
				if (!pass) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); tip = [x, y]; tipN = [q.nx, q.ny]; }
			}
		}
		g.globalAlpha = 1;
		return {tip, tipN, bb: [x0 - w * 2 - 8, y0 - w * 2 - 8, x1 + w * 2 + 8, y1 + w * 2 + 8] as [number, number, number, number], pts, lim};
	}
	/** dust falling off the chalk tip while drawing */
	private tipDust(x: number, y: number, w: number, seed: number, color = '#fffdf5') {
		const c = this.rc; c.save(); c.fillStyle = color;
		const f = Math.floor(this.time * 30);
		for (let k = 0; k < 16; k++) {
			const age = ((k + rnd(seed + k)) / 16);
			const ax = (rnd(seed + k * 3 + f * 0.01) - 0.5) * w * 3 + (rnd(k + f) - 0.5) * 6 * age;
			const ay = age * age * 46 + (rnd(seed + k * 5) - 0.5) * w;
			c.globalAlpha = (1 - age) * 0.85; const s = (1 - age) * 2.6 + 0.8;
			c.fillRect(x + ax, y + ay, s, s);
		}
		c.globalAlpha = 0.9; c.beginPath(); c.arc(x, y, w * 0.7, 0, 7); c.fill();
		c.restore();
	}
	/** turn sample points into flying chalk dust; b = 0..1 */
	private dustOut(src: {x: number; y: number}[], b: number, seed: number, o: {color?: string; size?: number; cx?: number; cy?: number; spread?: number} = {}) {
		if (b <= 0 || !src.length) return;
		const c = this.rc; c.save(); c.fillStyle = o.color ?? '#fffdf5';
		let cx = o.cx, cy = o.cy;
		if (cx === undefined || cy === undefined) { cx = 0; cy = 0; for (const p of src) { cx += p.x; cy += p.y; } cx /= src.length; cy /= src.length; }
		const sp = o.spread ?? 1;
		for (let i = 0; i < src.length; i++) {
			const p = src[i]; const r1 = rnd(seed + i * 1.3), r2 = rnd(seed + i * 2.7), r3 = rnd(seed + i * 4.1);
			const dx = p.x - cx!, dy = p.y - cy!, dl = Math.hypot(dx, dy) + 1;
			const delay = r3 * 0.35; const bb = clamp((b - delay) / (1 - delay * 0.6));
			if (bb <= 0) { c.globalAlpha = 0.9; c.fillRect(p.x, p.y, 2, 2); continue; }
			const e = 1 - Math.pow(1 - bb, 2);
			const v = (40 + r1 * 200) * sp;
			const x = p.x + (dx / dl) * v * e + (r2 - 0.5) * 60 * e * sp + Math.sin(bb * 6 + i) * 4 * bb;
			const y = p.y + (dy / dl) * v * e * 0.6 - 40 * e * sp + 220 * bb * bb * sp * (0.4 + r1);
			const s = (o.size ?? 2.6) * (0.6 + r2 * 0.9) * (1 - bb * 0.5);
			c.globalAlpha = Math.pow(1 - bb, 1.4) * 0.95;
			c.fillRect(x - s / 2, y - s / 2, s, s);
		}
		c.restore();
	}
	/** hand-drawn chalk polyline (screen px). prog 0..1 draws it on; o.burst 0..1 dissolves it into dust. */
	chalk(pts: Pt[], prog = 1, o: ChalkOpts = {}) {
		if (prog <= 0 || pts.length < 2) return;
		const w = Math.max(5, (o.w ?? 5) * this.chalkScale);
		const seed = (o.seed ?? 1) * 13 + this.boil() * 0.37;
		const P = o.close ? [...pts, pts[0]] : pts;
		const burst = o.burst ?? 0;
		const g = this.sg;
		if (burst < 1) {
			const r = this.stroke(g, P, clamp(prog), o, w, seed);
			this.flush(r.bb[0], r.bb[1], r.bb[2], r.bb[3], {alpha: (o.alpha ?? 0.96) * (1 - clamp(burst * 2.5)), grain: o.grain ?? 0.55});
			if (prog < 1 && (o.tipDust ?? true) && burst <= 0) this.tipDust(r.tip[0], r.tip[1], w, seed, o.color);
			if (burst > 0) this.dustOut(r.pts.filter((q, i) => q.s <= r.lim && i % 2 === 0).flatMap((q, i) => [{x: q.x + (rnd(i) - 0.5) * w, y: q.y + (rnd(i + 9) - 0.5) * w}, {x: q.x + (rnd(i + 3) - 0.5) * w, y: q.y + (rnd(i + 5) - 0.5) * w}]), burst, (o.seed ?? 1) * 17, {color: o.color});
		} else return;
	}
	circle(cx: number, cy: number, rx: number, ry: number, prog = 1, o: ChalkOpts = {}) {
		const pts: Pt[] = [];
		const s = o.seed ?? 1;
		for (let i = 0; i <= 48; i++) { const a = (i / 48) * Math.PI * 2.06 - Math.PI / 2; const k = 1 + (n1(i * 0.35 + s * 5) - 0.5) * 0.06; pts.push([cx + Math.cos(a) * rx * k, cy + Math.sin(a) * ry * k]); }
		this.chalk(pts, prog, o);
	}
	/** text; by default rendered as chalk (grainy) with a soft ink rim for legibility and a wipe-on reveal with dust */
	text(str: string, x: number, y: number, size: number, o: {font?: string; color?: string; rot?: number; align?: CanvasTextAlign; prog?: number; stroke?: string; sw?: number; weight?: number; alpha?: number;
		chalk?: boolean; burst?: number; reveal?: 'wipe' | 'pop'} = {}) {
		const prog = o.prog ?? 1; if (prog <= 0) return;
		const chalk = o.chalk ?? true;
		size = Math.max(size * this.textScale, 56);
		const font = `${o.weight ?? 400} ${size}px ${o.font ?? 'Neucha'}`;
		if (!chalk) {
			const c = this.rc; c.save(); c.translate(x, y); c.rotate(o.rot ?? 0);
			const sc = prog < 1 ? 0.6 + 0.4 * (1 - Math.pow(1 - prog, 3)) : 1; c.scale(sc, sc); c.globalAlpha = clamp(prog * 3) * (o.alpha ?? 1);
			c.font = font; c.textAlign = o.align ?? 'center'; c.textBaseline = 'middle';
			if (o.stroke) { c.lineWidth = o.sw ?? size * 0.16; c.strokeStyle = o.stroke; c.lineJoin = 'round'; c.strokeText(str, 0, 0); }
			c.fillStyle = o.color ?? '#fffdf5'; c.fillText(str, 0, 0); c.restore(); return;
		}
		const g = this.sg; const burst = o.burst ?? 0;
		g.save(); g.font = font; g.textAlign = o.align ?? 'center'; g.textBaseline = 'middle';
		const tw = g.measureText(str).width; const ax = g.textAlign === 'center' ? -tw / 2 : g.textAlign === 'right' || g.textAlign === 'end' ? -tw : 0;
		const reveal = o.reveal ?? 'wipe';
		const pop = reveal === 'pop' ? (prog < 1 ? 0.6 + 0.4 * (1 - Math.pow(1 - prog, 3)) : 1) : 1 + 0.06 * Math.sin(clamp(prog) * Math.PI);
		g.translate(x, y); g.rotate(o.rot ?? 0); g.scale(pop, pop);
		const wipe = reveal === 'wipe' ? clamp(prog * 1.08) : 1;
		const edge = ax - 10 + (tw + 20) * wipe;
		if (wipe < 1) {   // jagged wipe front
			g.beginPath(); g.moveTo(ax - 20, -size); g.lineTo(edge, -size);
			for (let i = 0; i <= 10; i++) g.lineTo(edge + (rnd(i + Math.floor(this.time * 15)) - 0.5) * size * 0.18, -size + (i / 10) * size * 2);
			g.lineTo(ax - 20, size); g.closePath(); g.clip();
		}
		// soft ink rim (legibility over busy backgrounds)
		if (o.stroke) { g.globalAlpha = 0.72; g.lineWidth = (o.sw ?? size * 0.13) * 0.85; g.strokeStyle = o.stroke; g.lineJoin = 'round'; g.strokeText(str, 0, 0); }
		g.globalAlpha = 1;
		// chalk body: fill + slightly offset second pass + thin stroke for a drawn edge
		g.fillStyle = o.color ?? '#fffdf5'; g.strokeStyle = o.color ?? '#fffdf5';
		g.fillText(str, 0, 0); g.globalAlpha = 0.5; g.fillText(str, size * 0.012, -size * 0.01); g.globalAlpha = 0.8; g.lineWidth = size * 0.02; g.strokeText(str, 0, 0);
		g.restore();
		const R = Math.max(tw, size) * pop * 0.75 + size;
		const bx0 = x - R, by0 = y - R, bx1 = x + R, by1 = y + R;
		if (burst > 0) {   // sample lit pixels → dust
			const pts = this.sampleScratch(bx0, by0, bx1, by1, 700, 7);
			this.flush(bx0, by0, bx1, by1, {alpha: clamp(prog * 3) * (o.alpha ?? 1) * (1 - clamp(burst * 3)), grain: 0.35});
			this.dustOut(pts, burst, 23, {color: o.color, size: 3});
			return;
		}
		this.flush(bx0, by0, bx1, by1, {alpha: clamp(prog * 3) * (o.alpha ?? 1), grain: 0.35, glow: 0.25});
		if (wipe < 1 && wipe > 0) {
			const c = Math.cos(o.rot ?? 0), s = Math.sin(o.rot ?? 0);
			const ex = x + edge * c, ey = y + edge * s;
			this.tipDust(ex, ey + size * 0.2, size * 0.05, 5, o.color);
		}
	}
	/** random lit pixels of the scratch canvas in a box (before flush) */
	private sampleScratch(x0: number, y0: number, x1: number, y1: number, n: number, seed: number) {
		x0 = Math.max(0, Math.floor(x0)); y0 = Math.max(0, Math.floor(y0)); x1 = Math.min(W, Math.ceil(x1)); y1 = Math.min(H, Math.ceil(y1));
		const w = x1 - x0, h = y1 - y0; const out: {x: number; y: number}[] = []; if (w <= 0 || h <= 0) return out;
		const d = this.sg.getImageData(x0, y0, w, h).data;
		for (let k = 0; k < n * 12 && out.length < n; k++) {
			const px = Math.floor(rnd(seed + k * 1.91) * w), py = Math.floor(rnd(seed + k * 3.07 + 5) * h);
			if (d[(py * w + px) * 4 + 3] > 120) out.push({x: x0 + px, y: y0 + py});
		}
		return out;
	}
	/** big chalk numeral / label: CaveatBrush, wipe-on with dust. size in px at 1080p */
	chalkText(str: string, x: number, y: number, size: number, prog = 1, o: Parameters<Overlay['text']>[4] = {}) {
		this.text(str, x, y, size, {font: 'Neucha', stroke: '#241a26', sw: size * 0.08, ...o, prog});
	}
	/** acting chalk figure: pose (or blend of two poses), feet at (x,y) screen px, height px. prog = draw-on, o.burst = dissolve */
	chalkFigure(pose: Pose, x: number, y: number, height: number, prog = 1, o: ChalkFigOpts & {burst?: number; alpha?: number; color?: string} = {}) {
		if (prog <= 0) return;
		const g = this.sg;
		const bb = drawChalkFigure(g, pose, x, y, height, {...o, time: this.time, color: o.color ?? '#fffdf5'});
		const burst = o.burst ?? 0;
		// draw-on: vertical sweep from the head down with a ragged front + dust
		if (prog < 1) {
			const fy = bb[1] + (bb[3] - bb[1]) * clamp(prog);
			g.save(); g.globalCompositeOperation = 'destination-out'; g.beginPath(); g.moveTo(bb[0] - 10, bb[3] + 10); g.lineTo(bb[0] - 10, fy);
			for (let i = 0; i <= 12; i++) g.lineTo(bb[0] + ((bb[2] - bb[0]) * i) / 12, fy + (rnd(i + Math.floor(this.time * 15) * 3) - 0.5) * height * 0.05);
			g.lineTo(bb[2] + 10, bb[3] + 10); g.closePath(); g.fill(); g.restore();
		}
		let pts: {x: number; y: number}[] = [];
		if (burst > 0) pts = this.sampleScratch(bb[0], bb[1], bb[2], bb[3], 1100, (o.seed ?? 1) * 11);
		this.flush(bb[0], bb[1], bb[2], bb[3], {alpha: (o.alpha ?? 1) * (1 - clamp(burst * 2.2)), grain: o.hatch === false ? 0.5 : 0.32});
		if (prog < 1) { const fy = bb[1] + (bb[3] - bb[1]) * clamp(prog); for (let k = 0; k < 3; k++) this.tipDust(lerp(bb[0], bb[2], rnd(k * 7 + Math.floor(this.time * 10))), fy, 4, k * 9, o.color); }
		if (burst > 0) this.dustOut(pts, burst, (o.seed ?? 1) * 31, {color: o.color, size: 3.2, cy: (bb[1] + bb[3]) / 2});
	}
	/** named chalk shapes in a box (x,y = top-left, w,h): 'car' | 'barbell' | 'arrow' | 'star'. Strokes are drawn in order by prog. */
	chalkShape(name: keyof typeof SHAPES, x: number, y: number, w: number, h: number, prog = 1, o: ChalkOpts = {}) {
		const strokes = SHAPES[name]; const n = strokes.length;
		strokes.forEach((s, i) => {
			const p = clamp(prog * n - i); if (p <= 0) return;
			this.chalk(s.map(([u, v]) => [x + u * w, y + v * h] as Pt), p, {...o, seed: (o.seed ?? 1) + i, close: false});
		});
	}

	// =====================================================================  SPEED / IMPACT LINES
	/** radial speed lines converging on (cx,cy): tapered wedges, varied weights, a few heavy strokes (redrawn on twos) */
	speed(cx: number, cy: number, amt: number, o: {color?: string; n?: number; inner?: number; seed?: number; dark?: string} = {}) {
		if (amt <= 0) return;
		const c = this.rc; const n = o.n ?? 80; const seed = (o.seed ?? 3) + this.step() * 5;
		c.save();
		const R = Math.hypot(W, H);
		for (let i = 0; i < n; i++) {
			const a = rnd(seed + i) * Math.PI * 2; const heavy = rnd(seed + i * 13) > 0.88;
			const inner = (o.inner ?? 0.38) * R * (0.65 + rnd(seed + i * 3) * 0.7) * (heavy ? 1.1 : 1);
			const wd = (heavy ? 0.018 : 0.003) + rnd(seed + i * 7) * (heavy ? 0.02 : 0.008);
			c.fillStyle = o.dark && rnd(seed + i * 17) > 0.75 ? o.dark : o.color ?? '#ffffff';
			c.globalAlpha = clamp(amt) * (heavy ? 0.9 : 0.45 + rnd(seed + i * 11) * 0.45);
			c.beginPath();
			c.moveTo(cx + Math.cos(a) * inner, cy + Math.sin(a) * inner);
			c.quadraticCurveTo(cx + Math.cos(a - wd * 0.6) * (inner + R) * 0.5, cy + Math.sin(a - wd * 0.6) * (inner + R) * 0.5, cx + Math.cos(a - wd) * R, cy + Math.sin(a - wd) * R);
			c.lineTo(cx + Math.cos(a + wd) * R, cy + Math.sin(a + wd) * R);
			c.quadraticCurveTo(cx + Math.cos(a + wd * 0.6) * (inner + R) * 0.5, cy + Math.sin(a + wd * 0.6) * (inner + R) * 0.5, cx + Math.cos(a) * inner, cy + Math.sin(a) * inner);
			c.fill();
		}
		c.restore();
	}
	/** parallel streaks (direction in radians): tapered lens strokes of varied weight, a few with a dark ink twin (redrawn on twos) */
	streaks(ang: number, amt: number, o: {color?: string; n?: number; seed?: number; len?: number} = {}) {
		if (amt <= 0) return;
		// r7: these read as rain when they cross the whole frame (thin white verticals in a sunny sky). Now they are action speed lines:
		// half as many, kept to the two outer bands of the frame (never across the subject in the middle), lens-shaped (both ends
		// tapered), a third of them in ink so they read as drawn lines, not falling water.
		const c = this.rc; const n = Math.round((o.n ?? 46) * 0.5); const seed = (o.seed ?? 9) + this.step() * 3;
		c.save(); c.translate(W / 2, H / 2); c.rotate(ang);
		const across = Math.abs(Math.cos(ang)) > 0.7 ? H : W;   // extent perpendicular to the lines
		for (let i = 0; i < n; i++) {
			const sgn = rnd(seed + i * 23) > 0.5 ? 1 : -1;
			const y = sgn * across * (0.3 + rnd(seed + i) * 0.22), x = (rnd(seed + i * 5) - 0.5) * 2400, L = (o.len ?? 420) * (0.5 + rnd(seed + i * 9));
			const heavy = rnd(seed + i * 19) > 0.8;
			const hw = (heavy ? 3.5 : 1.2) + rnd(seed + i * 13) * (heavy ? 4 : 1.6);
			c.fillStyle = rnd(seed + i * 29) > 0.66 ? '#241a26' : o.color ?? '#ffffff';
			c.globalAlpha = clamp(amt) * (heavy ? 0.7 : 0.3 + rnd(seed + i * 11) * 0.4);
			c.beginPath(); c.moveTo(x, y); c.quadraticCurveTo(x + L * 0.5, y - hw, x + L, y); c.quadraticCurveTo(x + L * 0.5, y + hw, x, y); c.fill();
		}
		c.restore();
	}
	/** r7: a drawn action smear (the in-between of a very fast move): every part is an elongated, curved, tapering shape in the part's
	 *  own colour following its world path, with an ink edge and a faint inner light line, plus 2-3 trailing speed lines. Depth-tested
	 *  just BEHIND the part, so the body itself covers the start and only the drag that sticks out of the silhouette shows.
	 *  Hard caps: a shape is never wider than its part, never longer than maxLen px, and all shapes together stay under 3% of the frame. */
	smear(parts: SmearPart[], k: number, o: {lines?: number; seed?: number; maxLen?: number; ink?: string} = {}) {
		if (k <= 0.01 || !parts.length) return;
		const g = this.sg; const ink = o.ink ?? '#241a26'; const seed = o.seed ?? 3; const maxLen = o.maxLen ?? 380;
		type R = {scr: number[][]; w: number; L: number; col: string; d: number};
		const rs: R[] = [];
		for (const p of parts) {
			if (p.pts.length < 2) continue;
			const scr: number[][] = []; let ok = true;
			for (const v of p.pts) { const q = this.P(v); if (q[2] < 0) { ok = false; break; } scr.push([q[0], q[1]]); }
			if (!ok) continue;
			const w = p.w * this.scaleAt(p.pts[0]);
			let L = 0; for (let i = 1; i < scr.length; i++) L += Math.hypot(scr[i][0] - scr[i - 1][0], scr[i][1] - scr[i - 1][1]);
			if (L < Math.max(10, w * 0.6) || w < 3) continue;
			rs.push({scr, w: Math.min(w, 140), L, col: p.col, d: this.vz(p.pts[0]) + 0.04});
		}
		if (!rs.length) return;
		// length cap: per shape and by total area (tapered shape ~ 0.55 * L * w)
		let area = 0; for (const r of rs) area += 0.55 * Math.min(r.L, maxLen) * r.w;
		const aK = Math.min(1, (0.03 * W * H) / Math.max(1, area));
		const trim = (r: R) => {   // shorten the polyline to the capped length
			const want = Math.min(r.L, maxLen) * aK; if (want >= r.L - 0.5) return r.scr;
			const out = [r.scr[0]]; let acc = 0;
			for (let i = 1; i < r.scr.length; i++) { const a = r.scr[i - 1], b = r.scr[i]; const s = Math.hypot(b[0] - a[0], b[1] - a[1]); if (acc + s >= want) { const f = (want - acc) / Math.max(1e-6, s); out.push([lerp(a[0], b[0], f), lerp(a[1], b[1], f)]); break; } acc += s; out.push(b); }
			return out;
		};
		const smooth = (pts: number[][]) => {   // Catmull-Rom resample -> curved
			if (pts.length < 3) return pts; const o2: number[][] = [];
			for (let i = 0; i < pts.length - 1; i++) { const p0 = pts[Math.max(0, i - 1)], p1 = pts[i], p2 = pts[i + 1], p3 = pts[Math.min(pts.length - 1, i + 2)];
				for (let s = 0; s < 4; s++) { const t = s / 4, t2 = t * t, t3 = t2 * t; o2.push([0, 1].map((j) => 0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2 + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3))); } }
			o2.push(pts[pts.length - 1]); return o2;
		};
		const outline = (pts: number[][], w0: number) => {
			const Lp: number[][] = [], Rp: number[][] = []; const n = pts.length;
			for (let i = 0; i < n; i++) {
				const a = pts[Math.max(0, i - 1)], b = pts[Math.min(n - 1, i + 1)]; const dx = b[0] - a[0], dy = b[1] - a[1], dd = Math.hypot(dx, dy) || 1;
				const u = i / (n - 1); const w = (w0 / 2) * Math.pow(1 - u, 0.75) * (1 + 0.08 * Math.sin(u * 9 + seed));
				Lp.push([pts[i][0] - dy / dd * w, pts[i][1] + dx / dd * w]); Rp.push([pts[i][0] + dy / dd * w, pts[i][1] - dx / dd * w]);
			}
			return [...Lp, ...Rp.reverse()];
		};
		for (const r of rs) {
			const pts = smooth(trim(r)); if (pts.length < 2) continue;
			const poly = outline(pts, r.w * 0.92);
			let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9; for (const [x, y] of poly) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
			g.save(); g.lineJoin = 'round'; g.lineCap = 'round';
			g.beginPath(); poly.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.closePath();
			g.globalAlpha = clamp(k) * 0.95; g.fillStyle = r.col; g.fill();
			g.globalAlpha = clamp(k); g.strokeStyle = ink; g.lineWidth = clamp(r.w * 0.06, 2, 3.6); g.stroke();
			// inner light line (volume) along the first half
			const half = pts.slice(0, Math.max(2, Math.ceil(pts.length * 0.55)));
			g.globalAlpha = clamp(k) * 0.4; g.fillStyle = mixHex(r.col, '#ffffff', 0.55); taper(g, half.map(([x, y]) => [x - r.w * 0.12, y - r.w * 0.08]), r.w * 0.18, 0.5);
			g.restore();
			this.compose(x0 - 6, y0 - 6, x1 + 6, y1 + 6, r.d);
		}
		// 2-3 trailing speed lines beside the widest shape
		const m = rs.reduce((a, b) => (b.w * b.L > a.w * a.L ? b : a));
		const mp = smooth(trim(m)); const n = Math.min(3, o.lines ?? 3);
		if (mp.length >= 2 && n > 0) {
			const e = mp[mp.length - 1], s0 = mp[0]; const dx = e[0] - s0[0], dy = e[1] - s0[1], dd = Math.hypot(dx, dy) || 1; const ux = dx / dd, uy = dy / dd;
			let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
			g.save();
			for (let i = 0; i < n; i++) {
				const side = (i - (n - 1) / 2) * m.w * 0.9 + (rnd(seed + i) - 0.5) * m.w * 0.3; const st0 = dd * (0.15 + rnd(seed + i * 3) * 0.25); const L = dd * (0.9 + rnd(seed + i * 5) * 0.5);
				const a = [s0[0] + ux * st0 - uy * side, s0[1] + uy * st0 + ux * side], b = [a[0] + ux * L, a[1] + uy * L];
				g.globalAlpha = clamp(k) * 0.85; g.fillStyle = i % 2 ? '#fffaf0' : ink; taper(g, [a, [lerp(a[0], b[0], 0.5), lerp(a[1], b[1], 0.5)], b], 4.5 - i, 0.4);
				x0 = Math.min(x0, a[0], b[0]); y0 = Math.min(y0, a[1], b[1]); x1 = Math.max(x1, a[0], b[0]); y1 = Math.max(y1, a[1], b[1]);
			}
			g.restore();
			this.compose(x0 - 8, y0 - 8, x1 + 8, y1 + 8, m.d);
		}
	}
	/** curved wind swooshes drifting along `ang`: filled tapered strokes with a hooked tail; t = seconds (stepped on twos) */
	wind(ang: number, t: number, amt = 1, o: {color?: string; n?: number; seed?: number; len?: number; speed?: number} = {}) {
		if (amt <= 0) return;
		const tq = Math.floor(t * 12) / 12;
		const c = this.rc; const n = o.n ?? 14; const seed = o.seed ?? 4; const L = o.len ?? 360;
		c.save(); c.translate(W / 2, H / 2); c.rotate(ang); c.fillStyle = o.color ?? '#ffffff';
		const sp0 = o.speed ?? 900;
		for (let i = 0; i < n; i++) {
			const sp = sp0 * (0.6 + rnd(seed + i * 3) * 0.8);
			const x = ((rnd(seed + i) * 3000 + tq * sp) % 3000) - 1500, y = (rnd(seed + i * 5) - 0.5) * 1100;
			const curl = (rnd(seed + i * 7) - 0.5) * 140; const len = L * (0.5 + rnd(seed + i * 9));
			const lw = 2 + rnd(seed + i * 11) * 4.5;
			const pts: number[][] = [];
			for (let k = 0; k <= 12; k++) { const u = k / 12; pts.push([x + len * u, y + Math.sin(u * Math.PI) * curl * u]); }
			if (rnd(seed + i * 13) > 0.55) { const e = pts[pts.length - 1]; for (let k = 1; k <= 5; k++) { const a = (k / 5) * Math.PI * 0.9; pts.push([e[0] + Math.sin(a) * lw * 3, e[1] - Math.sign(curl || 1) * (1 - Math.cos(a)) * lw * 2.2]); } }
			c.globalAlpha = clamp(amt) * (0.45 + rnd(seed + i * 17) * 0.4);
			taper(c, pts, 0.3, lw); // thin tail, thicker head
		}
		c.restore();
	}
	/** manga impact spikes (light/dark mix) + star at the centre */
	impact(cx: number, cy: number, amt: number, o: {dark?: string; light?: string; n?: number; seed?: number; inner?: number; star?: boolean} = {}) {
		if (amt <= 0) return;
		const c = this.rc; const n = o.n ?? 52; const seed = (o.seed ?? 5) + (this.step() % 2) * 0.37; const R = Math.hypot(W, H);
		c.save(); c.globalAlpha = clamp(amt);
		for (let i = 0; i < n; i++) {
			const a = (i / n) * Math.PI * 2 + rnd(seed + i) * 0.12; const heavy = rnd(seed + i * 11) > 0.8;
			const inner = (o.inner ?? 90) * (0.5 + rnd(seed + i * 3) * 1.6);
			const wd = (heavy ? 0.03 : 0.006) + rnd(seed + i * 7) * (heavy ? 0.05 : 0.02);
			c.fillStyle = i % 3 === 0 ? (o.dark ?? '#120f22') : (o.light ?? '#fff6d8');
			c.beginPath();
			c.moveTo(cx + Math.cos(a) * inner, cy + Math.sin(a) * inner);
			c.lineTo(cx + Math.cos(a - wd) * R, cy + Math.sin(a - wd) * R);
			c.lineTo(cx + Math.cos(a + wd) * R, cy + Math.sin(a + wd) * R);
			c.fill();
		}
		c.restore();
		if (o.star ?? true) this.star(cx, cy, (o.inner ?? 90) * 0.55, {fill: o.light ?? '#fff6d8', ink: o.dark ?? '#120f22', seed: o.seed ?? 5});
	}
	/** drawn burst star: irregular spikes, hot core, ink edge; o.rays = thin rays shooting out */
	star(cx: number, cy: number, r: number, o: {fill?: string; ink?: string; seed?: number; points?: number; lw?: number; rays?: number; core?: string} = {}) {
		const fill = o.fill ?? '#fff6d8';
		drawStar(this.rc, cx, cy, r, (o.seed ?? 1) + (this.step() % 2) * 0.5, {fill, ink: o.ink ?? '#241a26', points: o.points ?? 8, lw: o.lw ?? Math.max(2, r * 0.08), rays: o.rays, rayC: fill,
			core: o.core ?? (luma(fill) > 0.5 ? '#ffffff' : mixHex(fill, '#000000', 0.3))});
	}

	// =====================================================================  GROUND FX (world space)
	private ground(world: THREE.Vector3, r: number, a: number) { return this.P(world.clone().add(new THREE.Vector3(Math.cos(a) * r, 0, Math.sin(a) * r))); }
	/** expanding shockwave on the ground (was a chalk ring): drawn white band broken into tapered arcs */
	ring(world: THREE.Vector3, radius: number, alpha: number, o: {w?: number; seed?: number; color?: string} = {}) {
		if (alpha <= 0 || radius <= 0) return;
		const sc = this.scaleAt(world); const bw = Math.max(3, (o.w ?? 6) * 1.6) / Math.max(sc, 1e-3);
		this.band(world, radius, Math.min(bw, radius * 0.5), clamp(alpha), o.color ?? '#fffdf5', o.seed ?? 4);
	}
	/** ground ring of tapered arc pieces (drawn shock wave) composited behind anything standing in front of it */
	private band(world: THREE.Vector3, R: number, bw: number, a: number, color: string, seed: number) {
		const g = this.sg; const pal = this.pal();
		const segs = 5 + Math.floor(rnd(seed * 3.3) * 4); const a0 = rnd(seed * 7.1) * Math.PI * 2;
		let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
		g.save(); g.lineJoin = 'round';
		for (let s = 0; s < segs; s++) {
			const sa = a0 + (s / segs) * Math.PI * 2 + (rnd(seed + s) - 0.5) * 0.2;
			const span = (Math.PI * 2 / segs) * (0.62 + rnd(seed + s * 2.7) * 0.3);
			const outer: Pt[] = [], inner: Pt[] = []; let ok = true;
			const N = 16;
			for (let i = 0; i <= N; i++) {
				const u = i / N, an = sa + span * u; const tp = Math.pow(Math.sin(Math.PI * u), 0.55);
				const wob = 1 + (n1(i * 0.4 + s * 3 + seed * 3) - 0.5) * 0.06;
				const p = this.ground(world, R * wob, an), q = this.ground(world, Math.max(0.01, R * wob - bw * tp * (0.7 + 0.5 * rnd(seed + s * 5))), an);
				if (p[2] < 0 || q[2] < 0) { ok = false; break; }
				outer.push([p[0], p[1]]); inner.push([q[0], q[1]]);
			}
			if (!ok) continue;
			g.globalAlpha = a; g.fillStyle = color;
			g.beginPath(); outer.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); for (let i = inner.length - 1; i >= 0; i--) g.lineTo(inner[i][0], inner[i][1]); g.closePath(); g.fill();
			g.globalAlpha = a * 0.75; g.strokeStyle = pal.ink; g.lineWidth = 1.6; g.beginPath(); outer.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.stroke();
			for (const [x, y] of [...outer, ...inner]) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
		}
		g.restore();
		if (x1 > x0) this.compose(x0 - 6, y0 - 6, x1 + 6, y1 + 6, this.vz(world) + R * 0.2);
	}
	/** shockwave ring: t = seconds since impact; radius = final radius (m) */
	shock(world: THREE.Vector3, t: number, o: {radius?: number; life?: number; w?: number; color?: string; seed?: number; second?: boolean} = {}) {
		const life = o.life ?? 0.6; if (t < 0 || t > life) return;
		t = Math.floor(t * 12 + 1e-4) / 12 + 1 / 24;
		const u = clamp(t / life); const R = (o.radius ?? 4) * (1 - Math.pow(1 - u, 2.6));
		const wk = (o.w ?? 0.16) > 1 ? (o.w ?? 6) * 0.025 : o.w ?? 0.16;
		const bw = R * wk * (1 - u * 0.6);
		this.band(world, R, bw, Math.pow(1 - u, 0.7), o.color ?? '#fffdf5', o.seed ?? 3);
		if (o.second ?? true) { const u2 = clamp(u * 1.4 - 0.15); if (u2 > 0 && u2 < 1) this.band(world, (o.radius ?? 4) * 0.55 * (1 - Math.pow(1 - u2, 2.2)), bw * 0.6, (1 - u2) * 0.8, o.color ?? '#fffdf5', (o.seed ?? 3) + 7); }
	}
	/** ground cracks growing from a point: t 0..1 growth (keep calling with 1 afterwards: the damage stays), radius m.
	 *  Jagged dark fissures tapering out with branches, a lit lip on one side, a crater ringed by uplifted slabs. */
	crack(world: THREE.Vector3, t: number, o: {radius?: number; n?: number; seed?: number; ink?: string; light?: string; w?: number; alpha?: number} = {}) {
		if (t <= 0) return;
		const R = o.radius ?? 2.2, n = o.n ?? 7, seed = o.seed ?? 5; const gr = clamp(t);
		const sc = this.scaleAt(world); const g = this.sg; const pal = this.pal();
		const c0 = this.P(world); const gcol = c0[2] > 0 ? this.depth.colorAt(c0[0], c0[1], 24) : null;
		const ink = o.ink ?? '#1f1826', lip = o.light ?? (gcol ? mixHex(gcol, '#fff6e8', 0.45) : 'rgba(255,248,235,0.6)');
		const W0 = Math.max(3.4, (o.w ?? 0.045) * sc * 1.25);   // r7: never hair-thin
		let bx0 = 1e9, by0 = 1e9, bx1 = -1e9, by1 = -1e9;
		const ext = (x: number, y: number, m = 6) => { bx0 = Math.min(bx0, x - m); by0 = Math.min(by0, y - m); bx1 = Math.max(bx1, x + m); by1 = Math.max(by1, y + m); };
		g.save(); g.lineJoin = 'miter'; g.globalAlpha = o.alpha ?? 1;
		const branch = (x: number, z: number, a: number, len: number, w0: number, depth: number, sd: number, delay: number) => {
			const segs = 8; let px = x, pz = z; const pts: [number, number][] = [[x, z]];
			for (let i = 1; i <= segs; i++) {
				// r7: a real crack runs fairly straight with sharp small jags (was a ±0.5 rad random walk = a scribble)
				a += (rnd(sd + i * 3.1) - 0.5) * 0.35; const jag = (i % 2 ? 1 : -1) * (0.2 + rnd(sd + i * 4.3) * 0.25); const L = (len / segs) * (0.8 + rnd(sd + i) * 0.4);
				px += Math.cos(a + jag) * L; pz += Math.sin(a + jag) * L; pts.push([px, pz]);
				if (depth < 1 && i >= 2 && i <= 6 && rnd(sd + i * 7.7) > 0.5) branch(px, pz, a + (rnd(sd + i * 5) > 0.5 ? 0.6 : -0.6) + (rnd(sd + i * 9) - 0.5) * 0.3, len * (0.3 + rnd(sd + i * 2) * 0.25), w0 * 0.55, depth + 1, sd * 1.7 + i, delay + i / segs * 0.6);
			}
			const show = clamp((gr - delay * 0.35) / (0.55 + depth * 0.1)) * segs; if (show <= 0) return;
			const scr: number[][] = [];
			for (let i = 0; i < pts.length && i <= Math.ceil(show); i++) {
				const f = clamp(show - (i - 1));
				const [qx, qz] = i > 0 && f < 1 ? [lerp(pts[i - 1][0], pts[i][0], f), lerp(pts[i - 1][1], pts[i][1], f)] : pts[i];
				const p = this.P(world.clone().add(new THREE.Vector3(qx, 0, qz))); if (p[2] < 0) return;
				scr.push([p[0], p[1]]); ext(p[0], p[1], W0 * 2);
			}
			if (scr.length < 2) return;
			const wEnd = Math.max(0.6, w0 * (1 - scr.length / (segs + 1)) * 0.5);
			g.fillStyle = lip; taper(g, scr.map(([sx, sy]) => [sx - 0.25 * w0, sy - 0.6 * w0 - 0.8]), w0 * 0.7, wEnd * 0.8);   // lit lip
			g.fillStyle = ink; taper(g, scr, w0, wEnd);
		};
		for (let i = 0; i < n; i++) branch(0, 0, (i / n) * Math.PI * 2 + rnd(seed + i) * 0.6, R * (0.6 + rnd(seed + i * 3) * 0.5), W0 * (0.7 + rnd(seed + i * 9) * 0.7), 0, seed * 13 + i * 29, 0);
		// crater + uplifted slabs around it
		const cr = R * 0.2 * clamp(gr * 3);
		if (cr > 0) {
			const pts: Pt[] = [];
			for (let i = 0; i <= 16; i++) { const a = (i / 16) * Math.PI * 2; const p = this.ground(world, cr * (0.65 + rnd(seed + i * 2) * 0.55), a); if (p[2] < 0) { g.restore(); return; } pts.push([p[0], p[1]]); ext(p[0], p[1]); }
			g.beginPath(); pts.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.closePath(); g.fillStyle = mixHex(pal.rock, '#0d0a14', 0.55); g.fill();
			g.lineWidth = Math.max(1.5, W0 * 0.5); g.strokeStyle = ink; g.stroke();
			const k = 7 + Math.floor(rnd(seed * 2.2) * 4);
			for (let i = 0; i < k; i++) {
				const a = (i / k) * Math.PI * 2 + rnd(seed + i * 4.4) * 0.5; const rr = cr * (0.75 + rnd(seed + i * 6.1) * 0.55);
				const p = this.ground(world, rr, a); if (p[2] < 0) continue;
				const s = Math.min(70, cr * sc * (0.1 + rnd(seed + i * 8.3) * 0.12)) * clamp(gr * 2.5);
				if (s < 2) continue;
				const gc = this.depth.colorAt(p[0], p[1], 8) ?? pal.rock;
				drawShard(g, p[0], p[1] - s * 0.2, s, a + Math.PI / 2 + (rnd(seed + i) - 0.5) * 0.6, 0.55 + rnd(seed + i * 3) * 0.5, seed * 31 + i,
					{face: mixHex(gc, '#ffffff', 0.18), side: mixHex(gc, '#0f0b16', 0.5), ink, edge: mixHex(gc, '#ffffff', 0.55), lw: Math.max(1.2, Math.min(2.6, s * 0.1))});
				ext(p[0], p[1], s * 1.6);
			}
		}
		g.restore();
		if (bx1 > bx0) this.compose(bx0, by0, bx1, by1, this.vz(world) + R * 0.25);
	}
	/** debris thrown from a point with real gravity: drawn tumbling shards (rock / asphalt slabs with a dark side plane, glass with
	 *  white glints when the colour is pale), smeared when fast, settling on the ground. t = seconds (stepped on twos) */
	debris(world: THREE.Vector3, t: number, o: {n?: number; speed?: number; up?: number; size?: number; color?: string; light?: string; seed?: number; life?: number; groundY?: number; gravity?: number} = {}) {
		const life = o.life ?? 1.4; if (t < 0 || t > life) return;
		const tq = Math.floor(t * 12 + 1e-4) / 12 + 1 / 24;
		const n = o.n ?? 14, seed = o.seed ?? 8, gy = o.groundY ?? world.y, G = 9.8 * (o.gravity ?? 1);
		const pal = this.pal();
		let col = o.color ?? pal.rock;
		if (!o.color) {   // rubble takes the colour of the ground it is torn from
			const gp = this.P(new THREE.Vector3(world.x, gy, world.z)); const gc = gp[2] > 0 ? this.depth.colorAt(gp[0], gp[1], 10) : null;
			if (gc) col = mixHex(gc, pal.rock, 0.25);
		}
		const glass = !!o.color && luma(col) > 0.74;
		const st: ShardStyle = glass ? {face: mixHex(col, '#cfe0f2', 0.35), side: '#ffffff', ink: '#2a3150', glass: true}
			: {face: mixHex(col, '#ffffff', 0.25), side: mixHex(col, '#120d1a', 0.4), ink: '#211a28', edge: o.light ?? mixHex(col, '#ffffff', 0.6)};
		const at = (i: number, tt: number) => {
			const a = rnd(seed + i) * Math.PI * 2, sp = (o.speed ?? 5) * (0.4 + rnd(seed + i * 3) * 0.9), up = (o.up ?? 5) * (0.5 + rnd(seed + i * 5) * 0.8);
			const vx = Math.cos(a) * sp, vz = Math.sin(a) * sp;
			const tg = (up + Math.sqrt(up * up + 2 * G * Math.max(0, world.y - gy))) / G;
			const t1 = Math.min(tt, tg); const slide = Math.max(0, tt - tg);
			const y = Math.max(gy, world.y + up * t1 - 0.5 * G * t1 * t1);
			const k = t1 + slide * 0.25 * Math.exp(-slide * 2);
			const p = world.clone().add(new THREE.Vector3(vx * k, 0, vz * k)); p.y = y + (slide > 0 ? 0.005 : 0);
			return {p, landed: tt >= tg, tg};
		};
		const items: {x: number; y: number; s: number; i: number; z: number; vx: number; vy: number; landed: boolean; tg: number}[] = [];
		for (let i = 0; i < n; i++) {
			const A = at(i, tq), B = at(i, Math.max(0, tq - 1 / 12));
			const s = this.P(A.p), s0 = this.P(B.p); if (s[2] < 0) continue;
			const r = (o.size ?? 0.12) * (0.4 + rnd(seed + i * 7)) * this.scaleAt(A.p);
			items.push({x: s[0], y: s[1], s: r, i, z: this.vz(A.p), vx: s[0] - s0[0], vy: s[1] - s0[1], landed: A.landed, tg: A.tg});
		}
		items.sort((a, b) => b.z - a.z);
		const fade = clamp((life - t) / 0.3);
		const g = this.sg;
		for (const it of items) {
			if (it.s < 0.7) continue;
			const sd = seed * 7 + it.i * 13;
			const spin = it.landed ? 0.25 + rnd(sd + 2) * 0.3 : rnd(sd + 2) * 6 + Math.min(tq, it.tg) * (6 + rnd(sd + 3) * 12);
			const rot = rnd(sd + 4) * 6 + Math.min(tq, it.tg) * (rnd(sd + 5) - 0.5) * 9;
			let m: number;
			if (it.s < 2.2) {   // tiny: a dark chip with a glint
				g.save(); g.fillStyle = glass ? '#ffffff' : st.face; g.strokeStyle = st.ink; g.lineWidth = 1;
				g.beginPath(); g.moveTo(it.x, it.y - it.s * 1.4); g.lineTo(it.x + it.s * 1.2, it.y + it.s * 0.6); g.lineTo(it.x - it.s, it.y + it.s * 0.8); g.closePath(); g.fill(); g.stroke(); g.restore();
				m = it.s * 2 + 3;
			} else m = drawShard(g, it.x, it.y, it.s, rot, spin, sd, st, it.landed ? 0 : it.vx, it.landed ? 0 : it.vy);
			this.compose(it.x - m - 4, it.y - m - 4, it.x + m + 4, it.y + m + 4, it.z - 0.05, fade);
		}
	}
	/** sparks: tapered hot streaks flying out (orange glow, white core, some curving down), a burst star at the origin in the first
	 *  drawings; at = world point or [x,y] screen; t = seconds (stepped on twos) */
	sparks(at: THREE.Vector3 | Pt, t: number, o: {n?: number; speed?: number; color?: string; hot?: string; seed?: number; life?: number; dir?: number; cone?: number; len?: number} = {}) {
		const life = o.life ?? 0.4; if (t < 0 || t > life) return;
		const tq = Math.floor(t * 12 + 1e-4) / 12 + 1 / 30;
		const isScr = Array.isArray(at);
		const [cx, cy] = isScr ? at as Pt : this.P(at as THREE.Vector3);
		const d = isScr ? null : this.vz(at as THREE.Vector3) - 0.15;
		const n = o.n ?? 18, seed = o.seed ?? 6; const g = this.sg;
		const spd = o.speed ?? 1400;
		const col = o.color ?? '#ffb347', hot = o.hot ?? '#fffbe6';
		let x0 = cx, y0 = cy, x1 = cx, y1 = cy;
		g.save();
		for (let i = 0; i < n; i++) {
			const ti = tq - rnd(seed + i * 5) * 0.05; if (ti <= 0) continue;
			const a = o.dir !== undefined ? o.dir + (rnd(seed + i) - 0.5) * (o.cone ?? 1.2) : rnd(seed + i) * Math.PI * 2;
			const v = spd * (0.35 + rnd(seed + i * 3) * 0.85);
			const pos = (tt: number) => { const dd = (v * (1 - Math.exp(-tt * 5))) / 5; return [cx + Math.cos(a) * dd, cy + Math.sin(a) * dd + 300 * tt * tt * (0.4 + rnd(seed + i * 9))]; };
			const L = (o.len ?? 70) / v * (0.5 + rnd(seed + i * 7)) * (1 - ti / life * 0.6);
			const pts: number[][] = []; for (let k = 0; k <= 4; k++) pts.push(pos(Math.max(0, ti - L * (1 - k / 4) * 1.6)));
			const al = Math.pow(1 - ti / life, 0.6);
			const w = (1.8 + rnd(seed + i * 11) * 2.6) * (rnd(seed + i * 13) > 0.85 ? 1.7 : 1);
			g.globalAlpha = al * 0.75; g.fillStyle = col; taper(g, pts, 0.4, w * 2.3);
			g.globalAlpha = al; g.fillStyle = hot; taper(g, pts, 0.2, w);
			const h = pts[4]; x0 = Math.min(x0, pts[0][0], h[0]); y0 = Math.min(y0, pts[0][1], h[1]); x1 = Math.max(x1, pts[0][0], h[0]); y1 = Math.max(y1, pts[0][1], h[1]);
			if (rnd(seed + i * 17) > 0.6) { g.fillStyle = hot; g.beginPath(); g.arc(h[0] + (rnd(seed + i * 19) - 0.5) * 14, h[1] + (rnd(seed + i * 23) - 0.5) * 14, 1.6, 0, 7); g.fill(); }
		}
		g.globalAlpha = 1;
		if (tq < 0.12) { const r = clamp(spd / 1400, 0.4, 1.3) * 30 * (1 - tq / 0.15); if (r > 3) drawStar(g, cx, cy, r, seed + 3, {fill: col, core: hot, ink: mixHex(col, '#3a1a08', 0.6), lw: 1.5, rays: 6, rayC: hot}); }
		g.restore();
		this.compose(x0 - 40, y0 - 40, x1 + 40, y1 + 40, d);
	}

	// =====================================================================  DRAWN CLOUDS / DUST / SMOKE
	/** one drawn cumulus mass (screen px): scalloped lobes painted bottom-up with crisp shade bands, two-tone form shadow, rim light,
	 *  ink outline heavier on the shadow side. life 0..1: billows out, holds, breaks up into shrinking lobes and holes.
	 *  Redrawn on twos with a hand-drawn boil. Depth-tested against the scene when its depth is known. */
	cloud(x: number, y: number, r: number, life: number, o: CloudOpts = {}) {
		if (life <= 0 || life >= 1 || r < 1) return;
		const seed = o.seed ?? 1; const pal = this.pal();
		let L = o.color && o.color !== '#ffffff' ? o.color : pal.L;
		let M = o.shade ?? (o.color && o.color !== '#ffffff' ? mixHex(o.color, pal.sh, 0.3) : pal.M);
		let D = o.dark ?? (o.color && o.color !== '#ffffff' ? mixHex(o.color, pal.sh, 0.55) : pal.D);
		// sit the mass in the shot's light: shade tones pick up the colour of what is around it (as the benchmark foam goes blue-grey in a blue street)
		if (!o.glow) { const amb = this.depth.colorAt(x, y, Math.min(260, r * 1.3)); if (amb) { L = mixHex(L, amb, 0.1); M = mixHex(M, amb, 0.22); D = mixHex(D, mixHex(amb, '#000000', 0.3), 0.3); } }
		const lw = o.outline === false ? 0 : (o.lw ?? clamp(r * 0.026, 1.2, 3.4)) * (1 - clamp((life - 0.75) / 0.25) * 0.5);
		const st: MassStyle = {L, M, D, hi: pal.hi, ink: o.ink ?? pal.ink, lw, glow: o.glow ?? null};
		const auto = clamp(Math.round(6 + r / 22), 5, 22);
		const {lobes, holes} = massLobes(x, y, r, life, seed, this.step(), {n: Math.max(auto, o.lobes && o.lobes > 7 ? o.lobes : 0), squash: o.squash ?? 0.85, flat: o.flat ?? 0});
		if (!lobes.length) return;
		let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
		for (const l of lobes) { x0 = Math.min(x0, l.x - l.r); y0 = Math.min(y0, l.y - l.r); x1 = Math.max(x1, l.x + l.r); y1 = Math.max(y1, l.y + l.r); }
		const m = lw * 2.5 + 3; x0 -= m; y0 -= m; x1 += m; y1 += m;
		const bb = [Math.max(0, x0), Math.max(0, y0), Math.min(W, x1), Math.min(H, y1)];
		if (bb[2] <= bb[0] || bb[3] <= bb[1]) return;
		drawMass(this.sg, this.tg, lobes, holes, st, bb, r, x, y, seed);
		let z = o.depth ?? this.depthAt(x, y, Math.max(6, r * 0.12));
		let d: number | null = null;
		if (z !== null && z !== undefined) { const rw = (r * z) / this.kpx(); d = z - clamp(rw * 0.35, 0.08, 1.2); }
		const fade = (o.alpha ?? 1) * (1 - clamp((life - 0.9) / 0.1));
		this.compose(bb[0], bb[1], bb[2], bb[3], d, fade);
	}
	/** cartoon dust puffs flying out from a world point (drawn masses + flying grit). t = 0..1 life */
	puffs(world: THREE.Vector3, t: number, o: {n?: number; size?: number; color?: string; seed?: number; spread?: number; up?: number} = {}) {
		if (t < 0 || t > 1) return;
		const n = o.n ?? 9; const seed = o.seed ?? 2;
		const items: {x: number; y: number; r: number; i: number; z: number}[] = [];
		for (let i = 0; i < n; i++) {
			const a = rnd(seed + i) * Math.PI * 2; const sp = (o.spread ?? 1.1) * (0.5 + rnd(seed + i * 3));
			const e = 1 - Math.pow(1 - t, 2.5);
			const w = world.clone().add(new THREE.Vector3(Math.cos(a) * sp * e, (o.up ?? 0.5) * e * (0.4 + rnd(seed + i * 5)), Math.sin(a) * sp * e));
			const p = this.P(w); if (p[2] < 0) continue;
			const r = (o.size ?? 0.22) * this.scaleAt(w) * (0.6 + rnd(seed + i * 7)) * (0.75 + t * 0.6);
			items.push({x: p[0], y: p[1], r, i, z: this.vz(w)});
		}
		items.sort((a, b) => b.z - a.z);
		for (const it of items) {
			const lt = clamp(t * (0.85 + rnd(seed + it.i * 11) * 0.3) + 0.02, 0.001, 0.999);
			if (it.r < 5) {   // tiny: grit specks
				const g = this.sg; g.save(); g.fillStyle = this.pal().ink; g.globalAlpha = Math.min(1, (1 - t) * 2.5);
				g.beginPath(); g.arc(it.x, it.y, Math.max(1.1, it.r * 0.45), 0, 7); g.fill(); g.restore();
				this.compose(it.x - 8, it.y - 8, it.x + 8, it.y + 8, it.z - 0.05);
			} else this.cloud(it.x, it.y, it.r, lt, {seed: seed * 7 + it.i, color: o.color === '#ffffff' ? undefined : o.color, depth: it.z, squash: 0.8});
		}
	}
	/** ground dust burst: low flattened masses rolling outward + a few rising billows + flying grit; t = seconds (stepped on twos) */
	dust(world: THREE.Vector3, t: number, o: {n?: number; radius?: number; size?: number; life?: number; color?: string; seed?: number; rise?: number} = {}) {
		const life = o.life ?? 1.1; if (t < 0 || t > life) return;
		const tq = Math.min(life - 1e-3, Math.floor(t * 12 + 1e-4) / 12 + 1 / 24);
		const n = o.n ?? 12, seed = o.seed ?? 3, R = o.radius ?? 2.4; const u = tq / life;
		const items: {x: number; y: number; r: number; i: number; lt: number; z: number; up: boolean}[] = [];
		for (let i = 0; i < n; i++) {
			const a = (i / n) * Math.PI * 2 + rnd(seed + i) * 0.5; const e = 1 - Math.pow(1 - u, 3);
			// r7: dust hugs the ground (reviewer: puffs floating at chest height) — fewer, lower risers
			const up = rnd(seed + i * 3) > 0.85;
			const rise = (o.rise ?? 0.25) * (up ? 1.6 : 0.6) * e;
			const k = (0.55 + rnd(seed + i * 5) * 0.55) * (up ? 0.6 : 1);
			const p = world.clone().add(new THREE.Vector3(Math.cos(a) * R * e * k, rise + 0.05, Math.sin(a) * R * e * k));
			const s = this.P(p); if (s[2] < 0) continue;
			const r = (o.size ?? 0.35) * this.scaleAt(p) * (0.5 + rnd(seed + i * 7) * 0.9) * (0.55 + u * 0.85) * (up ? 1.15 : 1);
			items.push({x: s[0], y: s[1], r, i, lt: clamp(u * (0.88 + rnd(seed + i * 9) * 0.24), 0.001, 0.999), z: this.vz(p), up});
		}
		items.sort((a, b) => b.z - a.z);
		for (const it of items) this.cloud(it.x, it.y, it.r, it.lt, {seed: seed * 5 + it.i, color: o.color, squash: it.up ? 0.85 : 0.6, flat: it.up ? 0 : 1, depth: it.z});
		// grit kicked up with the dust
		const g = this.sg; const pal = this.pal(); const ng = Math.round(n * 0.9);
		for (let i = 0; i < ng; i++) {
			const a = rnd(seed * 3 + i * 1.7) * Math.PI * 2, sp = R * (0.5 + rnd(seed + i * 2.3)) * 1.4, up = R * (0.6 + rnd(seed + i * 3.9)) * 1.5;
			const tt = tq * 0.9; const y = up * tt - 4.9 * tt * tt; if (y < -0.02 || tt > life * 0.8) continue;
			const p = world.clone().add(new THREE.Vector3(Math.cos(a) * sp * tt, Math.max(0, y), Math.sin(a) * sp * tt));
			const s = this.P(p); if (s[2] < 0) continue;
			const r = Math.max(1, (o.size ?? 0.35) * 0.08 * this.scaleAt(p) * (0.5 + rnd(seed + i)));
			g.save(); g.fillStyle = pal.ink; g.globalAlpha = clamp((life * 0.8 - tt) / 0.2);
			g.beginPath(); g.moveTo(s[0], s[1] - r); g.lineTo(s[0] + r, s[1] + r * 0.6); g.lineTo(s[0] - r * 0.9, s[1] + r * 0.7); g.closePath(); g.fill(); g.restore();
			this.compose(s[0] - r - 3, s[1] - r - 3, s[0] + r + 3, s[1] + r + 3, this.vz(p) - 0.05);
		}
	}
	/** rising smoke column of drawn masses that grow, cool and break up; t = seconds, loops (stepped on twos) */
	smoke(world: THREE.Vector3, t: number, o: {n?: number; height?: number; size?: number; color?: string; seed?: number; period?: number; drift?: number} = {}) {
		const n = o.n ?? 6, seed = o.seed ?? 4, per = o.period ?? 2.2;
		const tq = Math.floor(t * 12 + 1e-4) / 12;
		const pal = this.pal();
		const base = o.color ?? mixHex(pal.L, pal.D, 0.3);
		const items: {x: number; y: number; r: number; lt: number; i: number; z: number}[] = [];
		for (let i = 0; i < n; i++) {
			const ph = ((tq / per + i / n) % 1 + 1) % 1;
			const p = world.clone().add(new THREE.Vector3((o.drift ?? 0.6) * ph + Math.sin(ph * 5 + i) * 0.12, (o.height ?? 3) * ph, 0));
			const s = this.P(p); if (s[2] < 0) continue;
			items.push({x: s[0], y: s[1], r: (o.size ?? 0.4) * this.scaleAt(p) * (0.5 + ph), lt: clamp(0.12 + ph * 0.86, 0.02, 0.98), i, z: this.vz(p)});
		}
		items.sort((a, b) => b.lt - a.lt);
		for (const it of items) this.cloud(it.x, it.y, it.r, it.lt, {seed: seed * 3 + it.i, color: mixHex(base, pal.D, it.lt * 0.35), depth: it.z, squash: 0.9});
	}
	/** water splash on a puddle / wet ground: a crown of tapered sheets, flying drops (tear shapes) and a ripple ring; t = seconds */
	splash(world: THREE.Vector3, t: number, o: {size?: number; n?: number; seed?: number; life?: number; color?: string} = {}) {
		const life = o.life ?? 0.7; if (t < 0 || t > life) return;
		const tq = Math.floor(t * 12 + 1e-4) / 12 + 1 / 24; const u = clamp(tq / life);
		const S = o.size ?? 0.5, seed = o.seed ?? 7, n = o.n ?? 9; const sc = this.scaleAt(world);
		const col = o.color ?? '#e6f2fb', ink = '#26304a', shade = mixHex(col, '#5d7ea6', 0.45);
		const g = this.sg; let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
		const ext = (x: number, y: number, m: number) => { x0 = Math.min(x0, x - m); y0 = Math.min(y0, y - m); x1 = Math.max(x1, x + m); y1 = Math.max(y1, y + m); };
		g.save(); g.lineJoin = 'round'; g.lineCap = 'round';
		// ripple ring
		const rr = S * (0.4 + u * 1.6); const ring: Pt[] = [];
		for (let i = 0; i <= 40; i++) { const p = this.ground(world, rr * (1 + (rnd(seed + i) - 0.5) * 0.04), (i / 40) * Math.PI * 2); if (p[2] > 0) ring.push([p[0], p[1]]); }
		if (ring.length > 8) { g.globalAlpha = 1 - u; g.strokeStyle = col; g.lineWidth = Math.max(1.5, S * 0.06 * sc * (1 - u)); g.beginPath(); ring.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.stroke(); for (const [x, y] of ring) ext(x, y, 4); }
		g.globalAlpha = 1;
		// crown sheets (rise then fall back), back ones first
		const hgt = S * 1.2 * Math.sin(Math.PI * clamp(u * 1.4));
		const crown = Array.from({length: n}, (_, i) => i).map((i) => ({i, a: (i / n) * Math.PI * 2 + rnd(seed + i) * 0.4})).sort((A, B) => Math.sin(A.a) - Math.sin(B.a));
		for (const {i, a} of crown) {
			if (hgt < 0.02) break;
			const r0 = S * (0.3 + u * 0.5), lean = 0.5 + rnd(seed + i * 3) * 0.4, h = hgt * (0.6 + rnd(seed + i * 5) * 0.6);
			const b = this.P(world.clone().add(new THREE.Vector3(Math.cos(a) * r0, 0, Math.sin(a) * r0)));
			const tip = this.P(world.clone().add(new THREE.Vector3(Math.cos(a) * (r0 + h * lean), h, Math.sin(a) * (r0 + h * lean))));
			if (b[2] < 0 || tip[2] < 0) continue;
			const w = Math.max(3, S * 0.28 * sc * (1 - u * 0.5));
			const mid = [lerp(b[0], tip[0], 0.55) + (tip[0] - b[0]) * 0.1, lerp(b[1], tip[1], 0.6)];
			g.fillStyle = Math.sin(a) < 0 ? shade : col; g.strokeStyle = ink; g.lineWidth = 1.4;
			taper(g, [[b[0], b[1]], mid, [tip[0], tip[1]]], w, 1.2); g.stroke();
			ext(b[0], b[1], w); ext(tip[0], tip[1], w);
		}
		// drops: tear shapes along their arcs
		for (let i = 0; i < n + 4; i++) {
			const a = rnd(seed * 2 + i * 3.3) * Math.PI * 2, sp = S * (1.2 + rnd(seed + i * 4.1) * 2.2), up = S * (3 + rnd(seed + i * 5.9) * 3);
			const tt = tq * 1.1 - rnd(seed + i * 7.3) * 0.08; if (tt <= 0) continue;
			const pos = (q: number) => world.clone().add(new THREE.Vector3(Math.cos(a) * sp * q, Math.max(0, up * q - 4.9 * q * q), Math.sin(a) * sp * q));
			const P1 = this.P(pos(tt)), P0 = this.P(pos(Math.max(0, tt - 0.05))); if (P1[2] < 0 || pos(tt).y <= 0.001) continue;
			const rd = Math.max(1.6, S * 0.07 * sc * (0.6 + rnd(seed + i) * 0.8));
			const dx = P1[0] - P0[0], dy = P1[1] - P0[1], dl = Math.hypot(dx, dy) || 1;
			g.fillStyle = col; g.strokeStyle = ink; g.lineWidth = 1.2;
			g.beginPath(); g.arc(P1[0], P1[1], rd, Math.atan2(dy, dx) - Math.PI / 2, Math.atan2(dy, dx) + Math.PI / 2); g.lineTo(P1[0] - (dx / dl) * rd * 3.2, P1[1] - (dy / dl) * rd * 3.2); g.closePath(); g.fill(); g.stroke();
			g.fillStyle = '#ffffff'; g.beginPath(); g.arc(P1[0] + rd * 0.25, P1[1] - rd * 0.3, rd * 0.3, 0, 7); g.fill();
			ext(P1[0], P1[1], rd * 4);
		}
		g.restore();
		if (x1 > x0) this.compose(x0, y0, x1, y1, this.vz(world) + S * 0.5);
	}

	/** screen-space hit burst after an impact card (s = seconds since the cards): a broken flash ring, shards flying out with smears,
	 *  sparks, and drawn smoke masses that linger ~0.6 s. Stepped on twos. */
	burst(x: number, y: number, s: number, o: {seed?: number; scale?: number; glass?: boolean} = {}) {
		if (s < 0 || s > 0.7) return;
		const sq = Math.floor(s * 12 + 1e-4) / 12 + 1 / 24; const seed = o.seed ?? 11, K = o.scale ?? 1; const pal = this.pal();
		// lingering smoke masses, thrown out in a ring and kept BEHIND whatever is at the hit point (the hero's head / hand stays readable)
		const zi = this.depth.zAt(x, y, 24); const zc = zi !== null && zi !== undefined ? zi + 1.25 : undefined;
		for (let i = 0; i < 6; i++) {
			const a = rnd(seed + i * 3.3) * Math.PI * 2, d = (110 + rnd(seed + i * 5.1) * 130) * K * (0.45 + 0.55 * (1 - Math.exp(-sq * 6)));
			const r = (38 + rnd(seed + i * 7.7) * 52) * K;
			this.cloud(x + Math.cos(a) * d, y + Math.sin(a) * d * 0.7, r, clamp(0.05 + sq / 0.75, 0.01, 0.99), {seed: seed * 3 + i, squash: 0.9, depth: zc});
		}
		// broken flash ring
		const g = this.sg; const u = clamp(sq / 0.35);
		if (u < 1) {
			const R = (60 + 520 * (1 - Math.pow(1 - u, 2.4))) * K, bw = R * 0.08 * (1 - u * 0.7);
			g.save(); g.fillStyle = '#fffdf3'; g.strokeStyle = pal.ink; g.lineWidth = 1.6; g.globalAlpha = 1 - u * 0.8;
			const segs = 7; const a0 = rnd(seed) * 6;
			for (let k = 0; k < segs; k++) {
				const sa = a0 + (k / segs) * Math.PI * 2, span = (Math.PI * 2 / segs) * (0.55 + rnd(seed + k) * 0.35);
				const out: number[][] = [], inn: number[][] = [];
				for (let i = 0; i <= 14; i++) { const v = i / 14, an = sa + span * v, tp = Math.pow(Math.sin(Math.PI * v), 0.6); out.push([x + Math.cos(an) * R, y + Math.sin(an) * R * 0.62]); inn.push([x + Math.cos(an) * (R - bw * tp), y + Math.sin(an) * (R - bw * tp) * 0.62]); }
				g.beginPath(); out.forEach(([px, py], i) => (i ? g.lineTo(px, py) : g.moveTo(px, py))); for (let i = inn.length - 1; i >= 0; i--) g.lineTo(inn[i][0], inn[i][1]); g.closePath(); g.fill(); g.stroke();
			}
			g.restore();
			this.compose(x - R - 10, y - R - 10, x + R + 10, y + R + 10, null);
		}
		// shards
		const st: ShardStyle = o.glass ? {face: '#dbe8f5', side: '#ffffff', ink: '#273150', glass: true} : {face: mixHex(pal.rock, '#ffffff', 0.3), side: mixHex(pal.rock, '#120d1a', 0.45), ink: '#211a28', edge: mixHex(pal.rock, '#ffffff', 0.65)};
		for (let i = 0; i < 16; i++) {
			const a = rnd(seed + i * 1.9) * Math.PI * 2, v = (700 + rnd(seed + i * 2.3) * 1500) * K;
			const pos = (tt: number) => { const d = (v * (1 - Math.exp(-tt * 3))) / 3; return [x + Math.cos(a) * d, y + Math.sin(a) * d * 0.8 + 700 * tt * tt]; };
			const [px, py] = pos(sq), [qx, qy] = pos(Math.max(0, sq - 1 / 12));
			const sz = (6 + rnd(seed + i * 4.1) * 16) * K;
			const m = drawShard(g, px, py, sz, rnd(seed + i) * 6 + sq * 8, rnd(seed + i * 6) * 6 + sq * (8 + rnd(seed + i) * 10), seed * 7 + i, st, px - qx, py - qy);
			this.compose(px - m - 4, py - m - 4, px + m + 4, py + m + 4, null, clamp((0.7 - s) / 0.2));
		}
		this.sparks([x, y], s, {n: 16, seed: seed + 2, life: 0.35, speed: 1700});
	}

	// =====================================================================  CHARACTER MARKS
	/** sweat drop at screen point; t seconds (slides down a little) */
	sweat(x: number, y: number, size: number, t = 0, o: {seed?: number} = {}) {
		const c = this.rc; const s = size; const dy = Math.min(1, Math.floor(Math.max(0, t) * 12) / 12 * 1.5) * s * 0.6; y += dy;
		c.save(); c.beginPath(); c.moveTo(x + s * 0.04, y - s * 1.05); c.bezierCurveTo(x + s * 0.2, y - s * 0.5, x + s * 0.58, y - s * 0.1, x + s * 0.56, y + s * 0.32);
		c.arc(x, y + s * 0.3, s * 0.56, 0, Math.PI); c.bezierCurveTo(x - s * 0.56, y - s * 0.12, x - s * 0.12, y - s * 0.55, x + s * 0.04, y - s * 1.05); c.closePath();
		c.fillStyle = '#d6efff'; c.fill();
		c.save(); c.clip(); c.fillStyle = '#9ccbec'; c.beginPath(); c.arc(x + s * 0.18, y + s * 0.42, s * 0.55, 0, 7); c.fill(); c.restore();
		c.lineWidth = Math.max(2, s * 0.09); c.strokeStyle = '#241a26'; c.stroke();
		c.beginPath(); c.ellipse(x - s * 0.2, y + s * 0.12, s * 0.1, s * 0.24, 0.3, 0, 7); c.fillStyle = '#ffffff'; c.fill();
		void o; c.restore();
	}
	/** anime surprise/shock lines around a point (3–5 tapered strokes fanning upward) */
	shockMarks(x: number, y: number, size: number, o: {n?: number; color?: string; seed?: number; ang?: number} = {}) {
		const c = this.rc; const n = o.n ?? 3; const a0 = o.ang ?? -Math.PI / 2; const bo = (this.step() % 2) * 0.04;
		c.save(); c.fillStyle = o.color ?? '#241a26';
		for (let i = 0; i < n; i++) {
			const a = a0 + (i - (n - 1) / 2) * 0.45 + (rnd((o.seed ?? 1) + i) - 0.5) * 0.1 + bo * (i % 2 ? 1 : -1);
			const r0 = size * 0.55, r1 = size * (1.05 + (i % 2) * 0.2), w = size * 0.07;
			const px = -Math.sin(a), py = Math.cos(a);
			c.beginPath(); c.moveTo(x + Math.cos(a) * r0, y + Math.sin(a) * r0);
			c.lineTo(x + Math.cos(a) * r1 + px * w, y + Math.sin(a) * r1 + py * w); c.lineTo(x + Math.cos(a) * r1 - px * w, y + Math.sin(a) * r1 - py * w); c.closePath(); c.fill();
		}
		c.restore();
	}
	/** anger vein mark */
	anger(x: number, y: number, size: number, o: {color?: string} = {}) {
		const c = this.rc; c.save(); c.strokeStyle = o.color ?? '#e2433b'; c.lineWidth = size * 0.16; c.lineCap = 'round';
		for (let i = 0; i < 4; i++) { const a = (i / 4) * Math.PI * 2 + Math.PI / 4; const cx = x + Math.cos(a) * size * 0.32, cy = y + Math.sin(a) * size * 0.32; c.beginPath(); c.arc(cx, cy, size * 0.3, a + Math.PI * 0.65, a + Math.PI * 1.35); c.stroke(); }
		c.restore();
	}
	flash(alpha: number, color = '#fffbe9') { if (alpha <= 0) return; const c = this.rc; c.save(); c.globalAlpha = clamp(alpha); c.fillStyle = color; c.fillRect(0, 0, W, H); c.restore(); }
	bars(amt: number) { if (amt <= 0) return; const c = this.rc; c.save(); c.fillStyle = '#000'; const h = 70 * amt; c.fillRect(0, 0, W, h); c.fillRect(0, H - h, W, h); c.restore(); }
}

// replay the recorded overlay right after each 3D frame (depth of that frame available)
if (!(Pipeline.prototype as any).__ovPatched) {
	(Pipeline.prototype as any).__ovPatched = true;
	const render0 = Pipeline.prototype.render;
	Pipeline.prototype.render = function (this: Pipeline, scene: THREE.Scene, cam: THREE.PerspectiveCamera, time: number) {
		render0.call(this, scene, cam, time);
		Overlay.last?.afterRender(this, cam);
	};
}

// ---------- chalk shapes (unit box, stroke lists) ----------
const SHAPES = {
	car: [
		[[0.02, 0.78], [0.0, 0.6], [0.05, 0.5], [0.2, 0.45], [0.32, 0.22], [0.45, 0.12], [0.66, 0.12], [0.8, 0.32], [0.95, 0.4], [1.0, 0.55], [0.98, 0.78], [0.88, 0.78], [0.86, 0.68], [0.78, 0.62], [0.7, 0.68], [0.68, 0.78], [0.32, 0.78], [0.3, 0.68], [0.22, 0.62], [0.14, 0.68], [0.12, 0.78], [0.02, 0.78]],
		[[0.36, 0.42], [0.43, 0.2], [0.56, 0.2], [0.56, 0.42], [0.36, 0.42]],
		[[0.62, 0.42], [0.62, 0.2], [0.68, 0.2], [0.76, 0.42], [0.62, 0.42]],
		...[0.22, 0.78].map((cx) => Array.from({length: 26}, (_, i) => { const a = (i / 24) * Math.PI * 2; return [cx + Math.cos(a) * 0.075, 0.8 + Math.sin(a) * 0.15]; })),
	] as Pt[][],
	barbell: [
		[[0.1, 0.5], [0.9, 0.5]],
		...[0.12, 0.17, 0.22, 0.78, 0.83, 0.88].map((x) => [[x - 0.02, 0.15], [x + 0.02, 0.15], [x + 0.02, 0.85], [x - 0.02, 0.85], [x - 0.02, 0.15]] as Pt[]),
	] as Pt[][],
	arrow: [[[0, 0.5], [0.95, 0.5]], [[0.75, 0.25], [0.97, 0.5], [0.75, 0.75]]] as Pt[][],
	star: [Array.from({length: 11}, (_, i) => { const a = (i / 10) * Math.PI * 2 - Math.PI / 2; const r = i % 2 ? 0.2 : 0.5; return [0.5 + Math.cos(a) * r, 0.5 + Math.sin(a) * r]; }) as Pt[]],
};
export {SHAPES as CHALK_SHAPES};
export type {Pose};
