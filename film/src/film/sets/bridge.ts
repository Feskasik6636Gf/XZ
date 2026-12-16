// Мост в тумане (холодное открытие): длинный висячий мост вдоль оси z, середина пролёта — z = 0, бег — в сторону +z.
// Настил 8 м (x −4..4), тротуары с перилами, тросы, ванты, красные пилоны, фонари, табличка «HALF», мелочи; внизу река.
import * as THREE from 'three';
import {defineLocation, tiledPlane, signTex, decalPlane, Batch, toon, canvas, tex, rng, inkLine, stain, crack, grain, shade} from '../../kit/location';
import {asphalt} from '../../engine/sets/paint';
import {poster} from '../../engine/sets/dress';

const PI = Math.PI;
export const BR = {half: 4, len: 150, tower: 70, towerH: 34};

/** вода: рисованная рябь */
function waterTex(seed: number) {
	const [c, x] = canvas(1024, 1024); const r = rng(seed);
	x.fillStyle = '#5fa8c8'; x.fillRect(0, 0, 1024, 1024);
	for (let i = 0; i < 260; i++) { const u = r() * 1024, v = r() * 1024, l = 20 + r() * 60; x.strokeStyle = i % 3 ? 'rgba(255,255,255,0.35)' : 'rgba(30,70,110,0.35)'; x.lineWidth = 3; x.beginPath(); x.moveTo(u, v); x.quadraticCurveTo(u + l / 2, v - 6, u + l, v); x.stroke(); }
	grain(x, 1024, 1024, 8, seed, 1); return tex(c);
}
/** настил: асфальт + разметка беговой полосы + рисованная грязь */
function deckTex(seed: number) {
	const [c, x] = canvas(512, 2048); const r = rng(seed);
	x.fillStyle = '#6a6478'; x.fillRect(0, 0, 512, 2048);
	for (let i = 0; i < 1400; i++) { x.fillStyle = r() > 0.5 ? 'rgba(255,255,255,0.06)' : 'rgba(0,0,0,0.08)'; x.fillRect(r() * 512, r() * 2048, 3 + r() * 6, 3 + r() * 6); }
	for (let k = 0; k < 8; k++) stain(x, r() * 512, r() * 2048, 30 + r() * 60, '#3a3446', 0.18, r);
	for (let k = 0; k < 6; k++) crack(x, r() * 512, r() * 2048, 60 + r() * 120, r() * 6.28, 2, r);
	// центральная прерывистая жёлтая линия и белые края полос
	for (let v = 0; v < 2048; v += 128) { x.fillStyle = '#f2c84a'; x.fillRect(250, v, 12, 70); }
	x.fillStyle = 'rgba(245,240,230,0.9)'; x.fillRect(22, 0, 10, 2048); x.fillRect(480, 0, 10, 2048);
	inkLine(x, [[250, 0], [250, 2048]], 1, r, {col: 'rgba(42,31,46,0.15)'});
	grain(x, 512, 2048, 10, seed, 1); return tex(c);
}

export const useBridge = defineLocation('bridge', [1000, 0, 0], (k) => {
	const {half, len, tower, towerH} = BR;
	// река далеко внизу
	const wt = waterTex(3); wt.repeat.set(40, 40);
	k.mesh(new THREE.PlaneGeometry(1400, 1400), toon('#ffffff', {map: wt}), [0, -28, 0], [-PI / 2, 0, 0], false);
	// настил (проезжая часть) + тротуары
	const dt = deckTex(5); dt.repeat.set(1, len * 2 / 40);
	k.mesh(new THREE.PlaneGeometry(half * 2, len * 2), toon('#ffffff', {map: dt}), [0, 0, 0], [-PI / 2, 0, 0], false);
	const b = new Batch();
	const B = (c: string, x: number, y0: number, z: number, w: number, h: number, d: number) => b.box(c, x, y0 + h / 2, z, w, h, d);
	const Cy = (c: string, x: number, y0: number, z: number, r0: number, r1: number, h: number, seg = 10) => b.cyl(c, x, y0 + h / 2, z, r0, r1, h, seg);
	for (const s of [-1, 1]) {
		B('#b9aea0', s * (half + 0.9), -0.02, 0, 1.8, 0.16, len * 2);                   // тротуар
		B('#8a7f78', s * (half + 0.02), -0.02, 0, 0.14, 0.2, len * 2);                  // бордюр
		B('#d8432f', s * (half + 1.85), -1.2, 0, 0.5, 1.2, len * 2);                    // балка-кромка (красная)
		for (let z = -len; z <= len; z += 2) B('#2f3a5a', s * (half + 1.75), 0, z, 0.08, 1.15, 0.08);   // стойки перил
		B('#3a4a7a', s * (half + 1.75), 1.12, 0, 0.12, 0.08, len * 2);                 // поручень
		B('#3a4a7a', s * (half + 1.75), 0.55, 0, 0.05, 0.05, len * 2);                 // средняя жердь
		// ванты от главного троса к кромке, каждые 4 м
		for (let z = -len; z <= len; z += 4) {
			const zt = Math.abs(z); if (zt > tower + 2 && zt < tower + 6) continue;
			const yC = cableY(z); if (yC < 1.2) continue;
			B('#cf3a2a', s * (half + 1.95), 1.1, z, 0.05, yC - 1.1, 0.05);
		}
		// фонари каждые 12 м
		for (let z = -len + 6; z < len; z += 12) {
			Cy('#2a2f4a', s * (half + 1.3), 0, z, 0.06, 0.08, 4.2, 8);
			B('#2a2f4a', s * (half + 0.95), 4.1, z, 0.7, 0.07, 0.07);
			B('#ffe2a0', s * (half + 0.6), 3.85, z, 0.26, 0.26, 0.26);
		}
	}
	// пилоны: две красные башни с поперечинами
	for (const zt of [-tower, tower]) for (const s of [-1, 1]) {
		B('#d8432f', s * (half + 2.3), -28, zt, 1.4, towerH + 28, 1.8);
		B('#b8321f', s * (half + 2.3), towerH, zt, 1.7, 0.6, 2.1);
	}
	for (const zt of [-tower, tower]) for (const y of [8, 20, 31]) B('#d8432f', 0, y, zt, half * 2 + 6, 1.1, 1.2);
	k.add(b.build({}, {cast: true}));
	// главные тросы (цепная линия) — трубки по точкам
	for (const s of [-1, 1]) {
		const pts: THREE.Vector3[] = []; for (let z = -len; z <= len; z += 2) pts.push(new THREE.Vector3(s * (half + 1.95), cableY(z), z));
		const curve = new THREE.CatmullRomCurve3(pts);
		k.mesh(new THREE.TubeGeometry(curve, 300, 0.16, 8, false), toon('#cf3a2a'), [0, 0, 0]);
	}
	// табличка середины пролёта и мелочи
	const half1 = decalPlane(signTex('HALFWAY  ·  2.5 KM', 1.6, 0.42, {bg: '#2f6a9a', fg: '#fff6e0', seed: 2}), 1.6, 0.42);
	half1.position.set(-(half + 1.68), 0.85, 0); half1.rotation.y = PI / 2; k.add(half1);
	const half2 = decalPlane(signTex('HALFWAY  ·  2.5 KM', 1.6, 0.42, {bg: '#2f6a9a', fg: '#fff6e0', seed: 3}), 1.6, 0.42);
	half2.position.set(half + 1.68, 0.85, 0); half2.rotation.y = -PI / 2; k.add(half2);
	const nf = decalPlane(signTex('NO FISHING', 0.9, 0.3, {bg: '#d8432f', fg: '#ffffff', seed: 5}), 0.9, 0.3);
	nf.position.set(half + 1.68, 0.85, -9); nf.rotation.y = -PI / 2; k.add(nf);
	const ps = decalPlane(poster(9, 'ECHO RUN', 'TODAY  6 AM', '#ffd23a', '#2a2230'), 0.55, 0.78);
	ps.position.set(-(half + 1.18), 2.2, 6.05); ps.rotation.y = PI / 2; k.add(ps);
	k.prop('trash', 0.95, half + 0.7, 4.5, 0.4);
	k.prop('hydrant', 0.7, -(half + 0.7), -14, 0);
	k.prop('bench', 0.85, half + 1.0, -22, -PI / 2);
	k.prop('cone', 0.6, -(half - 0.4), 15, 0.4); k.prop('cone', 0.6, -(half - 0.9), 17, 1.0);
	// брошенный велосипед у перил (рама из трубок, колёса — торы)
	const bike = new THREE.Group(); const rimM = toon('#2a2a33'), frM = toon('#2fb8d8');
	for (const z of [-0.55, 0.55]) { const w = new THREE.Mesh(new THREE.TorusGeometry(0.33, 0.035, 8, 24), rimM); w.position.set(0, 0.35, z); w.rotation.y = PI / 2; bike.add(w); }
	const bar = (a: number[], c: number[]) => { const A = new THREE.Vector3(...a), C = new THREE.Vector3(...c); const m = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, A.distanceTo(C), 6), frM); m.position.copy(A).add(C).multiplyScalar(0.5); m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), C.clone().sub(A).normalize()); bike.add(m); };
	bar([0, 0.35, -0.55], [0, 0.75, -0.1]); bar([0, 0.75, -0.1], [0, 0.35, 0.55]); bar([0, 0.35, -0.55], [0, 0.4, 0.1]); bar([0, 0.4, 0.1], [0, 0.75, -0.1]); bar([0, 0.75, -0.1], [0, 0.95, -0.15]); bar([0, 0.35, 0.55], [0, 0.95, 0.45]);
	bike.traverse((o: any) => { if (o.isMesh) o.castShadow = true; });
	bike.position.set(half + 1.45, 0, 9); bike.rotation.z = 0.12; k.add(bike);
	// дальний берег и город сквозь туман
	k.horizon({keep: [[-30, -400, 30, 400]], seed: 7});
});

/** высота главного троса над настилом в точке z */
export function cableY(z: number) {
	const {tower, towerH} = BR; const a = Math.abs(z);
	if (a <= tower) { const u = a / tower; return 3.2 + (towerH - 3.2) * u * u; }
	const u = Math.min(1, (a - tower) / 80); return towerH - (towerH + 6) * u * (2 - u) * 0.5;
}
export {shade};
