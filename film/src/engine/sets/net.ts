// Basketball hoop rig: cuts the hoop (pole, arm, board, rim) out of the single court mesh into its own movable group,
// removes the old solid "bucket" net from the court, and hangs a real rope net (white cord tubes in a diamond lattice)
// from the rim. Per-frame deformation: Net.set({...}), Stage.rimDip(), Stage.boardShake(); all reset in Stage.reset().
import * as THREE from 'three';
import {toon} from '../core';

export const NET_LOOPS = 12;     // hooks on the rim
export const NET_ROWS = 6;       // knot rows below the rim
export const NET_LEN = 0.45;     // m, rim to bottom
const NA = NET_LOOPS * 2;        // angular slots per row (diamond: row r uses slots with (i + r) even)
const R_TOP = 0.229, R_BOT = 0.14;
const SIDES = 6;

export type NetParams = {
	sway?: [number, number]; kick?: number; bulge?: {y: number; r: number} | null; pull?: number;
	touch?: {p: [number, number, number] | THREE.Vector3; r?: number; k?: number} | null; burst?: number; twist?: number;
};

const rnd = (s: number) => { const x = Math.sin(s * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };

/** rope net; `mesh` is in the local frame of `parent` (origin = rim centre, axes = world axes at rest) */
export class Net {
	/** white cords (layer 1: not seen by the ink pass) + `hull` = dark back-face tubes a bit fatter = the drawn outline */
	mesh: THREE.Mesh; hull: THREE.Mesh; group = new THREE.Group();
	private p: NetParams = {};
	private pos: Float32Array; private nrm: Float32Array; private hpos: Float32Array;
	/** outline width (m), set by the stage from pixels-per-metre (thin/none far away so the net stays light) */
	inkR = 0.0025;
	private segs: [number, number][] = [];
	private knots: THREE.Vector3[] = [];       // local, rows*NA (only valid slots used)
	private dirty = true;
	/** extra radius scale for far shots (set by the stage from pixels-per-metre) */
	cordR = 0.0075;
	constructor(private worldY: () => number, private toLocal: (v: THREE.Vector3) => THREE.Vector3, private toWorld: (v: THREE.Vector3) => THREE.Vector3) {
		for (let r = 0; r < NET_ROWS; r++) for (let i = 0; i < NA; i++) {
			if ((i + r) % 2) continue;
			this.segs.push([r * NA + i, (r + 1) * NA + ((i + 1) % NA)], [r * NA + i, (r + 1) * NA + ((i + NA - 1) % NA)]);
		}
		for (let k = 0; k < (NET_ROWS + 1) * NA; k++) this.knots.push(new THREE.Vector3());
		const nv = this.segs.length * SIDES * 2;
		this.pos = new Float32Array(nv * 3); this.nrm = new Float32Array(nv * 3); this.hpos = new Float32Array(nv * 3);
		const idx: number[] = [];
		this.segs.forEach((_, s) => { const b = s * SIDES * 2; for (let k = 0; k < SIDES; k++) { const a0 = b + k, a1 = b + ((k + 1) % SIDES), c0 = a0 + SIDES, c1 = a1 + SIDES; idx.push(a0, a1, c0, a1, c1, c0); } });
		const g = new THREE.BufferGeometry();
		g.setAttribute('position', new THREE.BufferAttribute(this.pos, 3).setUsage(THREE.DynamicDrawUsage));
		g.setAttribute('normal', new THREE.BufferAttribute(this.nrm, 3).setUsage(THREE.DynamicDrawUsage));
		g.setIndex(idx);
		this.mesh = new THREE.Mesh(g, toon('#f7f3ea', {rim: 0.15, spec: 0, emissive: new THREE.Color('#4a4640')}));
		this.mesh.castShadow = true; this.mesh.frustumCulled = false; this.mesh.name = 'net'; this.mesh.layers.set(1);
		const hg = new THREE.BufferGeometry();
		hg.setAttribute('position', new THREE.BufferAttribute(this.hpos, 3).setUsage(THREE.DynamicDrawUsage));
		hg.setIndex(idx);
		this.hull = new THREE.Mesh(hg, new THREE.MeshBasicMaterial({color: '#1b1730', side: THREE.BackSide}));
		this.hull.frustumCulled = false; this.hull.name = 'netInk'; this.hull.layers.set(1);
		this.group.add(this.mesh, this.hull);
		this.update();
	}
	get visible() { return this.group.visible; }
	set visible(v: boolean) { this.group.visible = v; }
	set(o: NetParams) { Object.assign(this.p, o); this.dirty = true; }
	reset() { if (Object.keys(this.p).length) { this.p = {}; this.dirty = true; } this.group.visible = true; }
	/** world knot positions [row][slot]; only slots with (slot + row) even are knots, the others are midpoints of the two neighbours */
	nodes(): THREE.Vector3[][] {
		this.update();
		const out: THREE.Vector3[][] = [];
		for (let r = 0; r <= NET_ROWS; r++) {
			const row: THREE.Vector3[] = [];
			for (let i = 0; i < NA; i++) {
				const k = r * NA + i;
				const v = (i + r) % 2 ? this.knots[r * NA + ((i + 1) % NA)].clone().add(this.knots[r * NA + ((i + NA - 1) % NA)]).multiplyScalar(0.5) : this.knots[k].clone();
				row.push(this.toWorld(v));
			}
			out.push(row);
		}
		return out;
	}
	update() {
		if (!this.dirty) return; this.dirty = false;
		const p = this.p; const sx = p.sway?.[0] ?? 0, sz = p.sway?.[1] ?? 0, kick = p.kick ?? 0, pull = p.pull ?? 0, burst = p.burst ?? 0, tw = p.twist ?? 0;
		const by = p.bulge ? p.bulge.y - this.worldY() : 0, br = p.bulge ? p.bulge.r : 0;
		let tp: THREE.Vector3 | null = null, tr = 0.18, tk = 1;
		if (p.touch) { const q = p.touch.p; tp = this.toLocal(Array.isArray(q) ? new THREE.Vector3(q[0], q[1], q[2]) : q.clone()); tr = p.touch.r ?? 0.18; tk = p.touch.k ?? 1; }
		const swing = (sx * sx + sz * sz) / (2 * NET_LEN);
		for (let r = 0; r <= NET_ROWS; r++) {
			const t = r / NET_ROWS, t2 = t * t;
			for (let i = 0; i < NA; i++) {
				if ((i + r) % 2) continue;
				const j = rnd(r * 31 + i * 7);
				let rad = R_TOP + (R_BOT - R_TOP) * (1 - Math.pow(1 - t, 1.5));
				let y = -NET_LEN * Math.pow(t, 1.08);
				let a = (i / NA) * Math.PI * 2 + tw * t2;
				// kick: + flips the bottom up (crumples outward), - stretches down
				y += kick * t2; if (kick > 0) rad *= 1 + (1.1 * kick / NET_LEN) * t * (0.8 + 0.4 * j);
				// pull: dragged down and narrowed
				y -= 0.25 * pull * Math.pow(t, 1.4); rad *= 1 - 0.32 * pull * t;
				// burst: lower rows splay out and up, ragged
				if (burst > 0) { rad *= 1 + 1.9 * burst * t2 * (0.7 + 0.6 * j); y += 0.22 * burst * t2 * (0.5 + j); a += (j - 0.5) * 0.5 * burst * t; }
				// bulge: a ball inside pushes the cords out
				if (br > 0 && r > 0) { const dy = y - by; const need = Math.sqrt(Math.max(0, (br + 0.03) * (br + 0.03) - dy * dy)); if (need > rad) rad = rad + (need - rad) * 1; }
				const v = this.knots[r * NA + i].set(Math.cos(a) * rad + sx * t2, y + swing * t2, Math.sin(a) * rad + sz * t2);
				if (tp && r > 0) { const d = v.distanceTo(tp); if (d < tr) { const w = tk * Math.pow(1 - d / tr, 2) * Math.min(1, t * 3); v.lerp(tp, 0.75 * w); } }
			}
		}
		// tubes
		const A = new THREE.Vector3(), B = new THREE.Vector3(), D = new THREE.Vector3(), U = new THREE.Vector3(), W = new THREE.Vector3(), N = new THREE.Vector3(), up = new THREE.Vector3(0, 1, 0), side = new THREE.Vector3(1, 0, 0);
		const cr = this.cordR, hr = cr + this.inkR, pos = this.pos, nrm = this.nrm, hp = this.hpos;
		this.segs.forEach(([a, b], s) => {
			A.copy(this.knots[a]); B.copy(this.knots[b]); D.subVectors(B, A); const L = D.length() || 1e-4; D.multiplyScalar(1 / L);
			A.addScaledVector(D, -cr * 0.8); B.addScaledVector(D, cr * 0.8);
			U.crossVectors(D, Math.abs(D.y) > 0.9 ? side : up).normalize(); W.crossVectors(D, U);
			const base = s * SIDES * 2;
			for (let k = 0; k < SIDES; k++) {
				const ang = (k / SIDES) * Math.PI * 2; N.copy(U).multiplyScalar(Math.cos(ang)).addScaledVector(W, Math.sin(ang));
				for (let e = 0; e < 2; e++) { const o = (base + k + e * SIDES) * 3; const P = e ? B : A; pos[o] = P.x + N.x * cr; pos[o + 1] = P.y + N.y * cr; pos[o + 2] = P.z + N.z * cr; hp[o] = P.x + N.x * hr; hp[o + 1] = P.y + N.y * hr; hp[o + 2] = P.z + N.z * hr; nrm[o] = N.x; nrm[o + 1] = N.y; nrm[o + 2] = N.z; }
			}
		});
		const g = this.mesh.geometry; g.attributes.position.needsUpdate = true; g.attributes.normal.needsUpdate = true; this.hull.geometry.attributes.position.needsUpdate = true;
	}
}

export type HoopRig = {group: THREE.Group; rim: THREE.Group; boardTop: number; boardZ: number; rimR: number; pivot: THREE.Vector3; rimPivot: THREE.Vector3; armH: number};

/** cut the hoop out of the court mesh. court = placed prop (world matrices updated); rim = rim centre (world). Returns the rig (group added to `parent`). */
export function cutHoop(court: THREE.Object3D, rim: THREE.Vector3, parent: THREE.Object3D, otherRims: THREE.Vector3[]): HoopRig | null {
	let mesh: THREE.Mesh | null = null;
	court.traverse((o: any) => { if (!mesh && o.isMesh && o.geometry?.index) mesh = o; });
	if (!mesh) return null;
	const m = mesh as THREE.Mesh; m.updateMatrixWorld(true);
	const g = m.geometry; const pa = g.attributes.position as THREE.BufferAttribute; const ix = g.index!;
	const wp: THREE.Vector3[] = []; for (let i = 0; i < pa.count; i++) wp.push(new THREE.Vector3().fromBufferAttribute(pa, i).applyMatrix4(m.matrixWorld));
	const keep: number[] = [], hoop: number[] = [], rimT: number[] = [];
	// old bucket net and the flat band rim (replaced by a tube): everything within 0.32 m of a rim axis from 0.7 m below to 3 cm above the rim
	const inNet = (v: THREE.Vector3, c: THREE.Vector3) => Math.hypot(v.x - c.x, v.z - c.z) < 0.32 && v.y < c.y + 0.03 && v.y > c.y - 0.7;
	const inRim = (v: THREE.Vector3) => { const d = Math.hypot(v.x - rim.x, v.z - rim.z); return d > 0.185 && d < 0.265 && Math.abs(v.y - rim.y) < 0.06; };
	const inAsm = (v: THREE.Vector3) => v.y > 0.3 && Math.abs(v.x - rim.x) < 1.3 && v.z > rim.z - 0.4 && v.z < rim.z + 2.6;
	let boardTop = rim.y + 0.95, boardZ = rim.z + 0.37, poleZ = rim.z + 2.1;
	for (let t = 0; t < ix.count; t += 3) {
		const a = wp[ix.getX(t)], b = wp[ix.getX(t + 1)], c = wp[ix.getX(t + 2)];
		const tri = [ix.getX(t), ix.getX(t + 1), ix.getX(t + 2)];
		if ([rim, ...otherRims].some((rc) => inNet(a, rc) && inNet(b, rc) && inNet(c, rc))) continue;      // old bucket net: dropped
		if (inRim(a) && inRim(b) && inRim(c)) { rimT.push(...tri); continue; }
		if (inAsm(a) && inAsm(b) && inAsm(c)) {
			hoop.push(...tri);
			for (const v of [a, b, c]) { if (v.z < rim.z + 0.6 && v.y > boardTop) boardTop = v.y; if (v.y > rim.y - 0.2 && v.z < rim.z + 0.6 && v.z > rim.z + 0.25 && Math.abs(v.x - rim.x) > 0.3) boardZ = Math.min(boardZ, v.z); if (v.y < 1) poleZ = v.z; }
			continue;
		}
		keep.push(...tri);
	}
	g.setIndex(keep);
	for (const rc of otherRims) { const t = new THREE.Mesh(new THREE.TorusGeometry(0.235, 0.0135, 10, 48), toon('#e4572a', {rim: 0.3, spec: 0.4})); t.rotation.x = Math.PI / 2; t.position.copy(rc); t.castShadow = true; parent.add(t); }
	if (!hoop.length) return null;
	// pole base pivot (bottom of the pole above the pad), rim pivot at the back of the rim (bracket)
	let pminY = 9, px = 0, pz = 0, pn = 0; for (const i of hoop) { const v = wp[i]; if (v.y < 0.6) { px += v.x; pz += v.z; pn++; pminY = Math.min(pminY, v.y); } }
	const pivot = pn ? new THREE.Vector3(px / pn, pminY, pz / pn) : new THREE.Vector3(rim.x, 0.39, poleZ);
	const rimPivot = new THREE.Vector3(rim.x, rim.y, rim.z + 0.24);
	const sub = (tris: number[], origin: THREE.Vector3) => {
		const map = new Map<number, number>(); const P: number[] = [], N: number[] = [], UV: number[] = [], I: number[] = [];
		const na = g.attributes.normal as THREE.BufferAttribute | undefined, ua = g.attributes.uv as THREE.BufferAttribute | undefined;
		const nm = new THREE.Matrix3().getNormalMatrix(m.matrixWorld); const n = new THREE.Vector3();
		for (const i of tris) {
			let j = map.get(i);
			if (j === undefined) { j = P.length / 3; map.set(i, j); const v = wp[i]; P.push(v.x - origin.x, v.y - origin.y, v.z - origin.z); if (na) { n.fromBufferAttribute(na, i).applyMatrix3(nm).normalize(); N.push(n.x, n.y, n.z); } if (ua) UV.push(ua.getX(i), ua.getY(i)); }
			I.push(j);
		}
		const ng = new THREE.BufferGeometry(); ng.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); if (na) ng.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3)); if (ua) ng.setAttribute('uv', new THREE.Float32BufferAttribute(UV, 2)); ng.setIndex(I);
		const o = new THREE.Mesh(ng, m.material); o.castShadow = o.receiveShadow = true; return o;
	};
	const group = new THREE.Group(); group.position.copy(pivot); group.name = 'hoop'; parent.add(group);
	group.add(sub(hoop, pivot));
	const rimG = new THREE.Group(); rimG.position.copy(rimPivot).sub(pivot); group.add(rimG);
	// the court's rim is a flat white band: replaced by a round orange tube
	void rimT;
	const tor = new THREE.Mesh(new THREE.TorusGeometry(0.235, 0.0135, 10, 48), toon('#e4572a', {rim: 0.3, spec: 0.4}));
	tor.rotation.x = Math.PI / 2; tor.position.set(rim.x - rimPivot.x, rim.y - rimPivot.y, rim.z - rimPivot.z); tor.castShadow = true; tor.name = 'rim'; rimG.add(tor);
	const brk = new THREE.Mesh(new THREE.BoxGeometry(0.13, 0.025, 0.2), toon('#d24e27')); brk.position.set(rim.x - rimPivot.x, rim.y - rimPivot.y - 0.005, 0.03); brk.castShadow = true; rimG.add(brk);
	return {group, rim: rimG, boardTop, boardZ, rimR: 0.235, pivot, rimPivot, armH: (boardTop + rim.y) / 2 - pivot.y};
}
