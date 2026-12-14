// Procedural city around the court: street blocks of textured mid-rises with shop fronts, cornices, roof tanks,
// sidewalks and street trees, then painted skyline rings far away. Everything is merged per material.
import * as THREE from 'three';
import {mergeGeometries} from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import {toon} from '../core';
import {FACADES, facade, shopfront, gravel, rng, canvas, tex, shade, pavers} from './paint';

const FLOOR = 3.1, GF = 4.4, BAY = 3;
export class Batch {
	geos = new Map<string, THREE.BufferGeometry[]>();
	add(key: string, g: THREE.BufferGeometry, m?: THREE.Matrix4) {
		let gg = g.index ? g.toNonIndexed() : g;
		if (m) gg.applyMatrix4(m);
		for (const k of Object.keys(gg.attributes)) if (k !== 'position' && k !== 'normal' && k !== 'uv') gg.deleteAttribute(k);
		if (!gg.attributes.uv) gg.setAttribute('uv', new THREE.Float32BufferAttribute(new Float32Array((gg.attributes.position.count) * 2), 2));
		if (!this.geos.has(key)) this.geos.set(key, []);
		this.geos.get(key)!.push(gg);
	}
	box(key: string, x: number, y: number, z: number, w: number, h: number, d: number, ry = 0, rx = 0, rz = 0) {
		const m = new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(rx, ry, rz)), new THREE.Vector3(1, 1, 1));
		this.add(key, new THREE.BoxGeometry(w, h, d), m);
	}
	cyl(key: string, x: number, y: number, z: number, r0: number, r1: number, h: number, seg = 10, rx = 0, rz = 0) {
		const m = new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(rx, 0, rz)), new THREE.Vector3(1, 1, 1));
		this.add(key, new THREE.CylinderGeometry(r0, r1, h, seg), m);
	}
	/** textured walls only (no caps), UVs in tiles of tu x tv metres with offsets */
	walls(key: string, x: number, y0: number, z: number, w: number, h: number, d: number, tu: number, tv: number, uo = 0, vo = 0) {
		const g = new THREE.BoxGeometry(w, h, d);
		const uv = g.attributes.uv as THREE.BufferAttribute;
		const dims = [d, d, w, w, w, w];
		for (let f = 0; f < 6; f++) for (let k = 0; k < 4; k++) {
			const i = f * 4 + k;
			uv.setXY(i, uv.getX(i) * dims[f] / tu + uo, uv.getY(i) * h / tv + vo);
		}
		const idx = Array.from(g.index!.array);
		g.setIndex([...idx.slice(0, 12), ...idx.slice(24, 36)]);
		this.add(key, g, new THREE.Matrix4().makeTranslation(x, y0 + h / 2, z));
	}
	build(mats: Record<string, THREE.Material>, o: {cast?: boolean; layer?: number} = {}) {
		const grp = new THREE.Group();
		for (const [k, list] of this.geos) {
			if (!list.length) continue;
			const g = mergeGeometries(list, false);
			if (!g) continue;
			const m = new THREE.Mesh(g, mats[k] ?? toon(k.startsWith('#') ? k : '#999999'));
			m.castShadow = !!o.cast;
			m.receiveShadow = true;
			if (o.layer) m.layers.set(o.layer);
			grp.add(m);
		}
		return grp;
	}
}

export type CityMats = {mats: Record<string, THREE.Material>; emissive: THREE.MeshToonMaterial[]};
let _mats: CityMats | null = null;
export function cityMats(): CityMats {
	if (_mats) return _mats;
	const mats: Record<string, THREE.Material> = {};
	const emissive: THREE.MeshToonMaterial[] = [];
	FACADES.forEach((st, i) => {
		const f = facade(st, 100 + i);
		const m = toon('#ffffff', {map: f.map, emissiveMap: f.emi, emissive: new THREE.Color('#ffffff'), emissiveIntensity: 0});
		mats['fac' + i] = m; emissive.push(m);
		const s = shopfront(200 + i, st.wall);
		const ms = toon('#ffffff', {map: s.map, emissiveMap: s.emi, emissive: new THREE.Color('#ffffff'), emissiveIntensity: 0});
		mats['shop' + i] = ms; emissive.push(ms);
	});
	const gr = gravel(5);
	mats.roof = toon('#ffffff', {map: gr});
	const pv = pavers(9);
	pv.repeat.set(6, 6);
	mats.walk = toon('#ffffff', {map: pv});
	mats.leaf = toon('#5f8f4e');
	mats.leaf2 = toon('#7aa35a');
	mats.trunk = toon('#6b4f3f');
	_mats = {mats, emissive};
	return _mats;
}

/** one tenement-style building with its base at (x, 0, z) centred, w along x, d along z */
export function tenement(b: Batch, r: () => number, x: number, z: number, w: number, d: number, floors: number, style: number, o: {shop?: boolean; tank?: boolean; detail?: number} = {}) {
	const st = FACADES[style % FACADES.length];
	const trim = st.trim;
	const wallDark = shade(st.wall, -0.25);
	const shop = o.shop ?? true;
	const uo = Math.floor(r() * 4) / 4, vo = Math.floor(r() * 4) / 4;
	if (shop) b.walls('shop' + (style % FACADES.length), x, 0, z, w, GF, d, BAY * 4, GF, Math.floor(r() * 4) / 4, 0);
	else b.walls('fac' + style, x, 0, z, w, GF, d, BAY * 4, FLOOR * 4, uo, vo);
	const H = GF + floors * FLOOR;
	b.walls('fac' + style, x, GF, z, w, floors * FLOOR, d, BAY * 4, FLOOR * 4, uo, vo + 0.0);
	// belt course + cornice + roof cap
	b.box(trim, x, GF, z, w + 0.24, 0.32, d + 0.24);
	b.box(trim, x, H + 0.2, z, w + 0.7, 0.4, d + 0.7);
	b.box(wallDark, x, H + 0.55, z, w + 0.3, 0.3, d + 0.3);
	b.box('roof', x, H + 0.4, z, w - 0.2, 0.2, d - 0.2);
	// parapet ring
	b.box(wallDark, x, H + 0.95, z - d / 2 + 0.1, w + 0.3, 0.5, 0.25);
	b.box(wallDark, x, H + 0.95, z + d / 2 - 0.1, w + 0.3, 0.5, 0.25);
	b.box(wallDark, x - w / 2 + 0.1, H + 0.95, z, 0.25, 0.5, d);
	b.box(wallDark, x + w / 2 - 0.1, H + 0.95, z, 0.25, 0.5, d);
	const det = o.detail ?? 1;
	if (det > 0) {
		// roof stuff
		if (o.tank ?? r() < 0.45) waterTank(b, x + (r() - 0.5) * (w - 4), H + 0.5, z + (r() - 0.5) * (d - 4), 0.9 + r() * 0.5);
		const nb = 1 + Math.floor(r() * 3);
		for (let i = 0; i < nb; i++) b.box(i ? '#8b8496' : shade(st.wall, -0.1), x + (r() - 0.5) * (w - 3), H + 0.5 + 0.6, z + (r() - 0.5) * (d - 3), 1 + r() * 2.2, 1.2 + r() * 1.4, 1 + r() * 2);
		if (r() < 0.5) b.cyl('#7b7f8c', x + (r() - 0.5) * (w - 2), H + 2.2, z + (r() - 0.5) * (d - 2), 0.04, 0.04, 3.4, 5);
	}
	if (det > 1) {
		// AC units and balconies on the long faces
		for (const side of [-1, 1]) {
			const fz = z + side * (d / 2 + 0.25);
			for (let f = 1; f < floors; f++) for (let bx = 0; bx < Math.round(w / BAY); bx++) {
				const px = x - w / 2 + (bx + 0.5) * BAY, py = GF + f * FLOOR;
				const q = r();
				if (q < 0.1) b.box('#d9d6d0', px + 0.55, py + 0.55, fz, 0.7, 0.45, 0.45);
				else if (q < 0.16) { b.box(trim, px, py - 0.05, fz + side * 0.35, 2.2, 0.12, 1.0); b.box('#3b3a48', px, py + 0.45, fz + side * 0.82, 2.2, 0.06, 0.06); for (let k = -2; k <= 2; k++) b.box('#3b3a48', px + k * 0.5, py + 0.22, fz + side * 0.82, 0.04, 0.5, 0.04); }
			}
		}
	}
	return H;
}
export function waterTank(b: Batch, x: number, y: number, z: number, s = 1) {
	const R = 1.3 * s, Ht = 2.6 * s, L = 2.2 * s;
	for (const [dx, dz] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) b.box('#4a3f3c', x + dx * R * 0.62, y + L / 2, z + dz * R * 0.62, 0.16 * s, L, 0.16 * s);
	b.box('#4a3f3c', x, y + L, z, R * 1.7, 0.14, R * 1.7);
	b.cyl('#9a6a48', x, y + L + Ht / 2, z, R, R, Ht, 14);
	for (const k of [0.2, 0.55, 0.88]) b.cyl('#3e3a3c', x, y + L + Ht * k, z, R + 0.03, R + 0.03, 0.08, 14);
	b.cyl('#6e4c3a', x, y + L + Ht + 0.45 * s, z, 0.08, R + 0.12, 0.9 * s, 14);
}

const inRect = (x0: number, z0: number, x1: number, z1: number, r: number[]) => !(x1 < r[0] || x0 > r[2] || z1 < r[1] || z0 > r[3]);

/** street blocks around the court. `keep` = rects [x0,z0,x1,z1] of existing hand-placed buildings / the court */
export function buildCity(keep: number[][], seed = 21) {
	const {mats} = cityMats();
	const near = new Batch(), far = new Batch();
	const r = rng(seed);
	const S = 40, BLK = 28;
	const cz0 = 10;
	for (let i = -7; i <= 7; i++) for (let j = -7; j <= 7; j++) {
		const cx = i * S, cz = cz0 + j * S;
		const dist = Math.hypot(cx, cz - cz0);
		if (dist > 300) continue;
		const B = dist < 120 ? near : far;
		const bx0 = cx - BLK / 2, bz0 = cz - BLK / 2;
		const blocked = keep.some((k) => inRect(bx0, bz0, bx0 + BLK, bz0 + BLK, k));
		if (!blocked) B.box('walk', cx, 0.08, cz, BLK + 3, 0.16, BLK + 3);
		// two rows of lots facing the streets on z
		for (const row of [0, 1]) {
			const dz = 13 - 0.4;
			const lz = bz0 + (row ? BLK - dz / 2 : dz / 2);
			let lx = bx0;
			while (lx < bx0 + BLK - 5) {
				const bays = Math.min(Math.round((bx0 + BLK - lx) / BAY), 3 + Math.floor(r() * 4));
				const w = bays * BAY;
				const x = lx + w / 2;
				lx += w;
				if (keep.some((k) => inRect(x - w / 2 - 1, lz - dz / 2 - 1, x + w / 2 + 1, lz + dz / 2 + 1, k))) continue;
				const dd = Math.hypot(x, lz - cz0);
				let floors: number;
				if (dd < 70) floors = 3 + Math.floor(r() * 5);
				else if (dd < 130) floors = r() < 0.05 ? 11 + Math.floor(r() * 6) : 4 + Math.floor(r() * 6);
				else floors = r() < 0.18 ? 18 + Math.floor(r() * 18) : 6 + Math.floor(r() * 10);
				const style = Math.floor(r() * FACADES.length);
				const bb = dd < 120 ? near : far;
				tenement(bb, r, x, lz, w - 0.1, dz, floors, style, {shop: dd < 160, detail: dd < 90 ? 2 : dd < 200 ? 1 : 0});
			}
		}
		// street trees along the block
		if (!blocked && dist < 200) for (let k = 0; k < 4; k++) {
			const tx = bx0 + 3 + k * (BLK - 6) / 3, tz = (k % 2 ? bz0 - 1.2 : bz0 + BLK + 1.2);
			const h = 5 + r() * 2.5;
			B.cyl('trunk', tx, h * 0.3, tz, 0.15, 0.2, h * 0.6, 6);
			const ico = new THREE.IcosahedronGeometry(1, 1);
			for (let q = 0; q < 3; q++) B.add(q ? 'leaf2' : 'leaf', ico.clone(), new THREE.Matrix4().compose(new THREE.Vector3(tx + (r() - 0.5) * 1.4, h * 0.72 + q * 0.6, tz + (r() - 0.5) * 1.4), new THREE.Quaternion(), new THREE.Vector3(1.8 + r(), 1.5 + r() * 0.6, 1.8 + r())));
		}
	}
	const g = new THREE.Group();
	g.add(near.build(mats, {cast: false}), far.build(mats, {cast: false}));
	return g;
}

/** painted skyline rings (silhouettes with lit windows) far out, fogged toward the sky */
export function skylineRing(radius: number, height: number, seed: number, col: string, winA: number) {
	const W = 8192, Hc = 512;
	const [c, x] = canvas(W, Hc);
	const r = rng(seed);
	let px = 0;
	while (px < W) {
		const bw = 30 + r() * 120;
		const bh = Hc * (0.15 + Math.pow(r(), 2.2) * 0.8);
		x.fillStyle = shade(col, (r() - 0.5) * 0.12);
		x.fillRect(px, Hc - bh, bw, bh);
		if (r() < 0.25) x.fillRect(px + bw * 0.3, Hc - bh - 20 - r() * 30, bw * 0.4, 40); // roof box
		if (r() < 0.12) x.fillRect(px + bw * 0.48, Hc - bh - 60, 3, 60); // antenna
		// windows
		for (let yy = Hc - bh + 8; yy < Hc - 6; yy += 9) for (let xx = px + 5; xx < px + bw - 5; xx += 8) {
			if (r() < winA) { x.fillStyle = r() < 0.7 ? 'rgba(255,214,150,0.9)' : 'rgba(255,240,200,0.8)'; x.fillRect(xx, yy, 3, 4); }
		}
		px += bw + (r() < 0.2 ? r() * 20 : 0);
	}
	const t = tex(c, {repeat: false});
	t.wrapS = THREE.RepeatWrapping;
	const m = new THREE.MeshBasicMaterial({map: t, transparent: true, alphaTest: 0.5, side: THREE.BackSide, fog: true});
	const mesh = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, height, 96, 1, true), m);
	mesh.position.y = height / 2 - 2;
	mesh.layers.set(1);
	return mesh;
}
