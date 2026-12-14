// Round 5: heads DESIGNED for this film (cast owner). Every recurring secondary character gets a purpose-made head mesh built in code:
// skull dome, cheek / jaw / chin planes (superellipse cross-sections stacked along the head's height), a modelled nose bridge with a
// rounded tip and wings, brow ridge, shallow eye sockets, cheek mass, real ears, and a neck that blends into the body; plus sculpted
// chunky hair (a shell with a tucked hairline + individual tapered clumps, each with its own ink outline and strand lines) and beards.
// The head replaces the stock body's head inside the same skinned mesh (same skeleton, clips, Char API). The drawn face is painted on
// a copy of the head's own front surface (planar UVs), so eyes / mouth sit exactly in the head's volume from any angle.
// All coordinates are head-bone local (the UBC male frame: y up, z forward, chin ~0, eyes ~0.1, crown ~0.23 m).
import * as THREE from 'three';
import type {BodyData, Prim} from './cast';

const ss = (a: number, b: number, x: number) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const g2 = (x: number) => Math.exp(-x * x);
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const sgnp = (v: number, p: number) => Math.sign(v) * Math.pow(Math.abs(v), p);
/** head-bone share of the skin weights along the neck (head-local y): the whole jaw underside rides the head */
const neckBlend = (y: number) => ss(-0.1, -0.028, y);

/** [y, half width X, front depth Zf, back depth Zb (negative), front squareness nF] */
export type Knot = [number, number, number, number, number];
export type HairStyle = 'flattop' | 'mop' | 'swept' | 'crop' | 'bob' | 'spiky' | 'bunback' | 'none';
export type HeadDesign = {
	key: string;
	knots: Knot[];          // ascending y, the last knot = dome start
	top: number;            // crown height
	eyeY: number; eyeX: number; mouthY: number; chinY: number;
	nose: {root: number; tip: number; h: number; w: number; wing?: number};
	brow?: number; socket?: number; muzzle?: number; cheekPuff?: number; cheekbone?: number; chin?: number;
	ear: {y: number; z: number; h: number; s?: number};
	hair: {style: HairStyle; flatY?: number; part?: number; fringeY?: number; long?: number; bulk?: number};
	beard?: {top: number; bulk: number};
	/** female body base: the neck knots are made a little narrower */
	neckK?: number;
};

// ---------------- the cast's heads ----------------
// Round 6: rounder, cleaner heads in the ref manner. Cross-sections are near-ellipses (nF ~2: no flat front plane with hard corners,
// which read as low-poly facets under cel light); the designs give only the head (jaw underside up); the neck is generated per body
// base (narrow, tucked well behind the chin, enclosing the stock neck). Shading uses a smooth proxy normal (see smoothNormals).
// young Shkaf: 13, big soft heavy kid. Child read = big round cranium, eyes well below the head's midline, a short round lower face,
// soft round cheeks, small chin, tiny nose. His adult self (giant) is the same family: same skull / nose, longer lower face,
// squarer jaw, heavier brow, beard.
const SHKAF_KID: HeadDesign = {
	key: 'shkafKid',
	knots: [
		[-0.012, 0.053, 0.052, -0.084, 2.0], [-0.002, 0.061, 0.066, -0.082, 2.0], [0.008, 0.070, 0.080, -0.081, 2.0], [0.020, 0.079, 0.092, -0.082, 2.0],
		[0.036, 0.088, 0.102, -0.084, 2.0], [0.056, 0.095, 0.107, -0.088, 2.0], [0.080, 0.100, 0.107, -0.094, 2.0], [0.105, 0.101, 0.105, -0.099, 2.0],
		[0.130, 0.100, 0.101, -0.102, 2.0], [0.150, 0.097, 0.096, -0.103, 2.0],
	],
	top: 0.233, eyeY: 0.086, eyeX: 0.035, mouthY: 0.038, chinY: 0.014,
	nose: {root: 0.084, tip: 0.060, h: 0.008, w: 0.009, wing: 0.002},
	brow: 0.0006, socket: 0.0008, muzzle: 0.002, cheekPuff: 0.007, chin: 0.0018,
	ear: {y: 0.076, z: -0.012, h: 0.026, s: 0.92},
	hair: {style: 'flattop', bulk: 1},
};
const SHKAF_ADULT: HeadDesign = {
	key: 'shkafAdult',
	knots: [
		[-0.014, 0.066, 0.064, -0.086, 2.0], [-0.004, 0.076, 0.086, -0.084, 2.15], [0.008, 0.082, 0.104, -0.082, 2.25], [0.024, 0.085, 0.112, -0.082, 2.25],
		[0.046, 0.087, 0.115, -0.084, 2.2], [0.070, 0.089, 0.115, -0.089, 2.1], [0.095, 0.091, 0.113, -0.095, 2.05], [0.120, 0.092, 0.109, -0.100, 2.0],
		[0.145, 0.091, 0.103, -0.103, 2.0],
	],
	top: 0.238, eyeY: 0.102, eyeX: 0.034, mouthY: 0.036, chinY: 0.004,
	nose: {root: 0.104, tip: 0.062, h: 0.014, w: 0.0105, wing: 0.003},
	brow: 0.004, socket: 0.0018, muzzle: 0.003, cheekbone: 0.002, chin: 0.003,
	ear: {y: 0.090, z: -0.012, h: 0.030, s: 1.0},
	hair: {style: 'flattop', bulk: 1},
	beard: {top: 0.05, bulk: 1},
};
// flashback kids: kidA tall lanky boy (long oval face, pointed chin, mop fringe), kidB stocky boy (wide round face, snub nose, cap),
// kidC girl (heart-shaped face, small chin, swept bangs)
const KID_A: HeadDesign = {
	key: 'kidA',
	knots: [
		[-0.012, 0.052, 0.054, -0.080, 2.0], [0.000, 0.060, 0.072, -0.079, 2.0], [0.012, 0.068, 0.088, -0.080, 2.0], [0.028, 0.078, 0.099, -0.082, 2.05],
		[0.050, 0.086, 0.105, -0.086, 2.05], [0.075, 0.090, 0.107, -0.092, 2.0], [0.100, 0.091, 0.105, -0.097, 2.0], [0.130, 0.090, 0.100, -0.101, 2.0],
		[0.150, 0.088, 0.095, -0.102, 2.0],
	],
	top: 0.245, eyeY: 0.090, eyeX: 0.033, mouthY: 0.040, chinY: 0.012,
	nose: {root: 0.090, tip: 0.062, h: 0.009, w: 0.008, wing: 0.002},
	brow: 0.0008, socket: 0.0008, muzzle: 0.0018, cheekPuff: 0.002, chin: 0.0022,
	ear: {y: 0.080, z: -0.012, h: 0.026},
	hair: {style: 'mop', fringeY: 0.118},
};
const KID_B: HeadDesign = {
	key: 'kidB',
	knots: [
		[-0.012, 0.060, 0.056, -0.082, 2.0], [0.000, 0.070, 0.074, -0.080, 2.0], [0.012, 0.080, 0.090, -0.080, 2.0], [0.028, 0.089, 0.100, -0.082, 2.05],
		[0.050, 0.095, 0.106, -0.086, 2.05], [0.072, 0.097, 0.107, -0.091, 2.0], [0.095, 0.096, 0.105, -0.096, 2.0], [0.120, 0.094, 0.101, -0.099, 2.0],
		[0.145, 0.091, 0.095, -0.100, 2.0],
	],
	top: 0.238, eyeY: 0.087, eyeX: 0.036, mouthY: 0.039, chinY: 0.014,
	nose: {root: 0.086, tip: 0.061, h: 0.008, w: 0.010, wing: 0.0025},
	brow: 0.001, socket: 0.0008, muzzle: 0.002, cheekPuff: 0.004, chin: 0.0015,
	ear: {y: 0.078, z: -0.012, h: 0.028, s: 1.04},
	hair: {style: 'crop'},
};
const KID_C: HeadDesign = {
	key: 'kidC',
	knots: [
		[-0.012, 0.046, 0.048, -0.074, 2.0], [0.000, 0.054, 0.066, -0.074, 2.0], [0.012, 0.062, 0.084, -0.076, 2.0], [0.030, 0.074, 0.097, -0.079, 2.05],
		[0.052, 0.085, 0.103, -0.084, 2.05], [0.078, 0.090, 0.105, -0.090, 2.0], [0.100, 0.091, 0.104, -0.095, 2.0], [0.130, 0.090, 0.100, -0.099, 2.0],
		[0.150, 0.088, 0.094, -0.100, 2.0],
	],
	top: 0.244, eyeY: 0.090, eyeX: 0.034, mouthY: 0.041, chinY: 0.012,
	nose: {root: 0.090, tip: 0.064, h: 0.008, w: 0.0072, wing: 0.0018},
	brow: 0.0004, socket: 0.0008, muzzle: 0.0015, cheekPuff: 0.002, chin: 0.0015,
	ear: {y: 0.080, z: -0.012, h: 0.025},
	hair: {style: 'swept', part: 0.45, fringeY: 0.112},
};
// present-day crowd: young adults (longer faces, defined jaw); granny: soft round older face
const ADULT_M: HeadDesign = {
	key: 'adultM',
	knots: [
		[-0.014, 0.056, 0.058, -0.082, 2.0], [-0.002, 0.064, 0.080, -0.080, 2.1], [0.010, 0.070, 0.097, -0.079, 2.2], [0.026, 0.075, 0.105, -0.080, 2.2],
		[0.050, 0.080, 0.108, -0.084, 2.15], [0.080, 0.084, 0.108, -0.090, 2.05], [0.105, 0.086, 0.106, -0.096, 2.0], [0.130, 0.087, 0.102, -0.100, 2.0],
		[0.150, 0.086, 0.097, -0.101, 2.0],
	],
	top: 0.232, eyeY: 0.100, eyeX: 0.032, mouthY: 0.036, chinY: 0.006,
	nose: {root: 0.102, tip: 0.060, h: 0.013, w: 0.009, wing: 0.0028},
	brow: 0.003, socket: 0.0015, muzzle: 0.002, cheekbone: 0.002, chin: 0.0025,
	ear: {y: 0.088, z: -0.012, h: 0.029},
	hair: {style: 'crop'},
};
const ADULT_F: HeadDesign = {
	...ADULT_M, key: 'adultF',
	knots: [
		[-0.012, 0.046, 0.052, -0.074, 2.0], [0.000, 0.054, 0.072, -0.074, 2.0], [0.012, 0.060, 0.089, -0.075, 2.1], [0.030, 0.070, 0.100, -0.078, 2.1],
		[0.055, 0.079, 0.105, -0.084, 2.05], [0.082, 0.085, 0.106, -0.091, 2.0], [0.105, 0.087, 0.104, -0.096, 2.0], [0.130, 0.087, 0.100, -0.100, 2.0],
		[0.150, 0.086, 0.095, -0.100, 2.0],
	],
	top: 0.234, eyeY: 0.100, eyeX: 0.033, mouthY: 0.040, chinY: 0.010,
	nose: {root: 0.100, tip: 0.064, h: 0.010, w: 0.0072, wing: 0.002},
	brow: 0.001, cheekbone: 0.0015, chin: 0.0018,
	ear: {y: 0.088, z: -0.012, h: 0.026},
	hair: {style: 'bob'},
};
const GRANNY: HeadDesign = {
	...ADULT_F, key: 'granny',
	knots: [
		[-0.012, 0.050, 0.054, -0.076, 2.0], [0.000, 0.060, 0.074, -0.076, 2.0], [0.014, 0.068, 0.089, -0.077, 2.0], [0.032, 0.078, 0.099, -0.080, 2.05],
		[0.056, 0.085, 0.103, -0.085, 2.05], [0.082, 0.087, 0.104, -0.091, 2.0], [0.105, 0.087, 0.102, -0.096, 2.0], [0.130, 0.086, 0.098, -0.099, 2.0],
		[0.150, 0.084, 0.093, -0.100, 2.0],
	],
	nose: {root: 0.100, tip: 0.058, h: 0.013, w: 0.0095, wing: 0.003},
	muzzle: 0.0015, cheekPuff: 0.003, chin: 0.0015,
	hair: {style: 'bunback'},
};
export const HEAD_DESIGNS: Record<string, HeadDesign> = {
	shkafKid: SHKAF_KID, shkafAdult: SHKAF_ADULT, kidA: KID_A, kidB: KID_B, kidC: KID_C, adultM: ADULT_M, adultF: ADULT_F, granny: GRANNY,
	adultMmop: {...ADULT_M, key: 'adultMmop', hair: {style: 'mop', fringeY: 0.13}},
	adultMspiky: {...ADULT_M, key: 'adultMspiky', hair: {style: 'spiky'}},
	adultFbun: {...ADULT_F, key: 'adultFbun', hair: {style: 'bunback'}},
	adultFswept: {...ADULT_F, key: 'adultFswept', hair: {style: 'swept', part: -0.4, fringeY: 0.125}},
	kidAcrop: {...KID_A, key: 'kidAcrop', hair: {style: 'crop'}},
};
/** neck knots per body base: narrow, set well behind the chin, slightly larger than the stock neck it encloses (stock neck tris
 *  inside it are dropped), meeting the stock trapezius / collar below */
const NECK: Record<'male' | 'female', Knot[]> = {
	male: [[-0.135, 0.063, 0.050, -0.102, 2], [-0.105, 0.060, 0.047, -0.100, 2], [-0.075, 0.058, 0.046, -0.097, 2], [-0.045, 0.057, 0.047, -0.092, 2]],
	female: [[-0.135, 0.055, 0.040, -0.110, 2], [-0.105, 0.051, 0.034, -0.108, 2], [-0.075, 0.048, 0.031, -0.099, 2], [-0.045, 0.047, 0.033, -0.092, 2]],
};

// ---------------- surface ----------------
type Ring = {y: number; X: number; Zf: number; Zb: number; nF: number};
const NA = 128;
const ANG: number[] = []; for (let i = 0; i < NA; i++) { const t = -1 + (2 * i) / NA; ANG.push(Math.PI * sgnp(t, 1.6)); }
export class HeadShape {
	d: HeadDesign; yc: number; yb: number;
	/** smooth proxy ellipsoid of the head (centre, radii) used for the cel normals */
	ell: {c: THREE.Vector3; r: THREE.Vector3};
	/** neckK < 1 = female body base (slimmer neck) */
	/** K = the rig's head scale (Shape.head): the neck is skinned from the neck bones (scale 1) to the head bone (scale K) over
	 *  neckBlend(y), so its knots are divided by the local scale and it keeps its designed world thickness (no ledge under the jaw) */
	K: number;
	constructor(d: HeadDesign, neckK = 1, K = 1) {
		this.K = K;
		const fem = neckK * (d.neckK ?? 1) < 0.95;
		// the forehead slopes back from the brow (a convex profile, not a flat front plane)
		const head = d.knots.filter((q) => q[0] > -0.03).map((q) => [q[0], q[1], q[2] - 0.007 * ss(d.eyeY + 0.005, d.eyeY + 0.065, q[0]), q[3], q[4]] as Knot);
		const knots = [...NECK[fem ? 'female' : 'male'].map((q) => { const s = this.sAt(q[0]); return [q[0], q[1] / s, q[2] / s, q[3] / s, q[4]] as Knot; }), ...head];
		this.d = {...d, knots};
		this.yc = knots[knots.length - 1][0]; this.yb = knots[0][0];
		let X = 0, Zf = 0, Zb = 0; for (const q of head) { X = Math.max(X, q[1]); Zf = Math.max(Zf, q[2]); Zb = Math.min(Zb, q[3]); }
		this.ell = {c: new THREE.Vector3(0, (d.top + d.chinY) / 2, (Zf + Zb) / 2), r: new THREE.Vector3(X, (d.top - d.chinY) / 2 + 0.008, (Zf - Zb) / 2)};
	}
	/** local scale of the skinned head-to-neck blend at height y */
	sAt(y: number) { return 1 + (this.K - 1) * neckBlend(y); }
	/** proxy normal: the ellipsoid's normal at p, with the front of the face turned toward the viewer (anime face lighting: the face
	 *  front stays one lit plane; the shadow comes from the side, and under the chin as one shape) */
	pnormal(p: THREE.Vector3, out = new THREE.Vector3()) {
		const {c, r} = this.ell; const d = this.d;
		out.set((p.x - c.x) / (r.x * r.x), (p.y - c.y) / (r.y * r.y), (p.z - c.z) / (r.z * r.z)).normalize();
		const front = ss(0.01, 0.06, p.z) * ss(0.0, 0.55, out.z);
		// the face front (brow to the chin's front) faces forward and a touch up: a head tilted down still reads lit; the shade edge
		// under the face is the chin's own contour
		const band = ss(d.chinY - 0.004, d.chinY + 0.01, p.y) * ss(d.eyeY + 0.07, d.eyeY + 0.035, p.y);
		out.y = out.y * (1 - 0.92 * front * band) + 0.18 * front * band;
		return out.normalize();
	}
	/** cross-section at height y (Catmull-Rom between knots, an elliptic dome above the last knot) */
	ring(y: number): Ring {
		const K = this.d.knots;
		if (y >= this.yc) {
			const c = K[K.length - 1]; const u = Math.min(1, (y - this.yc) / (this.d.top - this.yc)); const cs = Math.sqrt(Math.max(0, 1 - u * u));
			return {y, X: c[1] * cs, Zf: c[2] * cs, Zb: c[3] * cs, nF: lerp(c[4], 2, u)};
		}
		let i = 0; while (i < K.length - 2 && K[i + 1][0] < y) i++;
		const p0 = K[Math.max(0, i - 1)], p1 = K[i], p2 = K[i + 1], p3 = K[Math.min(K.length - 1, i + 2)];
		const t = Math.min(1, Math.max(0, (y - p1[0]) / (p2[0] - p1[0])));
		const cr = (j: number) => {
			const a = p1[j], b = p2[j];
			const m1 = (p2[j] - p0[j]) / Math.max(1e-6, p2[0] - p0[0]) * (p2[0] - p1[0]), m2 = (p3[j] - p1[j]) / Math.max(1e-6, p3[0] - p1[0]) * (p2[0] - p1[0]);
			const t2 = t * t, t3 = t2 * t;
			return (2 * t3 - 3 * t2 + 1) * a + (t3 - 2 * t2 + t) * m1 + (-2 * t3 + 3 * t2) * b + (t3 - t2) * m2;
		};
		return {y, X: cr(1), Zf: cr(2), Zb: cr(3), nF: cr(4)};
	}
	/** point on the head surface at height y and angle a (0 = front, +pi/2 = +x side) */
	at(y: number, a: number, out = new THREE.Vector3()) {
		const r = this.ring(y); const s = Math.sin(a), c = Math.cos(a);
		const n = c >= 0 ? r.nF : 2;
		let x = r.X * sgnp(s, 2 / n), z = (c >= 0 ? r.Zf : -r.Zb) * sgnp(c, 2 / n);
		if (c > 0) { const f = this.front(x, y); z += f[0] * c; x += f[1] * c; }
		return out.set(x, y, z);
	}
	/** modelled front features: [dz, dx] */
	front(x: number, y: number): [number, number] {
		const d = this.d; const ax = Math.abs(x); let dz = 0, dx = 0;
		const N = d.nose;
		// nose: flat-topped bridge (side planes) rising from the root to a rounded tip, nostril wings beside the tip
		if (y < N.root + 0.006 && y > N.tip - 0.012) {
			let h: number, w: number;
			if (y >= N.tip) { const u = (N.root - y) / (N.root - N.tip); h = N.h * (0.12 + 0.88 * Math.pow(Math.max(0, u), 1.35)) * ss(N.root + 0.006, N.root - 0.004, y); w = N.w * (0.6 + 0.4 * u); }
			else { const v = (N.tip - y) / 0.0095; h = N.h * Math.sqrt(Math.max(0, 1 - v * v)); w = N.w * (1 + 0.25 * v); }
			dz += h * Math.exp(-Math.pow(ax / w, 3.2));
			if (N.wing) dz += N.wing * g2((ax - N.w * 1.05) / (N.w * 0.55)) * g2((y - (N.tip - 0.0035)) / 0.0045);
		}
		if (d.brow) dz += d.brow * g2((y - (d.eyeY + 0.019)) / 0.009) * (1 - ss(0.055, 0.08, ax)) * (0.55 + 0.45 * ss(0.004, 0.02, ax));
		if (d.socket) dz -= d.socket * g2((ax - d.eyeX) / 0.02) * g2((y - d.eyeY) / 0.012);
		if (d.muzzle) dz += d.muzzle * g2((y - (d.mouthY + 0.004)) / 0.02) * g2(ax / 0.032);
		if (d.cheekPuff) dz += d.cheekPuff * g2((ax - 0.05) / 0.022) * g2((y - (d.mouthY + 0.016)) / 0.02);
		if (d.cheekbone) { const t = g2((y - (d.eyeY - 0.022)) / 0.012) * ss(0.045, 0.07, ax); dx += Math.sign(x) * d.cheekbone * t; dz += d.cheekbone * 0.4 * t; }
		if (d.chin) dz += d.chin * g2(x / 0.018) * g2((y - (d.chinY + 0.008)) / 0.009);
		return [dz, dx];
	}
	/** ring heights: 2 mm steps below the dome start, the dome sampled by angle */
	heights(): number[] {
		const H: number[] = [];
		for (let y = this.yb; y < this.yc - 1e-6; y += 0.0018) H.push(y);
		for (let i = 0; i < 30; i++) { const ps = (i / 30) * (Math.PI / 2); H.push(this.yc + (this.d.top - this.yc) * Math.sin(ps)); }
		return H;
	}
	normal(y: number, a: number, out = new THREE.Vector3()) {
		const e = 0.0008, ea = 0.004;
		const p = this.at(y, a), py = this.at(Math.min(this.d.top - 1e-4, y + e), a).sub(this.at(y - e, a)), pa = this.at(y, a + ea).sub(this.at(y, a - ea));
		out.crossVectors(pa, py).normalize();
		if (out.dot(p.clone().sub(new THREE.Vector3(0, 0.11, 0))) < 0) out.negate();
		return out;
	}
}

type Mesh = {P: number[]; N?: number[]; I: number[]; R?: number[]};
/** indexed head + neck surface (open at the bottom), with a pole at the crown */
function headSurface(S: HeadShape): Mesh {
	const H = S.heights(); const P: number[] = [], I: number[] = [];
	const v = new THREE.Vector3();
	for (const y of H) for (const a of ANG) { S.at(y, a, v); P.push(v.x, v.y, v.z); }
	const top = P.length / 3; P.push(0, S.d.top, S.at(S.d.top - 1e-4, 0).z * 0 + (S.ring(S.yc).Zf + S.ring(S.yc).Zb) * 0.0);
	// pole: centre of the last ring
	{ const n = H.length - 1; let sx = 0, sz = 0; for (let i = 0; i < NA; i++) { sx += P[(n * NA + i) * 3]; sz += P[(n * NA + i) * 3 + 2]; } P[top * 3] = sx / NA; P[top * 3 + 2] = sz / NA; }
	for (let r = 0; r + 1 < H.length; r++) for (let i = 0; i < NA; i++) {
		const a = r * NA + i, b = r * NA + ((i + 1) % NA), c = a + NA, d = b + NA;
		I.push(a, b, d, a, d, c);
	}
	const last = (H.length - 1) * NA; for (let i = 0; i < NA; i++) I.push(last + i, last + ((i + 1) % NA), top);
	return {P, I};
}
/** ear: a thin ellipsoid flared out and back, its outer face dished into a bowl with a raised rim */
function earMesh(S: HeadShape, side: number): Mesh {
	const E = S.d.ear; const s = E.s ?? 1;
	const g = new THREE.SphereGeometry(1, 24, 18);
	const p = g.getAttribute('position') as THREE.BufferAttribute;
	const h = E.h * s, d = h * 0.62, t = 0.0075 * s;
	for (let i = 0; i < p.count; i++) {
		let x = p.getX(i), y = p.getY(i), z = p.getZ(i);
		const r = Math.hypot(y, z);
		if (x > 0) x *= 0.35 + 0.65 * ss(0.55, 0.92, r);                 // dished outer face, thick rim
		y *= y > 0 ? 1 : 0.85; z *= 1 - 0.15 * Math.max(0, -y);             // lobe narrower
		p.setXYZ(i, x * t, y * h * 0.5, z * d * 0.5);
	}
	g.rotateY(-0.42); g.rotateX(0.12);   // flare out at the back, tilt
	if (side < 0) { const q = g.getAttribute('position') as THREE.BufferAttribute; for (let i = 0; i < q.count; i++) q.setX(i, -q.getX(i)); const ix = g.getIndex()!; for (let i = 0; i < ix.count; i += 3) { const a = ix.getX(i + 1); ix.setX(i + 1, ix.getX(i + 2)); ix.setX(i + 2, a); } }
	const base = S.at(E.y, side * Math.PI / 2);
	g.translate(base.x + side * 0.0035, E.y, E.z);
	const P = Array.from(p.array as Float32Array); const I = Array.from(g.getIndex()!.array);
	return {P, I};
}

// ---------------- body composition ----------------
export type DesignedHead = {bd: BodyData; shape: HeadShape; decal: {geo: THREE.BufferGeometry; eyeY: number; eyeX: number; y0: number; L: number}; parts: HairPart[]};
const CACHE = new Map<string, DesignedHead>();
/** stock body with its head replaced by the designed head (one skinned prim), a derived BodyData (eyes = the design's eye points),
 *  the face decal sheet and the hair / beard parts */
export function designedHead(bd: BodyData, d: HeadDesign, baseKey: string, headK = 1): DesignedHead {
	const ck = baseKey + '|' + d.key + '|' + headK; const hit = CACHE.get(ck); if (hit) return hit;
	const S = new HeadShape(d, baseKey === 'female' ? 0.86 : 1, headK);
	const pr = bd.body; const hi = bd.idx['Head']; const M = bd.M0[hi], inv = M.clone().invert(); const rot = new THREE.Matrix3().setFromMatrix4(M);
	const hw = (i: number) => { let s = 0; if (pr.ji && pr.w) for (let k = 0; k < 4; k++) if (pr.ji[i * 4 + k] === hi) s += pr.w[i * 4 + k]; return s; };
	const loc: THREE.Vector3[] = []; const HW = new Float32Array(pr.n);
	for (let i = 0; i < pr.n; i++) { loc.push(new THREE.Vector3(pr.pos[i * 3], pr.pos[i * 3 + 1], pr.pos[i * 3 + 2]).applyMatrix4(inv)); HW[i] = hw(i); }
	// drop the stock head (and its jaw underside) — the designed neck reaches down over the cut
	// round 6: also the stock neck enclosed by the designed neck (it z-fought through it as ragged grey patches)
	const inside = (v: THREE.Vector3) => { if (v.y < S.yb + 0.004 || v.y > d.chinY) return false; const r = S.ring(v.y); const s = S.sAt(v.y); const zz = v.z >= 0 ? v.z / (r.Zf * s) : v.z / (-r.Zb * s); return (v.x / (r.X * s)) ** 2 + zz * zz < 0.97; };
	const gone = (i: number) => HW[i] >= 0.45 || (HW[i] >= 0.12 && loc[i].y > -0.04) || inside(loc[i]);
	const keep: number[] = [];
	for (let t = 0; t < pr.idx.length; t += 3) { const a = pr.idx[t], b = pr.idx[t + 1], c = pr.idx[t + 2]; if (gone(a) && gone(b) && gone(c)) continue; keep.push(a, b, c); }
	// designed meshes (head-local)
	const parts: Mesh[] = [headSurface(S), earMesh(S, 1), earMesh(S, -1)];
	// weights for the new vertices: rigid head above the jaw; below, copied from the nearest stock neck vertex and blended to the head
	const cand: number[] = []; for (let i = 0; i < pr.n; i++) if (loc[i].y > -0.16 && loc[i].y < 0.04 && HW[i] < 0.6) cand.push(i);
	const nNew = parts.reduce((s, m) => s + m.P.length / 3, 0);
	const n = pr.n + nNew;
	const pos = new Float32Array(n * 3), nrm = new Float32Array(n * 3), ji = new Uint8Array(n * 4), w = new Float32Array(n * 4);
	pos.set(pr.pos); nrm.set(pr.nrm); if (pr.ji) ji.set(pr.ji); if (pr.w) w.set(pr.w);
	const idx: number[] = keep.slice();
	let o = pr.n; const v = new THREE.Vector3(), nn = new THREE.Vector3();
	for (const m of parts) {
		const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(m.P, 3)); g.setIndex(m.I); g.computeVertexNormals();
		const N = g.getAttribute('normal') as THREE.BufferAttribute;
		const cnt = m.P.length / 3;
		if (m === parts[0]) smoothNormals(S, m.P, N);
		for (let i = 0; i < cnt; i++) {
			v.set(m.P[i * 3], m.P[i * 3 + 1], m.P[i * 3 + 2]);
			const ly = v.y;
			const q = v.clone().applyMatrix4(M); pos.set([q.x, q.y, q.z], (o + i) * 3);
			nn.set(N.getX(i), N.getY(i), N.getZ(i)).applyMatrix3(rot).normalize(); nrm.set([nn.x, nn.y, nn.z], (o + i) * 3);
			const tH = neckBlend(ly);
			const wm = new Map<number, number>();
			if (tH < 1) {
				let best = cand[0], bd2 = 1e9; for (const c of cand) { const dd = loc[c].distanceToSquared(v); if (dd < bd2) { bd2 = dd; best = c; } }
				for (let k = 0; k < 4; k++) { const j = pr.ji![best * 4 + k], ww = pr.w![best * 4 + k]; if (ww > 0) wm.set(j, (wm.get(j) ?? 0) + ww * (1 - tH)); }
			}
			wm.set(hi, (wm.get(hi) ?? 0) + tH);
			const top4 = [...wm.entries()].sort((x, y) => y[1] - x[1]).slice(0, 4); const sum = top4.reduce((s2, e) => s2 + e[1], 0) || 1;
			for (let k = 0; k < 4; k++) { ji[(o + i) * 4 + k] = top4[k]?.[0] ?? 0; w[(o + i) * 4 + k] = (top4[k]?.[1] ?? 0) / sum; }
		}
		for (const ix of m.I) idx.push(ix + o);
		o += cnt;
	}
	const body: Prim = {n, pos, nrm, idx: new Uint32Array(idx), ji, w, body: pr.body, keep: pr.n};
	// eye points: the derived body's "eyes" (eyeYOf / headEll consumers)
	const ep = [[-d.eyeX, d.eyeY, S.at(d.eyeY, 0).z], [d.eyeX, d.eyeY, S.at(d.eyeY, 0).z]];
	const eyes: Prim = {n: 2, pos: new Float32Array(ep.flatMap((q) => v.set(q[0], q[1], q[2]).applyMatrix4(M).toArray())), nrm: new Float32Array(6), idx: new Uint16Array(0)};
	const bd2: BodyData = {...bd, body, eyes};
	const out: DesignedHead = {bd: bd2, shape: S, decal: faceSheet(S), parts: hairParts(S)};
	CACHE.set(ck, out);
	return out;
}

/** the face front is lit like stacked planes, not a sphere: front-of-face normals keep their sideways turn (nose sides, cheek planes,
 *  jaw) but lose most of their up/down tilt between the brow and the chin, so no shade band forms under the mouth ("goatee") or on
 *  the brow; the chin underside and the nose underside keep theirs (a crisp shadow under the nose tip / chin, as in ref) */
/** round 6: cel normals of the designed head. Skull and face take the smooth proxy normal (no facets, no bands: the terminator is one
 *  clean curve), the nose keeps part of its own form (a small shade on its far side / under the tip), the jaw underside keeps its
 *  downward normal and the neck is tilted down, so everything under the jaw line is ONE clean shadow shape bounded by the chin */
export function smoothNormals(S: HeadShape, P: ArrayLike<number>, N: THREE.BufferAttribute) {
	const d = S.d; const n = new THREE.Vector3(), p = new THREE.Vector3(), q = new THREE.Vector3();
	for (let i = 0; i < N.count; i++) {
		p.set(P[i * 3], P[i * 3 + 1], P[i * 3 + 2]);
		n.set(N.getX(i), N.getY(i), N.getZ(i));
		const y = p.y, ax = Math.abs(p.x);
		const head = ss(d.chinY - 0.016, d.chinY + 0.002, y);
		if (head > 0) {
			S.pnormal(p, q);
			const nose = (y < d.nose.root + 0.004 && y > d.nose.tip - 0.012 ? 1 : 0) * Math.exp(-Math.pow(ax / (d.nose.w * 1.8), 2)) * ss(0.02, 0.08, p.z);
			const w = 0.9 * (1 - 0.55 * nose) * head;
			n.lerp(q, w);
		}
		const neck = 1 - head;
		// neck: the shade fades out above the point where the neck tube sinks into the stock chest (that seam stays lit, invisible)
		if (neck > 0) { n.y -= 1.2 * neck * ss(-0.085, -0.035, y); }
		n.normalize(); N.setXYZ(i, n.x, n.y, n.z);
	}
}
/** (round 5 name, kept for compatibility) */
export function flattenFace(S: HeadShape, P: ArrayLike<number>, N: THREE.BufferAttribute) { smoothNormals(S, P, N); }

// ---------------- face sheet ----------------
/** the drawn face lives on a copy of the head's own front surface, lifted 1 mm along the normal; planar UVs (0.2 m square around the
 *  eyes, the same frame the face canvas was designed for) */
function faceSheet(S: HeadShape) {
	const d = S.d; const L = 0.2, y0 = d.eyeY - 0.12, x0 = -L / 2;
	const H = S.heights().filter((y) => y > Math.max(y0 - 0.004, d.chinY - 0.014) && y < y0 + L + 0.004);
	const As = ANG.filter((a) => Math.abs(a) < 1.75);
	const P: number[] = [], Nn: number[] = [], UV: number[] = [], I: number[] = [];
	const p = new THREE.Vector3(), q = new THREE.Vector3();
	for (const y of H) for (const a of As) {
		S.at(y, a, p); S.normal(y, a, q);
		// the ears' rims and the jaw underside must not carry paint: the sheet stops where the surface turns away
		p.addScaledVector(q, 0.0011);
		P.push(p.x, p.y, p.z); Nn.push(q.x, q.y, q.z); UV.push((p.x - x0) / L, (p.y - y0) / L);
	}
	const W = As.length;
	for (let r = 0; r + 1 < H.length; r++) for (let i = 0; i + 1 < W; i++) { const a = r * W + i, b = a + 1, c = a + W, e = c + 1; I.push(a, b, e, a, e, c); }
	const g = new THREE.BufferGeometry();
	g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(Nn, 3));
	g.setAttribute('uv', new THREE.Float32BufferAttribute(UV, 2)); g.setIndex(I);
	// the head's own normals (same surface, same face-plane flattening) so the painted features share its light
	g.computeVertexNormals(); smoothNormals(S, P, g.getAttribute('normal') as THREE.BufferAttribute);
	return {geo: g, eyeY: d.eyeY, eyeX: d.eyeX, y0, L};
}

// ---------------- hair ----------------
/** a part of the head rig: geometry in head-local space + how to shade it. kind 'shell' uses the hair pattern (15), 'locks' the clump
 *  pattern (21: per-lock shade / highlight / strand lines from aRest = [across, along, lock id]) */
export type HairPart = {geo: THREE.BufferGeometry; kind: 'shell' | 'locks' | 'beard'; ink: number};
type Lock = {y0: number; a0: number; y1: number; a1: number; w: number; th: number; lift: number; bulge?: number; curl?: number; off?: number};

function hairline(S: HeadShape, a: number): number {
	const d = S.d; const ca = Math.cos(a), sa = Math.abs(Math.sin(a));
	// forehead (front), above the ears (side), nape (back)
	const front = d.eyeY + 0.052, side = d.ear.y + d.ear.h * 0.55, back = d.chinY - 0.005;
	if (ca >= 0) return lerp(front, side, ss(0.3, 1.0, sa));
	return lerp(back, side, ss(0.55, 1.0, sa) * 0.9 + 0.1 * (1 - ss(-1, -0.6, ca)));
}
/** shell over the cranium above the hairline, thickness t(y, a) along the normal; optional flat top; the border tucks back to the skin */
function shellGeo(S: HeadShape, line: (a: number) => number, thick: (y: number, a: number) => number, flatY?: number): THREE.BufferGeometry {
	const rows = 34; const P: number[] = [], R: number[] = [], I: number[] = [];
	const p = new THREE.Vector3(), q = new THREE.Vector3();
	const As = ANG;
	const top = S.d.top;
	for (let j = -1; j <= rows; j++) for (const a of As) {
		const y0 = line(a);
		const u = Math.max(0, j) / rows; const y = lerp(y0, top - 0.0004, 1 - Math.pow(1 - u, 1.3));
		S.at(y, a, p); S.normal(y, a, q);
		const t = j < 0 ? 0.0006 : thick(y, a);
		p.addScaledVector(q, t);
		if (flatY !== undefined && j >= 0) {
			// flat-top crew cut: squared crown (smooth-min to a plane) and slightly squared sides
			// round 6: a neat low flat crown with a soft rolled edge; sides only barely squared (the old 8 % flare read as a bucket)
			const k = 0.009; const h = Math.max(k - Math.abs(p.y - flatY), 0) / k; p.y = Math.min(p.y, flatY) - h * h * k * 0.25;
			if (p.y > flatY - 0.03) { const s2 = 1 + 0.02 * ss(flatY - 0.05, flatY - 0.005, p.y); p.x *= s2; p.z = p.z * (1 + 0.012 * ss(flatY - 0.05, flatY, p.y)); }
		}
		P.push(p.x, p.y, p.z); R.push(p.x, p.y, p.z);
	}
	const W = As.length;
	for (let r = 0; r < rows + 1; r++) for (let i = 0; i < W; i++) { const a = r * W + i, b = r * W + ((i + 1) % W), c = a + W, e = b + W; I.push(a, b, e, a, e, c); }
	const g = new THREE.BufferGeometry();
	g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setIndex(I); g.computeVertexNormals();
	// round 6: the hair mass shades like the skull (one clean terminator), only the flat crown keeps its plane
	{ const nA = g.getAttribute('normal') as THREE.BufferAttribute; const v = new THREE.Vector3(), n = new THREE.Vector3(), q = new THREE.Vector3();
		for (let i = 0; i < nA.count; i++) { v.set(P[i * 3], P[i * 3 + 1], P[i * 3 + 2]); n.set(nA.getX(i), nA.getY(i), nA.getZ(i)); S.pnormal(v, q);
			const flat = flatY !== undefined ? ss(flatY - 0.008, flatY - 0.002, v.y) : 0; n.lerp(q, 0.7 * (1 - flat)).normalize(); nA.setXYZ(i, n.x, n.y, n.z); } }
	// open-border distance for the hairline ink (the first row is the border)
	const E = new Float32Array(P.length / 3); for (let r = 0; r <= rows + 1; r++) for (let i = 0; i < W; i++) E[r * W + i] = Math.min(1, r * 0.006);
	g.setAttribute('aEdge', new THREE.BufferAttribute(E, 1));
	g.setAttribute('aRest', new THREE.Float32BufferAttribute(R, 3));
	return g;
}
/** tapered clump lying on the skull, from (y0,a0) to (y1,a1); cross-section a flattened lens; tip lifts off the head */
function lockGeo(S: HeadShape, L: Lock, id: number, P: number[], Nn: number[], R: number[], I: number[]) {
	const NS = 14, NR = 10; const base = P.length / 3;
	const sp: THREE.Vector3[] = [], nr: THREE.Vector3[] = [];
	for (let s = 0; s <= NS; s++) {
		const t = s / NS; const y = lerp(L.y0, L.y1, t), a = lerp(L.a0, L.a1, t);
		const yy = Math.min(S.d.top - 0.0005, y);
		const p = S.at(yy, a), n = S.normal(yy, a);
		const off = (L.off ?? 0.004) + (L.bulge ?? 0.006) * 1.2 * Math.sin(Math.PI * Math.min(1, t * 1.2)) + L.lift * t * t;
		p.addScaledVector(n, off);
		if (y > S.d.top) p.y += (y - S.d.top);
		sp.push(p); nr.push(n);
	}
	for (let s = 0; s <= NS; s++) {
		const t = s / NS;
		const dir = sp[Math.min(NS, s + 1)].clone().sub(sp[Math.max(0, s - 1)]).normalize();
		const side = new THREE.Vector3().crossVectors(nr[s], dir).normalize();
		const up = new THREE.Vector3().crossVectors(dir, side).normalize();
		const wv = L.w * Math.pow(1 - t, 0.75) * (0.85 + 0.15 * Math.sin(Math.PI * t)) + 0.0006;
		const th = L.th * Math.pow(1 - t, 0.55) + 0.0004;
		const curl = (L.curl ?? 0) * t * t;
		for (let k = 0; k < NR; k++) {
			const ang = (k / NR) * Math.PI * 2; const cx = Math.cos(ang), sy = Math.sin(ang);
			const c = sp[s].clone().addScaledVector(side, cx * wv + curl * 0.3 * L.w).addScaledVector(up, sy * th + curl * Math.abs(cx) * 0.002);
			P.push(c.x, c.y, c.z);
			const nv = side.clone().multiplyScalar(cx / Math.max(wv, 1e-4)).addScaledVector(up, sy / Math.max(th, 1e-4)).normalize();
			Nn.push(nv.x, nv.y, nv.z);
			R.push(cx, t, id + 0.5);
		}
	}
	for (let s = 0; s < NS; s++) for (let k = 0; k < NR; k++) { const a = base + s * NR + k, b = base + s * NR + ((k + 1) % NR), c = a + NR, d = b + NR; I.push(a, c, d, a, d, b); }
	// root cap
	const rc = P.length / 3; P.push(sp[0].x, sp[0].y, sp[0].z); Nn.push(-1, 0, 0); R.push(0, 0, id + 0.5);
	for (let k = 0; k < NR; k++) I.push(rc, base + ((k + 1) % NR), base + k);
}
function locksToGeo(S: HeadShape, locks: Lock[]): THREE.BufferGeometry {
	const P: number[] = [], Nn: number[] = [], R: number[] = [], I: number[] = [];
	locks.forEach((L, i) => lockGeo(S, L, i, P, Nn, R, I));
	const g = new THREE.BufferGeometry();
	g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(Nn, 3));
	g.setAttribute('aRest', new THREE.Float32BufferAttribute(R, 3)); g.setIndex(I);
	// soften normals toward the skull direction so a whole clump reads as one cel shape with a clean terminator
	const pA = g.getAttribute('position') as THREE.BufferAttribute, nA = g.getAttribute('normal') as THREE.BufferAttribute; const v = new THREE.Vector3(), c = new THREE.Vector3(0, 0.12, 0.005);
	for (let i = 0; i < pA.count; i++) { v.set(pA.getX(i), pA.getY(i), pA.getZ(i)).sub(c).normalize(); const n = new THREE.Vector3(nA.getX(i), nA.getY(i), nA.getZ(i)).lerp(v, 0.55).normalize(); nA.setXYZ(i, n.x, n.y, n.z); }
	return g;
}
const rnd = (i: number) => { const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
function hairParts(S: HeadShape): HairPart[] {
	const d = S.d; const h = d.hair; const out: HairPart[] = []; const top = d.top;
	const ey = d.eyeY;
	const crown = (a: number) => top - 0.006 - 0.004 * Math.cos(a);
	const locks: Lock[] = [];
	const shell = (line: (a: number) => number, t: (y: number, a: number) => number, flatY?: number) => out.push({geo: shellGeo(S, line, t, flatY), kind: 'shell', ink: 3.2});
	if (h.style === 'flattop') {
		// crew sides + a squared flat top; the front edge is a row of short upright clumps (the cut's brush)
		// round 6: a neat low crew cut: thin sides, a little more on top, cut flat just above the skull; the hairline is one clean line
		// (straight across the forehead with soft corners, a slight recess at the temples), no zigzag
		const fy = (h.flatY ?? top) + 0.002;
		const line = (a: number) => { const b = hairline(S, a); const ca = Math.cos(a); return ca > 0 ? b + 0.010 * ca + 0.006 * g2((Math.abs(a) - 0.75) / 0.22) : b; };
		shell(line, (y, a) => 0.0032 + 0.0085 * ss(top - 0.075, top - 0.012, y) + 0.0025 * ss(0.5, 1, Math.cos(a)) * ss(top - 0.06, top - 0.02, y), fy);
	} else if (h.style === 'mop') {
		// boy's mop: crop shell + fringe clumps from the crown down over the forehead (pointed tips), sides over the ear tops, back to the nape
		const line = (a: number) => hairline(S, a) + 0.004;
		shell(line, (y) => 0.004 + 0.008 * ss(ey + 0.03, top - 0.02, y));
		const fy = h.fringeY ?? ey + 0.025;
		const NF = 11; for (let i = 0; i < NF; i++) { const u = i / (NF - 1); const a = -1.05 + u * 2.1; const len = 0.012 * rnd(i + 1); locks.push({y0: crown(a) - 0.01, a0: a * 0.35, y1: fy - len - 0.012 * (1 - Math.cos(a)) , a1: a * (1.0 + 0.08 * rnd(i)), w: 0.019 + 0.004 * rnd(i + 7), th: 0.0065, lift: 0.004, bulge: 0.008, off: 0.006, curl: (rnd(i + 2) - 0.5) * 0.6}); }
		for (const sd of [-1, 1]) for (let i = 0; i < 4; i++) { const a = sd * (1.25 + i * 0.28); locks.push({y0: crown(a) - 0.012, a0: a * 0.5, y1: d.ear.y + d.ear.h * 0.45 - 0.004 * i, a1: a + sd * 0.06, w: 0.02, th: 0.006, lift: 0.002, bulge: 0.008, off: 0.006}); }
		for (let i = 0; i < 7; i++) { const a = Math.PI * (0.62 + (i / 6) * 0.76) * (i % 2 ? 1 : -1) * 0 + Math.PI - 0.9 + (i / 6) * 1.8; locks.push({y0: crown(a) - 0.01, a0: a, y1: d.chinY + 0.025 + 0.012 * rnd(i + 9), a1: a + (rnd(i) - 0.5) * 0.1, w: 0.022, th: 0.006, lift: 0.006, bulge: 0.009, off: 0.006}); }
	} else if (h.style === 'swept') {
		// girl: pulled-back shell + side-swept bangs from a side part, face-framing locks to the jaw, ponytail of three clumps
		const part = h.part ?? 0.45;
		const line = (a: number) => hairline(S, a) + 0.002;
		shell(line, (y) => 0.004 + 0.009 * ss(ey + 0.03, top - 0.02, y));
		const fy = h.fringeY ?? ey + 0.02;
		for (let i = 0; i < 7; i++) { const u = i / 6; const a1 = -part * 0.3 - 1.0 + u * 1.5; locks.push({y0: crown(part) - 0.012, a0: part, y1: fy + 0.01 * u + 0.006 * rnd(i), a1: a1 * Math.sign(part || 1) * -1 * -1, w: 0.02, th: 0.006, lift: 0.003, bulge: 0.009, off: 0.006, curl: 0.3}); }
		for (const sd of [-1, 1]) for (let i = 0; i < 2; i++) locks.push({y0: hairline(S, sd * 0.9) + 0.03, a0: sd * (0.95 + i * 0.25), y1: d.mouthY - 0.01 - i * 0.012, a1: sd * (1.05 + i * 0.2), w: 0.014, th: 0.005, lift: 0.006, bulge: 0.004, off: 0.004});
		for (let i = 0; i < 3; i++) locks.push({y0: ey + 0.06, a0: Math.PI + (i - 1) * 0.25, y1: d.chinY - 0.13 - 0.02 * i, a1: Math.PI + (i - 1) * 0.12, w: 0.022, th: 0.012, lift: 0.05, bulge: 0.018, off: 0.012, curl: 0.4});
	} else if (h.style === 'bob') {
		const line = (a: number) => { const c = Math.cos(a); return c > 0.35 ? ey + 0.03 : d.chinY + 0.01; };
		shell((a) => Math.cos(a) > 0.35 ? ey + 0.05 : hairline(S, a) + 0.01, (y) => 0.005 + 0.008 * ss(ey + 0.03, top - 0.02, y));
		for (let i = 0; i < 9; i++) { const a = -0.6 + (i / 8) * 1.2; locks.push({y0: crown(a) - 0.015, a0: a * 0.3, y1: line(a) + 0.008 * rnd(i), a1: a, w: 0.018, th: 0.006, lift: 0.003, bulge: 0.008, off: 0.006}); }
		for (let i = 0; i < 16; i++) { const a = 0.7 + (i / 15) * (2 * Math.PI - 1.4); locks.push({y0: crown(a) - 0.012, a0: a, y1: d.chinY + 0.005 + 0.01 * rnd(i + 4), a1: a + (rnd(i) - 0.5) * 0.05, w: 0.024, th: 0.008, lift: 0.012, bulge: 0.014, off: 0.008}); }
	} else if (h.style === 'crop' || h.style === 'spiky') {
		const line = (a: number) => hairline(S, a) + 0.006;
		shell(line, (y) => 0.003 + 0.006 * ss(ey + 0.03, top - 0.02, y));
		const n = h.style === 'spiky' ? 14 : 8;
		for (let i = 0; i < n; i++) { const a = -0.9 + (i / (n - 1)) * 1.8; locks.push({y0: crown(a) - 0.02, a0: a * 0.4, y1: hairline(S, a) + 0.012 + 0.006 * rnd(i), a1: a, w: 0.016, th: 0.005, lift: h.style === 'spiky' ? 0.02 : 0.004, bulge: 0.005, off: 0.004}); }
	} else if (h.style === 'bunback') {
		shell((a) => hairline(S, a) + 0.002, (y) => 0.004 + 0.004 * ss(ey + 0.03, top - 0.02, y));
		for (let i = 0; i < 10; i++) { const a = -1.2 + (i / 9) * 2.4; locks.push({y0: hairline(S, a) + 0.004, a0: a, y1: top - 0.01, a1: Math.PI * 0.85 * Math.sign(a || 1) * 0 + a * 0.4, w: 0.02, th: 0.004, lift: 0, bulge: 0.003, off: 0.004}); }
	}
	if (locks.length) out.push({geo: locksToGeo(S, locks), kind: 'locks', ink: 2.6});
	if (d.beard) out.push(...beardParts(S));
	return out;
}
/** r10: the dropped-jaw opening in a full beard (head-local m): centre height, half width, half heights above / below the centre */
export const BEARD_JAW = (d: HeadDesign) => ({cy: d.mouthY - 0.013, rx: 0.029, ryT: 0.021, ryB: 0.022});
/** full beard: shell over the jaw / chin / upper lip with an opening for the mouth, plus chunky clumps at the chin and jawline */
function beardParts(S: HeadShape): HairPart[] {
	const d = S.d; const B = d.beard!;
	const rows = 30, cols = 70; const P: number[] = [], R: number[] = [], I: number[] = [], E: number[] = [];
	const p = new THREE.Vector3(), q = new THREE.Vector3();
	const aMax = 1.62;
	// moustache over the lip in front, a clean diagonal cheek line rising to the jaw corner, then a sideburn up to the hairline
	const yHi = (a: number) => { const x = Math.abs(a); const must = d.mouthY + 0.017 - 0.006 * ss(0.12, 0.3, x) * ss(0.75, 0.45, x);
		return lerp(lerp(must, B.top + 0.012, ss(0.35, 1.15, x)), hairline(S, a) + 0.004, ss(1.2, 1.55, x)); };
	// lower edge: three big designed points (centre + two at the jaw corners), not a straight cut
	const yLo = (a: number) => lerp(d.chinY - 0.026, d.chinY + 0.016, ss(0.45, 1.55, Math.abs(a))) + 0.007 * (1 - Math.pow(Math.abs(Math.cos(a * 3.4)), 0.6)) * ss(1.3, 0.25, Math.abs(a));
	const hole = (x: number, y: number) => Math.hypot(x / 0.024, (y - (d.mouthY - 0.002)) / (y > d.mouthY ? 0.011 : 0.0085)) - 1;
	for (let j = 0; j <= rows; j++) for (let i = 0; i <= cols; i++) {
		const a = -aMax + (2 * aMax * i) / cols; const y = lerp(yLo(a), yHi(a), j / rows);
		S.at(y, a, p); S.normal(y, a, q);
		const edge = Math.min(j, rows - j, i, cols - i) / 4;
		const hl = hole(p.x, p.y);
		// round 6: one designed mass: full and round at the chin, even over the jaw, thinning cleanly to the sideburns
		const t = (0.0035 + 0.009 * B.bulk * ss(d.mouthY + 0.006, d.chinY - 0.022, y) * ss(1.45, 0.2, Math.abs(a)) + 0.0035 * ss(1.6, 0.9, Math.abs(a))) * (0.45 + 0.55 * Math.min(1, edge)) * (0.35 + 0.65 * ss(0, 0.6, hl));
		p.addScaledVector(q, t + 0.0008);
		P.push(p.x, p.y, p.z); R.push(p.x, p.y, p.z); E.push(hl < 0.9 ? 1 : Math.min(1, Math.max(0, edge) * 0.012));
	}
	const W = cols + 1;
	// r10: a second, much taller opening for a dropped jaw (the char swaps the index when the face's jaw is open): the drawn open mouth
	//      is fitted to it, so a gape reads as a real open jaw in the beard instead of a dark slot in the small lip opening
	const J = BEARD_JAW(d); const jawHole = (x: number, y: number) => Math.hypot(x / J.rx, (y - J.cy) / (y > J.cy ? J.ryT : J.ryB)) - 1;
	const I2: number[] = [];
	for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
		const a = j * W + i, b = a + 1, c = a + W, e = c + 1;
		const inHole = [a, b, c, e].every((k) => hole(P[k * 3], P[k * 3 + 1]) < 0);
		if (!inHole) I.push(a, b, e, a, e, c);
		const inJaw = [a, b, c, e].some((k) => jawHole(R[k * 3], R[k * 3 + 1]) < 0);
		if (!inJaw) I2.push(a, b, e, a, e, c);
	}
	const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setIndex(I); g.computeVertexNormals();
	g.userData.idxClosed = g.getIndex(); g.userData.idxJaw = new THREE.Uint32BufferAttribute(I2, 1);
	// shade as one mass with the face (the chin underside keeps its own downward turn)
	{ const nA = g.getAttribute('normal') as THREE.BufferAttribute; const v = new THREE.Vector3(), n = new THREE.Vector3(), q = new THREE.Vector3();
		for (let i = 0; i < nA.count; i++) { v.set(P[i * 3], P[i * 3 + 1], P[i * 3 + 2]); n.set(nA.getX(i), nA.getY(i), nA.getZ(i)); S.pnormal(v, q); n.lerp(q, 0.6 * ss(d.chinY - 0.012, d.chinY + 0.006, v.y)).normalize(); nA.setXYZ(i, n.x, n.y, n.z); } }
	g.setAttribute('aRest', new THREE.Float32BufferAttribute(R, 3)); g.setAttribute('aEdge', new THREE.Float32BufferAttribute(E, 1));
	// round 6: no loose chin clumps (they read ragged / patchy): the beard is one clean designed shape
	return [{geo: g, kind: 'beard', ink: 2.4}];
}
