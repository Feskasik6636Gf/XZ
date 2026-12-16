// Seamless skinned bodies (Quaternius Universal Base Characters, CC0) on the Universal Animation Library skeleton,
// per-character proportions baked into the bind pose, clothing shells with clean clipped hems and procedural seams.
import * as THREE from 'three';
import {staticFile} from 'remotion';
import * as core from './core';

// ---------------- data ----------------
export type Prim = {n: number; pos: Float32Array; nrm: Float32Array; idx: Uint16Array | Uint32Array; uv?: Float32Array; ji?: Uint8Array; w?: Float32Array; body?: 'male' | 'female';
	/** round 6: vertices from this index on are designed (head / neck / ears): softBody leaves their positions and normals alone */
	keep?: number};
export type Joint = {name: string; parent: number; t: number[]; r: number[]; s: number[]};
export type BodyData = {joints: Joint[]; ibm: Float32Array; meshes: Record<string, Prim>; body: Prim; eyes?: Prim; M0: THREE.Matrix4[]; lm: LM; idx: Record<string, number>};
type Data = {male: BodyData; female: BodyData; hair: Record<string, Prim>};
let DATA: Data | null = null;

function b64(s: string): ArrayBuffer {
	const bin = atob(s); const u = new Uint8Array(bin.length);
	for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
	return u.buffer;
}
function decPrim(p: any): Prim {
	const nrm16 = new Int16Array(b64(p.nrm)); const nrm = new Float32Array(nrm16.length);
	for (let i = 0; i < nrm.length; i++) nrm[i] = nrm16[i] / 32767;
	const o: Prim = {n: p.n, pos: new Float32Array(b64(p.pos)), nrm, idx: p.idx32 ? new Uint32Array(b64(p.idx)) : new Uint16Array(b64(p.idx)), body: p.body};
	if (p.uv) o.uv = new Float32Array(b64(p.uv));
	if (p.ji) { o.ji = new Uint8Array(b64(p.ji)); const w8 = new Uint8Array(b64(p.w)); o.w = new Float32Array(w8.length); for (let i = 0; i < w8.length; i += 4) { let s = 0; for (let k = 0; k < 4; k++) s += w8[i + k]; for (let k = 0; k < 4; k++) o.w[i + k] = s ? w8[i + k] / s : k === 0 ? 1 : 0; } }
	return o;
}
export type LM = {hipY: number; chestY: number; neckY: number; armY: number; shX: number; elX: number; wrX: number; legX: number; kneeY: number; ankleY: number; crotchY: number; headY: number; toeZ: number; heelZ: number};
function restWorld(J: Joint[]) {
	const M: THREE.Matrix4[] = [];
	const get = (i: number): THREE.Matrix4 => {
		if (M[i]) return M[i];
		const j = J[i]; const m = new THREE.Matrix4().compose(new THREE.Vector3(...j.t), new THREE.Quaternion(...j.r), new THREE.Vector3(1, 1, 1));
		M[i] = j.parent >= 0 ? get(j.parent).clone().multiply(m) : m;
		return M[i];
	};
	J.forEach((_, i) => get(i));
	return M;
}
function decBody(b: any): BodyData {
	const meshes: Record<string, Prim> = {};
	for (const k in b.meshes) meshes[k] = decPrim(b.meshes[k]);
	const keys = Object.keys(meshes).sort((a, c) => meshes[c].n - meshes[a].n);
	const joints: Joint[] = b.joints;
	const M0 = restWorld(joints);
	const idx: Record<string, number> = {}; joints.forEach((j, i) => (idx[j.name] = i));
	const P = (n: string) => new THREE.Vector3().setFromMatrixPosition(M0[idx[n]]);
	const body = meshes[keys[0]];
	let toeZ = -9, heelZ = 9;
	for (let i = 0; i < body.n; i++) { const y = body.pos[i * 3 + 1], z = body.pos[i * 3 + 2]; if (y < 0.12) { toeZ = Math.max(toeZ, z); heelZ = Math.min(heelZ, z); } }
	const lm: LM = {hipY: P('pelvis').y, chestY: P('spine_03').y, neckY: P('neck_01').y, armY: P('upperarm_l').y, shX: P('upperarm_l').x, elX: P('lowerarm_l').x, wrX: P('hand_l').x, legX: P('thigh_l').x,
		kneeY: P('calf_l').y, ankleY: P('foot_l').y, crotchY: P('pelvis').y - 0.1, headY: P('Head').y, toeZ, heelZ};
	return {joints, ibm: new Float32Array(b64(b.ibm)), meshes, body, eyes: meshes['Eyes'], M0, lm, idx};
}
export function ubc(): Data {
	if (DATA) return DATA;
	const x = new XMLHttpRequest();
	x.open('GET', staticFile('cast/ubc.json'), false);
	x.send();
	const j = JSON.parse(x.responseText);
	const hair: Record<string, Prim> = {};
	for (const k in j.hair) hair[k] = decPrim(j.hair[k]);
	DATA = {male: decBody(j.male), female: decBody(j.female), hair};
	return DATA;
}

// ---------------- clips: retarget UAL clips by bone name ----------------
const RIG2UE = (n: string): string => {
	let s = n.replace(/^DEF-/, '');
	const side = (c: string) => (c === 'L' ? '_l' : '_r');
	let m: RegExpMatchArray | null;
	if (s === 'head') return 'Head';
	if (s === 'neck') return 'neck_01';
	if (s === 'hips') return 'pelvis';
	if ((m = s.match(/^spine00(\d)$/))) return 'spine_0' + m[1];
	if ((m = s.match(/^f_(index|middle|ring|pinky)0(\d)([LR])$/))) return `${m[1]}_0${m[2]}${side(m[3])}`;
	if ((m = s.match(/^thumb0(\d)([LR])$/))) return `thumb_0${m[1]}${side(m[2])}`;
	const T: Record<string, string> = {shoulder: 'clavicle', upper_arm: 'upperarm', forearm: 'lowerarm', hand: 'hand', thigh: 'thigh', shin: 'calf', foot: 'foot', toe: 'ball'};
	if ((m = s.match(/^(shoulder|upper_arm|forearm|hand|thigh|shin|foot|toe)([LR])$/))) return T[m[1]] + side(m[2]);
	return n;
};
const CLIPS: Record<string, Record<string, THREE.AnimationClip>> = {};
export function clipsFor(lib: string, src: THREE.AnimationClip[]) {
	if (CLIPS[lib]) return CLIPS[lib];
	const out: Record<string, THREE.AnimationClip> = {};
	for (const c of src) {
		const tracks: THREE.KeyframeTrack[] = [];
		for (const t of c.tracks) {
			const dot = t.name.lastIndexOf('.'); const bone = RIG2UE(t.name.slice(0, dot)); const prop = t.name.slice(dot + 1);
			if (prop === 'scale') continue;
			if (prop === 'position' && bone !== 'pelvis' && bone !== 'root') continue;
			const nt = t.clone(); nt.name = bone + '.' + prop; tracks.push(nt);
		}
		out[c.name] = new THREE.AnimationClip(c.name, c.duration, tracks);
	}
	return (CLIPS[lib] = out);
}

// ---------------- proportions ----------------
export type G = 'hips' | 'spine' | 'chest' | 'neck' | 'head' | 'clav' | 'uarm' | 'farm' | 'hand' | 'thigh' | 'calf' | 'foot';
/** kid: 0..1 child face (shorter, narrower, softer lower face; applied to the rest body before skinning) */
export type Shape = {len?: Partial<Record<G, number>>; thick?: Partial<Record<G, number | [number, number]>>; head?: number; hand?: number; foot?: number; kid?: number};
const groupOf = (n: string): G | null => {
	if (n === 'root') return null;
	if (n === 'pelvis') return 'hips';
	if (n === 'spine_01' || n === 'spine_02') return 'spine';
	if (n === 'spine_03') return 'chest';
	if (n === 'neck_01') return 'neck';
	if (n === 'Head') return 'head';
	if (/^clavicle/.test(n)) return 'clav';
	if (/^upperarm/.test(n)) return 'uarm';
	if (/^lowerarm/.test(n)) return 'farm';
	if (/^(hand|index|middle|ring|pinky|thumb)/.test(n)) return 'hand';
	if (/^thigh/.test(n)) return 'thigh';
	if (/^calf/.test(n)) return 'calf';
	if (/^(foot|ball)/.test(n)) return 'foot';
	return null;
};
function boneScale(n: string, sh: Shape): THREE.Vector3 {
	const g = groupOf(n); if (!g) return new THREE.Vector3(1, 1, 1);
	if (g === 'head') return new THREE.Vector3().setScalar(sh.head ?? 1);
	if (g === 'hand') return new THREE.Vector3().setScalar(sh.hand ?? 1);
	if (g === 'foot') return new THREE.Vector3().setScalar(sh.foot ?? 1);
	const t = sh.thick?.[g] ?? 1; const [tx, tz] = Array.isArray(t) ? t : [t, t];
	return new THREE.Vector3(tx, sh.len?.[g] ?? 1, tz);
}
export type Rig = {bd: BodyData; S: THREE.Vector3[]; T1: THREE.Vector3[]; M1: THREE.Matrix4[]; A: THREE.Matrix4[]; N: THREE.Matrix3[]; shape: Shape};
/** base: reuse the skeleton (bone positions) of another rig and only change the flesh thickness */
export function makeRig(bd: BodyData, shape: Shape, base?: Rig): Rig {
	const J = bd.joints;
	const S = J.map((j, i) => {
		const s = boneScale(j.name, shape);
		if (base) { if (['head', 'hand', 'foot'].includes(groupOf(j.name) ?? '')) s.copy(base.S[i]); else s.y = base.S[i].y; }
		return s;
	});
	const T1 = base ? base.T1 : J.map((j) => { const t = new THREE.Vector3(...j.t); if (j.parent >= 0) t.multiply(S[j.parent]); return t; });
	const M1: THREE.Matrix4[] = base ? base.M1 : [];
	const get = (i: number): THREE.Matrix4 => {
		if (M1[i]) return M1[i];
		const m = new THREE.Matrix4().compose(T1[i], new THREE.Quaternion(...J[i].r), new THREE.Vector3(1, 1, 1));
		M1[i] = J[i].parent >= 0 ? get(J[i].parent).clone().multiply(m) : m;
		return M1[i];
	};
	J.forEach((_, i) => get(i));
	const A = J.map((_, i) => M1[i].clone().multiply(new THREE.Matrix4().makeScale(S[i].x, S[i].y, S[i].z)).multiply(bd.M0[i].clone().invert()));
	const N = J.map((_, i) => {
		const r1 = new THREE.Matrix4().extractRotation(M1[i]);
		const r0 = new THREE.Matrix4().extractRotation(bd.M0[i]).transpose();
		const m = r1.multiply(new THREE.Matrix4().makeScale(1 / S[i].x, 1 / S[i].y, 1 / S[i].z)).multiply(r0);
		return new THREE.Matrix3().setFromMatrix4(m);
	});
	return {bd, S, T1, M1, A, N, shape};
}
export function buildSkeleton(rig: Rig) {
	const J = rig.bd.joints;
	const bones = J.map((j, i) => { const b = new THREE.Bone(); b.name = j.name; b.position.copy(rig.T1[i]); b.quaternion.set(j.r[0], j.r[1], j.r[2], j.r[3]); return b; });
	let root: THREE.Bone | null = null;
	J.forEach((j, i) => { if (j.parent >= 0) bones[j.parent].add(bones[i]); else root = bones[i]; });
	const inv = rig.M1.map((m) => m.clone().invert());
	return {bones, root: root! as THREE.Bone, skeleton: new THREE.Skeleton(bones, inv)};
}

// ---------------- vertices ----------------
export type Vtx = {o: number[]; p: number[]; n: number[]; j: number[]; w: number[]};
/** body vertices in proportioned rest pose; o = original rest coords (pattern space); thick: optional extra per-vertex radial factor */
export function bodyVerts(rig: Rig, prim: Prim, extraThick?: (o: THREE.Vector3, j: string) => number): Vtx[] {
	const out: Vtx[] = []; const v = new THREE.Vector3(), acc = new THREE.Vector3(), t = new THREE.Vector3(), n = new THREE.Vector3(), na = new THREE.Vector3();
	for (let i = 0; i < prim.n; i++) {
		v.set(prim.pos[i * 3], prim.pos[i * 3 + 1], prim.pos[i * 3 + 2]);
		n.set(prim.nrm[i * 3], prim.nrm[i * 3 + 1], prim.nrm[i * 3 + 2]);
		acc.set(0, 0, 0); na.set(0, 0, 0);
		const j = [0, 0, 0, 0], w = [1, 0, 0, 0];
		if (prim.ji && prim.w) for (let k = 0; k < 4; k++) {
			const ji = prim.ji[i * 4 + k], wi = prim.w[i * 4 + k]; j[k] = ji; w[k] = wi;
			if (wi <= 0) continue;
			acc.addScaledVector(t.copy(v).applyMatrix4(rig.A[ji]), wi);
			na.addScaledVector(t.copy(n).applyMatrix3(rig.N[ji]), wi);
		}
		else { acc.copy(v); na.copy(n); }
		na.normalize();
		out.push({o: [v.x, v.y, v.z], p: [acc.x, acc.y, acc.z], n: [na.x, na.y, na.z], j, w});
	}
	return out;
}
function lerpV(a: Vtx, b: Vtx, t: number): Vtx {
	const L = (x: number[], y: number[]) => x.map((v, i) => v + (y[i] - v) * t);
	const wm = new Map<number, number>();
	for (let k = 0; k < 4; k++) { wm.set(a.j[k], (wm.get(a.j[k]) ?? 0) + a.w[k] * (1 - t)); wm.set(b.j[k], (wm.get(b.j[k]) ?? 0) + b.w[k] * t); }
	const top = [...wm.entries()].sort((x, y) => y[1] - x[1]).slice(0, 4);
	while (top.length < 4) top.push([0, 0]);
	const s = top.reduce((q, e) => q + e[1], 0) || 1;
	const n = L(a.n, b.n); const nl = Math.hypot(n[0], n[1], n[2]) || 1;
	return {o: L(a.o, b.o), p: L(a.p, b.p), n: n.map((x) => x / nl), j: top.map((e) => e[0]), w: top.map((e) => e[1] / s)};
}
export type Field = (o: number[]) => number;   // > 0 inside
/** clip triangle soup against fields (marching triangles: clean hem lines independent of mesh density) */
export function clipTris(tris: Vtx[][], fields: Field[]): Vtx[][] {
	let cur = tris;
	for (const f of fields) {
		const nxt: Vtx[][] = [];
		for (const tri of cur) {
			const d = tri.map((v) => f(v.o));
			if (d[0] >= 0 && d[1] >= 0 && d[2] >= 0) { nxt.push(tri); continue; }
			if (d[0] < 0 && d[1] < 0 && d[2] < 0) continue;
			const poly: Vtx[] = [];
			for (let i = 0; i < 3; i++) {
				const a = tri[i], b = tri[(i + 1) % 3], da = d[i], db = d[(i + 1) % 3];
				if (da >= 0) poly.push(a);
				if ((da >= 0) !== (db >= 0)) poly.push(lerpV(a, b, da / (da - db)));
			}
			for (let i = 1; i + 1 < poly.length; i++) nxt.push([poly[0], poly[i], poly[i + 1]]);
		}
		cur = nxt;
	}
	return cur;
}
export function trisOf(vs: Vtx[], idx: ArrayLike<number>): Vtx[][] {
	const t: Vtx[][] = [];
	for (let i = 0; i < idx.length; i += 3) t.push([vs[idx[i]], vs[idx[i + 1]], vs[idx[i + 2]]]);
	return t;
}
/** build a skinned geometry from triangles; offset each vertex along its normal by thick(o) */
export function geoOf(tris: Vtx[][], thick: (o: number[], v: Vtx) => number = () => 0, smooth = 0): THREE.BufferGeometry {
	const n = tris.length * 3;
	const P = new Float32Array(n * 3), Nn = new Float32Array(n * 3), O = new Float32Array(n * 3), SI = new Uint16Array(n * 4), SW = new Float32Array(n * 4);
	let k = 0;
	const cache = new Map<Vtx, number>();
	for (const tri of tris) for (const v of tri) {
		let th = cache.get(v); if (th === undefined) { th = thick(v.o, v); cache.set(v, th); }
		for (let a = 0; a < 3; a++) { P[k * 3 + a] = v.p[a] + v.n[a] * th; Nn[k * 3 + a] = v.n[a]; O[k * 3 + a] = v.o[a]; }
		for (let a = 0; a < 4; a++) { SI[k * 4 + a] = v.j[a]; SW[k * 4 + a] = v.w[a]; }
		k++;
	}
	if (smooth > 0) smoothSoup(P, Nn, O, n, smooth);
	const g = new THREE.BufferGeometry();
	g.setAttribute('position', new THREE.BufferAttribute(P, 3));
	g.setAttribute('normal', new THREE.BufferAttribute(Nn, 3));
	g.setAttribute('aRest', new THREE.BufferAttribute(O, 3));
	g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(SI, 4));
	g.setAttribute('skinWeight', new THREE.BufferAttribute(SW, 4));
	g.computeBoundingSphere();
	return g;
}
/** Taubin smoothing of a triangle soup welded by rest position; recomputes normals (fills toe valleys of shoes etc.) */
function smoothSoup(P: Float32Array, Nn: Float32Array, O: Float32Array, n: number, iters: number) {
	const key = (i: number) => `${Math.round(O[i * 3] * 2000)},${Math.round(O[i * 3 + 1] * 2000)},${Math.round(O[i * 3 + 2] * 2000)}`;
	const id = new Map<string, number>(); const of = new Int32Array(n);
	for (let i = 0; i < n; i++) { const k = key(i); let u = id.get(k); if (u === undefined) { u = id.size; id.set(k, u); } of[i] = u; }
	const U = id.size; const pos = new Float32Array(U * 3); const cnt = new Float32Array(U);
	for (let i = 0; i < n; i++) { const u = of[i]; for (let a = 0; a < 3; a++) pos[u * 3 + a] += P[i * 3 + a]; cnt[u]++; }
	for (let u = 0; u < U; u++) for (let a = 0; a < 3; a++) pos[u * 3 + a] /= cnt[u];
	const nb: Set<number>[] = Array.from({length: U}, () => new Set<number>());
	const border = new Uint8Array(U); const edges = new Map<string, number>();
	for (let t = 0; t < n; t += 3) for (let e = 0; e < 3; e++) { const a = of[t + e], b = of[t + ((e + 1) % 3)]; nb[a].add(b); nb[b].add(a); const ek = a < b ? a + '_' + b : b + '_' + a; edges.set(ek, (edges.get(ek) ?? 0) + 1); }
	for (const [ek, c] of edges) if (c === 1) { const [a, b] = ek.split('_').map(Number); border[a] = border[b] = 1; }
	const tmp = new Float32Array(U * 3);
	for (let it = 0; it < iters * 2; it++) {
		const lam = it % 2 ? -0.53 : 0.5;
		for (let u = 0; u < U; u++) {
			if (border[u] || nb[u].size === 0) { for (let a = 0; a < 3; a++) tmp[u * 3 + a] = pos[u * 3 + a]; continue; }
			let ax = 0, ay = 0, az = 0; for (const v of nb[u]) { ax += pos[v * 3]; ay += pos[v * 3 + 1]; az += pos[v * 3 + 2]; }
			const m = nb[u].size; tmp[u * 3] = pos[u * 3] + lam * (ax / m - pos[u * 3]); tmp[u * 3 + 1] = pos[u * 3 + 1] + lam * (ay / m - pos[u * 3 + 1]); tmp[u * 3 + 2] = pos[u * 3 + 2] + lam * (az / m - pos[u * 3 + 2]);
		}
		pos.set(tmp);
	}
	const nrm = new Float32Array(U * 3);
	for (let t = 0; t < n; t += 3) {
		const a = of[t], b = of[t + 1], c = of[t + 2];
		const e1 = [pos[b * 3] - pos[a * 3], pos[b * 3 + 1] - pos[a * 3 + 1], pos[b * 3 + 2] - pos[a * 3 + 2]], e2 = [pos[c * 3] - pos[a * 3], pos[c * 3 + 1] - pos[a * 3 + 1], pos[c * 3 + 2] - pos[a * 3 + 2]];
		const fn = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]];
		for (const u of [a, b, c]) for (let q = 0; q < 3; q++) nrm[u * 3 + q] += fn[q];
	}
	for (let i = 0; i < n; i++) {
		const u = of[i]; const l = Math.hypot(nrm[u * 3], nrm[u * 3 + 1], nrm[u * 3 + 2]) || 1;
		for (let a = 0; a < 3; a++) { P[i * 3 + a] = pos[u * 3 + a]; Nn[i * 3 + a] = nrm[u * 3 + a] / l; }
	}
}
/** flatten the modelled lips/mouth crease so drawn mouths are not fighting sculpted ones; returns a smoothed copy of the body prim */
const FLAT = new WeakMap<BodyData, Prim>();
export function flatFace(bd: BodyData): Prim {
	const hit = FLAT.get(bd); if (hit) return hit;
	const pr = bd.body; const hi = bd.idx['Head']; const inv = bd.M0[hi].clone().invert(); const M = bd.M0[hi];
	const pos = pr.pos.slice(); const nrm = pr.nrm.slice();
	const n = pr.n; const v = new THREE.Vector3();
	const loc: THREE.Vector3[] = []; const sel = new Uint8Array(n);
	const wk = (i: number) => `${Math.round(pos[i * 3] * 5000)},${Math.round(pos[i * 3 + 1] * 5000)},${Math.round(pos[i * 3 + 2] * 5000)}`;
	const id = new Map<string, number>(); const of = new Int32Array(n);
	for (let i = 0; i < n; i++) {
		const k = wk(i); let u = id.get(k); if (u === undefined) { u = id.size; id.set(k, u); } of[i] = u;
		v.set(pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2]).applyMatrix4(inv); loc.push(v.clone());
		const r = Math.hypot(v.x / 0.04, (v.y - 0.024) / 0.032);
		if (v.z > 0.05 && r < 1) sel[i] = 1;
	}
	const U = id.size; const P = new Float32Array(U * 3); const S = new Uint8Array(U); const nb: Set<number>[] = Array.from({length: U}, () => new Set<number>());
	for (let i = 0; i < n; i++) { const u = of[i]; P[u * 3] = loc[i].x; P[u * 3 + 1] = loc[i].y; P[u * 3 + 2] = loc[i].z; if (sel[i]) S[u] = 1; }
	for (let t = 0; t < pr.idx.length; t += 3) for (let e = 0; e < 3; e++) { const a = of[pr.idx[t + e]], b = of[pr.idx[t + ((e + 1) % 3)]]; nb[a].add(b); nb[b].add(a); }
	const T = new Float32Array(U * 3);
	for (let it = 0; it < 14; it++) {
		T.set(P);
		for (let u = 0; u < U; u++) if (S[u]) { let ax = 0, ay = 0, az = 0; for (const q of nb[u]) { ax += P[q * 3]; ay += P[q * 3 + 1]; az += P[q * 3 + 2]; } const m = nb[u].size; T[u * 3] = P[u * 3] * 0.4 + 0.6 * ax / m; T[u * 3 + 1] = P[u * 3 + 1] * 0.4 + 0.6 * ay / m; T[u * 3 + 2] = P[u * 3 + 2] * 0.4 + 0.6 * az / m; }
		P.set(T);
	}
	// normals for the touched area (one ring wider)
	const touched = new Uint8Array(U); for (let u = 0; u < U; u++) if (S[u]) { touched[u] = 1; for (const q of nb[u]) touched[q] = 1; }
	const N = new Float32Array(U * 3);
	for (let t = 0; t < pr.idx.length; t += 3) {
		const a = of[pr.idx[t]], b = of[pr.idx[t + 1]], c = of[pr.idx[t + 2]];
		if (!touched[a] && !touched[b] && !touched[c]) continue;
		const e1 = [P[b * 3] - P[a * 3], P[b * 3 + 1] - P[a * 3 + 1], P[b * 3 + 2] - P[a * 3 + 2]], e2 = [P[c * 3] - P[a * 3], P[c * 3 + 1] - P[a * 3 + 1], P[c * 3 + 2] - P[a * 3 + 2]];
		const fn = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]];
		for (const u of [a, b, c]) for (let q = 0; q < 3; q++) N[u * 3 + q] += fn[q];
	}
	const rot = new THREE.Matrix3().setFromMatrix4(M);
	for (let i = 0; i < n; i++) {
		const u = of[i]; if (!S[u] && !(touched[u] && S[u])) { if (!S[u]) continue; }
		v.set(P[u * 3], P[u * 3 + 1], P[u * 3 + 2]).applyMatrix4(M); pos[i * 3] = v.x; pos[i * 3 + 1] = v.y; pos[i * 3 + 2] = v.z;
		const nn = new THREE.Vector3(N[u * 3], N[u * 3 + 1], N[u * 3 + 2]).normalize().applyMatrix3(rot).normalize(); nrm[i * 3] = nn.x; nrm[i * 3 + 1] = nn.y; nrm[i * 3 + 2] = nn.z;
	}
	// flat cel faces: blend head normals toward a smooth ellipsoid around the skull, so sculpted nose / lips / brow ridges / ears do not
	// break the light into noisy patches (the silhouette still carries the shape through the ink line)
	{
		const E = headEll(bd); const rotI = new THREE.Matrix3().setFromMatrix4(inv); const nl = new THREE.Vector3(), ne = new THREE.Vector3();
		for (let i = 0; i < n; i++) {
			let hw = 0; if (pr.ji && pr.w) for (let k = 0; k < 4; k++) if (pr.ji[i * 4 + k] === hi) hw += pr.w[i * 4 + k];
			if (hw <= 0.02) continue;
			const p = loc[i];
			ne.set((p.x - E.c.x) / (E.r.x * E.r.x), (p.y - E.c.y) / (E.r.y * E.r.y), (p.z - E.c.z) / (E.r.z * E.r.z)).normalize();
			nl.set(nrm[i * 3], nrm[i * 3 + 1], nrm[i * 3 + 2]).applyMatrix3(rotI).normalize();
			nl.lerp(ne, Math.min(1, hw * 1.6)).normalize().applyMatrix3(rot).normalize();
			nrm[i * 3] = nl.x; nrm[i * 3 + 1] = nl.y; nrm[i * 3 + 2] = nl.z;
		}
	}
	// faces read flat two-tone: on the front of the head the normals turn further toward the viewer's side (a sphere centred well
	// behind the face), so the lower face / chin no longer falls into the shade band (it read as a goatee)
	{
		const E = headEll(bd); const rotI = new THREE.Matrix3().setFromMatrix4(inv); const nl = new THREE.Vector3(), nf = new THREE.Vector3();
		for (let i = 0; i < n; i++) {
			let hw = 0; if (pr.ji && pr.w) for (let k = 0; k < 4; k++) if (pr.ji[i * 4 + k] === hi) hw += pr.w[i * 4 + k];
			if (hw <= 0.02) continue;
			const p = loc[i]; const fr = faceZone(E, p) * Math.min(1, hw * 1.3);
			if (fr <= 0) continue;
			faceNormal(E, p, nf);
			nl.set(nrm[i * 3], nrm[i * 3 + 1], nrm[i * 3 + 2]).applyMatrix3(rotI).normalize().lerp(nf, fr * 0.92).normalize().applyMatrix3(rot).normalize();
			nrm[i * 3] = nl.x; nrm[i * 3 + 1] = nl.y; nrm[i * 3 + 2] = nl.z;
		}
	}
	const out = {...pr, pos, nrm}; FLAT.set(bd, out); return out;
}
/** child face: the lower face (below the nose) gets narrower, shallower and shorter; vertices only move inward, so the face decal
 *  sheet (built from the adult head) stays on or just in front of the skin */
const KIDH = new WeakMap<Prim, Map<number, Prim>>();
export function kidHead(pr: Prim, bd: BodyData, k: number): Prim {
	let mp = KIDH.get(pr); if (!mp) KIDH.set(pr, (mp = new Map())); const hit = mp.get(k); if (hit) return hit;
	const hi = bd.idx['Head']; const M = bd.M0[hi], inv = M.clone().invert(); const E = headEll(bd);
	let ey = E.c.y + 0.02; if (bd.eyes) { let sy = 0; const v = new THREE.Vector3(); for (let i = 0; i < bd.eyes.n; i++) sy += v.set(bd.eyes.pos[i * 3], bd.eyes.pos[i * 3 + 1], bd.eyes.pos[i * 3 + 2]).applyMatrix4(inv).y; ey = sy / bd.eyes.n; }
	const pos = pr.pos.slice(); const p = new THREE.Vector3(), q = new THREE.Vector3();
	for (let i = 0; i < pr.n; i++) {
		let hw = 0; if (pr.ji && pr.w) for (let j = 0; j < 4; j++) if (pr.ji[i * 4 + j] === hi) hw += pr.w[i * 4 + j];
		if (hw <= 0.01) continue;
		p.set(pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2]).applyMatrix4(inv); q.copy(p);
		const t = ss(ey - 0.02, ey - 0.1, p.y), front = ss(E.c.z - 0.03, E.c.z + 0.04, p.z);
		q.x = p.x * (1 - 0.2 * k * t);
		q.z = p.z - Math.max(0, p.z - E.c.z) * 0.2 * k * t * front;
			q.y = p.y + 0.006 * k * t * (0.4 + 0.6 * front) + Math.max(0, ey - 0.035 - p.y) * 0.22 * k * t;
		p.lerp(q, Math.min(1, hw)).applyMatrix4(M); pos[i * 3] = p.x; pos[i * 3 + 1] = p.y; pos[i * 3 + 2] = p.z;
	}
	// soft body: normals averaged over welded neighbours (muscle sculpt no longer breaks the cel light into patches; silhouette unchanged)
	const nrm = pr.nrm.slice();
	{
		const n = pr.n; const id = new Map<string, number>(); const of = new Int32Array(n);
		for (let i = 0; i < n; i++) { const key = `${Math.round(pr.pos[i * 3] * 5000)},${Math.round(pr.pos[i * 3 + 1] * 5000)},${Math.round(pr.pos[i * 3 + 2] * 5000)}`; let u = id.get(key); if (u === undefined) { u = id.size; id.set(key, u); } of[i] = u; }
		const U = id.size; const N = new Float32Array(U * 3); const head = new Float32Array(U);
		for (let i = 0; i < n; i++) { const u = of[i]; for (let a = 0; a < 3; a++) N[u * 3 + a] += nrm[i * 3 + a]; let hw = 0; if (pr.ji && pr.w) for (let j = 0; j < 4; j++) if (pr.ji[i * 4 + j] === hi) hw += pr.w[i * 4 + j]; head[u] = Math.max(head[u], hw); }
		const nb: number[][] = Array.from({length: U}, () => []);
		for (let t = 0; t < pr.idx.length; t += 3) for (let e = 0; e < 3; e++) { const a = of[pr.idx[t + e]], b = of[pr.idx[t + ((e + 1) % 3)]]; if (a !== b) { nb[a].push(b); nb[b].push(a); } }
		let A = N, B = new Float32Array(U * 3);
		for (let it = 0; it < 8; it++) {
			for (let u = 0; u < U; u++) { let x = A[u * 3] * 2, y = A[u * 3 + 1] * 2, z = A[u * 3 + 2] * 2; for (const q of nb[u]) { x += A[q * 3]; y += A[q * 3 + 1]; z += A[q * 3 + 2]; } const l = Math.hypot(x, y, z) || 1; B[u * 3] = x / l; B[u * 3 + 1] = y / l; B[u * 3 + 2] = z / l; }
			[A, B] = [B, A];
		}
		const v = new THREE.Vector3(), w = new THREE.Vector3();
		for (let i = 0; i < n; i++) { const u = of[i]; const kk = k * (1 - Math.min(1, head[u] * 1.5)); if (kk <= 0) continue; v.set(nrm[i * 3], nrm[i * 3 + 1], nrm[i * 3 + 2]); w.set(A[u * 3], A[u * 3 + 1], A[u * 3 + 2]); v.lerp(w, Math.min(1, kk * 0.9)).normalize(); nrm[i * 3] = v.x; nrm[i * 3 + 1] = v.y; nrm[i * 3 + 2] = v.z; }
	}
	const out = {...pr, pos, nrm}; mp.set(k, out); return out;
}
/** drawn faces are lit like a vertical cylinder (ref: a clean side split, never a horizontal "goatee" shade band under the nose):
 *  front-of-face normals keep only a little of their vertical component */
export function faceZone(E: {c: THREE.Vector3; r: THREE.Vector3}, p: THREE.Vector3) { return ss(E.c.z - 0.02, E.c.z + 0.04, p.z) * ss(E.c.y + 0.11, E.c.y + 0.06, p.y); }
export function faceNormal(E: {c: THREE.Vector3; r: THREE.Vector3}, p: THREE.Vector3, out: THREE.Vector3) {
	return out.set((p.x - E.c.x) * 1.1, 0.12 * (p.y - E.c.y) + 0.02, p.z - E.c.z + 0.07).normalize();
}
/** ellipsoid (head-bone local space) fitted to the skull: centre + radii of the vertices skinned to the head */
const ELL = new WeakMap<BodyData, {c: THREE.Vector3; r: THREE.Vector3}>();
export function headEll(bd: BodyData) {
	const hit = ELL.get(bd); if (hit) return hit;
	const pr = bd.body; const hi = bd.idx['Head']; const inv = bd.M0[hi].clone().invert();
	const mn = new THREE.Vector3(9, 9, 9), mx = new THREE.Vector3(-9, -9, -9), v = new THREE.Vector3();
	for (let i = 0; i < pr.n; i++) {
		let hw = 0; if (pr.ji && pr.w) for (let k = 0; k < 4; k++) if (pr.ji[i * 4 + k] === hi) hw += pr.w[i * 4 + k];
		if (hw < 0.9) continue;
		v.set(pr.pos[i * 3], pr.pos[i * 3 + 1], pr.pos[i * 3 + 2]).applyMatrix4(inv); mn.min(v); mx.max(v);
	}
	const c = mn.clone().add(mx).multiplyScalar(0.5), r = mx.clone().sub(mn).multiplyScalar(0.5).max(new THREE.Vector3(0.03, 0.03, 0.03));
	const o = {c, r}; ELL.set(bd, o); return o;
}
/** procedural hair shells clipped from the body surface around the head (clean marching-triangle borders instead of ragged hair cards):
 *  'beard' = full beard + moustache with a mouth opening (male base), 'flattop' = squared flat-top crew cut. Fields/thickness work in
 *  head-bone local coordinates of the rest body. Returns clip fields (> 0 inside) and a per-vertex thickness (m). */
export const BEARD_HOLE = {y: 0.029, rx: 0.036, ry: 0.016};
export function headShell(kind: 'beard' | 'flattop', bd: BodyData): {fields: Field[]; thick: (o: number[], v: Vtx) => number} {
	const inv = bd.M0[bd.idx['Head']].clone().invert(); const t = new THREE.Vector3();
	const hl = (o: number[]) => t.set(o[0], o[1], o[2]).applyMatrix4(inv);
	if (kind === 'beard') {
		const H = BEARD_HOLE;
		const top = (o: number[]) => { const p = hl(o); return 0.046 + 0.058 * ss(0.03, 0.085, Math.abs(p.x)) - p.y; };
		// opening: taller above the mouth line than below (the decal does not reach far under the lower lip)
		const hole = (o: number[]) => { const p = hl(o); return p.z < 0.05 ? 1 : ell(Math.abs(p.x), p.y, 0, H.y, H.rx, p.y > H.y ? H.ry : H.ry * 0.72); };
		const fields: Field[] = [
			top,
			(o) => hl(o).z + 0.012,
			(o) => { const p = hl(o); return Math.max(0.076 - Math.abs(p.x), p.z - 0.028); },  // not the ears
			(o) => { const p = hl(o); return p.y + 0.03 + 0.6 * (p.z - 0.05); },                // stop at the neck under the jaw
			hole,
		];
		const thick = (o: number[]) => {
			const p = hl(o); const h = hole(o), tp = top(o);
			const bulk = 0.009 + 0.017 * ss(0.02, -0.025, p.y) * ss(0.0, 0.07, p.z) + 0.007 * ss(0.045, 0.0, p.y);
			return bulk * (0.15 + 0.85 * ss(0, 0.012, h)) * (0.3 + 0.7 * ss(0, 0.012, tp));
		};
		return {fields, thick};
	}
	const hairline = (p: THREE.Vector3) => 0.075 + 0.095 * ss(-0.07, 0.085, p.z);
	const fields: Field[] = [
		(o) => { const p = hl(o); return p.y - hairline(p); },
		(o) => { const p = hl(o); return Math.max(0.074 - Math.abs(p.x), p.y - 0.135); },
	];
	const thick = (o: number[], v: Vtx) => {
		const p = hl(o); const ny = Math.max(0.05, v.n[1]);
		const up = Math.min(0.032, Math.max(0, 0.229 - p.y) / Math.max(ny, 0.35)) * ss(0.72, 0.93, ny);
		const edge = ss(0, 0.012, p.y - hairline(p));
		return (0.0075 + up) * (0.35 + 0.65 * edge);
	};
	return {fields, thick};
}
/** indexed smooth body geometry (keeps shared normals) minus triangles fully covered by garments */
export function bodyGeo(vs: Vtx[], idx: ArrayLike<number>, covered: (o: number[]) => boolean): THREE.BufferGeometry {
	const keep: number[] = [];
	const cov = vs.map((v) => covered(v.o));
	for (let i = 0; i < idx.length; i += 3) if (!(cov[idx[i]] && cov[idx[i + 1]] && cov[idx[i + 2]])) keep.push(idx[i], idx[i + 1], idx[i + 2]);
	const n = vs.length;
	const P = new Float32Array(n * 3), Nn = new Float32Array(n * 3), O = new Float32Array(n * 3), SI = new Uint16Array(n * 4), SW = new Float32Array(n * 4);
	vs.forEach((v, i) => { for (let a = 0; a < 3; a++) { P[i * 3 + a] = v.p[a]; Nn[i * 3 + a] = v.n[a]; O[i * 3 + a] = v.o[a]; } for (let a = 0; a < 4; a++) { SI[i * 4 + a] = v.j[a]; SW[i * 4 + a] = v.w[a]; } });
	const g = new THREE.BufferGeometry();
	g.setAttribute('position', new THREE.BufferAttribute(P, 3));
	g.setAttribute('normal', new THREE.BufferAttribute(Nn, 3));
	g.setAttribute('aRest', new THREE.BufferAttribute(O, 3));
	g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(SI, 4));
	g.setAttribute('skinWeight', new THREE.BufferAttribute(SW, 4));
	g.setIndex(keep);
	g.computeBoundingSphere();
	return g;
}

// ---------------- garments ----------------
const ss = (a: number, b: number, x: number) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const ell = (x: number, y: number, cx: number, cy: number, rx: number, ry: number) => (Math.hypot((x - cx) / rx, (y - cy) / ry) - 1) * Math.min(rx, ry);
export type GarmentKind = 'shawl' | 'tank' | 'tee' | 'hoodie' | 'hood' | 'cardigan' | 'jersey' | 'jeans' | 'pants' | 'shorts' | 'sneaker' | 'flat' | 'sock' | 'band' | 'blouse';
export const KIND_ID: Record<string, number> = {skin: 0, tank: 1, tee: 2, hoodie: 3, cardigan: 4, jeans: 5, shorts: 6, jersey: 7, sneaker: 8, sock: 9, band: 10, skirt: 11, hood: 3, pants: 12, flat: 13, blouse: 2, shawl: 18};
export type GarmentDef = {fields: Field[]; thick: (o: number[]) => number; cover: boolean; params: number[]; margin?: number};
export function garment(kind: GarmentKind, L: LM, o: {sleeve?: number; hem?: number; loose?: number; neck?: number; draped?: boolean} = {}): GarmentDef {
	const ax = (p: number[]) => Math.abs(p[0]);
	switch (kind) {
		case 'tank': case 'jersey': {
			const deep = kind === 'jersey' ? 1 : 0;
			const hem = L.hipY + (o.hem ?? (kind === 'jersey' ? -0.1 : -0.065));
			const hole = [L.shX + 0.012, L.armY - 0.02 - deep * 0.02 + (1 - deep) * 0.02, 0.085 + deep * 0.012, 0.17 + deep * 0.03 - (1 - deep) * 0.04];
			const neck = (p: number[]) => ell(p[0], p[1], 0, L.neckY + 0.02, 0.078 + deep * 0.015, 0.07 + (0.04 + deep * 0.09) * ss(-0.03, 0.06, p[2]));
			const loose = o.loose ?? 1;
			return {fields: [(p) => L.shX - ax(p), (p) => ell(ax(p), p[1], hole[0], hole[1], hole[2], hole[3]), neck, (p) => p[1] - hem, (p) => L.neckY + 0.03 - p[1]],
				// thicker along the arm hole and the neck: the shoulder sculpt bulges there when the arms swing / tuck (skin showed through)
				thick: (p) => 0.008 + loose * 0.022 * ss(hem + 0.14, hem, p[1]) + 0.004 * ss(L.chestY - 0.1, L.chestY + 0.05, p[1]) * ss(0.02, 0.08, p[2]) + 0.007 * (1 - ss(0, 0.035, ell(ax(p), p[1], hole[0], hole[1], hole[2], hole[3]))),
				cover: true, margin: 0.003, params: [hem, ...hole, 0.078 + deep * 0.015, 0.07, 0.04 + deep * 0.09]};
		}
		case 'tee': case 'blouse': {
			const hem = L.hipY + (o.hem ?? -0.075);
			const slv = L.shX + (o.sleeve ?? 0.13);
			// r10: o.neck < 1 = a higher, closer crew neck (the young Shkaf's tee hides the head-to-neck seam)
			const nk = o.neck ?? 1, nrx = 0.068 * nk, nry = 0.055 * nk, nrf = 0.035 * nk;
			const neck = (p: number[]) => ell(p[0], p[1], 0, L.neckY + 0.035, nrx, nry + nrf * ss(-0.03, 0.06, p[2]));
			return {fields: [(p) => slv - ax(p), neck, (p) => p[1] - hem, (p) => L.neckY + 0.045 + 0.04 * (1 - nk) - p[1]],
				thick: (p) => (kind === 'blouse' ? 0.004 : 0.007) + 0.013 * ss(slv - 0.09, slv, ax(p)) * ss(L.armY - 0.2, L.armY - 0.05, p[1]) + (o.loose ?? 1) * 0.014 * ss(hem + 0.12, hem, p[1]),
				cover: true, params: [hem, slv, nrx, nry, nrf]};
		}
		case 'hoodie': case 'cardigan': {
			const card = kind === 'cardigan';
			const hem = L.hipY + (o.hem ?? (card ? -0.17 : -0.09));
			const slv = L.wrX - (o.sleeve ?? 0.025);
			const neck = (p: number[]) => ell(p[0], p[1], 0, L.neckY + 0.035, 0.066, 0.05 + 0.03 * ss(-0.03, 0.06, p[2]));
			const fields: Field[] = [(p) => slv - ax(p), neck, (p) => p[1] - hem, (p) => L.neckY + 0.045 - p[1]];
			const open = (y: number) => 0.016 + 0.07 * ss(L.chestY - 0.08, L.neckY + 0.02, y);
			if (card) fields.push((p) => ax(p) - open(p[1]) + 0.3 * ss(0.0, -0.04, p[2]));
			return {fields, thick: (p) => 0.011 + 0.012 * ss(L.shX + 0.08, L.elX, ax(p)) * ss(L.armY - 0.2, L.armY - 0.06, p[1]) - 0.006 * ss(slv - 0.05, slv - 0.01, ax(p)) + 0.016 * ss(hem + 0.15, hem + 0.05, p[1]) * ss(hem, hem + 0.05, p[1]),
				cover: true, params: [hem, slv, card ? 1 : 0, 0]};
		}
		case 'hood': {
			if (o.draped) {
				const width = 0.17;
				const rear = (p: number[]) => ss(0.025, -0.09, p[2]);
				const lower = (p: number[]) => L.neckY - 0.06 - rear(p) * (0.14 - 0.08 * (p[0] / width) ** 2);
				return {
					fields: [(p) => p[1] - lower(p), (p) => L.neckY + 0.047 - p[1], (p) => width - ax(p), (p) => 0.055 - p[2]],
					thick: (p) => 0.019 + (0.018 + 0.051 * rear(p)) * ss(0, 0.047, p[1] - lower(p)) * ss(width, 0.035, ax(p)),
					cover: false, params: [width, 0, 0, 2],
				};
			}
			const y0 = L.neckY - 0.01;
			return {fields: [(p) => 0.075 - Math.abs(p[1] - y0), (p) => 0.14 - ax(p), (p) => 0.08 - p[2]],
				thick: (p) => 0.012 + 0.05 * Math.max(0, 1 - Math.abs(p[1] - y0) / 0.075) * Math.max(0, 1 - ax(p) / 0.14) * (0.35 + 0.65 * ss(0.03, -0.05, p[2])),
				cover: false, params: [L.hipY - 0.09, L.wrX, 0, 1]};
		}
		case 'jeans': case 'pants': {
			const top = L.hipY + 0.055, cuff = L.ankleY + (o.hem ?? 0.035);
			return {fields: [(p) => top - p[1], (p) => p[1] - cuff],
				thick: (p) => 0.006 + 0.007 * ss(L.kneeY, cuff, p[1]) + (kind === 'jeans' ? 0.006 * ss(cuff + 0.05, cuff + 0.035, p[1]) : 0),
				cover: true, params: [top, cuff, 0, 0]};
		}
		case 'shorts': {
			const top = L.hipY + 0.06, hem = L.kneeY + (o.hem ?? 0.08);
			return {fields: [(p) => top - p[1], (p) => p[1] - hem],
				thick: (p) => 0.008 + (o.loose ?? 1) * 0.028 * ss(L.hipY - 0.12, hem, p[1]),
				cover: true, params: [top, hem, 0, 0]};
		}
		case 'sneaker': case 'flat': {
			const top = L.ankleY + (kind === 'sneaker' ? 0.045 : -0.01);
			const fl = kind === 'flat';
			return {fields: [(p) => top - p[1]],
				thick: (p) => (fl ? 0.005 : 0.011) + (fl ? 0.003 : 0.008) * ss(0.032, 0.012, p[1]) + (fl ? 0 : 0.005) * ss(L.toeZ - 0.07, L.toeZ - 0.02, p[2]) - (fl ? 0 : 0.004) * ss(top - 0.02, top, p[1]),
				cover: true, params: [top, L.toeZ - 0.065, L.heelZ, fl ? 1 : 0]};
		}
		case 'sock': {
			const top = L.kneeY - 0.15;
			return {fields: [(p) => top - p[1], (p) => p[1] - (L.ankleY - 0.02)], thick: () => 0.003, cover: false, params: [top, 0, 0, 0]};
		}
		case 'shawl': {
			const yBot = (p: number[]) => L.chestY - 0.02 - 0.2 * Math.max(0, 1 - ax(p) / 0.2) * ss(0.0, -0.06, p[2]) - 0.08 * ss(0.05, 0.1, ax(p)) * ss(0.01, 0.05, p[2]) * (1 - ss(0.13, 0.17, ax(p)));
			const open = (p: number[]) => ax(p) - (0.04 + 0.03 * ss(L.neckY, L.chestY - 0.06, p[1])) + 0.5 * ss(0.03, -0.01, p[2]);
			const neck = (p: number[]) => ell(p[0], p[1], 0, L.neckY + 0.04, 0.074, 0.06 + 0.035 * ss(-0.03, 0.06, p[2]));
			return {fields: [(p) => p[1] - yBot(p), open, neck, (p) => L.shX + 0.11 - ax(p), (p) => L.neckY + 0.06 - p[1]],
				thick: (p) => 0.024 + 0.01 * ss(yBot(p) + 0.05, yBot(p), p[1]), cover: false, params: [0, 0, 0, 0, 0]};
		}
		case 'band': {
			const a = L.wrX - 0.085, b = L.wrX - 0.02;
			return {fields: [(p) => ax(p) - a, (p) => b - ax(p)], thick: (p) => 0.011 - 0.002 * Math.pow(Math.abs((ax(p) - (a + b) / 2) / ((b - a) / 2)), 4), cover: false, params: [a, b, 0, 0]};
		}
	}
}

/** a flared skirt as its own skinned cone (does not follow the legs) */
export function skirtGeo(rig: Rig, vs: Vtx[], L: LM, len: number, flare: number, sec?: {a0: number; a1: number; grow: number}): THREE.BufferGeometry {
	const J = rig.bd.idx;
	const top = L.hipY + 0.05, bot = top - len;
	// measure the proportioned hips
	let rx = 0.1, rz = 0.08, zc = 0, cnt = 0, yTopP = 0;
	for (const v of vs) if (Math.abs(v.o[1] - (L.hipY - 0.02)) < 0.03 && Math.abs(v.o[0]) < 0.3) { rx = Math.max(rx, Math.abs(v.p[0])); rz = Math.max(rz, Math.abs(v.p[2] - 0)); zc += v.p[2]; cnt++; }
	for (const v of vs) if (Math.abs(v.o[1] - top) < 0.02) { yTopP += v.p[1]; }
	zc = cnt ? zc / cnt : 0;
	let ytp = 0, ytn = 0; for (const v of vs) if (Math.abs(v.o[1] - top) < 0.015 && Math.abs(v.o[0]) < 0.3) { ytp += v.p[1]; ytn++; }
	const yT = ytn ? ytp / ytn : top;
	const scaleY = (rig.M1[J['pelvis']].elements[13] - 0) / (rig.bd.M0[J['pelvis']].elements[13] || 1);
	const yB = yT - len * scaleY;
	const R = 40, Hs = 8;
	const P: number[] = [], Nn: number[] = [], O: number[] = [], SI: number[] = [], SW: number[] = [], I: number[] = [];
	for (let h = 0; h <= Hs; h++) {
		const t = h / Hs; const y = yT + (yB - yT) * t;
		const gr = sec?.grow ?? 0;
		const fx = (rx + 0.012) * (1 + flare * t * 1.2) + 0.004 + gr, fz = (rz + 0.012) * (1 + flare * t * 0.9) + 0.004 + gr;
		for (let r = 0; r <= R; r++) {
			const a = sec ? sec.a0 + (r / R) * (sec.a1 - sec.a0) : (r / R) * Math.PI * 2; const x = Math.cos(a) * fx, z = zc + Math.sin(a) * fz;
			P.push(x, y, z);
			const nn = new THREE.Vector3(Math.cos(a) / fx, (flare * 0.6) / Math.max(0.05, len), Math.sin(a) / fz).normalize(); Nn.push(nn.x, nn.y, nn.z);
			O.push(x, top - len * t, z);
			const side = Math.cos(a); const wl = t * 0.45 * (0.5 + 0.5 * side), wr = t * 0.45 * (0.5 - 0.5 * side);
			SI.push(J['pelvis'], J['thigh_l'], J['thigh_r'], 0); SW.push(1 - wl - wr, wl, wr, 0);
		}
	}
	for (let h = 0; h < Hs; h++) for (let r = 0; r < R; r++) { const a = h * (R + 1) + r, b = a + R + 1; I.push(a, a + 1, b, b, a + 1, b + 1); }
	const g = new THREE.BufferGeometry();
	g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3));
	g.setAttribute('normal', new THREE.Float32BufferAttribute(Nn, 3));
	g.setAttribute('aRest', new THREE.Float32BufferAttribute(O, 3));
	g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(SI, 4));
	g.setAttribute('skinWeight', new THREE.Float32BufferAttribute(SW, 4));
	g.setIndex(I);
	// cone winding: make sure faces point outward
	g.computeBoundingSphere();
	void yTopP;
	return g;
}

// ---------------- material: two-tone toon + warm rim + procedural cloth detail ----------------
let _g2: THREE.DataTexture | null = null;
export function toon2() {
	if (_g2) return _g2;
	_g2 = new THREE.DataTexture(new Uint8Array([108, 108, 250, 255]), 4, 1, THREE.RedFormat);
	_g2.minFilter = _g2.magFilter = THREE.NearestFilter; _g2.needsUpdate = true;
	return _g2;
}
const PATTERN = /* glsl */ `
varying vec3 vRest;
uniform vec3 uA, uB, uC; uniform float uKind, uRim, uRimW; uniform vec3 uRimC;
uniform vec4 uL1, uL2, uL3, uP, uQ, uE; uniform mat4 uHI;
uniform vec4 uKn[15]; uniform vec3 uKd[5]; uniform float uHand;
float lnp(float d, float w, float px){ return 1. - smoothstep(w, w + px * 1.5, abs(d)); }
float lnw(float d, float w){ float fw = fwidth(d) * 1.0 + 1e-5; return 1. - smoothstep(w, w + fw * 1.5, abs(d)); }
float dsh(float s, float f){ return step(0.42, fract(s * f)); }
float hsh(float x){ return fract(sin(x * 91.345) * 47453.5453); }
// broken ink fold strokes: horizontal-ish wavy dashes across a band of y (waist / hem bunching)
float bunch(vec3 p, float y0, float n, float sp, float w){ float s = 0.; for (int i = 0; i < 3; i++) { if (float(i) >= n) break; float fi = float(i); float d = p.y - (y0 + fi * sp) - 0.008 * sin(p.x * 47. + fi * 2.1) - 0.006 * sin(p.z * 31. + fi); float seg = step(0.45, hsh(floor(p.x * 11. + fi * 0.37 + p.z * 7.) + fi * 3.)); s = max(s, lnw(d, w) * seg); } return s; }
float box(vec2 p, vec2 a, vec2 b){ vec2 q = step(a, p) * step(p, b); return q.x * q.y; }
vec3 garment(vec3 base){
	vec3 p = vRest; float ax = abs(p.x); vec3 c = base; float k = uKind;
	float hipY = uL1.x, chestY = uL1.y, neckY = uL1.z, armY = uL1.w;
	float shX = uL2.x, wrX = uL2.y, legX = uL2.z, kneeY = uL2.w;
	float ankleY = uL3.x, toeZ = uL3.y, heelZ = uL3.z;
	vec3 dk = uA * 0.5;
	float front = smoothstep(0.0, 0.03, p.z), back = smoothstep(0.0, -0.03, p.z);
	if (k < 0.5) return base;
	c = uA;
	if (abs(k - 1.) < .5 || abs(k - 7.) < .5) {               // tank / jersey
		float hem = uP.x;
		float eh = length(vec2((ax - uP.y) / uP.w, (p.y - uP.z) / uQ.x)) - 1.;
		float en = length(vec2(p.x / uQ.y, (p.y - (neckY + 0.02)) / (uQ.z + uQ.w * smoothstep(-0.03, 0.06, p.z)))) - 1.;
		float bw = k > 6.5 ? 0.16 : 0.1;
		float band = max(step(eh, bw), step(en, bw));
		c = mix(c, uB, band);
		c = mix(c, dk, lnw(eh - bw, 0.003) + lnw(en - bw, 0.003));
		c = mix(c, uA * 0.62, lnw(p.y - (hem + 0.018), 0.0012) * dsh(p.x * 0.8 + p.z * 0.6, 55.));
		if (k > 6.5) { c = mix(c, uB, step(abs(p.z + 0.01), 0.012) * step(0.1, ax) * step(p.y, armY - 0.17)); }
		else {
			// sewn-on patch, lower left front
			float pt = box(vec2(p.x, p.y), vec2(-0.105, hipY + 0.025), vec2(-0.035, hipY + 0.1)) * front;
			c = mix(c, uC, pt);
			float pe = max(max(lnw(p.x + 0.105, 0.0012), lnw(p.x + 0.035, 0.0012)) * step(hipY + 0.025, p.y) * step(p.y, hipY + 0.1), max(lnw(p.y - hipY - 0.025, 0.0012), lnw(p.y - hipY - 0.1, 0.0012)) * step(-0.105, p.x) * step(p.x, -0.035));
			c = mix(c, dk, pe * front * dsh(p.x + p.y, 90.));
			// fold lines from the armpit and at the waist
			for (int i = 0; i < 2; i++) { float o = float(i) * 0.035; float d = p.y - (armY - 0.19 - o) + (ax - 0.12) * 1.4; c = mix(c, uA * 0.7, lnw(d, 0.0016) * step(0.085, ax) * step(ax, 0.15) * front); }
			float wf = p.y - (hipY + 0.06) - 0.25 * (ax - 0.05); c = mix(c, dk, lnw(wf, 0.0016) * step(0.04, ax) * step(ax, 0.12));
			c = mix(c, dk, bunch(p, hem + 0.05, 2., 0.03, 0.0016) * step(ax, 0.16));
			// drag folds from the strap under the chest, side seam
			for (int i = 0; i < 2; i++) { float d = ax - (0.06 + float(i) * 0.03) - 0.35 * (chestY + 0.06 - p.y); c = mix(c, dk, lnw(d, 0.0015) * step(chestY - 0.08, p.y) * step(p.y, chestY + 0.04) * front * step(0.5, hsh(float(i) + 2.))); }
			c = mix(c, dk, lnw(ax - 0.135 - 0.2 * (p.y - hipY), 0.0015) * step(hipY + 0.03, p.y) * step(p.y, chestY - 0.06) * step(0.4, hsh(floor(p.y * 12.) + 5.)));
		}
	} else if (abs(k - 2.) < .5) {                              // tee
		float hem = uP.x, slv = uP.y;
		float en = length(vec2(p.x / uP.z, (p.y - (neckY + 0.035)) / (uP.w + uQ.x * smoothstep(-0.03, 0.06, p.z)))) - 1.;
		if (uQ.y > 0.5) c = mix(c, uB, step(0.5, fract(p.y * uQ.y)));
		if (uQ.z > 0.5) { float r = length(vec2(p.x, p.y - (chestY + 0.03))); c = mix(c, uC, step(r, 0.05) * front); c = mix(c, uA, step(r, 0.032) * front); c = mix(c, uC, step(r, 0.018) * front); }
		if (uQ.w > 0.5) { c = mix(c, uB, step(abs(p.y - (chestY + 0.02)), 0.018)); }
		c = mix(c, uB, step(en, 0.18)); c = mix(c, dk, lnw(en - 0.18, 0.004));
		// round 6: details that read at medium distance: ribbed collar edge, contrast sleeve cuffs, a turned hem band
		c = mix(c, dk, lnw(en - 0.07, 0.0025) * 0.6);
		float arm = step(armY - 0.25, p.y) * step(shX - 0.02, ax);
		c = mix(c, uB, step(slv - 0.03, ax) * arm); c = mix(c, dk, lnw(ax - (slv - 0.03), 0.0018) * arm);
		c = mix(c, uA * 0.8, step(p.y, hem + 0.03) * (1. - arm)); c = mix(c, dk, lnw(p.y - (hem + 0.03), 0.0016) * (1. - arm));
		c = mix(c, dk, lnw(p.y - (hem + 0.018), 0.0012) * dsh(p.x * 0.8 + p.z * 0.6, 55.));
		for (int i = 0; i < 2; i++) { float o = float(i) * 0.03; float d = p.y - (armY - 0.17 - o) + (ax - 0.12) * 1.3; c = mix(c, dk, lnw(d, 0.0017) * step(0.09, ax) * step(ax, 0.15) * front); }
		c = mix(c, dk, bunch(p, hem + 0.045, 2., 0.028, 0.0016) * step(ax, 0.17));
		// sleeve: two folds from the armpit across the sleeve, side seam drag lines
		for (int i = 0; i < 2; i++) { float d = ax - (shX + 0.03 + float(i) * 0.035) - 0.5 * (armY - 0.04 - p.y); c = mix(c, dk, lnw(d, 0.0016) * step(p.y, armY) * step(armY - 0.06, p.y) * step(ax, slv - 0.02)); }
		c = mix(c, dk, lnw(ax - 0.14 - 0.25 * (p.y - hipY), 0.0015) * step(hipY, p.y) * step(p.y, armY - 0.12) * step(0.5, hsh(floor(p.y * 14.))) );
	} else if (abs(k - 3.) < .5 || abs(k - 4.) < .5) {          // hoodie / cardigan
		if (k < 3.5 && uP.w > 1.5) {
			float x = p.x / uP.x;
			float rear = 1. - smoothstep(-0.09, 0.025, p.z);
			float edge = neckY - 0.06 - rear * (0.14 - 0.08 * x * x);
			float fold = p.y - (neckY - 0.072 + 0.05 * x * x);
			c = mix(c, uA * 0.52, (1. - smoothstep(0., 0.009, fold)) * smoothstep(-0.042, -0.014, fold) * rear);
			return mix(c, dk, 0.8 * lnw(p.y - edge - 0.009, 0.002));
		}
		float hem = uP.x, slv = uP.y;
		float rib = step(slv - 0.06, ax) * step(armY - 0.25, p.y) + step(p.y, hem + 0.05) * step(ax, 0.3);
		if (uQ.x > 0.5) { float sy = p.y - (chestY - 0.06); float band = step(abs(sy), 0.055) * step(abs(fract(sy * 36.) - 0.5), 0.25); c = mix(c, uC, band * step(ax, 0.6)); }
		c = mix(c, uA * 0.82, clamp(rib, 0., 1.));
		// elbow folds (short crossing strokes), shoulder drag, waist bunching above the rib
		for (int i = 0; i < 3; i++) { float fi = float(i); float d = ax - (uL2.x + (wrX - uL2.x) * 0.45 + fi * 0.028) - 0.35 * abs(p.y - armY + 0.01) * (fi - 1.); c = mix(c, dk, lnw(d, 0.0017) * step(abs(p.y - armY + 0.005), 0.032 - fi * 0.006)); }
		for (int i = 0; i < 2; i++) { float d = ax - (shX + 0.05 + float(i) * 0.05) + 0.6 * (p.y - armY); c = mix(c, dk, lnw(d, 0.0016) * step(abs(p.y - armY), 0.04) * step(p.z, 0.0)); }
		c = mix(c, dk, bunch(p, hem + 0.07, 2., 0.03, 0.0017) * step(ax, 0.2));
		for (int i = 0; i < 2; i++) { float d = p.y - (armY - 0.13 - float(i) * 0.05) + (ax - 0.11) * 1.1; c = mix(c, dk, lnw(d, 0.0017) * step(0.08, ax) * step(ax, 0.16) * front); }
		c = mix(c, dk, lnw(ax - (slv - 0.06), 0.002) * step(armY - 0.25, p.y) + lnw(p.y - (hem + 0.05), 0.002) * step(ax, 0.3));
		if (k < 3.5) {
			if (uP.w < 0.5) {
				// kangaroo pocket + drawstrings
				float py = p.y - hem - 0.05; float hw = 0.11 - py * 0.35;
				float pk = step(0., py) * step(py, 0.13) * step(ax, hw) * front;
				c = mix(c, uA * 0.9, pk);
				c = mix(c, dk, (lnw(py - 0.13, 0.0018) * step(ax, hw) + lnw(ax - hw, 0.0018) * step(0., py) * step(py, 0.13)) * front);
				float ds = lnw(ax - 0.035 - (neckY - p.y) * 0.05, 0.0035) * step(neckY - 0.19, p.y) * step(p.y, neckY + 0.0) * front;
				c = mix(c, uB, ds);
			}
			c = mix(c, dk, lnw(length(vec2(p.x / 0.07, (p.y - neckY - 0.035) / 0.065)) - 1., 0.03) * 0.8);
		} else {
			float op = 0.016 + 0.07 * smoothstep(chestY - 0.08, neckY + 0.02, p.y);
			float pl = step(ax - op, 0.02) * front;
			c = mix(c, uB, pl); c = mix(c, dk, lnw(ax - op - 0.02, 0.0016) * front);
			for (int i = 0; i < 4; i++) { float by = chestY - 0.02 - float(i) * 0.075; float r = length(vec2(p.x - (op + 0.01), p.y - by)); c = mix(c, uC, step(r, 0.009) * step(0., p.x) * front); c = mix(c, dk, lnw(r - 0.009, 0.0015) * step(0., p.x) * front); }
			float pk = box(vec2(ax, p.y), vec2(0.06, hem + 0.07), vec2(0.15, hem + 0.16)) * front; c = mix(c, uA * 0.88, pk);
			c *= 0.94 + 0.06 * step(0.5, fract(p.x * 140.));
		}
	} else if (abs(k - 5.) < .5 || abs(k - 12.) < .5) {        // jeans / pants
		float top = uP.x, cuff = uP.y;
		float zc = -0.025;
		float outer = step(legX * 0.95, ax), lower = step(p.y, hipY - 0.1);
		c = mix(c, dk, lnw(p.z - zc, 0.0015) * clamp(outer + lower, 0., 1.));
		if (k < 5.5) {
			c = mix(c, uB, lnw(p.z - zc - 0.007, 0.001) * dsh(p.y, 70.) * outer);
			float wb = top - 0.035;
			c = mix(c, dk, lnw(p.y - wb, 0.0016));
			c = mix(c, uB, lnw(p.y - wb - 0.012, 0.0009) * dsh(p.x + p.z, 80.) + lnw(p.y - wb + 0.008, 0.0009) * dsh(p.x + p.z, 80.));
			// belt loops
			for (int i = 0; i < 3; i++) { float lx = 0.05 + float(i) * 0.06; c = mix(c, uA * 0.75, step(abs(ax - lx), 0.006) * step(wb, p.y)); }
			float t = clamp((wb - p.y) / 0.09, 0., 1.);
			float pk = ax - (0.06 + 0.075 * sqrt(t));
			c = mix(c, dk, lnw(pk, 0.0016) * step(wb - 0.1, p.y) * step(p.y, wb) * front);
			c = mix(c, uB, lnw(pk + 0.008, 0.0009) * dsh(p.y, 70.) * step(wb - 0.1, p.y) * step(p.y, wb) * front);
			float fx = p.x - 0.03 * smoothstep(hipY - 0.12, hipY - 0.07, p.y);
			c = mix(c, uB, lnw(fx, 0.0009) * dsh(p.y, 70.) * step(hipY - 0.13, p.y) * step(p.y, wb) * front);
			c = mix(c, dk, lnw(p.x, 0.0013) * step(hipY - 0.13, p.y) * step(p.y, wb) * front);
			float yk = p.y - (wb - 0.05 - 0.22 * (0.14 - ax));
			c = mix(c, dk, lnw(yk, 0.0015) * back * step(ax, 0.16));
			float pb = max(lnw(ax - 0.035, 0.0015) * step(hipY - 0.14, p.y) * step(p.y, wb - 0.07), max(lnw(ax - 0.125, 0.0015) * step(hipY - 0.14, p.y) * step(p.y, wb - 0.07), lnw(p.y - (hipY - 0.14), 0.0015) * step(0.035, ax) * step(ax, 0.125)));
			c = mix(c, dk, pb * back);
			c = mix(c, uA * 1.3 + 0.05, step(p.y, cuff + 0.035)); c = mix(c, dk, lnw(p.y - cuff - 0.035, 0.0018));
			// knee fold lines
			for (int i = 0; i < 2; i++) { float d = p.y - (kneeY + 0.03 - float(i) * 0.03) - 0.4 * (ax - legX); c = mix(c, dk, lnw(d, 0.0017) * step(abs(ax - legX), 0.04) * front); }
			for (int i = 0; i < 2; i++) { float d = p.y - (kneeY - 0.01 - float(i) * 0.025) + 0.5 * (ax - legX); c = mix(c, dk, lnw(d, 0.0017) * step(abs(ax - legX), 0.035) * back); }
		}
		// crotch whiskers + ankle stacking (both jeans and trousers)
		for (int i = 0; i < 3; i++) { float fi = float(i); float d = p.y - (hipY - 0.11 - fi * 0.028) + (ax - 0.03) * (0.55 - fi * 0.08); c = mix(c, dk, lnw(d, 0.0016) * step(0.025, ax) * step(ax, 0.085 + fi * 0.01) * front); }
		{ float th = atan(p.z + 0.02, ax - legX); for (int i = 0; i < 3; i++) { float fi = float(i); float d = p.y - (cuff + 0.07 + fi * 0.035) - 0.012 * sin(th * 3. + fi * 1.7); c = mix(c, dk, lnw(d, 0.0016) * step(0.35, fract(th * 0.6 + fi * 0.31)) * step(p.y, kneeY - 0.1)); } }
	} else if (abs(k - 6.) < .5) {                              // shorts
		float top = uP.x, hem = uP.y;
		c = mix(c, uB, step(abs(p.z + 0.02), 0.014) * step(legX * 0.8, ax));
		c = mix(c, uB, step(p.y, hem + 0.025));
		c = mix(c, uA * 0.75, step(top - 0.04, p.y)); c = mix(c, dk, lnw(p.y - top + 0.04, 0.0018));
		c = mix(c, vec3(0.95), lnw(p.x, 0.003) * step(top - 0.1, p.y) * step(p.y, top - 0.04) * front);
	} else if (abs(k - 8.) < .5 || abs(k - 13.) < .5) {        // shoes
		float top = uP.x, tz = uP.y;
		if (k > 12.5) { c = mix(c, dk, lnw(p.y - top + 0.006, 0.002)); return c; }
		float sole = step(p.y, 0.03);
		c = mix(c, uC, sole);
		c = mix(c, dk * 0.7, lnw(p.y - 0.03, 0.0018));
		c = mix(c, uC * 0.75, lnw(p.y - 0.012, 0.0012) * 0.7);
		float cap = step(tz, p.z) * (1. - sole);
		c = mix(c, uC, cap); c = mix(c, dk, lnw(p.z - tz, 0.0016) * (1. - sole));
		float lx = ax - legX, lz = p.z;
		float tongue = step(abs(lx), 0.026) * step(-0.045, lz) * step(lz, tz - 0.005) * step(0.05, p.y);
		c = mix(c, uA * 0.75, tongue);
		float x1 = fract((lz + lx * 0.9) / 0.019), x2 = fract((lz - lx * 0.9) / 0.019);
		float lace = (step(abs(x1 - 0.5), 0.12) + step(abs(x2 - 0.5), 0.12)) * step(abs(lx), 0.02) * step(-0.035, lz) * step(lz, tz - 0.012) * step(0.05, p.y);
		c = mix(c, uB, clamp(lace, 0., 1.));
		c = mix(c, uB, step(p.z, heelZ + 0.03) * step(0.05, p.y));
		c = mix(c, uC, lnw(p.y - 0.045 - 0.25 * (p.z - heelZ) * (p.z - tz) , 0.003) * step(legX + 0.02, ax) * step(heelZ + 0.03, p.z) * step(p.z, tz));
		c = mix(c, dk, lnw(p.y - top + 0.004, 0.002));
	} else if (abs(k - 9.) < .5) {                              // sock
		float top = uP.x; c = mix(c, uB, step(abs(p.y - top + 0.025), 0.006) + step(abs(p.y - top + 0.045), 0.006));
	} else if (abs(k - 10.) < .5) {                             // wristband
		float m = (uP.x + uP.y) * 0.5; c = mix(c, uB, step(abs(ax - m), 0.008));
	} else if (abs(k - 11.) < .5) {                             // skirt (uP.y > 0.5: school plaid)
		float a = atan(p.z, p.x); float pl = abs(fract(a * 14. / 6.2831853) - 0.5);
		if (uP.y > 0.5) {
			float u = a * 0.11 / 1.0, v = p.y;
			float gx = step(abs(fract(u * 30.) - 0.5), 0.09), gy = step(abs(fract(v * 26.) - 0.5), 0.09);
			c = mix(c, uB, max(gx, gy) * 0.55); c = mix(c, uC, gx * gy * 0.8);
			c = mix(c, uC * 0.9, lnw(fract(u * 30. + 0.25) - 0.5, 0.012) * 0.5 + lnw(fract(v * 26. + 0.25) - 0.5, 0.012) * 0.5);
		}
		c *= 0.86 + 0.14 * smoothstep(0.0, 0.4, pl);
		c = mix(c, dk, lnw(pl - 0.5, 0.05) * step(p.y, uP.x - 0.04));
		c = mix(c, uA * 0.8, step(uP.x - 0.04, p.y)); c = mix(c, dk, lnw(p.y - uP.x + 0.04, 0.002));
	} else if (k > 13.5 && k < 16.5) {                          // 14 beard, 15 hair shell, 16 pack hair: designed hair (solid mass, highlight band, a few ink strands)
		vec3 d = p - uP.xyz; float r = length(d); vec3 n = d / max(r, 1e-4);
		float e = n.y, a = atan(n.x, n.z);
		if (k < 14.5) {
			// beard: darker under the jaw, a lighter bulge band on the chin / cheeks, short downward ink strands, an inked moustache split
			// uP.w > .5 (round 6): designed beard = one mass, a darker underside, one clean highlight sweep over the cheeks / chin, a few
			// long confident strand strokes (no scatter)
			float cl = step(0.5, uP.w);
			c = mix(c, uA * 0.88, smoothstep(-0.3, -0.7, e) * (1. - cl * 0.4));
			float hb = mix(step(abs(e + 0.32 + 0.05 * sin(a * 9.)), 0.05) * step(abs(a), 1.25) * step(0.5, fract(a * 4.3 + 0.2)),
				step(abs(e + 0.3 + 0.04 * sin(a * 2.)), 0.045 * smoothstep(1.35, 0.7, abs(a))), cl);
			c = mix(c, uB, hb * 0.75 * max(step(uQ.w, 0.5), cl));
			float s = a * mix(26., 9., cl); float id = floor(s); float f = fract(s) - 0.5; float h = fract(sin(id * 12.9898) * 43758.5453);
			float y0 = -0.18 - 0.38 * h;
			float st = lnw(f + (e - y0) * 2.2 * (h - 0.5), mix(0.07, 0.035, cl)) * step(y0 - mix(0.16, 0.3, cl), e) * step(e, y0 + 0.02) * step(mix(0.35, 0.55, cl), h);
			c = mix(c, uC, st * 0.9);
			float s2 = a * 13. + 0.5; float id2 = floor(s2); float h2 = fract(sin(id2 * 78.233) * 43758.5453);
			c = mix(c, uC, lnw(fract(s2) - 0.5 + (e + 0.62) * 1.5, 0.06) * step(e, -0.5) * step(-0.8, e) * step(0.45, h2) * 0.8 * (1. - cl));
		} else {
			// underside / nape a step darker, the highlight ring broken into wedges on the upper front, sparse strands from the hairline up
			c = mix(c, uA * 0.8, smoothstep(0.15, -0.15, e) * smoothstep(0.2, -0.5, n.z));
			// uP.w > .5 (round 6 designed heads): one clean highlight band (gentle sweep, long tapered ends) + very few strands
			float cl = step(0.5, uP.w);
			float wob = mix(0.035 * sin(a * 7.) + 0.02 * sin(a * 17. + 1.), 0.03 * sin(a * 2.3 + 0.6), cl);
			float bw = mix(0.55 + 0.45 * cos(a * 11.), (0.75 + 0.25 * cos(a * 3.)) * smoothstep(2.3, 1.2, abs(a)) * smoothstep(0.02, 0.3, abs(fract(a * 0.62 + 0.31) - 0.5) * 2.), cl);
			float band = step(abs(e - uQ.x - wob), uQ.y * bw) * smoothstep(-0.7, 0.2, n.z + n.x * 0.3);
			c = mix(c, uB, band);
			float s = a * uQ.z; float id = floor(s); float f = fract(s) - 0.5; float h = fract(sin(id * 12.9898) * 43758.5453);
			float top = uQ.w + 0.25 * h;
			float st = lnw(f + (e - 0.2) * 1.4 * (h - 0.5), 0.045) * step(e, top) * step(mix(0.55, 0.86, cl), h);
			c = mix(c, uC, st);
			// a couple of strands cut through the highlight (ref hair)
			c = mix(c, uC, lnw(f, 0.035) * band * step(0.82, h) * (1. - cl));
		}
	} else if (abs(k - 17.) < .5) {                             // cap / beanie crown: panel seams from the apex (uP.w > .5 beanie: rib knit)
		vec3 d = p - uP.xyz; vec3 n = normalize(d); float a = atan(n.x, n.z);
		if (uP.w > 0.5) { c *= 0.9 + 0.1 * step(0.5, fract(a * 18. / 3.14159)); c = mix(c, dk, lnw(fract(a * 6. / 3.14159) - 0.5, 0.04) * 0.6); }
		else {
			c = mix(c, dk, lnw(fract(a * 3. / 3.14159 + 0.5) - 0.5, 0.025) * step(0.25, n.y));
			c = mix(c, uB, step(length(vec2(a * 0.5, n.y - 0.3)), 0.06) * step(0.1, n.z));
			c = mix(c, dk, step(0.985, n.y));
		}
	} else if (abs(k - 18.) < .5) {                             // knit (scarf / shawl): rib stripes + diamonds, fringe edge (uQ.x = stripes)
		float u = p.x, v = p.y;
		if (uQ.x > 0.5) c = mix(c, uB, step(0.5, fract(u * uQ.x)));
		float dm = abs(fract(u * 18. + v * 18.) - 0.5) + abs(fract(u * 18. - v * 18.) - 0.5);
		c = mix(c, uA * 0.8, lnw(dm - 0.5, 0.05) * 0.5);
		c = mix(c, dk, lnw(fract(v * 9.) - 0.5, 0.04) * 0.35);
	} else if (abs(k - 19.) < .5) {                             // apron: waistband, pocket, hem, a fold or two
		float y = p.y, ag = atan(p.z, p.x) - 1.5708;
		c = mix(c, uB, step(uP.x - 0.035, y)); c = mix(c, dk, lnw(y - uP.x + 0.035, 0.0018));
		float pk = step(abs(ag), 0.28) * step(abs(y - (uP.x - 0.2)), 0.07); c = mix(c, uC, pk);
		c = mix(c, dk, (lnw(abs(ag) - 0.28, 0.008) * step(abs(y - (uP.x - 0.2)), 0.07) + lnw(abs(y - (uP.x - 0.2)) - 0.07, 0.0016) * step(abs(ag), 0.28)));
		c = mix(c, dk, lnw(y - uP.y - 0.03, 0.0016) * dsh(ag, 30.));
		c = mix(c, uA * 0.72, lnw(fract(ag * 2.2) - 0.5, 0.012) * step(y, uP.x - 0.3));
	} else if (abs(k - 20.) < .5) {                             // skin with drawn ear (head-local via uHI): rim C, inner fold, shaded bowl
		vec3 q = (uHI * vec4(p, 1.)).xyz; float ex = abs(q.x);
		vec2 e2 = vec2((q.z - uE.z) / 0.016, (q.y - uE.y) / 0.026);
		float el = length(e2);
		float ear = step(uE.x - 0.016, ex);
		c = mix(c, uA * 0.82, step(el, 0.62) * ear * step(-0.3, e2.x));
		c = mix(c, uC, lnw(el - 0.7, 0.05) * ear * step(-0.15, e2.x) * step(e2.y, 0.7));
		c = mix(c, uC, lnw(length(e2 - vec2(0.15, -0.15)) - 0.32, 0.05) * ear * step(0., e2.x) * 0.8);
		if (uHand > 0.5) {
			// drawn hands (rest-pose finger joints): knuckle creases across each finger on the back, knuckle arcs over the
			// metacarpal heads, nails with a lighter plate on the last segment
			vec3 q2 = vec3(abs(p.x), p.y, p.z);
			float hpx = length(fwidth(p)) * 0.7 + 1e-6;   // derivatives outside the loop (no gradients in divergent flow)
			for (int i = 0; i < 15; i++) {
				int f = i / 3; int s = i - f * 3;
				vec3 jp = uKn[i].xyz; float r = uKn[i].w; vec3 dir = uKd[f];
				vec3 d = q2 - jp; float al = dot(d, dir); vec3 pp = d - al * dir; float rr = length(pp);
				float on = step(rr, r * 1.7);
				float dors = smoothstep(0.1, 0.5, pp.y / max(rr, 1e-5)) * on;
				float mid = 1. - smoothstep(0.45, 0.8, abs(pp.z) / max(rr, 1e-5));
				if (s == 0) c = mix(c, uC, lnp(length(d) - r * 1.05, r * 0.09, hpx) * dors * step(-0.1 * r, -al) * 0.75);
				else c = mix(c, uC, lnp(al, r * 0.1, hpx) * dors * mid * 0.85 + lnp(al - r * 0.3, r * 0.07, hpx) * dors * mid * 0.45 * float(s == 1));
				if (s == 2) {
					float L = r * 2.3; float u = al / L; float v = pp.z / max(r, 1e-5);
					float e = length(vec2((u - 0.62) / 0.3, v / 0.62)) - 1.;
					float nail = step(e, 0.) * dors * step(0., u);
					c = mix(c, mix(uA, vec3(1.), 0.28), nail * 0.8);
					c = mix(c, uC, lnp(e, 0.07, hpx / (0.3 * L)) * dors * step(0.3, u) * 0.85);
				}
			}
		}
	} else if (abs(k - 21.) < .5) {                             // sculpted hair clump: root shade, broken highlight band on top, strand lines
		float an = p.x * 6.2831853; float t = p.y; float hh = fract(sin(floor(p.z) * 12.9898) * 43758.5453);
		float sy = sin(an), cx = cos(an);
		c = mix(c, uA * 0.8, clamp(smoothstep(0.16, 0.0, t) + smoothstep(0.1, -0.6, sy) * 0.6, 0., 1.));
		float band = step(abs(t - (0.28 + 0.2 * hh)), 0.06 + 0.05 * (1. - abs(cx))) * step(0.15, sy);
		c = mix(c, uB, band * 0.9);
		float sl = lnw(cx - (0.3 - 0.25 * hh), 0.05) + lnw(cx + 0.4 + 0.1 * hh, 0.05) * step(0.4, hh);
		c = mix(c, uC, clamp(sl, 0., 1.) * step(0.06, t) * step(t, 0.88 - 0.25 * hh) * step(-0.2, sy));
	}
	return c;
}
`;
const RIM = /* glsl */ `
#if NUM_DIR_LIGHTS > 0
{
	vec3 vd = normalize(vViewPosition);
	float fr = 1.0 - clamp(dot(normal, vd), 0.0, 1.0);
	float nl = dot(normal, directionalLights[0].direction);
	float rim = smoothstep(uRimW, uRimW + 0.035, fr) * smoothstep(-0.1, 0.2, nl);
	outgoingLight += uRimC * directionalLights[0].color * rim * uRim * 0.35;
}
#endif
`;
export type HandMarks = {kn: THREE.Vector4[]; kd: THREE.Vector3[]};
export type MatOpts = {hands?: HandMarks; shK?: {value: number}; floor?: number; ear?: number[]; headInv?: THREE.Matrix4; edgeInk?: number; edgeD?: number; color: THREE.ColorRepresentation; kind?: number; A?: THREE.ColorRepresentation; B?: THREE.ColorRepresentation; C?: THREE.ColorRepresentation; lm?: LM; params?: number[]; map?: THREE.Texture | null; transparent?: boolean; rim?: number; rimW?: number; side?: THREE.Side};
export function charMat(o: MatOpts): THREE.MeshToonMaterial {
	const m = new THREE.MeshToonMaterial({color: o.color, gradientMap: toon2(), map: o.map ?? null, transparent: !!o.transparent, side: o.side ?? THREE.FrontSide});
	if (o.transparent) { m.depthWrite = false; m.polygonOffset = true; m.polygonOffsetFactor = -2; m.polygonOffsetUnits = -2; }
	const L = o.lm; const P = o.params ?? [];
	const u = {
		uA: {value: new THREE.Color(o.A ?? o.color)}, uB: {value: new THREE.Color(o.B ?? '#ffffff')}, uC: {value: new THREE.Color(o.C ?? '#ffffff')},
		uKind: {value: o.kind ?? 0}, uRim: {value: o.rim ?? 1}, uRimW: {value: o.rimW ?? 0.6}, uRimC: {value: new THREE.Color('#ffd7a0')},
		uL1: {value: new THREE.Vector4(L?.hipY ?? 0, L?.chestY ?? 0, L?.neckY ?? 0, L?.armY ?? 0)},
		uL2: {value: new THREE.Vector4(L?.shX ?? 0, L?.wrX ?? 0, L?.legX ?? 0, L?.kneeY ?? 0)},
		uL3: {value: new THREE.Vector4(L?.ankleY ?? 0, L?.toeZ ?? 0, L?.heelZ ?? 0, 0)},
		uP: {value: new THREE.Vector4(P[0] ?? 0, P[1] ?? 0, P[2] ?? 0, P[3] ?? 0)},
		uQ: {value: new THREE.Vector4(P[4] ?? 0, P[5] ?? 0, P[6] ?? 0, P[7] ?? 0)},
	};
	if (o.kind === 8 && L) u.uL3.value.y = P[1] ?? L.toeZ - 0.065;
	(u as any).uKn = {value: o.hands?.kn ?? Array.from({length: 15}, () => new THREE.Vector4(9, 9, 9, 0.001))};
	(u as any).uKd = {value: o.hands?.kd ?? Array.from({length: 5}, () => new THREE.Vector3(1, 0, 0))};
	(u as any).uHand = {value: o.hands ? 1 : 0};
	(u as any).uShK = o.shK ?? {value: 1};
	// round 5: heads (skin, face sheet, hair, beard) never sink into brown/black shade: shaded luminance floored at uFloor x the lit value (hue kept)
	(u as any).uFloor = {value: o.floor ?? ([14, 15, 20, 21].includes(o.kind ?? 0) || o.map ? 0.5 : 0)};
	(u as any).uEdgeW = {value: o.edgeInk ?? 0}; (u as any).uEdgeD = {value: o.edgeD ?? 0}; (u as any).uEdgeC = {value: new THREE.Color('#17132a')};
	m.userData.u = u;
	const mine = (sh: any, rim: boolean) => {
		Object.assign(sh.uniforms, u);
		sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nattribute vec3 aRest;\nvarying vec3 vRest;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvRest = aRest;');
		sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\n' + PATTERN)
			.replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.rgb = garment(diffuseColor.rgb);');
		if (rim) sh.fragmentShader = sh.fragmentShader.replace('#include <opaque_fragment>', RIM + '\n#include <opaque_fragment>');
		if ((u as any).uFloor.value > 0) sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nuniform float uFloor;').replace(/#include <opaque_fragment>(?![\s\S]*#include <opaque_fragment>)/, `
#if NUM_DIR_LIGHTS > 0
{
	vec3 amb0 = ambientLightColor;
	#if NUM_HEMI_LIGHTS > 0
	amb0 += (hemisphereLights[0].skyColor + hemisphereLights[0].groundColor) * 0.5;
	#endif
	vec3 litRef = diffuseColor.rgb * RECIPROCAL_PI * (amb0 + directionalLights[0].color);
	float ll = dot(litRef, vec3(.3, .59, .11)), lo = dot(outgoingLight, vec3(.3, .59, .11));
	float fl = uFloor * ll;
	if (lo < fl) outgoingLight *= fl / max(lo, 1e-4);
}
#endif
#include <opaque_fragment>`);
		if (o.edgeInk) {
			// ink line along the open border of the mesh (hairline, beard edge), constant width in screen px
			sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nattribute float aEdge;\nvarying float vEdge;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvEdge = aEdge;');
			sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vEdge;\nuniform float uEdgeW, uEdgeD; uniform vec3 uEdgeC;')
				.replace(/#include <opaque_fragment>(?![\s\S]*#include <opaque_fragment>)/, '{ float mpp = length(fwidth(vViewPosition)) * 0.7 + 1e-6; float pxd = (vEdge - uEdgeD) / mpp; float ln = smoothstep(-1.2, 0., pxd) * (1. - smoothstep(uEdgeW - 0.7, uEdgeW + 0.7, pxd)); outgoingLight = mix(outgoingLight, uEdgeC, ln); }\n#include <opaque_fragment>');
		}
		// the sun's shadow map is low-res for close shots: where one shadow texel covers more than ~3-6 screen px, characters ignore it
		// (form shading stays: the crisp analytic N.L terminator) — no blocky shadow-map edges on skin and clothes in close-ups
		// round 5: cast shadows on characters are CRISP cel shapes (the filtered shadow value is re-thresholded: PCF contours give
		// smooth shape edges instead of texel stairs), faded out only where a texel would be huge on screen (> ~14 px), and switchable
		// per character per frame (uShK = Char.shadowK; also gates the window gobo)
		if (sh.fragmentShader.includes('vDirectionalShadowCoord[ i ] ) : 1.0;') && sh.fragmentShader.includes('celShTexel')) {
			sh.fragmentShader = sh.fragmentShader
				.replace('#include <common>', '#include <common>\nuniform float uShK;\nfloat celCrisp(float v){ float a = fwidth(v) * 0.6 + 0.03; return smoothstep(0.5 - a, 0.5 + a, v); }')
				.replace(/void main\(\)\s*\{/, 'float celShWv;\nvoid main() {\n\tcelShWv = (1. - smoothstep(9.0, 14.0, celShTexel * 1.4 / max(length(fwidth(vViewPosition)), 1e-6))) * uShK;')
				.replace('? getShadow( directionalShadowMap', '? mix(1.0, celCrisp(getShadow( directionalShadowMap')
				.replace('vDirectionalShadowCoord[ i ] ) : 1.0;', 'vDirectionalShadowCoord[ i ] )), celShWv) : 1.0;')
				.replace('directLight.color *= celGoboF(geometryPosition);', 'directLight.color *= mix(1., celGoboF(geometryPosition), uShK);');
		}
	};
	const flags = (o.map ? 'm' : '') + (o.transparent ? 't' : '') + (o.edgeInk ? 'e' : '');
	// the look pipeline (core.ts) patches every toon material to its cel model; compose with it instead of being overwritten
	const cp = (core as any).celPatch;
	if (typeof cp === 'function') {
		cp(m, o.rim ?? 1, 0);
		const cel = m.onBeforeCompile;
		m.onBeforeCompile = (sh, r) => { cel.call(m, sh, r); mine(sh, false); };
		m.customProgramCacheKey = () => 'cel1-charmat3' + flags;
	} else {
		m.onBeforeCompile = (sh) => mine(sh, true);
		m.customProgramCacheKey = () => 'charmat3' + flags;
	}
	return m;
}

// ---------------- face decal grid for modelled heads (head-bone local space) ----------------
export type Decal = {geo: THREE.BufferGeometry; eyeY: number; eyeX: number; y0: number; L: number};
const DECALS: Record<string, Decal> = {};
export function faceDecal(bd: BodyData, key: string, prim?: Prim, beardLift = 1): Decal {
	if (DECALS[key]) return DECALS[key];
	const hi = bd.idx['Head']; const inv = bd.M0[hi].clone().invert();
	const tris: number[][] = [];
	const addPrim = (pr: Prim, all: boolean) => {
		const V: THREE.Vector3[] = []; const ok: boolean[] = [];
		for (let i = 0; i < pr.n; i++) {
			V.push(new THREE.Vector3(pr.pos[i * 3], pr.pos[i * 3 + 1], pr.pos[i * 3 + 2]).applyMatrix4(inv));
			let best = 0, bw = -1; if (pr.ji && pr.w) for (let k = 0; k < 4; k++) if (pr.w[i * 4 + k] > bw) { bw = pr.w[i * 4 + k]; best = pr.ji[i * 4 + k]; }
			ok.push(all || best === hi);
		}
		for (let i = 0; i < pr.idx.length; i += 3) { const a = pr.idx[i], b = pr.idx[i + 1], c = pr.idx[i + 2]; if (ok[a] && ok[b] && ok[c] && V[a].z + V[b].z + V[c].z > -0.02) tris.push([V[a].x, V[a].y, V[a].z, V[b].x, V[b].y, V[b].z, V[c].x, V[c].y, V[c].z]); }
		return V;
	};
	addPrim(prim ?? bd.body, false);
	let eyeY = 0.1, eyeX = 0.032;
	if (bd.eyes) { const V = addPrim(bd.eyes, true); let sy = 0, mx = 0; for (const v of V) { sy += v.y; mx = Math.max(mx, Math.abs(v.x)); } eyeY = sy / V.length; eyeX = mx * 0.62; }
	const L = 0.2, y0 = eyeY - 0.12, x0 = -L / 2;
	const NX = 44, NY = 44;
	const Z: number[] = new Array((NX + 1) * (NY + 1)).fill(NaN);
	for (let iy = 0; iy <= NY; iy++) for (let ix = 0; ix <= NX; ix++) {
		const x = x0 + (ix / NX) * L, y = y0 + (iy / NY) * L;
		let best = NaN;
		for (const t of tris) {
			// point-in-triangle in xy, then barycentric z
			const d = (t[4] - t[7]) * (t[0] - t[6]) + (t[6] - t[3]) * (t[1] - t[7]); if (Math.abs(d) < 1e-12) continue;
			const a = ((t[4] - t[7]) * (x - t[6]) + (t[6] - t[3]) * (y - t[7])) / d;
			const b = ((t[7] - t[1]) * (x - t[6]) + (t[0] - t[6]) * (y - t[7])) / d;
			const c = 1 - a - b;
			if (a < -1e-4 || b < -1e-4 || c < -1e-4) continue;
			const z = a * t[2] + b * t[5] + c * t[8];
			if (!(z <= best)) best = z;
		}
		Z[iy * (NX + 1) + ix] = best;
	}
	// smooth the sheet over sockets / brow ridges and close small holes: drawn features must not be cut by steep sculpt detail.
	// never below the skin (max with the raw height)
	{
		const id = (x: number, y: number) => y * (NX + 1) + x;
		let Zs = Z.slice();
		for (let it = 0; it < 10; it++) {
			const T = Zs.slice();
			for (let iy = 0; iy <= NY; iy++) for (let ix = 0; ix <= NX; ix++) {
				let a = 0, c = 0;
				for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const x = ix + dx, y = iy + dy; if (x < 0 || y < 0 || x > NX || y > NY) continue; const v = Zs[id(x, y)]; if (!isNaN(v)) { a += v; c++; } }
				const v0 = Zs[id(ix, iy)];
				if (isNaN(v0)) { if (c >= 3 && it < 3) T[id(ix, iy)] = a / c; }
				else if (c) T[id(ix, iy)] = v0 * 0.5 + 0.5 * (a / c);
			}
			Zs = T;
		}
		// smoothed sheet only over the eye band (sockets / brow ridges); the lower face hugs the (already flattened) skin, so in 3/4 the
		// mouth corners no longer float off the cheek past the silhouette
		for (let i = 0; i < Z.length; i++) {
			const yy = y0 + (Math.floor(i / (NX + 1)) / NY) * L; const wE = Math.min(1, Math.max(0, (yy - (eyeY - 0.045)) / 0.02));
			Z[i] = isNaN(Z[i]) ? Zs[i] : isNaN(Zs[i]) ? Z[i] : Z[i] + (Math.max(Z[i], Zs[i]) - Z[i]) * wE;
		}
	}
	const P: number[] = [], UV: number[] = [], I: number[] = [];
	for (let iy = 0; iy <= NY; iy++) for (let ix = 0; ix <= NX; ix++) {
		const z = Z[iy * (NX + 1) + ix];
		// the lower face floats a little more so drawn mouths stay above beards / moustaches
		const yy = y0 + (iy / NY) * L, lift = 0.0014 + 0.0065 * beardLift * Math.min(1, Math.max(0, (eyeY - 0.03 - yy) / 0.03));
		P.push(x0 + (ix / NX) * L, yy, (isNaN(z) ? 0 : z) + lift); UV.push(ix / NX, iy / NY);
	}
	for (let iy = 0; iy < NY; iy++) for (let ix = 0; ix < NX; ix++) {
		const a = iy * (NX + 1) + ix, b = a + 1, c = a + NX + 1, d = c + 1;
		if ([a, b, c, d].some((q) => isNaN(Z[q]))) continue;
		if (Math.max(Z[a], Z[b], Z[c], Z[d]) - Math.min(Z[a], Z[b], Z[c], Z[d]) > 0.05) continue;
		I.push(a, b, d, a, d, c);
	}
	const g = new THREE.BufferGeometry();
	g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3));
	g.setAttribute('uv', new THREE.Float32BufferAttribute(UV, 2));
	g.setIndex(I); g.computeVertexNormals();
	// same flattened normals as the skin underneath (flatFace blends toward the skull ellipsoid), so drawn features share its light
	{
		const E = headEll(bd); const nA = g.getAttribute('normal') as THREE.BufferAttribute; const ne = new THREE.Vector3(), nn = new THREE.Vector3(), pp = new THREE.Vector3(), nf = new THREE.Vector3();
		for (let i = 0; i < nA.count; i++) {
			ne.set((P[i * 3] - E.c.x) / (E.r.x * E.r.x), (P[i * 3 + 1] - E.c.y) / (E.r.y * E.r.y), (P[i * 3 + 2] - E.c.z) / (E.r.z * E.r.z)).normalize();
			nn.set(nA.getX(i), nA.getY(i), nA.getZ(i)).lerp(ne, 0.85).normalize();
			pp.set(P[i * 3], P[i * 3 + 1], P[i * 3 + 2]); const fr = faceZone(E, pp); if (fr > 0) nn.lerp(faceNormal(E, pp, nf), fr * 0.92).normalize();
			nA.setXYZ(i, nn.x, nn.y, nn.z);
		}
	}
	return (DECALS[key] = {geo: g, eyeY, eyeX, y0, L});
}

/** a pack hairstyle as a rigid mesh in head-bone local space of body `bd` */
export function hairGeo(h: Prim, data: Data): THREE.BufferGeometry {
	const src = data[h.body ?? 'male'];
	const hi = src.idx['Head'];
	const inv = src.M0[hi].clone().invert(); const rot = new THREE.Matrix3().setFromMatrix4(inv);
	const P = new Float32Array(h.n * 3), Nn = new Float32Array(h.n * 3); const v = new THREE.Vector3();
	for (let i = 0; i < h.n; i++) {
		v.set(h.pos[i * 3], h.pos[i * 3 + 1], h.pos[i * 3 + 2]).applyMatrix4(inv); P.set([v.x, v.y, v.z], i * 3);
		v.set(h.nrm[i * 3], h.nrm[i * 3 + 1], h.nrm[i * 3 + 2]).applyMatrix3(rot).normalize(); Nn.set([v.x, v.y, v.z], i * 3);
	}
	// clean cel shapes on hair / beard: normals mostly radial from the skull ellipsoid (kills the faceted, blotchy terminator)
	const E = headEll(src); const ne = new THREE.Vector3();
	for (let i = 0; i < h.n; i++) {
		ne.set((P[i * 3] - E.c.x) / (E.r.x * E.r.x), (P[i * 3 + 1] - E.c.y) / (E.r.y * E.r.y), (P[i * 3 + 2] - E.c.z) / (E.r.z * E.r.z)).normalize();
		v.set(Nn[i * 3], Nn[i * 3 + 1], Nn[i * 3 + 2]).lerp(ne, 0.75).normalize(); Nn.set([v.x, v.y, v.z], i * 3);
	}
	const g = new THREE.BufferGeometry();
	g.setAttribute('position', new THREE.BufferAttribute(P, 3));
	g.setAttribute('normal', new THREE.BufferAttribute(Nn, 3));
	g.setAttribute('aRest', new THREE.BufferAttribute(P.slice(), 3));
	g.setAttribute('aEdge', new THREE.BufferAttribute(edgeDist(P, h.idx, h.n), 1));
	g.setIndex(new THREE.BufferAttribute(h.idx, 1));
	return g;
}
/** add the border-distance attribute (aEdge) to a triangle-soup geometry from geoOf (shell hairline ink) */
export function soupEdge(g: THREE.BufferGeometry) {
	const P = g.getAttribute('aRest').array as Float32Array; const n = P.length / 3;
	const idx = new Uint32Array(n); for (let i = 0; i < n; i++) idx[i] = i;
	g.setAttribute('aEdge', new THREE.BufferAttribute(edgeDist(P, idx, n), 1));
	return g;
}
/** distance (m, along the surface) from every vertex to the open border of the mesh: lets the shader ink the hairline / beard edge */
function edgeDist(P: Float32Array, idx: ArrayLike<number>, n: number): Float32Array {
	const key = (i: number) => `${Math.round(P[i * 3] * 4000)},${Math.round(P[i * 3 + 1] * 4000)},${Math.round(P[i * 3 + 2] * 4000)}`;
	const id = new Map<string, number>(); const of = new Int32Array(n);
	for (let i = 0; i < n; i++) { const k = key(i); let u = id.get(k); if (u === undefined) { u = id.size; id.set(k, u); } of[i] = u; }
	const U = id.size; const pos = new Float32Array(U * 3);
	for (let i = 0; i < n; i++) pos.set([P[i * 3], P[i * 3 + 1], P[i * 3 + 2]], of[i] * 3);
	const edges = new Map<string, number>();
	for (let t = 0; t + 2 < idx.length; t += 3) for (let e = 0; e < 3; e++) { const a = of[idx[t + e]], b = of[idx[t + ((e + 1) % 3)]]; if (a === b) continue; const ek = a < b ? a + '_' + b : b + '_' + a; edges.set(ek, (edges.get(ek) ?? 0) + 1); }
	const d = new Float32Array(U).fill(1e9);
	const E: [number, number, number][] = [];
	for (const [ek, c] of edges) {
		const [a, b] = ek.split('_').map(Number);
		const l = Math.hypot(pos[a * 3] - pos[b * 3], pos[a * 3 + 1] - pos[b * 3 + 1], pos[a * 3 + 2] - pos[b * 3 + 2]);
		E.push([a, b, l]); if (c === 1) { d[a] = 0; d[b] = 0; }
	}
	for (let it = 0; it < 40; it++) { let ch = false; for (const [a, b, l] of E) { if (d[a] + l < d[b]) { d[b] = d[a] + l; ch = true; } if (d[b] + l < d[a]) { d[a] = d[b] + l; ch = true; } } if (!ch) break; }
	const out = new Float32Array(n); for (let i = 0; i < n; i++) out[i] = Math.min(1, d[of[i]]);
	return out;
}

// ================= round 3: purpose-made cast helpers =================
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
/** head-local eye height and ear centre (head-bone space of the rest body) */
const EYEY = new WeakMap<BodyData, number>();
export function eyeYOf(bd: BodyData): number {
	const hit = EYEY.get(bd); if (hit !== undefined) return hit;
	const inv = bd.M0[bd.idx['Head']].clone().invert(); let ey = headEll(bd).c.y + 0.02;
	if (bd.eyes) { let sy = 0; const v = new THREE.Vector3(); for (let i = 0; i < bd.eyes.n; i++) sy += v.set(bd.eyes.pos[i * 3], bd.eyes.pos[i * 3 + 1], bd.eyes.pos[i * 3 + 2]).applyMatrix4(inv).y; ey = sy / bd.eyes.n; }
	EYEY.set(bd, ey); return ey;
}
const EAR = new WeakMap<BodyData, number[]>();
export function earOf(bd: BodyData): number[] {
	const hit = EAR.get(bd); if (hit) return hit;
	const pr = bd.body; const hi = bd.idx['Head']; const inv = bd.M0[hi].clone().invert(); const ey = eyeYOf(bd); const v = new THREE.Vector3();
	let best = [0.07, ey - 0.005, -0.005], bx = 0;
	for (let i = 0; i < pr.n; i++) {
		let hw = 0; if (pr.ji && pr.w) for (let k = 0; k < 4; k++) if (pr.ji[i * 4 + k] === hi) hw += pr.w[i * 4 + k];
		if (hw < 0.9) continue; v.set(pr.pos[i * 3], pr.pos[i * 3 + 1], pr.pos[i * 3 + 2]).applyMatrix4(inv);
		if (v.y < ey - 0.06 || v.y > ey + 0.04 || v.z > 0.04) continue;
		if (Math.abs(v.x) > bx) { bx = Math.abs(v.x); best = [Math.abs(v.x), v.y, v.z]; }
	}
	const o = [best[0], best[1] + 0.004, best[2] + 0.004, ey]; EAR.set(bd, o); return o;
}
/** soft child / plump body: Taubin-smooth the superhero sculpt (muscle bumps) away from head and hands; optional belly push */
const SOFT = new WeakMap<Prim, Map<string, Prim>>();
export function softBody(pr: Prim, bd: BodyData, k: number, belly = 0): Prim {
	let mp = SOFT.get(pr); if (!mp) SOFT.set(pr, (mp = new Map())); const key = k + '|' + belly; const hit = mp.get(key); if (hit) return hit;
	const n = pr.n; const id = new Map<string, number>(); const of = new Int32Array(n);
	for (let i = 0; i < n; i++) { const kk = `${Math.round(pr.pos[i * 3] * 5000)},${Math.round(pr.pos[i * 3 + 1] * 5000)},${Math.round(pr.pos[i * 3 + 2] * 5000)}`; let u = id.get(kk); if (u === undefined) { u = id.size; id.set(kk, u); } of[i] = u; }
	const U = id.size; const P = new Float32Array(U * 3); const wgt = new Float32Array(U);
	const lock = new Set(['Head', 'neck_01', 'hand_l', 'hand_r', 'foot_l', 'foot_r', 'ball_l', 'ball_r'].map((s) => bd.idx[s]));
	for (let i = 0; i < n; i++) { const u = of[i]; P.set([pr.pos[i * 3], pr.pos[i * 3 + 1], pr.pos[i * 3 + 2]], u * 3); let lw = 0; if (pr.ji && pr.w) for (let j = 0; j < 4; j++) { const ji = pr.ji[i * 4 + j]; if (lock.has(ji) || ji >= (bd.idx['index_01_l'] ?? 999) && /index|middle|ring|pinky|thumb/.test(bd.joints[ji]?.name ?? '')) lw += pr.w[i * 4 + j]; } wgt[u] = pr.keep !== undefined && i >= pr.keep ? 0 : Math.max(0, 1 - lw * 1.4); }
	const nb: Set<number>[] = Array.from({length: U}, () => new Set<number>());
	for (let t = 0; t < pr.idx.length; t += 3) for (let e = 0; e < 3; e++) { const a = of[pr.idx[t + e]], b = of[pr.idx[t + ((e + 1) % 3)]]; if (a !== b) { nb[a].add(b); nb[b].add(a); } }
	const T = new Float32Array(U * 3); const it = Math.round(6 + 10 * k);
	for (let s = 0; s < it * 2; s++) {
		const lam = (s % 2 ? -0.53 : 0.5) * k;
		for (let u = 0; u < U; u++) { const m = nb[u].size; if (!m || wgt[u] <= 0) { T[u * 3] = P[u * 3]; T[u * 3 + 1] = P[u * 3 + 1]; T[u * 3 + 2] = P[u * 3 + 2]; continue; } let ax = 0, ay = 0, az = 0; for (const q of nb[u]) { ax += P[q * 3]; ay += P[q * 3 + 1]; az += P[q * 3 + 2]; } const l = lam * wgt[u]; T[u * 3] = P[u * 3] + l * (ax / m - P[u * 3]); T[u * 3 + 1] = P[u * 3 + 1] + l * (ay / m - P[u * 3 + 1]); T[u * 3 + 2] = P[u * 3 + 2] + l * (az / m - P[u * 3 + 2]); }
		P.set(T);
	}
	// belly / soft front (heavy kid): push the lower torso forward and to the sides
	if (belly > 0) {
		const L = bd.lm;
		for (let u = 0; u < U; u++) { const y = P[u * 3 + 1], z = P[u * 3 + 2], x = P[u * 3]; if (Math.abs(x) > 0.2) continue; const t = ss(L.hipY - 0.06, L.hipY + 0.12, y) * ss(L.chestY + 0.02, L.hipY + 0.1, y) * wgt[u]; P[u * 3 + 2] += belly * 0.05 * t * ss(-0.02, 0.08, z); P[u * 3] += belly * 0.02 * t * Math.sign(x) * ss(0.04, 0.12, Math.abs(x)); }
	}
	const N = new Float32Array(U * 3);
	for (let t = 0; t < pr.idx.length; t += 3) { const a = of[pr.idx[t]], b = of[pr.idx[t + 1]], c = of[pr.idx[t + 2]]; const e1 = [P[b * 3] - P[a * 3], P[b * 3 + 1] - P[a * 3 + 1], P[b * 3 + 2] - P[a * 3 + 2]], e2 = [P[c * 3] - P[a * 3], P[c * 3 + 1] - P[a * 3 + 1], P[c * 3 + 2] - P[a * 3 + 2]]; const fn = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]]; for (const q of [a, b, c]) for (let z = 0; z < 3; z++) N[q * 3 + z] += fn[z]; }
	const pos = pr.pos.slice(), nrm = pr.nrm.slice();
	for (let i = 0; i < n; i++) { const u = of[i]; if (wgt[u] <= 0) continue; pos[i * 3] = P[u * 3]; pos[i * 3 + 1] = P[u * 3 + 1]; pos[i * 3 + 2] = P[u * 3 + 2]; const l = Math.hypot(N[u * 3], N[u * 3 + 1], N[u * 3 + 2]) || 1; const w = wgt[u]; for (let a = 0; a < 3; a++) nrm[i * 3 + a] = nrm[i * 3 + a] * (1 - w) + (N[u * 3 + a] / l) * w; const nl = Math.hypot(nrm[i * 3], nrm[i * 3 + 1], nrm[i * 3 + 2]) || 1; for (let a = 0; a < 3; a++) nrm[i * 3 + a] /= nl; }
	const out = {...pr, pos, nrm}; mp.set(key, out); return out;
}
/** designed hair shells clipped from the head surface (head-local fields): 'cap' short crop, 'mop' boy with pointed fringe locks,
 *  'bob' girl's bob (sides + back to the jaw, straight bangs), 'swept' pulled back + side-swept bangs (ponytail / bun base) */
export type HairKind = 'cap' | 'mop' | 'bob' | 'swept';
export function hairShell(kind: HairKind, bd: BodyData): {fields: Field[]; thick: (o: number[], v: Vtx) => number} {
	const inv = bd.M0[bd.idx['Head']].clone().invert(); const t = new THREE.Vector3();
	const hl = (o: number[]) => t.set(o[0], o[1], o[2]).applyMatrix4(inv);
	const ey = eyeYOf(bd);
	const zig = (x: number, per: number) => Math.abs(((x / per) % 1 + 1) % 1 - 0.5) * 2;   // 0..1 triangle wave
	const ear = (p: THREE.Vector3) => ss(0.05, 0.066, Math.abs(p.x)) * (1 - ss(0.018, 0.04, Math.abs(p.z + 0.004)));
	const base = (p: THREE.Vector3, front: number, back: number) => {
		let h = lerp(back, front, ss(-0.075, 0.06, p.z));
		h = lerp(h, Math.max(h, ey + 0.03), ear(p));                           // above the ear
		return h;
	};
	if (kind === 'cap') {
		const line = (p: THREE.Vector3) => base(p, ey + 0.072 - 0.006 * zig(p.x, 0.03), ey - 0.07);
		return {fields: [(o) => { const p = hl(o); return p.y - line(p); }],
			thick: (o) => { const p = hl(o); const f = p.y - line(p); return (0.0055 + 0.006 * ss(ey + 0.05, ey + 0.13, p.y)) * (0.35 + 0.65 * ss(0, 0.01, f)); }};
	}
	if (kind === 'mop') {
		const line = (p: THREE.Vector3) => {
			const fr = ss(0.02, 0.06, p.z) * (1 - ss(0.05, 0.075, Math.abs(p.x)));
			const fringe = ey + 0.032 + 0.018 * zig(p.x + 0.011, 0.034) - 0.006 * Math.cos(p.x * 40);
			return lerp(base(p, ey + 0.07, ey - 0.075), fringe, fr);
		};
		return {fields: [(o) => { const p = hl(o); return p.y - line(p); }],
			thick: (o) => { const p = hl(o); const f = p.y - line(p); const a = Math.atan2(p.x, p.z); return (0.011 + 0.024 * ss(ey + 0.02, ey + 0.13, p.y) + 0.006 * Math.max(0, Math.sin(a * 7 + p.y * 40))) * (0.3 + 0.7 * ss(0, 0.014, f)); }};
	}
	if (kind === 'swept') {
		const line = (p: THREE.Vector3) => {
			const fr = ss(0.02, 0.06, p.z) * (1 - ss(0.05, 0.075, Math.abs(p.x)));
			const bang = ey + 0.04 + 0.03 * ss(-0.06, 0.06, p.x) + 0.006 * zig(p.x, 0.022);
			const lock = ss(0.048, 0.06, Math.abs(p.x)) * ss(-0.02, 0.01, p.z) * (1 - ss(0.08, 0.09, Math.abs(p.x)));
			return Math.min(lerp(base(p, ey + 0.075, ey - 0.08), bang, fr), lerp(9, ey - 0.085 + 2.4 * Math.abs(Math.abs(p.x) - 0.066) + 1.2 * Math.max(0, p.z - 0.02), lock));
		};
		return {fields: [(o) => { const p = hl(o); return p.y - line(p); }],
			thick: (o) => { const p = hl(o); const f = p.y - line(p); return (0.008 + 0.018 * ss(ey + 0.03, ey + 0.13, p.y) + 0.008 * ss(ey + 0.0, ey - 0.06, p.y)) * (0.35 + 0.65 * ss(0, 0.01, f)); }};
	}
	// bob
	const side = (p: THREE.Vector3) => Math.max(ss(0.058, 0.07, Math.abs(p.x)), ss(0.01, -0.03, p.z));
	const line = (p: THREE.Vector3) => {
		const bangs = ey + 0.03 + 0.004 * zig(p.x, 0.016) + 1.5 * p.x * p.x;
		return lerp(bangs, ey - 0.118 + 0.01 * zig(p.x + p.z, 0.03), side(p));
	};
	return {fields: [(o) => { const p = hl(o); return p.y - line(p); }],
		thick: (o) => { const p = hl(o); const f = p.y - line(p); return (0.009 + 0.012 * ss(ey + 0.03, ey + 0.13, p.y) + 0.024 * side(p) * ss(ey + 0.02, ey - 0.11, p.y)) * (0.4 + 0.6 * ss(0, 0.01, f)); }};
}
/** shell geometry (from geoOf) → its pattern coordinates (aRest) in head-local space, so hair patterns line up with pack hair */
export function shellToHead(g: THREE.BufferGeometry, bd: BodyData) {
	const inv = bd.M0[bd.idx['Head']].clone().invert(); const a = g.getAttribute('aRest') as THREE.BufferAttribute; const v = new THREE.Vector3();
	for (let i = 0; i < a.count; i++) { v.set(a.getX(i), a.getY(i), a.getZ(i)).applyMatrix4(inv); a.setXYZ(i, v.x, v.y, v.z); }
	a.needsUpdate = true; return g;
}
function withRest(g: THREE.BufferGeometry) { g.setAttribute('aRest', new THREE.BufferAttribute((g.getAttribute('position').array as Float32Array).slice(), 3)); return g; }
/** rigid head props in head-local space: baseball cap, beanie, bun, ponytail */
export function capGeo(bd: BodyData, kind: 'cap' | 'beanie'): {crown: THREE.BufferGeometry; brim?: THREE.BufferGeometry} {
	const E = headEll(bd); const ey = eyeYOf(bd);
	const r = E.r.clone().multiplyScalar(kind === 'beanie' ? 1.0 : 0.98).add(new THREE.Vector3(0.012, 0.01, 0.012));
	r.x *= kind === 'beanie' ? 0.86 : 0.9; r.z *= 0.95;   // the fitted box includes ears / nose: hats hug the skull
	const cut = kind === 'beanie' ? ey + 0.045 : ey + 0.058;
	const g = new THREE.SphereGeometry(1, 48, 32);
	const P = g.getAttribute('position') as THREE.BufferAttribute;
	const zc = E.c.z - (kind === 'cap' ? 0.004 : 0.008);
	for (let i = 0; i < P.count; i++) {
		// remap the polar angle so the crown ends on a tilted cut line (back lower) and hugs the skull there (no flat flare)
		const ux = P.getX(i), uy = P.getY(i), uz = P.getZ(i);
		const th = Math.acos(Math.max(-1, Math.min(1, uy))), ph = Math.atan2(ux, uz);
		const zz = Math.cos(ph) * r.z;
		const lo = cut - 0.04 * ss(0.03, -0.09, zz) - (kind === 'beanie' ? 0.01 : 0);
		const thMax = Math.acos(Math.max(-0.95, Math.min(0.95, (lo - E.c.y) / r.y)));
		const t2 = (th / Math.PI) * thMax;
		const x = E.c.x + Math.sin(t2) * Math.sin(ph) * r.x, z = zc + Math.sin(t2) * Math.cos(ph) * r.z;
		let y = E.c.y + Math.cos(t2) * r.y;
		if (kind === 'beanie') { const top = E.c.y + r.y; y += 0.018 * ss(top - 0.06, top, y); }   // slouch
		P.setXYZ(i, x, y, z);
	}
	{ const N = g.getAttribute('normal') as THREE.BufferAttribute; const v = new THREE.Vector3(); for (let i = 0; i < P.count; i++) { v.set((P.getX(i) - E.c.x) / (r.x * r.x), (P.getY(i) - E.c.y) / (r.y * r.y), (P.getZ(i) - zc) / (r.z * r.z)).normalize(); N.setXYZ(i, v.x, v.y, v.z); } }
	withRest(g);
	if (kind === 'beanie') return {crown: g};
	// brim: flattened half-disc in front, slight downward curve
	const b = new THREE.CircleGeometry(1, 32, -Math.PI * 0.08, Math.PI * 1.16);
	const Q = b.getAttribute('position') as THREE.BufferAttribute;
	for (let i = 0; i < Q.count; i++) { const x = Q.getX(i), yy = Q.getY(i); const X = x * r.x * 0.92, Z = E.c.z + Math.max(0, yy) * (r.z + 0.075) + yy * 0.0; Q.setXYZ(i, X, cut + 0.004 - 0.022 * Math.max(0, yy) ** 2 - 0.012 * (X / r.x) ** 2, Math.max(Z, E.c.z + 0.02)); }
	b.computeVertexNormals();
	const nb = b.getAttribute('normal') as THREE.BufferAttribute; for (let i = 0; i < nb.count; i++) nb.setXYZ(i, 0, 1, 0.15);
	withRest(b);
	return {crown: g, brim: b};
}
export function bunGeo(bd: BodyData, at: 'top' | 'back', r = 0.034): THREE.BufferGeometry {
	const E = headEll(bd);
	const g = new THREE.SphereGeometry(r, 32, 24); g.scale(1, 0.85, 1);
	if (at === 'top') g.translate(E.c.x, E.c.y + E.r.y * 1.0, E.c.z - E.r.z * 0.6); else g.translate(E.c.x, E.c.y + E.r.y * 0.45, E.c.z - E.r.z * 1.02);
	// a few wrap grooves are painted by the hair pattern (strands)
	return withRest(g);
}
export function ponytailGeo(bd: BodyData, len = 0.2): THREE.BufferGeometry {
	const E = headEll(bd);
	const top = new THREE.Vector3(E.c.x, E.c.y + E.r.y * 0.4, E.c.z - E.r.z * 0.98);
	const pts = [top, top.clone().add(new THREE.Vector3(0, 0.01, -0.035)), top.clone().add(new THREE.Vector3(0.005, -len * 0.35, -0.06)), top.clone().add(new THREE.Vector3(0.012, -len * 0.75, -0.045)), top.clone().add(new THREE.Vector3(0.02, -len, -0.02))];
	const cur = new THREE.CatmullRomCurve3(pts);
	const g = new THREE.TubeGeometry(cur, 40, 1, 16, false);
	// taper: full near the tie, then a lock that narrows to a point
	const P = g.getAttribute('position') as THREE.BufferAttribute; const v = new THREE.Vector3();
	for (let i = 0; i < P.count; i++) {
		const seg = Math.floor(i / 17); const t = seg / 40; const c = cur.getPoint(t); v.set(P.getX(i), P.getY(i), P.getZ(i)).sub(c);
		const rad = 0.006 + 0.026 * Math.sin(Math.PI * Math.min(1, t * 1.15 + 0.12)) * (1 - 0.25 * t);
		v.multiplyScalar(rad); P.setXYZ(i, c.x + v.x, c.y + v.y, c.z + v.z);
	}
	g.computeVertexNormals();
	return withRest(g);
}
/** nearest body vertex (rest pattern coords) — straps / scarves follow the skin under them */
function nearestV(vs: Vtx[], o: number[], filter?: (v: Vtx) => boolean): Vtx {
	let b = vs[0], bd2 = 1e9;
	for (const v of vs) { if (filter && !filter(v)) continue; const d = (v.o[0] - o[0]) ** 2 + (v.o[1] - o[1]) ** 2 + (v.o[2] - o[2]) ** 2; if (d < bd2) { bd2 = d; b = v; } }
	return b;
}
/** skinned tube that rides on the body surface through rest-space points (offset along the skin normal); weights from the skin below */
export function tubeOnBody(vs: Vtx[], pathO: number[][], off: number, rad: (t: number) => number, o: {closed?: boolean; seg?: number; flat?: number} = {}): THREE.BufferGeometry {
	const anchors = pathO.map((q) => nearestV(vs, q));
	const pts = anchors.map((v, i) => new THREE.Vector3(v.p[0] + v.n[0] * off, v.p[1] + v.n[1] * off, v.p[2] + v.n[2] * off));
	const cur = new THREE.CatmullRomCurve3(pts, !!o.closed);
	const S = o.seg ?? 48, R = 10;
	const fr = cur.computeFrenetFrames(S, !!o.closed);
	const P: number[] = [], Nn: number[] = [], O: number[] = [], SI: number[] = [], SW: number[] = [], I: number[] = [];
	for (let s = 0; s <= S; s++) {
		const t = s / S; const c = cur.getPointAt(t); const nv = fr.normals[s], bv = fr.binormals[s];
		// skin weights: nearest anchor along the path
		const ai = Math.min(anchors.length - 1, Math.round(t * (o.closed ? anchors.length : anchors.length - 1)) % anchors.length); const av = anchors[ai];
		const r = rad(t);
		for (let k = 0; k <= R; k++) {
			const a = (k / R) * Math.PI * 2; const cx = Math.cos(a), sy = Math.sin(a) * (o.flat ?? 1);
			const n = nv.clone().multiplyScalar(cx).add(bv.clone().multiplyScalar(sy)).normalize();
			P.push(c.x + (nv.x * cx + bv.x * sy) * r, c.y + (nv.y * cx + bv.y * sy) * r, c.z + (nv.z * cx + bv.z * sy) * r); Nn.push(n.x, n.y, n.z);
			O.push(t, k / R, 0);
			SI.push(...av.j); SW.push(...av.w);
		}
	}
	for (let s = 0; s < S; s++) for (let k = 0; k < R; k++) { const a = s * (R + 1) + k, b = a + R + 1; I.push(a, b, a + 1, a + 1, b, b + 1); }
	const g = new THREE.BufferGeometry();
	g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(Nn, 3));
	g.setAttribute('aRest', new THREE.Float32BufferAttribute(O, 3)); g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(SI, 4)); g.setAttribute('skinWeight', new THREE.Float32BufferAttribute(SW, 4));
	g.setIndex(I); g.computeBoundingSphere();
	return g;
}
/** backpack: rounded box on the upper back, skinned to the spine vertex under it; straps over the shoulders */
export function backpackGeo(vs: Vtx[], L: LM, size = [0.26, 0.3, 0.12]): {bag: THREE.BufferGeometry; straps: THREE.BufferGeometry[]} {
	const back = nearestV(vs, [0, L.chestY - 0.07, -0.3], (v) => v.n[2] < -0.6);
	const g = new THREE.BoxGeometry(size[0], size[1], size[2], 8, 8, 6);
	const P = g.getAttribute('position') as THREE.BufferAttribute; const rr = 0.04; const h = size.map((s) => s / 2);
	const v = new THREE.Vector3(), inner = new THREE.Vector3();
	for (let i = 0; i < P.count; i++) { v.set(P.getX(i), P.getY(i), P.getZ(i)); inner.set(Math.max(-h[0] + rr, Math.min(h[0] - rr, v.x)), Math.max(-h[1] + rr, Math.min(h[1] - rr, v.y)), Math.max(-h[2] + rr, Math.min(h[2] - rr, v.z))); const d = v.clone().sub(inner).normalize(); v.copy(inner).addScaledVector(d, rr); v.z *= 1 + 0.0 * v.y; P.setXYZ(i, v.x, v.y, v.z); }
	g.computeVertexNormals();
	const O = (P.array as Float32Array).slice();
	g.translate(0, 0, -h[2] - 0.004);
	g.translate(back.p[0] * 0, back.p[1], back.p[2]);
	g.setAttribute('aRest', new THREE.BufferAttribute(O, 3));
	const n = P.count; const SI = new Uint16Array(n * 4), SW = new Float32Array(n * 4);
	for (let i = 0; i < n; i++) for (let k = 0; k < 4; k++) { SI[i * 4 + k] = back.j[k]; SW[i * 4 + k] = back.w[k]; }
	g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(SI, 4)); g.setAttribute('skinWeight', new THREE.BufferAttribute(SW, 4));
	const g2 = g.toNonIndexed(); g2.computeBoundingSphere();
	const straps = [1, -1].map((s) => tubeOnBody(vs, [[s * 0.075, L.chestY + 0.02, -0.12], [s * 0.1, L.neckY - 0.02, -0.04], [s * 0.11, L.neckY - 0.03, 0.04], [s * 0.115, L.chestY - 0.02, 0.12], [s * 0.13, L.chestY - 0.12, 0.08]], 0.012, () => 0.012, {flat: 0.35, seg: 30}));
	return {bag: g2, straps};
}
/** chunky scarf: a loop around the neck + one tail hanging over the chest */
export function scarfGeo(vs: Vtx[], L: LM): THREE.BufferGeometry[] {
	const y = L.neckY - 0.03; const ring: number[][] = [];
	for (let i = 0; i < 8; i++) { const a = (i / 8) * Math.PI * 2; ring.push([Math.sin(a) * 0.07, y - 0.012 * Math.cos(a), Math.cos(a) * 0.07]); }
	const loop = tubeOnBody(vs, ring, 0.018, () => 0.024, {closed: true, seg: 40, flat: 0.7});
	const tail = tubeOnBody(vs, [[0.04, y - 0.01, 0.08], [0.06, L.chestY + 0.05, 0.12], [0.065, L.chestY - 0.06, 0.13], [0.06, L.chestY - 0.14, 0.12]], 0.02, (t) => 0.022 - 0.004 * t, {flat: 0.35, seg: 24});
	return [loop, tail];
}

/** rest-pose finger joints of the left hand (the shader mirrors |x|) for drawn knuckles / nails */
const HM = new WeakMap<BodyData, HandMarks>();
export function handMarks(bd: BodyData): HandMarks {
	const hit = HM.get(bd); if (hit) return hit;
	const P = (n: string) => bd.idx[n] !== undefined ? new THREE.Vector3().setFromMatrixPosition(bd.M0[bd.idx[n]]) : null;
	const kn: THREE.Vector4[] = [], kd: THREE.Vector3[] = [];
	const rad: Record<string, number> = {index: 0.0085, middle: 0.009, ring: 0.0082, pinky: 0.007, thumb: 0.0095};
	for (const f of ['index', 'middle', 'ring', 'pinky', 'thumb']) {
		const j = [1, 2, 3].map((k) => P(`${f}_0${k}_l`));
		const dir = j[0] && j[2] ? j[2].clone().sub(j[0]).normalize() : new THREE.Vector3(1, 0, 0);
		kd.push(dir);
		const r = rad[f] * (bd.body.body === 'female' ? 0.88 : 1);
		for (let k = 0; k < 3; k++) { const p = j[k] ?? new THREE.Vector3(9, 9, 9); kn.push(new THREE.Vector4(Math.abs(p.x), p.y, p.z, r)); }
	}
	const o = {kn, kd}; HM.set(bd, o); return o;
}
