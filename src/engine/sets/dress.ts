// Set dressing: street court surroundings, tower roof, tower facade (floors 5 and 9), the hero's bedroom.
// Uses Kenney / Quaternius / Poly Pizza models from public/sets (see assets/sources.tsv) plus procedural geometry.
import * as THREE from 'three';
import {GLTFLoader, GLTF} from 'three/examples/jsm/loaders/GLTFLoader.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
import {staticFile} from 'remotion';
import {prop, toon, toonify, noOutline, V} from '../core';
import type {Stage} from '../stage';
import {BLD, ROOM} from '../stage';
import {Batch, waterTank, cityMats} from './city';
import {canvas, tex, rng, grain, shade, wallpaper, gravel, asphalt} from './paint';
import {courtDecal, backboardDecal, streetStrip, roofPaint, wallpaperPainted, floorPlanks, windowView, doorPaint} from './painted';
/** r5: lit painted decal (alpha), no extra procedural paint on top */
export function paintedDecal(t: THREE.Texture, w: number, h: number, order = 1) {
	const m = toon('#ffffff', {map: t, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2});
	m.userData.celPaint = 0;
	const me = new THREE.Mesh(new THREE.PlaneGeometry(w, h), m); me.receiveShadow = true; me.renderOrder = order; me.layers.set(1); return me;
}

type X = Record<string, GLTF>;
const FILES: Record<string, string> = {
	ac: 'sets/ac_unit.glb', roofExit: 'sets/roof_exit.glb', dish: 'sets/dish.glb', dish2: 'sets/dish2.glb', tank2: 'sets/tank2.glb',
	pole: 'sets/roads/electricity-pole.glb', streetLight: 'sets/roads/light-curved.glb', dumpster: 'sets/roads/dumpster.glb', trafficLight: 'sets/roads/traffic-light.glb',
	cone: 'sets/roads/construction-cone.glb', streetSign: 'sets/roads/road-sign-street.glb', barrier: 'sets/roads/construction-barrier.glb',
	awning: 'sets/comm/detail-awning.glb', awningWide: 'sets/comm/detail-awning-wide.glb', parasol: 'sets/comm/detail-parasol-a.glb',
};
const FURN = ['bedSingle', 'desk', 'chairDesk', 'lampSquareTable', 'lampRoundFloor', 'laptop', 'books', 'bookcaseOpen', 'bookcaseOpenLow', 'rugRounded', 'pillow', 'pillowLong',
	'plantSmall1', 'plantSmall2', 'pottedPlant', 'cardboardBoxOpen', 'cardboardBoxClosed', 'speakerSmall', 'sideTableDrawers', 'coatRackStanding', 'bear', 'trashcan', 'radio', 'lampWall', 'cabinetBedDrawer'];
for (const f of FURN) FILES[f] = `sets/furn/${f}.glb`;

export async function loadSetAssets(): Promise<X> {
	const gl = new GLTFLoader();
	const out: X = {};
	await Promise.all(Object.entries(FILES).map(async ([k, f]) => {
		try { out[k] = await gl.loadAsync(staticFile(f)); } catch (e) { console.warn('missing set asset', f); }
	}));
	return out;
}
const P = (x: X, n: string, o: Parameters<typeof prop>[2] = {}) => prop({glb: x, tex: {}}, n, o);
const mesh = (g: THREE.BufferGeometry, m: THREE.Material, p: number[], r: number[] = [0, 0, 0], sh = true) => {
	const o = new THREE.Mesh(g, m);
	o.position.set(p[0], p[1], p[2]);
	o.rotation.set(r[0], r[1], r[2]);
	o.castShadow = sh; o.receiveShadow = true;
	return o;
};
const B = (w: number, h: number, d: number) => new THREE.BoxGeometry(w, h, d);

// ---------- painted decals ----------
export function decal(c: HTMLCanvasElement, w: number, h: number, o: {basic?: boolean; alpha?: boolean; opacity?: number; blend?: THREE.Blending} = {}) {
	const t = tex(c, {repeat: false});
	const m = o.basic
		? new THREE.MeshBasicMaterial({map: t, transparent: true, opacity: o.opacity ?? 1, depthWrite: false, blending: o.blend ?? THREE.NormalBlending, fog: true})
		: toon('#ffffff', {map: t, transparent: !!o.alpha, alphaTest: o.alpha ? 0.35 : 0});
	if (o.alpha && !o.basic) m.transparent = false;
	const me = new THREE.Mesh(new THREE.PlaneGeometry(w, h), m);
	me.receiveShadow = !o.basic;
	return me;
}
export function graffiti(seed: number, word: string, w = 1024, h = 400) {
	const [c, x] = canvas(w, h);
	const r = rng(seed);
	const cols = [['#ff5a8a', '#ffd23f'], ['#3fc1ff', '#ffffff'], ['#7cff6b', '#1b1730'], ['#ff8a3d', '#fff2a8'], ['#b98aff', '#ffe066']];
	const [a, b] = cols[seed % cols.length];
	x.font = `${Math.round(h * 0.62)}px CaveatBrush, Neucha`;
	x.textAlign = 'center'; x.textBaseline = 'middle';
	x.lineJoin = 'round';
	x.save(); x.translate(w / 2, h / 2); x.rotate((r() - 0.5) * 0.15);
	x.lineWidth = h * 0.12; x.strokeStyle = '#1b1730'; x.strokeText(word, 6, 8);
	x.lineWidth = h * 0.07; x.strokeStyle = b; x.strokeText(word, 0, 0);
	const g = x.createLinearGradient(0, -h * 0.3, 0, h * 0.3); g.addColorStop(0, a); g.addColorStop(1, shade(a, -0.35));
	x.fillStyle = g; x.fillText(word, 0, 0);
	x.fillStyle = 'rgba(255,255,255,0.5)';
	for (let i = 0; i < 12; i++) { x.beginPath(); x.arc((r() - 0.5) * w * 0.7, (r() - 0.5) * h * 0.4, 3 + r() * 6, 0, 7); x.fill(); }
	x.restore();
	// drips
	x.strokeStyle = a; x.lineWidth = 5;
	for (let i = 0; i < 6; i++) { const px = w * (0.2 + r() * 0.6), py = h * (0.6 + r() * 0.15); x.beginPath(); x.moveTo(px, py); x.lineTo(px, py + 20 + r() * 60); x.stroke(); }
	return c;
}
export function poster(seed: number, title: string, sub: string, bg: string, fg: string, w = 360, h = 512) {
	const [c, x] = canvas(w, h);
	const r = rng(seed);
	x.fillStyle = bg; x.fillRect(0, 0, w, h);
	x.fillStyle = fg;
	x.beginPath(); x.arc(w * 0.5, h * 0.4, w * 0.3, 0, 7); x.fill();
	x.fillStyle = bg; x.fillRect(w * 0.47, h * 0.4 - w * 0.3, w * 0.06, w * 0.6); x.fillRect(w * 0.2, h * 0.4 - w * 0.03, w * 0.6, w * 0.06);
	x.fillStyle = fg; x.textAlign = 'center';
	x.font = `900 ${Math.round(w * 0.15)}px Montserrat`; x.fillText(title, w / 2, h * 0.8, w * 0.9);
	x.font = `700 ${Math.round(w * 0.07)}px Montserrat`; x.fillText(sub, w / 2, h * 0.9, w * 0.9);
	grain(x, w, h, 18, seed, 1);
	// torn corner + wrinkles
	x.fillStyle = 'rgba(0,0,0,0.12)';
	for (let i = 0; i < 4; i++) x.fillRect(0, r() * h, w, 2);
	return c;
}
function puddleCanvas(seed: number) {
	const S = 256;
	const [c, x] = canvas(S, S);
	const r = rng(seed);
	x.fillStyle = 'rgba(255,255,255,1)';
	x.beginPath();
	for (let i = 0; i < 7; i++) { x.moveTo(S / 2, S / 2); x.ellipse(S * (0.3 + r() * 0.4), S * (0.35 + r() * 0.3), S * (0.12 + r() * 0.16), S * (0.08 + r() * 0.1), r() * 3, 0, 7); }
	x.fill();
	// reflection streaks
	x.globalCompositeOperation = 'source-atop';
	x.fillStyle = 'rgba(160,170,200,0.6)';
	for (let i = 0; i < 4; i++) x.fillRect(0, S * (0.2 + i * 0.18), S, 6);
	return c;
}
function shirtCanvas(kind: number) {
	const S = 128;
	const [c, x] = canvas(S, S);
	x.fillStyle = '#ffffff';
	x.beginPath();
	if (kind === 0) { x.moveTo(30, 8); x.lineTo(98, 8); x.lineTo(124, 36); x.lineTo(104, 50); x.lineTo(96, 42); x.lineTo(96, 122); x.lineTo(32, 122); x.lineTo(32, 42); x.lineTo(24, 50); x.lineTo(4, 36); }
	else if (kind === 1) { x.moveTo(26, 6); x.lineTo(102, 6); x.lineTo(110, 122); x.lineTo(72, 122); x.lineTo(64, 50); x.lineTo(56, 122); x.lineTo(18, 122); }
	else { x.moveTo(14, 6); x.lineTo(114, 6); x.lineTo(114, 110); x.lineTo(14, 116); }
	x.closePath(); x.fill();
	x.fillStyle = 'rgba(0,0,0,0.12)';
	x.fillRect(0, 70, S, 4);
	return c;
}
const LAUNDRY = ['#f2efe6', '#e46a5a', '#6aa3d6', '#f3c84b', '#8bc28a', '#ffffff', '#c47fb8', '#3d4a6b'];
export function laundryLine(grp: THREE.Object3D, a: THREE.Vector3, b: THREE.Vector3, seed: number, sag = 0.18, scale = 1) {
	const r = rng(seed);
	const pts: THREE.Vector3[] = [];
	for (let i = 0; i <= 12; i++) { const t = i / 12; const p = a.clone().lerp(b, t); p.y -= Math.sin(t * Math.PI) * sag; pts.push(p); }
	const cur = new THREE.CatmullRomCurve3(pts);
	grp.add(mesh(new THREE.TubeGeometry(cur, 24, 0.008 * scale, 4), toon('#2b2838'), [0, 0, 0], [0, 0, 0], false));
	const len = a.distanceTo(b);
	let t = 0.08;
	const tx = [shirtCanvas(0), shirtCanvas(1), shirtCanvas(2)].map((cv) => tex(cv, {repeat: false}));
	const dir = b.clone().sub(a).normalize();
	const yaw = Math.atan2(-dir.z, dir.x);
	while (t < 0.92) {
		const k = Math.floor(r() * 3);
		const w = (k === 2 ? 0.55 : 0.45) * scale, h = (k === 1 ? 0.7 : 0.5) * scale;
		const p = cur.getPoint(t);
		const m = new THREE.MeshToonMaterial({color: LAUNDRY[Math.floor(r() * LAUNDRY.length)], map: tx[k], alphaTest: 0.5, side: THREE.DoubleSide});
		const o = mesh(new THREE.PlaneGeometry(w, h), m, [p.x, p.y - h / 2 + 0.02, p.z], [0, yaw, (r() - 0.5) * 0.08]);
		grp.add(o);
		t += (w + 0.08 * scale) / len;
	}
}
export function catenary(grp: THREE.Object3D, a: THREE.Vector3, b: THREE.Vector3, sag: number, r = 0.022, col = '#26222f') {
	const pts: THREE.Vector3[] = [];
	for (let i = 0; i <= 16; i++) { const t = i / 16; const p = a.clone().lerp(b, t); p.y -= 4 * t * (1 - t) * sag; pts.push(p); }
	grp.add(mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 32, r, 4), toon(col), [0, 0, 0], [0, 0, 0], false));
}
export function pigeonAt(st: Stage, grp: THREE.Object3D, p: number[], yaw: number, clipName = 'Idle', t = 0) {
	const src = st.a.glb.pigeon;
	if (!src) return;
	const pg = SkeletonUtils.clone(src.scene);
	toonify(pg);
	pg.traverse((o: any) => { o.frustumCulled = false; });
	pg.updateMatrixWorld(true);
	const bb = new THREE.Box3().setFromObject(pg);
	const k = 0.34 / Math.max(0.001, bb.max.y - bb.min.y);
	pg.scale.multiplyScalar(k);
	pg.position.y = -bb.min.y * k;
	const mix = new THREE.AnimationMixer(pg);
	const c = src.animations.find((a) => a.name.split('|').pop() === clipName) ?? src.animations[0];
	if (c) { const ac = mix.clipAction(c); ac.play(); ac.time = t % c.duration; mix.update(0); }
	const g = new THREE.Group();
	g.add(pg);
	g.position.set(p[0], p[1], p[2]);
	g.rotation.y = yaw;
	grp.add(g);
}
/** world-space paint/plaster grain on a toon material (resolution independent; survives extreme close-ups) */
export function plasterGrain(m: THREE.MeshToonMaterial, amp = 0.06, k = 1) {
	const prev = m.onBeforeCompile;   // keep the cel patch (it used to be overwritten here: the walls lost the cel model)
	m.onBeforeCompile = (s, r) => {
		prev.call(m, s, r);
		s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vWp;').replace('#include <worldpos_vertex>', '#include <worldpos_vertex>\nvWp = (modelMatrix * vec4(transformed,1.)).xyz;');
		s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
varying vec3 vWp;
float hh(vec3 p){ return fract(sin(dot(p, vec3(12.9898,78.233,37.719))) * 43758.5453); }
float vn(vec3 p){ vec3 i = floor(p), f = fract(p); f = f*f*(3.-2.*f);
  return mix(mix(mix(hh(i), hh(i+vec3(1,0,0)), f.x), mix(hh(i+vec3(0,1,0)), hh(i+vec3(1,1,0)), f.x), f.y),
             mix(mix(hh(i+vec3(0,0,1)), hh(i+vec3(1,0,1)), f.x), mix(hh(i+vec3(0,1,1)), hh(i+vec3(1,1,1)), f.x), f.y), f.z); }
float fbm(vec3 p){ float a = .5, s = 0.; for (int i = 0; i < 6; i++){ s += a*vn(p); p *= 2.7; a *= .5; } return s; }`)
			.replace('#include <map_fragment>', `#include <map_fragment>
diffuseColor.rgb *= 1. + (fbm(vWp*${(3 * k).toFixed(2)}) - .5) * ${(amp * 2).toFixed(3)} + (fbm(vWp*${(90 * k).toFixed(2)}) - .5) * ${amp.toFixed(3)};`);
	};
	m.customProgramCacheKey = () => 'cel2-plaster' + amp + k;
	return m;
}

// =====================================================================================
// STREET COURT
// =====================================================================================
export function dressYard(st: Stage, x: X) {
	const y = st.yard;
	const g = new THREE.Group();
	g.name = 'yardDress';
	y.add(g);
	const r = rng(77);
	const b = new Batch();
	// --- sidewalks with kerbs on both long sides and along the far end
	const walkM = toon('#ffffff', {map: (() => { const t = cityMats().mats.walk as THREE.MeshToonMaterial; const m = t.map!.clone(); m.needsUpdate = true; m.repeat.set(1, 1); return m; })()});
	for (const sx of [-1, 1]) {
		const w = 3.0, cx = sx * (9.65 + w / 2);
		const s = mesh(B(w, 0.14, 70), walkM, [cx, 0.07, 6], [0, 0, 0], false);
		(s.material as THREE.MeshToonMaterial).map!.repeat.set(w / 2, 35);
		g.add(s);
		b.box('#bdb6bf', sx * (9.65 + w) , 0.08, 6, 0.22, 0.16, 70);
		// far sidewalk in front of the buildings
		const fw = 3.4, fx = sx * (20.6 + fw / 2);
		g.add(mesh(B(fw, 0.14, 70), walkM, [fx, 0.07, 6], [0, 0, 0], false));
		b.box('#bdb6bf', sx * 20.6, 0.08, 6, 0.22, 0.16, 70);
		// road markings: dashed centre line and parking bays
		for (let z = -28; z < 40; z += 4) b.box('#efe6c8', sx * 16.4, 0.012, z, 0.14, 0.02, 2.0);
		for (let z = -26; z < 40; z += 5.6) b.box('#e9e2d0', sx * 14.2, 0.012, z, 1.6, 0.02, 0.1);
	}
	// end sidewalk behind the back fence + crossing stripes
	g.add(mesh(B(26, 0.14, 3), walkM, [0, 0.07, -18.2], [0, 0, 0], false));
	for (let i = -4; i <= 4; i++) b.box('#efe9dc', i * 1.1, 0.012, -22.5, 0.55, 0.02, 3.4);
	// darker street asphalt between the sidewalks (ground plane is the court surrounding)
	const roadT = asphalt(31, 1024, '#4f4c5a');
	roadT.repeat.set(2, 18);
	for (const sx of [-1, 1]) g.add(mesh(new THREE.PlaneGeometry(8.4, 74).rotateX(-Math.PI / 2), toon('#ffffff', {map: roadT}), [sx * 16.4, 0.004, 6], [0, 0, 0], false));

	// --- parked cars along both kerbs (existing car model, recoloured) + a bus at the far end
	const CARC = ['#d9483b', '#3d6fb6', '#e8e1d0', '#2f3a4a', '#e0a33a', '#5c8f6a', '#9c4f7a'];
	const cars: [number, number, number][] = [[-13.4, -20, 0], [-13.4, -9.5, 1], [-13.4, 16, 2], [-13.4, 26, 3], [13.4, -24, 4], [13.4, -3, 5], [13.4, 7.5, 6], [13.4, 21, 0], [19.2, 33, 3], [-19.2, -30, 5]];
	for (const [cx, cz, ci] of cars) {
		const c = prop(st.a, 'car', {h: 1.45, toon: {recolor: {'Material.001': CARC[ci]}}});
		c.position.set(cx, 0, cz);
		c.rotation.y = (cx < 0 ? 0 : Math.PI) + (r() - 0.5) * 0.06 + Math.PI / 2 * 0;
		g.add(c);
		// fix orientation: the car model's long axis is x; park parallel to the kerb (z)
		const sz = (c as any).size as THREE.Vector3;
		if (sz && sz.x > sz.z) c.rotation.y += Math.PI / 2;
	}
	if (st.a.glb.bus) { const bus = prop(st.a, 'bus', {h: 3.2, toon: {sat: 0.9}}); bus.position.set(-6, 0, -25.5); const sz = (bus as any).size as THREE.Vector3; bus.rotation.y = sz.z > sz.x ? Math.PI / 2 : 0; g.add(bus); }

	// --- trees: re-place the existing low-poly ones in a natural palette with outlines, add more along the sidewalks
	st.yard.children.filter((o) => o.userData.tree).forEach((o) => o.removeFromParent());
	const trees = ['NormalTree_1', 'NormalTree_2', 'NormalTree_3', 'NormalTree_4', 'NormalTree_5'];
	const TP: number[][] = [[-11.6, -9], [-11.6, 3.5], [-11.6, 18.5], [11.6, -14.8], [11.6, 1], [11.6, 17.5], [-21.8, -14], [21.8, 3], [-21.8, 10], [21.8, -18], [-8, -19.8], [8, -19.8]];
	TP.forEach(([tx, tz], i) => {
		const t = prop(st.a, 'trees', {node: trees[i % 5], h: 7 + r() * 2.5, toon: {sat: 0.55, light: 0.95, tint: i % 2 ? '#b9d39a' : '#a9c98c'}});
		t.position.set(tx, 0.14, tz);
		t.rotation.y = i * 1.3;
		// leaf cards would get scribbly ink edges: keep the trunk outlined, leaves line-free
		t.traverse((o) => { const m = (o as THREE.Mesh).material as THREE.Material | THREE.Material[] | undefined; if (m && (Array.isArray(m) ? m : [m]).some((q) => /Leaves/i.test(q.name))) o.layers.set(1); });
		g.add(t);
		// tree pit
		b.box('#5a4a40', tx, 0.15, tz, 1.3, 0.02, 1.3);
	});

	// --- street furniture
	const put = (n: string, p: number[], h: number, yaw = 0, o: any = {}) => { if (!x[n]) return null; const m = P(x, n, {h, toon: o}); m.position.set(p[0], p[1] ?? 0, p[2]); m.rotation.y = yaw; g.add(m); return m; };
	put('dumpster', [-21.6, 0.14, -7], 1.5, Math.PI / 2, {sat: 0.9, tint: '#9fd0a0'}); put('dumpster', [21.7, 0.14, 12.2], 1.5, -Math.PI / 2, {sat: 0.9, tint: '#a8c4e8'});
	put('trafficLight', [-11.2, 0.14, -17.2], 4.6, Math.PI / 2); put('trafficLight', [11.2, 0.14, 30.5], 4.6, -Math.PI / 2);
	put('streetSign', [-10.9, 0.14, -16.6], 2.8, 0); put('cone', [12.6, 0, -15.8], 0.7); put('cone', [12.9, 0, -14.9], 0.7); put('barrier', [14.0, 0, -15.4], 1.0, Math.PI / 2);
	for (const [px, pz] of [[-10.3, 21], [10.3, -17.5], [-10.4, -15.5]]) { const t = prop(st.a, 'trash', {h: 1.0, toon: {sat: 0.9}}); t.position.set(px, 0.14, pz); g.add(t); }
	{ const h2 = prop(st.a, 'hydrant', {h: 0.9}); h2.position.set(12.0, 0.14, -6.5); g.add(h2); }
	// bike rack + bus stop shelter at the far end
	for (let i = 0; i < 5; i++) b.add('#4a4f63', new THREE.TorusGeometry(0.38, 0.03, 5, 12, Math.PI), new THREE.Matrix4().makeTranslation(4.5 + i * 0.7, 0.14, -18.6));
	{
		const sx0 = -6.0, sz0 = -19.1;
		b.box('#3a3f52', sx0 - 1.6, 1.3, sz0, 0.08, 2.6, 0.08); b.box('#3a3f52', sx0 + 1.6, 1.3, sz0, 0.08, 2.6, 0.08);
		b.box('#3a3f52', sx0 - 1.6, 1.3, sz0 - 1.1, 0.08, 2.6, 0.08); b.box('#3a3f52', sx0 + 1.6, 1.3, sz0 - 1.1, 0.08, 2.6, 0.08);
		b.box('#d8483a', sx0, 2.65, sz0 - 0.55, 3.6, 0.14, 1.5);
		b.box('#6d7fa3', sx0, 1.4, sz0 - 1.1, 3.2, 2.2, 0.03);
		b.box('#b5713c', sx0, 0.5, sz0 - 0.9, 2.6, 0.06, 0.4);
		const ad = decal(poster(5, 'RISE', 'SPORTS ACADEMY', '#ffcf3f', '#1b1730', 360, 512), 1.0, 1.42);
		ad.position.set(sx0 + 1.0, 1.4, sz0 - 1.07);
		g.add(ad);
	}
	// newspaper kiosk on the far corner
	{
		b.box('#2f7d5b', 15.8, 1.3, -18.4, 2.8, 2.6, 2.0); b.box('#f2e6c8', 15.8, 2.75, -18.4, 3.2, 0.3, 2.4);
		const s = decal(poster(9, 'NEWS', 'magazines · water', '#2f7d5b', '#fff3d6', 512, 160), 2.6, 0.5); s.position.set(15.8, 2.75, -17.18); g.add(s);
	}

	// --- power poles and sagging wires (over the streets and one span across the court end)
	const poles: THREE.Vector3[][] = [[], []];
	for (const [si, sx] of [[0, -1], [1, 1]] as const) for (const pz of [-30, -6, 18, 42]) {
		const px = sx * 20.9;
		const pl = put('pole', [px, 0.14, pz], 9, sx < 0 ? Math.PI / 2 : -Math.PI / 2, {sat: 0.8});
		if (!pl) { b.cyl('#6b5a4a', px, 4.6, pz, 0.12, 0.16, 9.2, 7); b.box('#4b3f36', px, 8.6, pz, 0.12, 0.12, 2.2); }
		poles[si].push(V(px, 8.6, pz));
	}
	for (const side of poles) for (let i = 0; i + 1 < side.length; i++) for (const dz of [-0.9, 0, 0.9]) {
		const a = side[i].clone().add(V(0, dz === 0 ? 0.25 : 0, dz)), bb = side[i + 1].clone().add(V(0, dz === 0 ? 0.25 : 0, dz));
		catenary(g, a, bb, 0.9 + Math.abs(dz) * 0.2, 0.02);
	}
	catenary(g, V(-20.9, 8.6, -6), V(20.9, 8.6, -6), 1.6, 0.025);
	catenary(g, V(-20.9, 8.1, -6.3), V(20.9, 8.1, -6.3), 1.9, 0.02);
	catenary(g, V(-20.9, 8.6, 18), V(-9, 11.5, 24.6), 0.6, 0.02);
	catenary(g, V(20.9, 8.6, 18), V(9, 13, 24.6), 0.7, 0.02);

	// --- dressing the near building faces that look at the court: graffiti, posters, AC units, laundry, awnings
	const words = ['RISE', 'FLY', 'JUMP', 'HOOPS', '3×3', 'KING'];
	let wi = 0;
	for (const bld of st.nearBld) {
		const bb = new THREE.Box3().setFromObject(bld);
		const c = bb.getCenter(new THREE.Vector3());
		// face toward the court centre (0, 10)
		const dx = 0 - c.x, dz = 8 - c.z;
		let fp: THREE.Vector3, yaw: number, along: THREE.Vector3, span: number;
		if (Math.abs(dx) > Math.abs(dz)) { const sx = Math.sign(dx); fp = V(sx > 0 ? bb.max.x : bb.min.x, 0, c.z); yaw = sx > 0 ? Math.PI / 2 : -Math.PI / 2; along = V(0, 0, 1); span = bb.max.z - bb.min.z; }
		else { const sz = Math.sign(dz); fp = V(c.x, 0, sz > 0 ? bb.max.z : bb.min.z); yaw = sz > 0 ? 0 : Math.PI; along = V(1, 0, 0); span = bb.max.x - bb.min.x; }
		const nrm = V(Math.sin(yaw), 0, Math.cos(yaw));
		const at = (u: number, hgt: number, out: number) => fp.clone().addScaledVector(along, u * span * 0.5).add(V(0, hgt, 0)).addScaledVector(nrm, out);
		// r7: wall-mounted pieces sit on the REAL wall (raycast in from the bounding-box face); the bbox face is in front of recessed bays,
		// which left AC boxes / dishes floating in the air (reviewer: "floating white boxes" at 4.0-4.8 and 58-59.2). null = no wall there.
		bld.updateMatrixWorld(true);
		const wallRay = new THREE.Raycaster();
		const onWall = (u: number, hgt: number, out: number) => {
			const o = at(u, hgt, 1.0); wallRay.set(o, nrm.clone().negate()); wallRay.far = 8;
			const hit = wallRay.intersectObject(bld, true)[0]; if (!hit) return null;
			return hit.point.clone().addScaledVector(nrm, out);
		};
		const H = bb.max.y;
		// r5: painted street level (inked brick patches, grime, shop sign, drainpipe, posters, tag)
		{ const sw = Math.min(span * 0.92, 30); const ss = paintedDecal(streetStrip(wi * 17 + 5, sw), sw, 4.2); ss.position.copy(at(0, 2.1, 0.07)); ss.rotation.y = yaw; g.add(ss); }
		// graffiti band at street level
		const gr = decal(graffiti(wi + 3, words[wi % words.length]), 3.2, 1.25, {alpha: true});
		gr.position.copy(at((r() - 0.5) * 0.6, 1.1, 0.12)); gr.rotation.y = yaw; g.add(gr); wi++;
		// a few posters
		for (let k = 0; k < 3; k++) {
			const pc = poster(wi * 7 + k, ['CONCERT', 'FOR RENT', '3×3', 'CLUB'][k % 4], ['Saturday 7 PM', 'call 555…', 'street tournament', 'robotics'][k % 4], ['#f4e3c1', '#ffffff', '#ff7a4d', '#7fc8f8'][k % 4], '#1b1730');
			const p = decal(pc, 0.55, 0.78);
			p.position.copy(at(-0.35 + k * 0.12 + (r() - 0.5) * 0.05, 1.5 + (r() - 0.5) * 0.3, 0.13)); p.rotation.set(0, yaw, (r() - 0.5) * 0.12); g.add(p);
		}
		// AC units and satellite dishes scattered on upper floors
		for (let k = 0; k < 5; k++) {
			const hy = 4 + r() * (H - 7);
			const w = onWall((r() - 0.5) * 0.8, hy, 0.25);
			if (x.ac && w) { const a = P(x, 'ac', {h: 0.62, toon: {sat: 0.4}}); a.position.copy(w); a.rotation.y = yaw; g.add(a); }
		}
		if (x.dish && r() < 0.8) { const w = onWall((r() - 0.5) * 0.8, 5 + r() * (H - 8), 0.3); if (w) { const d = P(x, 'dish', {h: 0.7}); d.position.copy(w); d.rotation.y = yaw + 0.6; g.add(d); } }
		// laundry strung out of a window
		if (r() < 0.7) { const u0 = (r() - 0.5) * 0.5, hy = 6 + r() * Math.max(1, H - 10); laundryLine(g, at(u0, hy, 0.1), at(u0 + 0.18, hy - 0.1, 1.6), wi * 13, 0.12); }
		// awnings over shop doors
		if (x.awningWide && r() < 0.75) { const aw = P(x, 'awningWide', {h: 1.0, toon: {sat: 1.0, tint: ['#ffd0c4', '#c8e6ff', '#fff0b0'][wi % 3]}}); aw.position.copy(at((r() - 0.5) * 0.5, 2.7, 0.55)); aw.rotation.y = yaw; g.add(aw); }
	}

	// --- pigeons on the fence tops / kerb, a couple on the wires' poles
	pigeonAt(st, g, [-9.4, 2.02, -11.5], 0.4, 'Idle', 0.3); pigeonAt(st, g, [-9.4, 2.02, -10.9], 2.4, 'Idle', 1.1);
	pigeonAt(st, g, [10.3, 0.14, 19.5], 1.0, 'Idle', 0.7); pigeonAt(st, g, [10.8, 0.14, 19.9], -1.4, 'Eat', 0.2); pigeonAt(st, g, [-10.6, 0.14, -14.1], 2.0, 'Eat', 0.5);
	g.add(b.build({...cityMats().mats}, {cast: true}));

	// --- r5: painted court surface: worn painted lines, patched asphalt with inked outlines, cracks, skid marks, chalk drawings,
	// stains, leaves and litter, a storm drain (sets/painted.ts). Lit (receives sun, shadows and gobos), line-free (layer 1).
	{
		const wear = paintedDecal(courtDecal(18.6, 32, 104, st.rimPos.z), 18.6, 32);
		wear.rotation.x = -Math.PI / 2; wear.position.set(0, 0.012, 0);
		g.add(wear); st.extras.courtPaint = wear;
		// backboard: scratches, stickers, tag, rust drips, ball smudges (moves with the shaking hoop)
		const h = st.hoop;
		if (h) {
			const bb = paintedDecal(backboardDecal(), 1.8, 1.05, 2);
			const wp = V(st.rimPos.x, Math.max(st.rimPos.y + 0.3, h.boardTop - 0.53), h.boardZ - 0.012);
			bb.position.copy(wp.sub(h.pivot)); bb.rotation.y = Math.PI;
			h.group.add(bb); st.extras.boardPaint = bb;
		}
	}
	// --- puddles (overcast only) and soft warm light pools (sunset only)
	const pud = new THREE.Group(); pud.name = 'puddles';
	const PUD: number[][] = [[-6.8, -4, 2.6], [6.5, 3, 2.0], [-3.5, -12, 3.2], [4.2, 15.5, 2.4], [-11.3, 6.5, 1.6], [11.0, -9, 1.8], [16, 2, 3.4], [-16.5, -12, 3.0], [-2.5, 17.5, 2.6], [7.5, -14.5, 2.2]];
	PUD.forEach(([px, pz, s], i) => {
		// r3: real reflections (sets/wet.ts planar mirror), ripples, dark wet rim
		const m = new THREE.Mesh(new THREE.PlaneGeometry(s * 1.3, s * 0.91), st.wet.material(tex(puddleCanvas(i + 1), {repeat: false})));
		m.rotation.x = -Math.PI / 2; m.rotation.z = r() * 3; m.position.set(px, 0.03 + i * 0.0005, pz); m.layers.set(1);
		pud.add(m);
	});
	pud.visible = st.mood === 'overcast';
	y.add(pud);
	st.extras.puddles = pud;
}

// =====================================================================================
// TOWER FACADE — floor 5 balcony (granny) and floor 9 ledge (pigeon)
// =====================================================================================
export function dressFacade(st: Stage, x: X) {
	const g = new THREE.Group();
	g.name = 'facadeDress';
	st.yard.add(g);
	const fz = BLD.z - BLD.depth / 2;
	const F5 = 4 * BLD.floorH, F9 = 8 * BLD.floorH;
	const metal = toon('#2f2c3d'), conc = toon('#cbbfb2'), concD = toon('#a69a90');
	const r = rng(5);
	// --- floor 5 balcony (slab exists: x 3.3, w 2.6, d 1.2)
	const bx = 3.3, bw = 2.6, bd = 1.2;
	g.add(mesh(B(bw + 0.08, 0.12, 0.1), concD, [bx, F5 - 0.12, fz - bd + 0.02]));                    // slab nose
	g.add(mesh(B(bw, 0.05, 0.05), metal, [bx, F5 + 0.95, fz - bd + 0.09]));                         // top rail
	g.add(mesh(B(bw, 0.03, 0.03), metal, [bx, F5 + 0.12, fz - bd + 0.09]));                         // bottom rail
	for (let i = 0; i <= 20; i++) g.add(mesh(B(0.022, 0.84, 0.022), metal, [bx - bw / 2 + 0.02 + i * (bw - 0.04) / 20, F5 + 0.53, fz - bd + 0.09], [0, 0, 0], false));
	for (const s of [-1, 1]) {
		g.add(mesh(B(0.05, 0.05, bd), metal, [bx + s * (bw / 2 - 0.02), F5 + 0.95, fz - bd / 2 + 0.06]));
		for (let i = 1; i < 7; i++) g.add(mesh(B(0.022, 0.84, 0.022), metal, [bx + s * (bw / 2 - 0.02), F5 + 0.53, fz - bd + 0.09 + i * bd / 7], [0, 0, 0], false));
	}
	// flower boxes hung on the rail with blooms
	for (const s of [-0.62, 0.62]) {
		g.add(mesh(B(0.7, 0.18, 0.2), toon('#b5683c'), [bx + s, F5 + 0.86, fz - bd - 0.02]));
		for (let k = 0; k < 7; k++) {
			const fl = mesh(new THREE.IcosahedronGeometry(0.055 + r() * 0.03, 0), toon(['#ff6f91', '#ffd166', '#f25c54', '#ffffff', '#c77dff'][k % 5]), [bx + s - 0.3 + k * 0.1, F5 + 1.0 + r() * 0.06, fz - bd - 0.02 + (r() - 0.5) * 0.08]);
			g.add(fl);
			g.add(mesh(new THREE.IcosahedronGeometry(0.07, 0), toon('#5f8f4e'), [bx + s - 0.27 + k * 0.1, F5 + 0.96, fz - bd - 0.03]));
		}
	}
	// balcony door + window behind, with frames and curtains
	const winFrame = (cx: number, cy: number, w: number, h: number, curtain: string, lit = 0) => {
		const W = new THREE.Group();
		const glass = toon('#3d4866', {emissive: new THREE.Color('#ffcf8a'), emissiveIntensity: lit});
		W.add(mesh(B(w, h, 0.02), glass, [cx, cy, fz - 0.03], [0, 0, 0], false));
		for (const [ww, hh, ox, oy] of [[w + 0.12, 0.08, 0, h / 2], [w + 0.12, 0.08, 0, -h / 2], [0.08, h, -w / 2, 0], [0.08, h, w / 2, 0], [0.05, h, 0, 0]]) W.add(mesh(B(ww, hh, 0.07), toon('#f3eee4'), [cx + ox, cy + oy, fz - 0.05], [0, 0, 0], false));
		W.add(mesh(B(w + 0.2, 0.06, 0.18), conc, [cx, cy - h / 2 - 0.06, fz - 0.1]));
		const cg = new THREE.PlaneGeometry(w * 0.32, h * 0.92, 10, 1);
		const pos = cg.attributes.position as THREE.BufferAttribute;
		for (let i = 0; i < pos.count; i++) pos.setZ(i, Math.sin(pos.getX(i) * 40) * 0.015);
		cg.computeVertexNormals();
		for (const s of [-1, 1]) W.add(mesh(cg, toon(curtain, {side: THREE.DoubleSide}), [cx + s * w * 0.33, cy, fz - 0.045], [0, 0, 0], false));
		g.add(W);
	};
	winFrame(bx - 0.55, F5 + 1.15, 0.9, 2.1, '#e7c46a', 0.35);
	winFrame(bx + 0.6, F5 + 1.45, 1.0, 1.3, '#f0e6d2', 0.0);
	// laundry rack across the balcony + a stool and a watering bucket
	laundryLine(g, V(bx - bw / 2 + 0.05, F5 + 1.75, fz - bd + 0.25), V(bx + bw / 2 - 0.05, F5 + 1.75, fz - bd + 0.25), 9, 0.06, 0.75);
	for (const s of [-1, 1]) g.add(mesh(B(0.03, 1.75, 0.03), metal, [bx + s * (bw / 2 - 0.05), F5 + 0.88, fz - bd + 0.25], [0, 0, 0], false));
	if (x.pottedPlant) { const pp = P(x, 'pottedPlant', {h: 0.7, toon: {sat: 0.8}}); pp.position.set(bx + 1.05, F5, fz - 0.35); g.add(pp); }
	g.add(mesh(new THREE.CylinderGeometry(0.17, 0.15, 0.42, 10), toon('#d9834a'), [bx - 1.05, F5 + 0.21, fz - 0.3]));
	// neighbouring windows on floor 5: flower box, AC, dish
	if (x.ac) { const a = P(x, 'ac', {h: 0.6, toon: {sat: 0.4}}); a.position.set(bx - 1.95, F5 + 0.35, fz - 0.3); a.rotation.y = Math.PI; g.add(a); }
	if (x.dish) { const d = P(x, 'dish', {h: 0.75}); d.position.set(bx - 2.2, F5 + 2.2, fz - 0.3); d.rotation.y = Math.PI + 0.5; g.add(d); }
	// --- floor 9 ledge (x -3.2, w 1.6, d 0.6): weathered stone, stains, droppings, drain pipe, a window above
	const lx = -3.2, lw = 1.6, ld = 0.6;
	{
		const [c, cx] = canvas(256, 128);
		cx.fillStyle = '#b9ab9c'; cx.fillRect(0, 0, 256, 128);
		grain(cx, 256, 128, 30, 4, 1); grain(cx, 256, 128, 40, 5, 24);
		const rr = rng(8);
		cx.fillStyle = 'rgba(70,60,55,0.35)';
		for (let i = 0; i < 10; i++) { cx.beginPath(); cx.ellipse(rr() * 256, rr() * 128, 8 + rr() * 30, 4 + rr() * 10, 0, 0, 7); cx.fill(); }
		cx.fillStyle = 'rgba(255,255,250,0.9)';
		for (let i = 0; i < 14; i++) { cx.beginPath(); cx.arc(rr() * 256, rr() * 128, 1.5 + rr() * 3, 0, 7); cx.fill(); }
		const lm = toon('#ffffff', {map: tex(c, {repeat: false})});
		(st.extras.ledge9 as THREE.Mesh).material = lm;
		// streaks below the ledge
		const [c2, x2] = canvas(128, 256);
		const gg = x2.createLinearGradient(0, 0, 0, 256); gg.addColorStop(0, 'rgba(60,50,45,0.55)'); gg.addColorStop(1, 'rgba(60,50,45,0)');
		x2.fillStyle = gg; for (let i = 0; i < 9; i++) x2.fillRect(rr() * 120, 0, 3 + rr() * 8, 80 + rr() * 170);
		const sd = decal(c2, lw * 0.9, 1.6, {basic: true, opacity: 0.8});
		sd.position.set(lx, F9 - 0.95, fz - 0.015); sd.rotation.y = Math.PI; g.add(sd);
	}
	g.add(mesh(B(lw + 0.1, 0.06, ld + 0.04), concD, [lx, F9 - 0.17, fz - ld / 2 + 0.05]));
	// corbels under the ledge
	for (const s of [-0.55, 0.55]) g.add(mesh(B(0.14, 0.3, ld * 0.8), concD, [lx + s, F9 - 0.32, fz - ld * 0.4]));
	winFrame(lx, F9 + 1.0, 1.0, 1.4, '#7fa6c9', 0.0);
	g.add(mesh(new THREE.CylinderGeometry(0.06, 0.06, 36, 8), toon('#5d5a66'), [lx - 1.25, 18, fz - 0.1]));
	for (let k = 1; k < 12; k++) g.add(mesh(B(0.18, 0.05, 0.16), metal, [lx - 1.25, k * BLD.floorH, fz - 0.08], [0, 0, 0], false));
}

// =====================================================================================
// ROOFTOP of the 12-storey tower
// =====================================================================================
export function dressRoof(st: Stage, x: X) {
	const g = new THREE.Group();
	g.name = 'roofDress';
	st.yard.add(g);
	const RY = BLD.h + 0.5, fz = BLD.z - BLD.depth / 2, bz = BLD.z + BLD.depth / 2, hw = BLD.width / 2 + 0.25;
	const r = rng(12);
	// roofing: gravel + tar seams on top of the existing roof slab
	const gt = roofPaint(); gt.repeat.set(2, 1.2); void gravel;
	const roofM = toon('#ffffff', {map: gt});
	g.add(mesh(B(BLD.width + 0.3, 0.02, BLD.depth + 0.3), roofM, [BLD.x, RY + 0.01, BLD.z], [0, 0, 0], false));
	// parapet on the other three sides (front exists) + coping
	const parM = toon('#9a6b5a'), copM = toon('#d8cfc4');
	(st.extras.parapet as THREE.Mesh).material = parM;
	g.add(mesh(B(BLD.width + 0.5, 0.7, 0.4), parM, [BLD.x, RY + 0.35, bz + 0.05]));
	for (const s of [-1, 1]) g.add(mesh(B(0.4, 0.7, BLD.depth + 0.5), parM, [BLD.x + s * hw, RY + 0.35, BLD.z]));
	g.add(mesh(B(BLD.width + 0.6, 0.08, 0.5), copM, [BLD.x, RY + 0.74, bz + 0.05]));
	for (const s of [-1, 1]) g.add(mesh(B(0.5, 0.08, BLD.depth + 0.6), copM, [BLD.x + s * hw, RY + 0.74, BLD.z]));
	g.add(mesh(B(BLD.width + 0.6, 0.12, 0.06), copM, [BLD.x, RY + 0.64, fz - 0.28]));   // front coping lip (below the hero's feet)
	// cornice band under the roof line
	g.add(mesh(B(BLD.width + 0.9, 0.35, 0.3), copM, [BLD.x, RY - 0.55, fz - 0.35]));
	// stair bulkhead with door
	const bkx = -3.6, bkz = bz - 1.6;
	if (x.roofExit) { const e = P(x, 'roofExit', {h: 2.7, toon: {sat: 0.7, tint: '#f0d8cc'}}); e.position.set(bkx, RY, bkz); e.rotation.y = Math.PI; g.add(e); }
	else g.add(mesh(B(2.4, 2.6, 2.4), toon('#a5786a'), [bkx, RY + 1.3, bkz]));
	// classic wooden water tank on a steel stand
	const b = new Batch();
	waterTank(b, -0.4, RY, bz - 1.7, 1.0);
	// vents, ducts, pipes, skylight, chimney
	for (const [vx, vz] of [[1.2, bz - 0.9], [2.4, bz - 2.2], [-1.9, fz + 1.1]]) { b.cyl('#9aa1ad', vx, RY + 0.35, vz, 0.12, 0.12, 0.7, 10); b.cyl('#7d8492', vx, RY + 0.78, vz, 0.02, 0.28, 0.2, 10); }
	b.box('#a7adb8', 2.2, RY + 0.35, bz - 0.7, 3.6, 0.5, 0.5); b.box('#a7adb8', 0.6, RY + 0.35, bz - 1.7, 0.5, 0.5, 2.5);
	for (let k = 0; k < 6; k++) b.box('#7d8492', 0.6 + k * 0.6, RY + 0.35, bz - 0.7, 0.05, 0.56, 0.56);
	for (let k = 0; k < 4; k++) b.box('#7d8492', 0.6, RY + 0.35, bz - 2.7 + k * 0.6, 0.56, 0.56, 0.05);
	for (const [sx2, sz2] of [[2.2, bz - 0.7], [0.6, bz - 1.7]]) b.box('#6b7280', sx2, RY + 0.09, sz2, 0.2, 0.18, 0.2);
	b.box('#8c94a3', 4.1, RY + 0.55, bz - 0.7, 0.8, 1.1, 0.8);
	b.cyl('#6f7682', -5.0, RY + 0.25, BLD.z, 0.06, 0.06, BLD.depth - 0.6, 6, Math.PI / 2);
	b.cyl('#6f7682', BLD.x, RY + 0.18, bz - 0.35, 0.05, 0.05, BLD.width - 1.2, 6, 0, Math.PI / 2);
	b.box('#c8d4e2', -1.2, RY + 0.35, fz + 1.6, 1.4, 0.4, 1.0); b.box('#7f93b8', -1.2, RY + 0.58, fz + 1.6, 1.2, 0.06, 0.8);
	b.box('#8b4f42', 4.4, RY + 0.9, bz - 2.6, 0.7, 1.8, 0.7); b.box('#d8cfc4', 4.4, RY + 1.85, bz - 2.6, 0.85, 0.1, 0.85);
	// TV antenna masts
	for (const [ax, az, h] of [[-4.6, fz + 0.6, 3.2], [1.0, bz - 0.2, 2.6]]) {
		b.cyl('#3b3a48', ax, RY + h / 2, az, 0.03, 0.03, h, 5);
		for (let k = 0; k < 4; k++) b.box('#3b3a48', ax, RY + h - 0.15 - k * 0.22, az, 0.9 - k * 0.15, 0.025, 0.025, 0.7);
	}
	g.add(b.build({}, {cast: true}));
	if (x.ac) for (const [ax, az, yaw] of [[3.2, bz - 1.9, Math.PI], [-2.2, bz - 0.55, 0], [-2.7, fz + 2.6, Math.PI / 2]]) { const a = P(x, 'ac', {h: 0.85, toon: {sat: 0.4}}); a.position.set(ax, RY, az); a.rotation.y = yaw; g.add(a); }
	if (x.dish2) { const d = P(x, 'dish2', {h: 1.1}); d.position.set(4.6, RY + 0.78, bz - 0.2); d.rotation.y = 2.4; g.add(d); }
	if (x.dish) { const d = P(x, 'dish', {h: 0.8}); d.position.set(-5.2, RY + 0.78, bz - 1.2); d.rotation.y = -2.2; g.add(d); }
	// roof laundry line between the antenna and the tank leg
	laundryLine(g, V(-4.6, RY + 1.7, fz + 0.6), V(-1.2, RY + 1.6, bz - 2.5), 21, 0.12, 0.9);
	// pigeons on the back parapet and the tank stand
	pigeonAt(st, g, [-2.2, RY + 0.78, bz + 0.05], Math.PI, 'Idle', 0.2);
	pigeonAt(st, g, [-1.7, RY + 0.78, bz + 0.05], Math.PI - 0.8, 'Idle', 1.0);
	pigeonAt(st, g, [5.0, RY + 0.78, BLD.z + 1.4], -Math.PI / 2, 'Eat', 0.4);
	pigeonAt(st, g, [2.6, RY + 0.02, BLD.z + 0.9], 0.8, 'Eat', 0.9);
}

// =====================================================================================
// BEDROOM (room origin = ROOM; back wall z = -1.6, side walls x = ±3, ceiling 2.6)
// =====================================================================================
export function dressRoom(st: Stage, x: X) {
	const R = st.room;
	// hide the old placeholder furniture except the bookcase/rug/plant which still read well
	const keepNames = new Set<THREE.Object3D>();
	const g = new THREE.Group();
	g.name = 'roomDress';
	R.add(g);
	const r = rng(41);
	// walls: wallpaper with world-space plaster grain
	const wp = wallpaperPainted(11); void wallpaper;
	wp.repeat.set(3, 1.3);
	// r5: painted plank floor (inked seams, grain, knots, worn path)
	R.children.forEach((o) => { const m = o as THREE.Mesh; const gp = (m.geometry as any)?.parameters; if (m.isMesh && gp && gp.width === 6 && gp.height === 6 && Math.abs(m.rotation.x + Math.PI / 2) < 1e-3) { const ft = floorPlanks(13); ft.repeat.set(3, 3); m.material = toon('#ffffff', {map: ft}); m.receiveShadow = true; } });
	const wallM = plasterGrain(toon('#ffffff', {map: wp}), 0.09);
	R.children.forEach((o) => { if ((o as THREE.Mesh).isMesh && (o as THREE.Mesh).geometry.type === 'PlaneGeometry') { const m = o as THREE.Mesh; const gp = (m.geometry as THREE.PlaneGeometry).parameters; if (gp.height === 2.6) m.material = wallM; } });
	// front wall (behind the cameras) so reverse/wide shots never see the void
	g.add(mesh(new THREE.PlaneGeometry(6, 2.6), wallM, [0, 1.3, 3.2], [0, Math.PI, 0], false));
	// skirting + crown moulding
	const trimM = toon('#f2ebe0');
	g.add(mesh(B(6, 0.14, 0.04), trimM, [0, 0.07, -1.58])); g.add(mesh(B(6, 0.08, 0.08), trimM, [0, 2.56, -1.56]));
	for (const s of [-1, 1]) { g.add(mesh(B(0.04, 0.14, 6), trimM, [s * 2.98, 0.07, 0])); g.add(mesh(B(0.08, 0.08, 6), trimM, [s * 2.96, 2.56, 0])); }
	// door on the left wall
	{
		const dz = 2.35;
		g.add(mesh(B(0.06, 2.05, 0.9), toon('#c79a6b'), [-2.96, 1.03, dz]));
		{ const df = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 2.05), toon('#ffffff', {map: doorPaint()})); df.position.set(-2.925, 1.03, dz); df.rotation.y = Math.PI / 2; df.receiveShadow = true; g.add(df); }
		for (const [h, oz] of [[2.15, -0.5], [2.15, 0.5]]) g.add(mesh(B(0.08, h, 0.08), trimM, [-2.94, h / 2, dz + oz]));
		g.add(mesh(B(0.08, 0.08, 1.08), trimM, [-2.94, 2.12, dz]));
		g.add(mesh(new THREE.SphereGeometry(0.035, 8, 6), toon('#e8c35a'), [-2.9, 1.0, dz + 0.32]));
		const dp = decal(poster(3, 'KEEP OUT', 'practice!', '#fff7e6', '#d8483a', 360, 260), 0.4, 0.29); dp.position.set(-2.92, 1.55, dz); dp.rotation.y = Math.PI / 2; g.add(dp);
	}
	// window: upgrade frame, sill, curtains and an evening view
	{
		const wx = 1.9, wy = 1.55, ww = 1.3, wh = 1.2;
		const [c, cx] = canvas(512, 512);
		const gr = cx.createLinearGradient(0, 0, 0, 512); gr.addColorStop(0, '#6c6fb8'); gr.addColorStop(0.45, '#e69aa6'); gr.addColorStop(0.8, '#ffc98a'); gr.addColorStop(1, '#ffdca0');
		cx.fillStyle = gr; cx.fillRect(0, 0, 512, 512);
		const rr = rng(4);
		for (let i = 0; i < 9; i++) { cx.fillStyle = 'rgba(255,220,200,0.5)'; cx.beginPath(); cx.ellipse(rr() * 512, 60 + rr() * 160, 60 + rr() * 80, 10 + rr() * 10, 0, 0, 7); cx.fill(); }
		let px = 0;
		while (px < 512) { const bw = 40 + rr() * 70, bh = 120 + rr() * 220; cx.fillStyle = shade('#5b4f7a', (rr() - 0.5) * 0.2); cx.fillRect(px, 512 - bh, bw, bh); for (let yy = 512 - bh + 10; yy < 500; yy += 16) for (let xx = px + 6; xx < px + bw - 8; xx += 12) if (rr() < 0.3) { cx.fillStyle = '#ffd58a'; cx.fillRect(xx, yy, 5, 7); } px += bw + 4; }
		const view = new THREE.Mesh(new THREE.PlaneGeometry(ww * 1.6, wh * 1.6), new THREE.MeshBasicMaterial({map: windowView(4), fog: false})); void c;
		view.position.set(wx, wy, -2.1); view.layers.set(1); g.add(view);
		// old placeholder poster (replaced by shelves) and the solid frame slab behind the window opening
		R.children.forEach((o) => { const m = o as THREE.Mesh; const p = (m.geometry as any)?.parameters; if (!m.isMesh || !p) return; if ((p.width === 0.6 && p.height === 0.84) || (p.width === 1.45 && p.height === 1.35)) m.visible = false; });
		for (const [w2, h2, ox, oy] of [[ww + 0.14, 0.07, 0, wh / 2], [ww + 0.14, 0.07, 0, -wh / 2], [0.07, wh, -ww / 2, 0], [0.07, wh, ww / 2, 0]]) g.add(mesh(B(w2, h2, 0.08), toon('#f4efe6'), [wx + ox, wy + oy, -1.57], [0, 0, 0], false));
		// cut a hole: the old window plane becomes glass (transparent tint)
		R.children.forEach((o) => { const m = o as THREE.Mesh; if (m.isMesh && (m.material as THREE.MeshBasicMaterial).color?.getHexString?.() === 'ffb46a') { m.material = new THREE.MeshBasicMaterial({color: '#ffe6c8', transparent: true, opacity: 0.12, depthWrite: false}); m.layers.set(1); } });
		// the wall behind the window must not hide the view: rebuild back wall around the opening
		R.children.forEach((o) => { const m = o as THREE.Mesh; if (m.isMesh && Math.abs(m.position.z + 1.6) < 0.001 && (m.geometry as any).parameters?.width === 6) { m.visible = false; m.userData.hiddenByDress = true; } });
		const seg = (x0: number, x1: number, y0: number, y1: number) => { const w = x1 - x0, h = y1 - y0; const pg = new THREE.PlaneGeometry(w, h); const uv = pg.attributes.uv as THREE.BufferAttribute; for (let i = 0; i < uv.count; i++) uv.setXY(i, (x0 + 3 + uv.getX(i) * w) / 6, (y0 + uv.getY(i) * h) / 2.6); g.add(mesh(pg, wallM, [(x0 + x1) / 2, (y0 + y1) / 2, -1.6], [0, 0, 0], false)); };
		seg(-3, wx - ww / 2, 0, 2.6); seg(wx + ww / 2, 3, 0, 2.6); seg(wx - ww / 2, wx + ww / 2, 0, wy - wh / 2); seg(wx - ww / 2, wx + ww / 2, wy + wh / 2, 2.6);
		// reveal (wall thickness) around the opening
		const rev = toon('#e9e2d6');
		g.add(mesh(B(ww, 0.04, 0.3), rev, [wx, wy - wh / 2, -1.75])); g.add(mesh(B(ww, 0.04, 0.3), rev, [wx, wy + wh / 2, -1.75]));
		for (const s of [-1, 1]) g.add(mesh(B(0.04, wh, 0.3), rev, [wx + s * ww / 2, wy, -1.75]));
		g.add(mesh(B(ww + 0.3, 0.05, 0.26), toon('#f4efe6'), [wx, wy - wh / 2 - 0.02, -1.5]));          // sill
		// curtains with folds + rod
		const cg = new THREE.PlaneGeometry(0.5, 2.0, 16, 1);
		const pos = cg.attributes.position as THREE.BufferAttribute;
		for (let i = 0; i < pos.count; i++) pos.setZ(i, Math.sin(pos.getX(i) * 38) * 0.025);
		cg.computeVertexNormals();
		const curtM = toon('#e2a24a', {side: THREE.DoubleSide});
		for (const s of [-1, 1]) g.add(mesh(cg, curtM, [wx + s * (ww / 2 + 0.12), 1.45, -1.5]));
		g.add(mesh(new THREE.CylinderGeometry(0.015, 0.015, ww + 0.9, 6), toon('#3b3330'), [wx, 2.42, -1.48], [0, 0, Math.PI / 2]));
		// evening light: a warm shaft from the window and a patch on the floor
		const [c3, x3] = canvas(64, 256);
		const g3 = x3.createLinearGradient(0, 0, 0, 256); g3.addColorStop(0, 'rgba(255,190,130,0.0)'); g3.addColorStop(0.15, 'rgba(255,190,130,0.35)'); g3.addColorStop(1, 'rgba(255,190,130,0)');
		x3.fillStyle = g3; x3.fillRect(0, 0, 64, 256);
		const shaft = decal(c3, ww, 3.2, {basic: true, opacity: 0.55, blend: THREE.AdditiveBlending});
		shaft.position.set(wx - 0.2, 1.0, -0.5); shaft.rotation.set(-1.1, 0, 0.12); shaft.layers.set(1); g.add(shaft);
		const [c4, x4] = canvas(256, 256);
		x4.fillStyle = 'rgba(255,180,120,0.5)'; x4.filter = 'blur(10px)';
		x4.beginPath(); x4.moveTo(40, 30); x4.lineTo(216, 30); x4.lineTo(236, 226); x4.lineTo(20, 226); x4.fill();
		x4.filter = 'none'; x4.fillStyle = 'rgba(0,0,0,1)'; x4.globalCompositeOperation = 'destination-out'; x4.fillRect(124, 0, 8, 256); x4.fillRect(0, 120, 256, 8);
		const patch = decal(c4, 1.2, 1.4, {basic: true, opacity: 0.6, blend: THREE.AdditiveBlending});
		patch.rotation.x = -Math.PI / 2; patch.position.set(wx - 0.3, 0.012, 0.3); patch.layers.set(1); g.add(patch);
	}
	// hide placeholder bed/desk/chair (replaced with Kenney furniture), keep bookcase/rug/plant
	const putF = (n: string, p: number[], h: number, yaw = 0, o: any = {}) => { if (!x[n]) return null; const m = P(x, n, {h, toon: {sat: 0.9, ...o}}); m.position.set(p[0], p[1] ?? 0, p[2]); m.rotation.y = yaw; g.add(m); return m; };
	if (x.bedSingle) {
		R.children.forEach((o) => { const sz = (o as any).size as THREE.Vector3 | undefined; if (sz && Math.abs(sz.y - 0.75) < 0.01 && o.position.x === -2.0) o.visible = false; });
		const bedM = putF('bedSingle', [-2.25, 0, 0.35], 0.62, Math.PI / 2, {recolor: {carpet: '#d8483a', carpetWhite: '#f4efe6', wood: '#9c6a44'}});
		// blanket, pillow and bear placed from the bed model's own footprint and mattress height (they used to float ~30 cm above it)
		const [c, cx] = canvas(256, 256);
		cx.fillStyle = '#3d6fb6'; cx.fillRect(0, 0, 256, 256);
		cx.fillStyle = '#ffcf3f'; for (let i = 0; i < 8; i++) cx.fillRect(0, i * 32 + 10, 256, 8);
		cx.fillStyle = '#f4efe6'; cx.fillRect(0, 0, 256, 18);
		grain(cx, 256, 256, 14, 3, 1);
		let ctr = new THREE.Vector3(-2.25, 0, 0.35), alongX = false, len = 1.9, wid = 1.0, mt = 0.4, headSgn = -1;
		if (bedM) {
			bedM.updateMatrixWorld(true);
			const bb = new THREE.Box3().setFromObject(bedM); const lo = g.worldToLocal(bb.min.clone()), hi = g.worldToLocal(bb.max.clone());
			const mn = lo.clone().min(hi), mx = lo.clone().max(hi);
			ctr = mn.clone().add(mx).multiplyScalar(0.5); const sx = mx.x - mn.x, sz = mx.z - mn.z;
			alongX = sx > sz; len = Math.max(sx, sz); wid = Math.min(sx, sz);
			// head end = the end nearer a wall (left wall x = -3, back wall z = -1.6)
			headSgn = -1;
			const rc = new THREE.Raycaster(); const hs: number[] = [];
			for (const fa of [0.0, 0.15, 0.3]) for (const fw of [-0.25, 0, 0.25]) {
				const lp = alongX ? new THREE.Vector3(ctr.x + fa * len, 3, ctr.z + fw * wid) : new THREE.Vector3(ctr.x + fw * wid, 3, ctr.z + fa * len);
				rc.set(g.localToWorld(lp), new THREE.Vector3(0, -1, 0)); const h = rc.intersectObject(bedM, true)[0]; if (h) hs.push(g.worldToLocal(h.point.clone()).y);
			}
			if (hs.length) { hs.sort((p, q) => p - q); mt = hs[Math.floor(hs.length / 2)]; }
		}
		const at = (fa: number, fw: number, y: number) => alongX ? [ctr.x + fa * len, y, ctr.z + fw * wid] : [ctr.x + fw * wid, y, ctr.z + fa * len];
		// the Kenney bed already carries its own cover, sheet and pillow: the extra slab blanket / pillow are gone; the bear sits on
		// the mattress at the measured height next to the pillow
		void at; void mt;
		const bp = alongX ? new THREE.Vector3(ctr.x + headSgn * 0.3 * len, 3, ctr.z + 0.28 * wid) : new THREE.Vector3(ctr.x + 0.28 * wid, 3, ctr.z + headSgn * 0.3 * len);
		let by = mt;
		if (bedM) { const h = new THREE.Raycaster(g.localToWorld(bp.clone()), new THREE.Vector3(0, -1, 0)).intersectObject(bedM, true)[0]; if (h) by = g.worldToLocal(h.point.clone()).y; }
		putF('bear', [bp.x, by - 0.01, bp.z], 0.3, alongX ? 0.9 : 0.6, {tint: '#e8c39a'});
	}
	if (x.desk) {
		R.children.forEach((o) => { const sz = (o as any).size as THREE.Vector3 | undefined; if (sz && (Math.abs(sz.y - 0.8) < 0.01 || Math.abs(sz.y - 0.95) < 0.01) && o.position.x > 1.5 && o.position.z < 0) o.visible = false; });
		const dk = putF('desk', [1.95, 0, -1.22], 0.76, Math.PI, {recolor: {wood: '#c79a6b', metal: '#3b3a48'}});
		putF('chairDesk', [1.9, 0, -0.5], 0.95, Math.PI + 0.35, {recolor: {}});
		const top = 0.77;
		putF('lampSquareTable', [2.5, top, -1.35], 0.42, Math.PI + 0.4);
		putF('laptop', [1.75, top, -1.2], 0.2, Math.PI - 0.2);
		putF('books', [1.25, top, -1.38], 0.22, 0.2);
		putF('radio', [2.2, top, -1.45], 0.16, Math.PI);
		// pencil cup and papers
		g.add(mesh(new THREE.CylinderGeometry(0.04, 0.035, 0.1, 10), toon('#d8483a'), [2.05, top + 0.05, -1.4]));
		for (let k = 0; k < 4; k++) g.add(mesh(new THREE.CylinderGeometry(0.005, 0.005, 0.16, 4), toon(['#ffd166', '#3d6fb6', '#5f8f4e', '#1b1730'][k]), [2.05 + (k - 1.5) * 0.012, top + 0.12, -1.4], [0.15 * (k - 1.5), 0, 0.1]));
		g.add(mesh(B(0.3, 0.004, 0.22), toon('#fbf7ee'), [1.45, top + 0.003, -1.05], [0, 0.3, 0]));
		// trophy
		g.add(mesh(B(0.1, 0.05, 0.1), toon('#3b3330'), [1.3, top + 0.025, -1.1]));
		g.add(mesh(new THREE.CylinderGeometry(0.012, 0.02, 0.14, 8), toon('#e8b83a'), [1.3, top + 0.12, -1.1]));
		g.add(mesh(new THREE.SphereGeometry(0.045, 12, 8), toon('#e8b83a'), [1.3, top + 0.23, -1.1]));
		void dk;
	}
	putF('sideTableDrawers', [-2.6, 0, -1.25 + 2.65], 0.5, 0, {recolor: {wood: '#c79a6b'}});
	putF('lampRoundFloor', [-1.1, 0, 2.6], 1.5, 0);
	putF('cardboardBoxOpen', [2.6, 0, 1.6], 0.4, 0.4);
	putF('speakerSmall', [1.1, 0, -1.4], 0.4, Math.PI);
	putF('trashcan', [2.75, 0, -0.85], 0.35, 0);
	putF('coatRackStanding', [2.65, 0, 2.6], 1.7, 0);
	putF('plantSmall2', [-2.65, 0.5, 1.3 + 0.1], 0.25, 0);
	// wall shelf left of the marks with trophies, ball, books
	const shelfM = toon('#c79a6b');
	for (const [sx, sy] of [[-1.25, 1.95], [-1.25, 1.5]]) {
		g.add(mesh(B(0.75, 0.035, 0.22), shelfM, [sx, sy, -1.48]));
		for (const s of [-1, 1]) g.add(mesh(B(0.02, 0.12, 0.16), toon('#3b3a48'), [sx + s * 0.3, sy - 0.07, -1.52]));
	}
	for (let k = 0; k < 6; k++) g.add(mesh(B(0.04, 0.18 + r() * 0.06, 0.15), toon(['#d8483a', '#3d6fb6', '#ffcf3f', '#5f8f4e', '#f4efe6', '#7b4fa0'][k]), [-1.55 + k * 0.05, 1.5 + 0.11, -1.48], [0, 0, k === 5 ? 0.25 : 0]));
	g.add(mesh(new THREE.SphereGeometry(0.11, 16, 12), toon('#e07a2c'), [-1.0, 1.5 + 0.13, -1.47]));
	for (const [tx, h, c] of [[-1.5, 0.22, '#e8b83a'], [-1.3, 0.17, '#c9ccd6'], [-1.1, 0.14, '#c98a4a']] as const) {
		g.add(mesh(B(0.07, 0.04, 0.07), toon('#3b3330'), [tx, 1.95 + 0.04, -1.47]));
		g.add(mesh(new THREE.CylinderGeometry(0.035, 0.012, h, 8), toon(c), [tx, 1.95 + 0.06 + h / 2, -1.47]));
	}
	// posters / pennant / calendar / mini hoop around the marks wall (marks zone x∈[-0.65,0.65] stays clean)
	const wallPoster = (cv: HTMLCanvasElement, w: number, h: number, p: number[], yaw = 0, rz = 0) => { const d = decal(cv, w, h); d.position.set(p[0], p[1], p[2]); d.rotation.set(0, yaw, rz); g.add(d); };
	wallPoster(dunkPoster(1, '#1f3b73', '#ff8a3d', 'SLAM'), 0.62, 0.86, [-2.35, 1.72, -1.585], 0, 0.02);
	wallPoster(dunkPoster(2, '#d8483a', '#ffe9b0', 'MVP'), 0.5, 0.7, [-2.985, 1.55, -0.2], Math.PI / 2, -0.03);
	wallPoster(dunkPoster(3, '#2c8a6e', '#fff3d6', '23'), 0.46, 0.64, [-2.985, 1.62, 0.65], Math.PI / 2, 0.03);
	wallPoster(calendarCanvas(), 0.34, 0.48, [-0.95, 1.05, -1.585], 0, 0.0);
	wallPoster(pennant(), 0.7, 0.26, [1.0, 2.22, -1.585], 0, -0.08);
	{
		// mini door-hoop
		const hx = 0.98, hy = 1.85;
		g.add(mesh(B(0.48, 0.32, 0.02), toon('#f7f3ea'), [hx, hy, -1.57]));
		g.add(mesh(B(0.2, 0.14, 0.022), toon('#d8483a'), [hx, hy - 0.05, -1.565]));
		g.add(mesh(new THREE.TorusGeometry(0.1, 0.008, 6, 20), toon('#ff7a2c'), [hx, hy - 0.14, -1.47], [Math.PI / 2, 0, 0]));
		const net = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.065, 0.14, 12, 1, true), new THREE.MeshToonMaterial({color: '#ffffff', wireframe: true}));
		net.position.set(hx, hy - 0.21, -1.47); g.add(net);
	}
	// rug: replace with a round patterned rug
	{
		const [c, cx] = canvas(512, 512);
		cx.fillStyle = '#c4553f'; cx.beginPath(); cx.arc(256, 256, 250, 0, 7); cx.fill();
		cx.strokeStyle = '#f2d48a'; cx.lineWidth = 14; cx.beginPath(); cx.arc(256, 256, 210, 0, 7); cx.stroke();
		cx.strokeStyle = '#2f4a7a'; cx.lineWidth = 22; cx.beginPath(); cx.arc(256, 256, 150, 0, 7); cx.stroke();
		cx.fillStyle = '#f2d48a'; cx.beginPath(); cx.arc(256, 256, 60, 0, 7); cx.fill();
		grain(cx, 512, 512, 20, 9, 1);
		const rugM = toon('#ffffff', {map: tex(c, {repeat: false}), transparent: true, alphaTest: 0.5});
		rugM.transparent = false;
		const rg = mesh(new THREE.PlaneGeometry(1.9, 1.9), rugM, [0.35, 0.008, 0.8], [-Math.PI / 2, 0, 0], false);
		g.add(rg);
		R.children.forEach((o) => { const sz = (o as any).size as THREE.Vector3 | undefined; if (sz && Math.abs(sz.y - 0.03) < 0.005) o.visible = false; });
	}
	// floor clutter: sneakers, backpack, socks, dumbbells
	const sneaker = (p: number[], yaw: number) => { g.add(mesh(B(0.11, 0.06, 0.27), toon('#f4efe6'), [p[0], 0.03, p[2]], [0, yaw, 0])); g.add(mesh(B(0.105, 0.05, 0.2), toon('#d8483a'), [p[0], 0.075, p[2] - 0.03 * Math.cos(yaw)], [0, yaw, 0])); };
	sneaker([-1.2, 0, 1.5], 0.4); sneaker([-1.0, 0, 1.6], -0.2);
	g.add(mesh(B(0.32, 0.4, 0.18), toon('#2f4a7a'), [1.35, 0.2, -0.75], [0.15, 0.5, 0]));
	g.add(mesh(B(0.26, 0.16, 0.06), toon('#ffcf3f'), [1.35, 0.13, -0.66], [0.15, 0.5, 0]));
	for (const s of [-1, 1]) { g.add(mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.05, 10), toon('#3b3a48'), [0.9 + s * 0.12, 0.05, 1.9], [0, 0, Math.PI / 2])); }
	g.add(mesh(new THREE.CylinderGeometry(0.015, 0.015, 0.25, 6), toon('#9aa1ad'), [0.9, 0.05, 1.9], [0, 0, Math.PI / 2]));
	// ceiling pendant lamp
	g.add(mesh(new THREE.CylinderGeometry(0.005, 0.005, 0.45, 4), toon('#2b2838'), [0.4, 2.38, 0.6], [0, 0, 0], false));
	const shadeM = new THREE.MeshBasicMaterial({color: '#ffe2a8'});
	g.add(mesh(new THREE.CylinderGeometry(0.12, 0.25, 0.2, 16, 1, true), toon('#f2d48a', {side: THREE.DoubleSide, emissive: new THREE.Color('#ffd28a'), emissiveIntensity: 0.6}), [0.4, 2.08, 0.6], [0, 0, 0], false));
	const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.05, 10, 8), shadeM); bulb.position.set(0.4, 2.02, 0.6); bulb.layers.set(1); g.add(bulb);
	// desk lamp light (warm practical)
	const dl = new THREE.PointLight('#ffc070', 2.2, 3.2, 1.6); dl.position.set(2.45, 1.15, -1.25); g.add(dl);
	st.extras.deskLight = dl;
	void keepNames; void ROOM;
}
function dunkPoster(seed: number, bg: string, fg: string, title: string) {
	const w = 360, h = 500;
	const [c, x] = canvas(w, h);
	const gr = x.createLinearGradient(0, 0, 0, h); gr.addColorStop(0, bg); gr.addColorStop(1, shade(bg, -0.35));
	x.fillStyle = gr; x.fillRect(0, 0, w, h);
	// speed rays
	x.fillStyle = 'rgba(255,255,255,0.08)';
	for (let i = 0; i < 14; i++) { const a = (i / 14) * Math.PI * 2; x.beginPath(); x.moveTo(w * 0.55, h * 0.35); x.lineTo(w * 0.55 + Math.cos(a) * 600, h * 0.35 + Math.sin(a) * 600); x.lineTo(w * 0.55 + Math.cos(a + 0.12) * 600, h * 0.35 + Math.sin(a + 0.12) * 600); x.fill(); }
	// dunking silhouette
	x.fillStyle = fg; x.strokeStyle = fg; x.lineCap = 'round'; x.lineWidth = 26;
	x.beginPath(); x.arc(w * 0.5, h * 0.24, 26, 0, 7); x.fill();
	x.beginPath(); x.moveTo(w * 0.5, h * 0.3); x.lineTo(w * 0.45, h * 0.5); x.lineTo(w * 0.3, h * 0.62); x.moveTo(w * 0.45, h * 0.5); x.lineTo(w * 0.55, h * 0.64); x.lineTo(w * 0.5, h * 0.75);
	x.moveTo(w * 0.5, h * 0.32); x.lineTo(w * 0.68, h * 0.14); x.moveTo(w * 0.48, h * 0.34); x.lineTo(w * 0.3, h * 0.42); x.stroke();
	x.fillStyle = '#ff7a2c'; x.beginPath(); x.arc(w * 0.72, h * 0.1, 18, 0, 7); x.fill();
	x.fillStyle = '#fff'; x.fillRect(w * 0.62, h * 0.02, w * 0.36, 8);
	x.fillStyle = fg; x.textAlign = 'center'; x.font = `900 ${Math.round(w * 0.2)}px Montserrat`; x.fillText(title, w / 2, h * 0.92);
	grain(x, w, h, 16, seed, 1);
	x.strokeStyle = 'rgba(255,255,255,0.85)'; x.lineWidth = 8; x.strokeRect(4, 4, w - 8, h - 8);
	return c;
}
function calendarCanvas() {
	const w = 340, h = 480;
	const [c, x] = canvas(w, h);
	x.fillStyle = '#fbf7ee'; x.fillRect(0, 0, w, h);
	x.fillStyle = '#3d6fb6'; x.fillRect(0, 0, w, 150);
	x.fillStyle = '#ffcf3f'; x.beginPath(); x.arc(w * 0.7, 70, 40, 0, 7); x.fill();
	x.fillStyle = '#1b1730'; x.font = '900 34px Montserrat'; x.textAlign = 'center'; x.fillText('SEPTEMBER', w / 2, 190);
	x.font = '700 22px Montserrat';
	for (let i = 0; i < 30; i++) { const cx = 40 + (i % 7) * 44, cy = 235 + Math.floor(i / 7) * 48; x.fillStyle = '#1b1730'; x.fillText(String(i + 1), cx, cy); if (i < 12) { x.strokeStyle = '#d8483a'; x.lineWidth = 4; x.beginPath(); x.moveTo(cx - 14, cy - 18); x.lineTo(cx + 14, cy + 6); x.moveTo(cx + 14, cy - 18); x.lineTo(cx - 14, cy + 6); x.stroke(); } }
	return c;
}
function pennant() {
	const w = 512, h = 190;
	const [c, x] = canvas(w, h);
	x.fillStyle = '#d8483a'; x.beginPath(); x.moveTo(0, 0); x.lineTo(w, h / 2); x.lineTo(0, h); x.fill();
	x.fillStyle = '#f4efe6'; x.fillRect(0, 0, 40, h);
	x.fillStyle = '#fff3d6'; x.font = '900 64px Montserrat'; x.textBaseline = 'middle'; x.fillText('HOOPS', 60, h / 2 + 4);
	return c;
}
