// Живые реквизиты фильма: собака, костюм хот-дога, капельница на колёсиках, рисованная толпа копий в тумане,
// купюры с купоном. Создаются один раз на сцене и прячутся каждый кадр (обёртка st.reset); шот показывает нужное.
import * as THREE from 'three';
import type {Stage} from '../engine/stage';
import type {Char} from '../engine/char';
import {toon, V} from '../engine/core';
import {canvas, tex, rng} from '../kit/location';

const PI = Math.PI;
type Rig = {dog: Dog; hot: THREE.Group[]; iv: THREE.Group; crowd: THREE.Mesh[]; cash: THREE.Group; seagull: THREE.Group; binoc: THREE.Group; ybox: THREE.Group; press: THREE.Group[]; all: THREE.Object3D[]};
type Dog = {g: THREE.Group; legs: THREE.Group[]; tail: THREE.Group; head: THREE.Group; tongue: THREE.Mesh; ears: THREE.Mesh[]};

function mk(geo: THREE.BufferGeometry, col: string, p: number[] = [0, 0, 0], s: number[] = [1, 1, 1]) {
	const m = new THREE.Mesh(geo, toon(col)); m.position.set(p[0], p[1], p[2]); m.scale.set(s[0], s[1], s[2]); m.castShadow = true; m.receiveShadow = true; return m;
}
function buildDog(): Dog {
	// r4: an organic ginger mutt (reviewer: the boxy dog read as a placeholder): overlapping soft volumes for chest, belly and hips,
	// a neck, a round head with a white muzzle, big eyes with highlights, floppy ears, two-segment legs with paws, a curled bushy tail
	const g = new THREE.Group(); const C = '#e0883a', W = '#fff4e4', D = '#9a4a22', K = '#1a1420';
	const S = (r: number, col: string, p: number[], sc: number[] = [1, 1, 1], seg = 18) => mk(new THREE.SphereGeometry(r, seg, Math.round(seg * 0.75)), col, p, sc);
	const body = new THREE.Group(); g.add(body);
	body.add(S(0.2, C, [0.16, 0.47, 0], [1.15, 1.0, 0.95]));        // грудь
	body.add(S(0.17, C, [-0.04, 0.45, 0], [1.4, 0.92, 0.9]));       // живот
	body.add(S(0.18, C, [-0.24, 0.47, 0], [1.05, 1.0, 0.95]));      // круп
	body.add(S(0.14, W, [0.27, 0.42, 0], [0.9, 1.15, 0.95]));       // белая грудка
	body.add(S(0.12, D, [-0.06, 0.6, 0], [1.6, 0.35, 0.8]));        // тёмная «седловина» на спине
	const neck = mk(new THREE.CapsuleGeometry(0.1, 0.12, 6, 14), C, [0.3, 0.6, 0]); neck.rotation.z = -0.7; g.add(neck);
	const head = new THREE.Group(); head.position.set(0.4, 0.72, 0); g.add(head);
	head.add(S(0.15, C, [0, 0, 0], [1.05, 0.98, 0.98], 22));
	head.add(S(0.085, W, [0.12, -0.05, 0], [1.35, 0.85, 1.0]));     // морда
	head.add(S(0.035, K, [0.235, -0.02, 0], [1, 0.85, 1.2]));        // нос
	for (const s2 of [-1, 1]) {
		head.add(S(0.038, '#ffffff', [0.105, 0.04, s2 * 0.075], [0.7, 1.1, 1]));   // белок
		head.add(S(0.024, K, [0.128, 0.04, s2 * 0.078], [0.7, 1, 1]));            // зрачок
		head.add(S(0.008, '#ffffff', [0.142, 0.052, s2 * 0.07]));                // блик
		const br = mk(new THREE.CapsuleGeometry(0.008, 0.035, 4, 6), D, [0.11, 0.095, s2 * 0.075]); br.rotation.x = PI / 2; br.rotation.y = s2 * 0.3; head.add(br);  // бровь
	}
	const ears: THREE.Mesh[] = [];
	for (const s2 of [-1, 1]) { const e = S(0.075, D, [-0.03, 0.06, s2 * 0.13], [0.65, 1.25, 0.28]); e.geometry.translate(0, -0.06, 0); e.rotation.x = s2 * 0.35; head.add(e); ears.push(e); }
	const tongue = S(0.04, '#ff6a8a', [0.17, -0.1, 0], [0.8, 0.25, 0.9]); head.add(tongue);
	const legs: THREE.Group[] = [];
	for (const [x, z] of [[0.2, 0.1], [0.2, -0.1], [-0.25, 0.1], [-0.25, -0.1]]) {
		const l = new THREE.Group(); l.position.set(x, 0.44, z);
		l.add(S(0.075, C, [0, -0.02, 0], [1.1, 1.3, 1]));
		l.add(mk(new THREE.CapsuleGeometry(0.05, 0.16, 6, 10), C, [0, -0.15, 0]));
		const low = new THREE.Group(); low.position.set(0, -0.25, 0); l.add(low); low.name = 'low';
		low.add(mk(new THREE.CapsuleGeometry(0.038, 0.1, 6, 10), C, [0, -0.06, 0]));
		low.add(S(0.05, W, [0.025, -0.15, 0], [1.4, 0.75, 1.1]));
		g.add(l); legs.push(l);
	}
	const tail = new THREE.Group(); tail.position.set(-0.4, 0.55, 0); g.add(tail);
	let prev = tail; for (let i = 0; i < 4; i++) { const seg = new THREE.Group(); seg.position.set(0, i ? 0.09 : 0, 0); seg.rotation.z = i ? 0.35 : 0; prev.add(seg); seg.add(S(0.05 - i * 0.004, i === 3 ? W : C, [0, 0.05, 0], [1, 1.4, 1])); prev = seg; }
	tail.rotation.z = -0.8;
	g.visible = false; return {g, legs, tail, head, tongue, ears};
}
/** рисованный силуэт бегущей копии (шаровая голова + тело), n фигур в ряд на одном листе */
function crowdTex(seed: number, col: string) {
	const [c, x] = canvas(1024, 512); const r = rng(seed); x.clearRect(0, 0, 1024, 512);
	for (let i = 0; i < 5; i++) {
		const cx = 100 + i * 200 + (r() - 0.5) * 40, by = 480, sc = 0.8 + r() * 0.3; const ph = r() * 6.28;
		x.fillStyle = col; x.strokeStyle = col; x.lineCap = 'round'; x.lineWidth = 34 * sc;
		const hip = [cx, by - 190 * sc], neck = [cx + 18 * sc, by - 330 * sc];
		x.beginPath(); x.moveTo(hip[0], hip[1]); x.lineTo(neck[0], neck[1]); x.stroke();
		for (const s of [1, -1]) { const a = Math.sin(ph) * 0.7 * s; x.lineWidth = 26 * sc; x.beginPath(); x.moveTo(hip[0], hip[1]); x.lineTo(hip[0] + Math.sin(a) * 90 * sc, hip[1] + Math.cos(a) * 95 * sc); x.lineTo(hip[0] + Math.sin(a) * 90 * sc - 30 * sc * s, by); x.stroke();
			x.lineWidth = 20 * sc; x.beginPath(); x.moveTo(neck[0], neck[1] + 15 * sc); x.lineTo(neck[0] - Math.sin(a) * 70 * sc, neck[1] + 80 * sc); x.lineTo(neck[0] - Math.sin(a) * 70 * sc + 40 * sc * s, neck[1] + 40 * sc); x.stroke(); }
		x.beginPath(); x.arc(neck[0] + 6 * sc, neck[1] - 62 * sc, 66 * sc, 0, 7); x.fill();
		// раскрытый в крике рот — светлым
		x.fillStyle = 'rgba(255,240,240,0.55)'; x.beginPath(); x.ellipse(neck[0] + 20 * sc, neck[1] - 45 * sc, 14 * sc, 18 * sc, 0, 0, 7); x.fill();
	}
	return tex(c, {repeat: false});
}
function cashGroup() {
	const g = new THREE.Group(); const [c, x] = canvas(256, 120); x.fillStyle = '#9ad8a0'; x.fillRect(0, 0, 256, 120); x.strokeStyle = '#2f6a3a'; x.lineWidth = 6; x.strokeRect(6, 6, 244, 108);
	x.fillStyle = '#2f6a3a'; x.font = '900 58px Montserrat'; x.textAlign = 'center'; x.fillText('$1', 128, 82); const t = tex(c, {repeat: false});
	for (let i = 0; i < 4; i++) { const m = new THREE.Mesh(new THREE.PlaneGeometry(0.156, 0.066), toon('#ffffff', {map: i === 0 ? (() => { const [c2, x2] = canvas(256, 120); x2.drawImage(c, 0, 0); x2.fillStyle = '#9ad8a0'; x2.fillRect(70, 20, 120, 80); x2.fillStyle = '#2f6a3a'; x2.font = '900 58px Montserrat'; x2.textAlign = 'center'; x2.fillText('$10', 128, 82); return tex(c2, {repeat: false}); })() : t, side: THREE.DoubleSide})); m.rotation.x = -PI / 2; m.position.set(i * 0.03, 0.002 * i, i * 0.012); m.rotation.z = (i - 1.5) * 0.15; g.add(m); }
	const [cc, cx] = canvas(256, 128); cx.fillStyle = '#fff6c8'; cx.fillRect(0, 0, 256, 128); cx.setLineDash([10, 8]); cx.strokeStyle = '#c0302a'; cx.lineWidth = 6; cx.strokeRect(6, 6, 244, 116);
	cx.fillStyle = '#c0302a'; cx.font = '900 40px Montserrat'; cx.textAlign = 'center'; cx.fillText('10% OFF', 128, 60); cx.font = '600 22px Montserrat'; cx.fillText('ONE PAIR ONLY', 128, 95);
	const cp = new THREE.Mesh(new THREE.PlaneGeometry(0.21, 0.105), toon('#ffffff', {map: tex(cc, {repeat: false}), side: THREE.DoubleSide})); cp.rotation.x = -PI / 2; cp.position.set(0.2, 0.01, 0.02); cp.rotation.z = 0.2; g.add(cp);
	g.visible = false; return g;
}
function seagull() {
	const g = new THREE.Group(); const W = '#f6f4ee', G = '#9aa0b8';
	const b = mk(new THREE.CapsuleGeometry(0.08, 0.22, 6, 10), W); b.rotation.z = PI / 2; g.add(b);
	g.add(mk(new THREE.SphereGeometry(0.07, 10, 8), W, [0.17, 0.05, 0]));
	const bk = mk(new THREE.ConeGeometry(0.025, 0.09, 6), '#ffb02a', [0.26, 0.04, 0]); bk.rotation.z = -PI / 2; g.add(bk);
	// r3: real swept wings (tapered, grey tip) instead of flat boxes; tail fan
	const wingGeo = (pts: number[][]) => { const sh = new THREE.Shape(); sh.moveTo(pts[0][0], pts[0][1]); for (const q of pts.slice(1)) sh.lineTo(q[0], q[1]); const gg = new THREE.ExtrudeGeometry(sh, {depth: 0.012, bevelEnabled: false}); gg.rotateX(PI / 2); gg.translate(0, 0.006, 0); return gg; };
	const WG = wingGeo([[0.09, 0], [-0.07, 0], [-0.13, 0.22], [-0.2, 0.46], [-0.1, 0.44], [0.0, 0.26], [0.06, 0.1]]);
	const TG = wingGeo([[-0.12, 0.3], [-0.2, 0.46], [-0.1, 0.44], [-0.04, 0.34]]);
	for (const s of [-1, 1]) {
		const w = new THREE.Group(); w.position.set(0, 0.05, s * 0.05);
		const wm = mk(WG, W); const tip = mk(TG, '#3a3a48'); tip.position.y = 0.002;
		for (const m of [wm, tip]) (m.material as any).side = THREE.DoubleSide;
		if (s < 0) { wm.scale.z = -1; tip.scale.z = -1; }
		w.add(wm, tip); w.name = 'w' + s; g.add(w);
	}
	const tail = mk(wingGeo([[-0.12, -0.06], [-0.3, -0.1], [-0.3, 0.1], [-0.12, 0.06]]), G); tail.position.y = 0.02; g.add(tail);
	g.add(mk(new THREE.SphereGeometry(0.015, 6, 6), '#1a1420', [0.21, 0.08, 0.05]));
	g.visible = false; return g;
}
function binoculars() {
	const g = new THREE.Group(); for (const s of [-1, 1]) { const t = mk(new THREE.CylinderGeometry(0.03, 0.035, 0.12, 10), '#2a2a33', [0, 0, s * 0.04]); t.rotation.z = PI / 2; g.add(t); }
	g.add(mk(new THREE.BoxGeometry(0.05, 0.03, 0.04), '#3a3a44')); g.visible = false; return g;
}
export function rig(st: Stage): Rig {
	const s = st as any; if (s.__ekRig) return s.__ekRig as Rig;
	const dog = buildDog(); st.scene.add(dog.g);
	const hot: THREE.Group[] = [];
	{ // r4: hot-dog costume WORN on the body: the sausage is a padded suit from the hips to above the head, the face pokes out of
		// an opening at the front; the bun halves hug it at the sides (behind the arms' swing), mustard zigzag down the front of the hood
		const g = new THREE.Group();
		const sau = mk(new THREE.CapsuleGeometry(0.25, 0.85, 8, 18), '#d0503a', [0, 1.58, -0.16], [1.05, 1, 0.82]); g.add(sau);
		for (const s2 of [-1, 1]) { const bun = mk(new THREE.CapsuleGeometry(0.15, 0.8, 6, 16), '#e8b86a', [s2 * 0.3, 1.5, -0.2], [0.7, 1, 1.1]); bun.rotation.z = s2 * 0.06; g.add(bun); }
		const pts: THREE.Vector3[] = []; for (let i = 0; i <= 10; i++) pts.push(new THREE.Vector3((i % 2 ? 0.08 : -0.08), 1.92 + i * 0.022, 0.02 - i * 0.012));
		g.add(new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 50, 0.02, 6), toon('#ffd23a')));
		g.visible = false; st.scene.add(g); hot.push(g);
	}
	const iv = new THREE.Group();
	{ iv.add(mk(new THREE.CylinderGeometry(0.015, 0.015, 1.9, 8), '#c9cfdc', [0, 1.0, 0])); iv.add(mk(new THREE.BoxGeometry(0.3, 0.02, 0.02), '#c9cfdc', [0, 1.92, 0]));
		const bag = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.22, 0.05), toon('#d8f0ff', {transparent: true, opacity: 0.8})); bag.position.set(0.12, 1.78, 0); iv.add(bag);
		for (let i = 0; i < 5; i++) { const a = (i / 5) * PI * 2; iv.add(mk(new THREE.BoxGeometry(0.22, 0.02, 0.02), '#c9cfdc', [Math.cos(a) * 0.11, 0.07, Math.sin(a) * 0.11])); iv.children[iv.children.length - 1].rotation.y = -a; iv.add(mk(new THREE.SphereGeometry(0.03, 8, 6), '#2a2a33', [Math.cos(a) * 0.22, 0.03, Math.sin(a) * 0.22])); }
		iv.visible = false; st.scene.add(iv); }
	const crowd: THREE.Mesh[] = [];
	const tx = [crowdTex(3, '#b88aa0'), crowdTex(7, '#a87a96'), crowdTex(11, '#c49aaa')];
	for (let i = 0; i < 70; i++) { const m = new THREE.Mesh(new THREE.PlaneGeometry(4.2, 2.1), new THREE.MeshBasicMaterial({map: tx[i % 3], transparent: true, depthWrite: false, fog: true})); m.visible = false; m.renderOrder = -1; m.layers.set(1); st.scene.add(m); crowd.push(m); }
	const cash = cashGroup(); st.scene.add(cash);
	const gull = seagull(); st.scene.add(gull);
	const binoc = binoculars(); st.scene.add(binoc);
	const ybox = new THREE.Group(); { const m = new THREE.Mesh(new THREE.BoxGeometry(0.6, 0.26, 0.44), toon('#ffd23a')); m.castShadow = true; ybox.add(m); const lid = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.05, 0.46), toon('#ffe46a')); lid.position.y = 0.13; ybox.add(lid); const st2 = new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.06, 0.3), toon('#e8a82a')); st2.position.set(-0.31, 0, 0); ybox.add(st2); ybox.visible = false; st.scene.add(ybox); }
	const press = pressKit(); for (const g of press) st.scene.add(g);
	const r: Rig = {dog, hot, iv, crowd, cash, seagull: gull, binoc, ybox, press, all: [dog.g, ...hot, iv, ...crowd, cash, gull, binoc, ybox, ...press]};
	const reset0 = st.reset.bind(st); st.reset = () => { reset0(); for (const o of r.all) o.visible = false; };
	s.__ekRig = r; return r;
}
/** собака бежит/стоит: p — лапы на земле, yaw — куда смотрит нос (0 = +x), t — время цикла, run 0..1 */
export function dog(st: Stage, p: number[], yaw: number, t: number, run = 1, o: {s?: number; lift?: number} = {}) {
	const d = rig(st).dog; const g = d.g; g.visible = true; const sc = o.s ?? 1;
	const ph = t * 11 * run; const hop = run * Math.abs(Math.sin(ph)) * 0.08;
	g.position.set(p[0], p[1] + hop + (o.lift ?? 0), p[2]); g.rotation.set(0, yaw, run * Math.sin(ph * 2) * 0.05); g.scale.setScalar(sc);
	d.legs.forEach((l, i) => { const a = ph + (i < 2 ? 0 : PI) + (i % 2) * 0.5; l.rotation.z = run ? Math.sin(a) * 0.8 * run : 0; const lo = l.getObjectByName('low'); if (lo) lo.rotation.z = run ? (i < 2 ? -1 : 1) * Math.max(0, Math.cos(a)) * 0.9 * run : 0; });
	d.tail.rotation.z = -0.8 + Math.sin(t * 18) * 0.35; d.tail.rotation.x = Math.sin(t * 18) * 0.4;
	d.head.rotation.z = run * Math.sin(ph) * 0.08; d.tongue.position.y = -0.1 - Math.abs(Math.sin(ph)) * 0.02;
	d.ears.forEach((e, i) => { e.rotation.z = run * 0.7 + Math.sin(ph + i) * 0.25 * (0.3 + run); });
	return g;
}
/** костюм хот-дога на персонаже (звать после put) */
export function hotdog(st: Stage, c: Char) {
	const g = rig(st).hot[0]; g.visible = true;
	const pel = c.bones['pelvis']; const pp = pel ? pel.getWorldPosition(new THREE.Vector3()) : c.root.position.clone().add(V(0, 0.95, 0));
	g.position.set(pp.x, pp.y - 0.95 * c.root.scale.y, pp.z); g.quaternion.copy(c.root.quaternion);
	const sp = c.bones['spine_03']; if (sp) { const q = sp.getWorldQuaternion(new THREE.Quaternion()); const e = new THREE.Euler().setFromQuaternion(q, 'YXZ'); g.rotation.set(e.x * 0.6, c.root.rotation.y, e.z * 0.6, 'YXZ'); }
	g.scale.setScalar(c.root.scale.y); return g;
}
/** капельница у правой руки персонажа (едет следом) */
export function ivPole(st: Stage, c: Char, t: number) {
	const g = rig(st).iv; g.visible = true; const h = c.handPos('R'); const yaw = c.root.rotation.y;
	const side = V(-Math.cos(yaw), 0, Math.sin(yaw)).multiplyScalar(-0.12);
	g.position.set(h.x + side.x, 0, h.z + side.z); g.rotation.set(Math.sin(t * 9) * 0.06, yaw, Math.cos(t * 7) * 0.08); return g;
}
/** рисованная толпа копий в тумане: n листов в полосе z0..z1 (мира) вдоль оси x0±w, бегут к +z со скоростью v, листы смотрят в камеру */
export function fogCrowd(st: Stage, o: {x0: number; w: number; z0: number; z1: number; n?: number; v?: number; T: number; y?: number; seed?: number}) {
	const cr = rig(st).crowd; const n = Math.min(cr.length, o.n ?? 50); const r = rng(o.seed ?? 5);
	for (let i = 0; i < n; i++) {
		const m = cr[i]; m.visible = true; const u = r(), z = o.z0 + (o.z1 - o.z0) * u + (o.v ?? 6) * o.T % 3; const x = o.x0 + (r() - 0.5) * 2 * o.w;
		m.position.set(x, (o.y ?? 0) + 1.05 + Math.abs(Math.sin(o.T * 9 + i)) * 0.12, z); m.quaternion.copy(st.cam.quaternion); m.scale.setScalar(0.85 + r() * 0.3);
	}
}
/** чайка: p — центр, flap — фаза взмахов */
export function gull(st: Stage, p: number[], yaw: number, flap: number, s = 1) {
	const g = rig(st).seagull; g.visible = true; g.position.set(p[0], p[1], p[2]); g.rotation.set(0, yaw, Math.sin(flap * 0.5) * 0.1); g.scale.setScalar(s);
	for (const ch of g.children) if (ch.name === 'w1' || ch.name === 'w-1') ch.rotation.x = (ch.name === 'w1' ? 1 : -1) * Math.sin(flap) * 0.8;
	return g;
}
/** r3: reporters' kit: [0] hand microphone with a station cube, [1] notepad with a pen, [2] shoulder TV camera with a red tally light */
function pressKit(): THREE.Group[] {
	const mic = new THREE.Group();
	mic.add(mk(new THREE.CylinderGeometry(0.022, 0.016, 0.22, 10), '#2a2a33', [0, 0.11, 0]));
	mic.add(mk(new THREE.SphereGeometry(0.045, 12, 10), '#9aa0b0', [0, 0.25, 0]));
	mic.add(mk(new THREE.BoxGeometry(0.075, 0.06, 0.075), '#e8503a', [0, 0.17, 0]));
	const pad = new THREE.Group();
	pad.add(mk(new THREE.BoxGeometry(0.11, 0.16, 0.012), '#fff6d8', [0, 0, 0]));
	pad.add(mk(new THREE.BoxGeometry(0.115, 0.02, 0.016), '#e8503a', [0, 0.085, 0]));
	for (let i = 0; i < 4; i++) pad.add(mk(new THREE.BoxGeometry(0.08, 0.006, 0.014), '#7a8aa8', [0, 0.045 - i * 0.028, 0.002]));
	const pen = mk(new THREE.CylinderGeometry(0.006, 0.006, 0.13, 6), '#3a5ad8', [0.07, -0.02, 0.02]); pen.rotation.z = 0.5; pad.add(pen);
	const tv = new THREE.Group();
	tv.add(mk(new THREE.BoxGeometry(0.42, 0.2, 0.16), '#2f3442', [0, 0, 0]));
	const lens = mk(new THREE.CylinderGeometry(0.06, 0.07, 0.18, 14), '#1a1c24', [0.29, 0, 0]); lens.rotation.z = PI / 2; tv.add(lens);
	tv.add(mk(new THREE.CylinderGeometry(0.05, 0.05, 0.01, 14), '#7ad0ff', [0.385, 0, 0]));
	(tv.children[tv.children.length - 1] as THREE.Mesh).rotation.z = PI / 2;
	tv.add(mk(new THREE.BoxGeometry(0.2, 0.05, 0.05), '#14121c', [-0.02, 0.13, 0]));
	tv.add(mk(new THREE.SphereGeometry(0.018, 8, 6), '#ff3030', [0.15, 0.12, 0.06]));
	tv.add(mk(new THREE.BoxGeometry(0.12, 0.08, 0.005), '#ffffff', [-0.05, 0.02, 0.083]));
	for (const g of [mic, pad, tv]) g.visible = false;
	return [mic, pad, tv];
}
/** place one press prop: i = 0 mic, 1 notepad, 2 TV camera; p = position, yaw = facing */
export function press(st: Stage, i: number, p: THREE.Vector3 | number[], yaw: number, tilt = 0) {
	const g = rig(st).press[i]; g.visible = true; const v = p as any; g.position.set(v.x ?? v[0], v.y ?? v[1], v.z ?? v[2]); g.rotation.set(0, yaw, tilt); return g;
}
export function cash(st: Stage, p: number[], yaw = 0, s = 1) { const g = rig(st).cash; g.visible = true; g.position.set(p[0], p[1], p[2]); g.rotation.set(0, yaw, 0); g.scale.setScalar(s); return g; }
export function binocs(st: Stage, c: Char) {
	const g = rig(st).binoc; g.visible = true; const a = c.handPos('L').add(c.handPos('R')).multiplyScalar(0.5); g.position.copy(a); g.rotation.set(0, c.root.rotation.y + PI / 2, 0); return g;
}

/** жёлтая обувная коробка (падает с горки в магазине) */
export function yBox(st: Stage, p: number[], rot: number[]) { const g = rig(st).ybox; g.visible = true; g.position.set(p[0], p[1], p[2]); g.rotation.set(rot[0], rot[1], rot[2]); return g; }
