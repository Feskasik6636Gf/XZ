// Школьный стадион (воспоминание «в прошлом году»): прямая беговой дорожки вдоль x (финиш — x = 0), трибуны, растяжка
// «SCHOOL MILE», табло, флажки, сетка-забор, школа на заднем плане, деревья.
import * as THREE from 'three';
import {defineLocation, signTex, decalPlane, Batch, toon, canvas, tex, rng, grain, stain} from '../../kit/location';
import {poster} from '../../engine/sets/dress';

const PI = Math.PI;
function trackTex(seed: number) {
	const [c, x] = canvas(2048, 512); const r = rng(seed);
	x.fillStyle = '#c8553a'; x.fillRect(0, 0, 2048, 512);
	for (let i = 0; i < 3000; i++) { x.fillStyle = r() > 0.5 ? 'rgba(255,220,200,0.1)' : 'rgba(80,20,10,0.12)'; x.fillRect(r() * 2048, r() * 512, 3, 3); }
	for (let k = 0; k < 10; k++) stain(x, r() * 2048, r() * 512, 40 + r() * 60, '#7a2a1a', 0.12, r);
	x.fillStyle = 'rgba(255,250,240,0.92)'; for (let l = 0; l <= 6; l++) x.fillRect(0, 10 + l * 82, 2048, 7);
	grain(x, 2048, 512, 10, seed, 1); return tex(c);
}
function grassTex(seed: number) {
	const [c, x] = canvas(512, 512); const r = rng(seed);
	x.fillStyle = '#6cbf4a'; x.fillRect(0, 0, 512, 512);
	for (let i = 0; i < 1600; i++) { x.strokeStyle = r() > 0.5 ? 'rgba(200,240,140,0.35)' : 'rgba(40,110,40,0.3)'; x.lineWidth = 2; const u = r() * 512, v = r() * 512; x.beginPath(); x.moveTo(u, v); x.lineTo(u + (r() - 0.5) * 6, v - 6 - r() * 8); x.stroke(); }
	return tex(c);
}
export const TR = {w: 6 * 1.22, finishX: 0};

export const useTrack = defineLocation('track', [1400, 0, 0], (k) => {
	const gt = grassTex(3); gt.repeat.set(120, 120);
	k.mesh(new THREE.PlaneGeometry(600, 600), toon('#ffffff', {map: gt}), [0, -0.01, 0], [-PI / 2, 0, 0], false);
	const tt = trackTex(5); tt.repeat.set(8, 1);
	k.mesh(new THREE.PlaneGeometry(200, TR.w), toon('#ffffff', {map: tt}), [0, 0.005, 0], [-PI / 2, 0, 0], false);
	const b = new Batch();
	const B = (c: string, x: number, y0: number, z: number, W: number, H: number, D: number, ry = 0) => b.box(c, x, y0 + H / 2, z, W, H, D, ry);
	// финишная линия (шашки) и столбы с лентой
	for (let i = 0; i < 12; i++) for (let j = 0; j < 2; j++) B((i + j) % 2 ? '#ffffff' : '#2a2230', TR.finishX + j * 0.3, 0.006, -TR.w / 2 + 0.3 + i * 0.61, 0.3, 0.004, 0.61);
	for (const s of [-1, 1]) { B('#ffffff', TR.finishX, 0, s * (TR.w / 2 + 0.4), 0.1, 1.3, 0.1); B('#e8503a', TR.finishX, 1.3, s * (TR.w / 2 + 0.4), 0.2, 0.2, 0.2); }
	// бордюр дорожки
	B('#f4efe2', 0, 0, -TR.w / 2 - 0.1, 200, 0.08, 0.15); B('#f4efe2', 0, 0, TR.w / 2 + 0.1, 200, 0.08, 0.15);
	// флажки-конусы вдоль бровки
	for (let x = -60; x <= 60; x += 6) { B(x % 12 ? '#ffd23a' : '#2fb8d8', x, 0, TR.w / 2 + 0.6, 0.08, 0.9, 0.08); }
	// табло на двух опорах
	B('#3a3a4a', 14, 0, -16, 0.4, 4.5, 0.4); B('#3a3a4a', 20, 0, -16, 0.4, 4.5, 0.4); B('#1e2238', 17, 4.5, -16, 7.4, 2.6, 0.5);
	// скамейка запасных и ящик с мячами
	B('#2f6a9a', -6, 0, -TR.w / 2 - 2.0, 4, 0.45, 0.5); B('#ffffff', -6, 0.45, -TR.w / 2 - 2.0, 4, 0.06, 0.55);
	B('#e8503a', -2.8, 0, -TR.w / 2 - 2.4, 0.8, 0.5, 0.6);
	k.add(b.build({}, {cast: true}));
	for (let i = 0; i < 6; i++) { const m = k.mesh(new THREE.SphereGeometry(0.11, 12, 10), toon(['#ffffff', '#ffd23a', '#e8503a'][i % 3]), [-3.0 + (i % 3) * 0.22, 0.6, -TR.w / 2 - 2.35 + Math.floor(i / 3) * 0.2]); m.castShadow = true; }
	// табло: надпись
	const sb = decalPlane(signTex('HOME 0  ·  MILE  ·  12:47', 7.0, 2.2, {bg: '#1e2238', fg: '#ffd23a', seed: 9}), 7.0, 2.2);
	sb.position.set(17, 5.8, -15.74); k.add(sb);
	// трибуны (модель) и сетка-забор
	k.prop('stands', 4.5, -14, -18, 0);
	k.prop('stands', 4.5, 4, -18, 0);
	for (let x = -40; x <= 40; x += 4) k.prop('fence', 2.2, x, -11, 0);
	// растяжка «SCHOOL MILE» над финишем на двух мачтах
	const bnr = decalPlane(signTex('SCHOOL MILE', 5.0, 0.9, {bg: '#1e3a8a', fg: '#ffd23a', seed: 3}), 5.0, 0.9);
	bnr.position.set(TR.finishX - 0.5, 3.4, 0); bnr.rotation.y = PI / 2; k.add(bnr);
	const mb = new Batch(); for (const s of [-1, 1]) mb.box('#d8d0c0', TR.finishX - 0.5, 1.9, s * 2.8, 0.12, 3.8, 0.12); k.add(mb.build({}, {cast: true}));
	const p1 = decalPlane(poster(31, 'GO EAGLES!', 'FIELD DAY', '#e8503a', '#ffffff'), 0.9, 1.3); p1.position.set(-8, 1.3, -10.9); k.add(p1);
	// школа и деревья на заднем плане
	k.prop('bld_c', 14, -30, -45, 0); k.prop('bld_a', 12, 8, -48, 0);
	for (let i = 0; i < 9; i++) k.prop('trees', 7 + (i % 3), -50 + i * 12, -26 - (i % 2) * 4, i * 1.3, {node: 'NormalTree_' + ((i % 5) + 1), toon: {sat: 0.7, light: 1.0, tint: i % 2 ? '#c9e39a' : '#a9d98c'}, ink: false});
	for (let i = 0; i < 6; i++) k.prop('trees', 6 + (i % 3), -40 + i * 16, 22 + (i % 2) * 5, i * 2.1, {node: 'NormalTree_' + (((i + 2) % 5) + 1), toon: {sat: 0.7, light: 1.0, tint: '#b9df8c'}, ink: false});
	k.horizon({keep: [[-60, -60, 60, 40]], seed: 15});
});
