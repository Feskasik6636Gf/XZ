// r5: foreground framing elements. Staging calls st.foreground(kind, opts) in a shot; the element is placed for that frame only,
// relative to the camera (x, y = where on the frame, -1..1, d = metres in front of the lens), so shots can frame through
// a fence, past branches, a lamp post, a laundry line, a bench or a parked car's hood.
// Alpha-card elements (fence mesh, leaves, laundry) carry their ink drawn in the texture and stay out of the ink pass (layer 1).
import * as THREE from 'three';
import {prop, toon, V, Assets} from '../core';
import {canvas, tex, rng, shade} from './paint';

export type FgKind = 'fence' | 'branch' | 'lamp' | 'laundry' | 'bench' | 'carHood' | 'post';
export type FgOpts = {
	/** distance from the lens (m); default per kind */
	d?: number;
	/** frame position: x -1 (left edge) .. 1 (right edge), y -1 (bottom) .. 1 (top); default per kind */
	x?: number; y?: number;
	/** extra yaw (rad), roll (rad, branches / laundry tilt), scale */
	yaw?: number; roll?: number; s?: number;
	/** colour override (e.g. a darker silhouette) */
	color?: string;
	/** seed for variations (branch shape, laundry colours, car colour) */
	seed?: number;
};
const DEF: Record<FgKind, {d: number; x: number; y: number}> = {
	fence: {d: 1.0, x: 0, y: 0}, branch: {d: 1.6, x: 0.85, y: 0.85}, lamp: {d: 2.6, x: -0.78, y: 0}, laundry: {d: 3.2, x: 0, y: 0.75},
	bench: {d: 2.2, x: 0.55, y: -1}, carHood: {d: 1.7, x: 0, y: -1}, post: {d: 1.3, x: 0.82, y: 0},
};
const INK = '#241a26';

// ---------- painted cards ----------
function chainLinkCanvas() {
	const S = 512, cell = 64;
	const [c, x] = canvas(S, S);
	x.clearRect(0, 0, S, S);
	x.lineCap = 'round';
	// two passes: dark ink wire, then a thin lit edge on top so it reads as galvanised steel against both sky and wall
	for (const [col, w, off] of [[INK, 7, 0], ['#b9b6c4', 2.6, -1.2]] as [string, number, number][]) {
		x.strokeStyle = col; x.lineWidth = w;
		for (let k = -S; k < S * 2; k += cell) {
			// zig-zag wires (each wire bends at every crossing)
			x.beginPath();
			for (let yy = 0; yy <= S; yy += cell / 2) { const xx = k + ((yy / (cell / 2)) % 2) * cell / 2; x.lineTo(xx + off, yy + off); }
			x.stroke();
			x.beginPath();
			for (let yy = 0; yy <= S; yy += cell / 2) { const xx = k + cell / 2 - ((yy / (cell / 2)) % 2) * cell / 2; x.lineTo(xx + off, yy + off); }
			x.stroke();
		}
	}
	const t = tex(c);
	return t;
}
function leafCard(seed: number, w = 768, h = 768) {
	const [c, x] = canvas(w, h);
	const r = rng(seed);
	x.clearRect(0, 0, w, h);
	// a twig from the top-right corner with clusters of leaves; two tones (lit / shade) + ink outline + midrib
	const twig: [number, number][] = [];
	let px = w * 0.98, py = h * 0.02, a = Math.PI * 0.78;
	for (let i = 0; i < 14; i++) { twig.push([px, py]); a += (r() - 0.5) * 0.35; px += Math.cos(a) * w * 0.06; py += Math.sin(a) * h * 0.06; }
	x.strokeStyle = INK; x.lineWidth = 16; x.lineCap = 'round'; x.lineJoin = 'round';
	x.beginPath(); twig.forEach(([u, v], i) => (i ? x.lineTo(u, v) : x.moveTo(u, v))); x.stroke();
	x.strokeStyle = '#5a4436'; x.lineWidth = 9; x.stroke();
	const leaves: [number, number, number, number][] = [];
	twig.forEach(([u, v], i) => { if (i < 2) return; const n = 2 + Math.floor(r() * 3); for (let k = 0; k < n; k++) leaves.push([u + (r() - 0.5) * 90, v + (r() - 0.5) * 90, r() * Math.PI * 2, 0.7 + r() * 0.6]); });
	const leaf = (u: number, v: number, ang: number, s: number, fill: string, ink: boolean) => {
		x.save(); x.translate(u, v); x.rotate(ang); x.scale(s, s);
		x.beginPath(); x.moveTo(0, 0); x.bezierCurveTo(26, -30, 70, -26, 96, 0); x.bezierCurveTo(70, 26, 26, 30, 0, 0); x.closePath();
		x.fillStyle = fill; x.fill();
		if (ink) { x.strokeStyle = INK; x.lineWidth = 5 / s; x.stroke(); x.beginPath(); x.moveTo(6, 0); x.quadraticCurveTo(50, -4, 88, 0); x.lineWidth = 2.5 / s; x.stroke(); }
		x.restore();
	};
	for (const [u, v, ang, s] of leaves) {
		const lit = Math.cos(ang - 0.8) > 0.2;
		leaf(u, v, ang, s, lit ? '#6f8f58' : '#45603f', true);
		if (lit) { x.save(); x.translate(u, v); x.rotate(ang); x.scale(s, s); x.beginPath(); x.moveTo(10, -3); x.bezierCurveTo(30, -22, 66, -20, 88, -3); x.closePath(); x.fillStyle = 'rgba(214,226,150,0.55)'; x.fill(); x.restore(); }
	}
	return tex(c, {repeat: false});
}
function laundryCanvas(seed: number) {
	const W = 1024, Hh = 300;
	const [c, x] = canvas(W, Hh);
	const r = rng(seed);
	x.clearRect(0, 0, W, Hh);
	const COLS = ['#e8e2d4', '#c9574a', '#6a93c4', '#e2b84b', '#7fae7a', '#b07aa8', '#3d4a6b', '#f2efe6'];
	// sagging line
	const yAt = (u: number) => 18 + Math.sin((u / W) * Math.PI) * 26;
	let u = 20;
	while (u < W - 60) {
		const k = Math.floor(r() * 3), w = k === 2 ? 150 : 110, h = k === 1 ? 210 : 150, y0 = yAt(u + w / 2);
		const col = COLS[Math.floor(r() * COLS.length)];
		x.beginPath();
		if (k === 0) { x.moveTo(u, y0); x.lineTo(u + w, y0); x.lineTo(u + w + 18, y0 + 34); x.lineTo(u + w - 10, y0 + 44); x.lineTo(u + w - 12, y0 + h); x.lineTo(u + 12, y0 + h); x.lineTo(u + 10, y0 + 44); x.lineTo(u - 18, y0 + 34); }
		else if (k === 1) { x.moveTo(u, y0); x.lineTo(u + w, y0); x.lineTo(u + w + 6, y0 + h); x.lineTo(u + w * 0.56, y0 + h); x.lineTo(u + w / 2, y0 + 60); x.lineTo(u + w * 0.44, y0 + h); x.lineTo(u - 6, y0 + h); }
		else { x.moveTo(u, y0); x.lineTo(u + w, y0 + 4); x.lineTo(u + w - 4, y0 + h * 0.8); x.lineTo(u + 4, y0 + h * 0.84); }
		x.closePath(); x.fillStyle = col; x.fill();
		// fold shadows and hem
		x.save(); x.clip(); x.fillStyle = 'rgba(30,20,50,0.22)'; for (let f = 0; f < 3; f++) { x.beginPath(); const fx = u + w * (0.25 + f * 0.25); x.moveTo(fx, y0 + 10); x.quadraticCurveTo(fx + 12, y0 + h * 0.5, fx - 6, y0 + h); x.lineTo(fx + 12, y0 + h); x.quadraticCurveTo(fx + 20, y0 + h * 0.5, fx + 8, y0 + 10); x.fill(); } x.restore();
		x.strokeStyle = INK; x.lineWidth = 5; x.lineJoin = 'round'; x.stroke();
		// pegs
		x.fillStyle = '#d9c39c'; x.fillRect(u + 8, y0 - 10, 8, 22); x.fillRect(u + w - 16, y0 - 10, 8, 22);
		u += w + 26 + r() * 30;
	}
	x.strokeStyle = INK; x.lineWidth = 4; x.beginPath(); for (let q = 0; q <= W; q += 16) x.lineTo(q, yAt(q)); x.stroke();
	return tex(c, {repeat: false});
}

export class Foreground {
	private pool = new Map<FgKind, THREE.Object3D[]>();
	private req: [FgKind, FgOpts][] = [];
	private used = new Map<FgKind, number>();
	constructor(private scene: THREE.Scene, private a: Assets) {}
	add(kind: FgKind, o: FgOpts) { this.req.push([kind, o]); }
	clear() { for (const list of this.pool.values()) for (const o of list) o.visible = false; this.req.length = 0; this.used.clear(); }
	private get(kind: FgKind, seed: number) {
		const list = this.pool.get(kind) ?? []; this.pool.set(kind, list);
		const i = this.used.get(kind) ?? 0; this.used.set(kind, i + 1);
		if (!list[i]) { const o = this.build(kind, seed); o.visible = false; this.scene.add(o); list[i] = o; }
		return list[i];
	}
	private build(kind: FgKind, seed: number): THREE.Object3D {
		const g = new THREE.Group();
		const card = (t: THREE.Texture, w: number, h: number, col = '#ffffff') => {
			const m = toon(col, {map: t, alphaTest: 0.5, side: THREE.DoubleSide});
			m.userData.celPaint = 0;
			const me = new THREE.Mesh(new THREE.PlaneGeometry(w, h), m); me.layers.set(1); me.castShadow = true; me.receiveShadow = true; return me;
		};
		if (kind === 'fence') {
			const t = chainLinkCanvas(); t.repeat.set(6, 3.6);
			const pane = card(t, 3.2, 1.9, '#9d9aa8'); pane.position.y = 0.95; g.add(pane);
			const steel = toon('#6c6a78', {rim: 0.6, spec: 0.3});
			for (const sx of [-1.6, 1.6]) { const p = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 2.05, 10), steel); p.position.set(sx, 1.0, 0); p.castShadow = true; g.add(p); }
			const rail = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 3.2, 8), steel); rail.rotation.z = Math.PI / 2; rail.position.y = 1.9; g.add(rail);
		} else if (kind === 'branch') {
			const t = leafCard(seed + 3);
			for (let k = 0; k < 3; k++) { const c = card(t, 1.3 - k * 0.2, 1.3 - k * 0.2); c.position.set(-k * 0.35, -k * 0.22, -k * 0.12); c.rotation.z = k * 0.5; g.add(c); }
		} else if (kind === 'laundry') {
			const c = card(laundryCanvas(seed + 1), 4.4, 1.3); c.position.y = -0.62; g.add(c);
		} else if (kind === 'lamp' || kind === 'post') {
			if (kind === 'lamp' && this.a.glb.lamp) { const l = prop(this.a, 'lamp', {h: 6}); g.add(l); }
			else { const p = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.09, 4.2, 12), toon('#3c3a4a', {rim: 0.6})); p.position.y = 2.1; p.castShadow = true; g.add(p);
				// a paper ad taped round the post
				const [c, x] = canvas(256, 256); x.fillStyle = '#efe6d0'; x.fillRect(0, 0, 256, 256); x.fillStyle = INK; x.font = '900 46px Montserrat'; x.textAlign = 'center'; x.fillText('FOR RENT', 128, 80, 236); x.font = '700 26px Montserrat'; x.fillText('1 bedroom', 128, 130);
				for (let i = 0; i < 7; i++) { x.save(); x.translate(20 + i * 34, 200); x.rotate(Math.PI / 2); x.font = '600 18px Montserrat'; x.fillText('555-41', 0, 0); x.restore(); }
				const ad = new THREE.Mesh(new THREE.CylinderGeometry(0.095, 0.095, 0.3, 16, 1, true, -1.2, 2.4), toon('#ffffff', {map: tex(c, {repeat: false})})); ad.position.y = 1.55; g.add(ad); }
		} else if (kind === 'bench') {
			if (this.a.glb.bench) g.add(prop(this.a, 'bench', {h: 0.85, toon: {recolor: {Wood: '#9c6a44'}}}));
		} else if (kind === 'carHood') {
			const cols = ['#c9574a', '#3d6fb6', '#e8e1d0', '#5c8f6a'];
			if (this.a.glb.car) { const c = prop(this.a, 'car', {h: 1.45, toon: {recolor: {'Material.001': cols[seed % cols.length]}}}); const sz = (c as any).size as THREE.Vector3; if (sz && sz.x > sz.z) c.rotation.y = Math.PI / 2; g.add(c); }
		}
		g.userData.fgKind = kind;
		return g;
	}
	/** place this frame's requests for the current camera */
	resolve(cam: THREE.PerspectiveCamera) {
		if (!this.req.length) return;
		cam.updateMatrixWorld(true);
		const f = cam.getWorldDirection(new THREE.Vector3());
		const right = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 0).normalize();
		const up = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1).normalize();
		const th = Math.tan((cam.fov * Math.PI) / 360);
		for (const [kind, o] of this.req) {
			const D = DEF[kind]; const d = o.d ?? D.d; const sx = o.x ?? D.x, sy = o.y ?? D.y;
			const obj = this.get(kind, o.seed ?? 1); obj.visible = true;
			const hw = th * d * cam.aspect, hh = th * d;
			const p = cam.position.clone().addScaledVector(f, d).addScaledVector(right, sx * hw).addScaledVector(up, sy * hh);
			const yawCam = Math.atan2(-f.x, -f.z);          // object +z faces the camera
			obj.scale.setScalar(o.s ?? 1);
			obj.rotation.set(0, 0, 0);
			if (kind === 'fence') {
				// stand on the ground, panel square to the lens
				obj.position.set(p.x, 0, p.z); obj.rotation.y = yawCam + (o.yaw ?? 0);
			} else if (kind === 'lamp' || kind === 'post' || kind === 'bench' || kind === 'carHood') {
				obj.position.set(p.x, 0, p.z); obj.rotation.y = yawCam + (o.yaw ?? (kind === 'bench' ? 0.35 : kind === 'carHood' ? Math.PI / 2 : 0));
				if (kind === 'carHood') { obj.position.addScaledVector(f.clone().setY(0).normalize(), 1.2 * (o.s ?? 1)); }
			} else {
				// hanging cards (branch, laundry): at the frame point, facing the lens, rolled
				obj.position.copy(p); obj.quaternion.copy(cam.quaternion); obj.rotateZ(o.roll ?? 0); if (o.yaw) obj.rotateY(o.yaw);
			}
			if (o.color) obj.traverse((m: any) => { if (m.isMesh && m.material?.color && !m.userData.fgCol) { m.material = m.material.clone(); m.material.color.set(o.color); m.userData.fgCol = true; } });
			obj.updateMatrixWorld(true);
		}
	}
}
void shade; void V;
