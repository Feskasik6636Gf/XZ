// Турнир: открытый стадион на закате. Ринг на помосте (канаты, угловые стойки), трибуны по кругу с тысячами зрителей
// (инстансы: тело, голова, руки; руки поднимаются по TOURN.cheer), экраны, фермы со светом, камеры, стол судей.
import * as THREE from 'three';
import {defineLocation, tiledPlane, tiles, signTex, toon, canvas, tex, rng, shade} from '../../kit/location';
import {metalTex, crateTex, clothTex, tbox, tcyl} from './detail';

export const TOURN = {cheer: 0.5, screen: 0};
export const RINGY = 0.9;      // высота ковра ринга
export const RW = 3.4;         // полуширина ринга

function matTex() {
	const S = 1024; const [c, x] = canvas(S, S); const r = rng(91);
	x.fillStyle = '#2c4a7a'; x.fillRect(0, 0, S, S);
	for (let i = 0; i < 9000; i++) { x.fillStyle = `rgba(${r() > 0.5 ? 255 : 0},${r() > 0.5 ? 255 : 0},255,${0.03 + r() * 0.04})`; x.fillRect(r() * S, r() * S, 2 + r() * 4, 2 + r() * 4); }
	x.strokeStyle = '#e8e0d0'; x.lineWidth = 14; x.beginPath(); x.arc(S / 2, S / 2, S * 0.18, 0, Math.PI * 2); x.stroke();
	x.fillStyle = '#c23a3a'; x.fillRect(0, 0, 110, 110); x.fillStyle = '#2a6ac2'; x.fillRect(S - 110, S - 110, 110, 110);
	for (let i = 0; i < 40; i++) { x.fillStyle = `rgba(20,20,30,${0.05 + r() * 0.08})`; x.beginPath(); x.ellipse(r() * S, r() * S, 20 + r() * 60, 10 + r() * 30, r() * 3, 0, 7); x.fill(); }
	x.font = '120px Neucha'; x.fillStyle = 'rgba(240,232,214,0.85)'; x.textAlign = 'center'; x.fillText('ФИНАЛ', S / 2, S / 2 + 40);
	return tex(c);
}
function screenTex() {
	const W = 1024, H = 576; const [c, x] = canvas(W, H); const r = rng(93);
	const g = x.createLinearGradient(0, 0, 0, H); g.addColorStop(0, '#1a2a4a'); g.addColorStop(1, '#3a1a3a'); x.fillStyle = g; x.fillRect(0, 0, W, H);
	for (let i = 0; i < 60; i++) { x.fillStyle = `rgba(255,${180 + r() * 60},${100 + r() * 80},${0.05 + r() * 0.1})`; x.fillRect(r() * W, r() * H, 4 + r() * 50, 2 + r() * 6); }
	// два силуэта бойцов
	x.fillStyle = '#e8402f'; x.beginPath(); x.ellipse(330, 240, 60, 70, 0, 0, 7); x.fill(); x.fillRect(270, 300, 120, 220);
	x.fillStyle = '#2fa8a2'; x.beginPath(); x.ellipse(700, 240, 60, 70, 0, 0, 7); x.fill(); x.fillRect(640, 300, 120, 220);
	x.font = '110px Neucha'; x.fillStyle = '#ffe9b0'; x.textAlign = 'center'; x.fillText('против', W / 2, 330);
	x.fillStyle = 'rgba(255,255,255,0.08)'; for (let y = 0; y < H; y += 6) x.fillRect(0, y, W, 2);
	return tex(c);
}
function standTex() {
	const S = 512; const [c, x] = canvas(S, S); const r = rng(95);
	x.fillStyle = '#5a5e6a'; x.fillRect(0, 0, S, S);
	for (let y = 0; y < S; y += 64) { x.fillStyle = shade('#5a5e6a', -0.25); x.fillRect(0, y, S, 8); x.fillStyle = shade('#5a5e6a', 0.15); x.fillRect(0, y + 8, S, 4); }
	for (let i = 0; i < 3000; i++) { x.fillStyle = `rgba(0,0,0,${r() * 0.12})`; x.fillRect(r() * S, r() * S, 2, 2); }
	for (let i = 0; i < 30; i++) { x.fillStyle = `rgba(30,20,20,${0.05 + r() * 0.1})`; x.fillRect(r() * S, r() * S, 10 + r() * 40, 3 + r() * 6); }
	for (let xx = 0; xx < S; xx += 128) { x.fillStyle = '#c9a23a'; x.fillRect(xx + 60, 0, 6, S); }
	return tex(c);
}

export const useTourn = defineLocation('tourn', [1800, 0, 0], (k) => {
	const PI = Math.PI;
	k.ground('#4a4a52');
	k.mesh(tiledPlane(90, 90, 10), toon('#ffffff', {map: tiles(97, '#6a6a74', 12)}), [0, 0.0, 0], [-PI / 2, 0, 0], false);
	// помост и ринг
	const apron = signTex('ТУРНИР СИЛЬНЕЙШИХ', 8, 0.9, {bg: '#1c1c26', fg: '#f0d070', seed: 5});
	for (let i = 0; i < 4; i++) { const yaw = (i * PI) / 2; const m = new THREE.Mesh(new THREE.PlaneGeometry(2 * RW + 0.6, RINGY), toon('#ffffff', {map: apron})); m.position.set(Math.sin(yaw) * (RW + 0.3), RINGY / 2, Math.cos(yaw) * (RW + 0.3)); m.rotation.y = yaw; k.add(m); }
	k.mesh(new THREE.BoxGeometry(2 * RW + 0.58, RINGY - 0.02, 2 * RW + 0.58), toon('#ffffff', {map: metalTex(98, '#2a2a34', 3)}), [0, RINGY / 2 - 0.01, 0]);
	k.mesh(new THREE.PlaneGeometry(2 * RW + 0.6, 2 * RW + 0.6), toon('#ffffff', {map: matTex()}), [0, RINGY + 0.005, 0], [-PI / 2, 0, 0], false);
	const postCols = ['#c23a3a', '#e8e0d0', '#2a6ac2', '#e8e0d0'];
	const corners: number[][] = [[-RW, -RW], [RW, -RW], [RW, RW], [-RW, RW]];
	corners.forEach(([x, z], i) => { tcyl(k, 0.08, 1.5, metalTex(100 + i, postCols[i], 2), [x, RINGY, z]); tbox(k, 0.3, 1.2, 0.3, clothTex(104 + i, postCols[i], ''), [x, RINGY + 0.15, z], PI / 4); });
	const ropeM = toon('#f2ece0');
	for (let j = 0; j < 3; j++) {
		const y = RINGY + 0.45 + j * 0.38;
		for (let i = 0; i < 4; i++) {
			const [ax, az] = corners[i], [bx, bz] = corners[(i + 1) % 4]; const L = Math.hypot(bx - ax, bz - az);
			const m = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, L, 8), j === 1 ? toon('#c23a3a') : ropeM); m.position.set((ax + bx) / 2, y, (az + bz) / 2);
			m.rotation.order = 'YXZ'; m.rotation.set(0, Math.atan2(-(bz - az), bx - ax), PI / 2); m.castShadow = true; k.add(m);
		}
	}
	// ступени к рингу, стулья в углах, вёдра, полотенца
	tbox(k, 1.2, 0.3, 0.6, metalTex(110, '#3a3a44', 2), [0, 0, RW + 0.9]); tbox(k, 1.2, 0.6, 0.4, metalTex(111, '#3a3a44', 2), [0, 0, RW + 0.6]);
	[[-RW - 1.1, -RW - 1.1], [RW + 1.1, RW + 1.1]].forEach(([x, z], i) => { tbox(k, 0.5, 0.5, 0.5, crateTex(112 + i, i ? '#2a5aa2' : '#a23a3a', ''), [x, 0, z]); tcyl(k, 0.18, 0.35, metalTex(114 + i, '#c8c8d0', 1), [x + 0.6, 0, z]); });
	// стол судей и камеры
	tbox(k, 3.2, 0.8, 0.8, clothTex(120, '#1c2a4a', 'СУДЬИ'), [-1.5, 0, -RW - 2.2]);
	for (let i = 0; i < 3; i++) { tbox(k, 0.4, 0.04, 0.3, metalTex(121 + i, '#222', 1), [-2.6 + i * 1.1, 0.8, -RW - 2.2]); }
	[[-RW - 3, 2], [RW + 3, -2], [4, RW + 3.5]].forEach(([x, z], i) => {
		tcyl(k, 0.04, 1.5, metalTex(130, '#2a2a30', 1), [x, 0, z]);
		tbox(k, 0.35, 0.3, 0.6, metalTex(131 + i, '#30323a', 2), [x, 1.5, z], Math.atan2(-x, -z));
		tcyl(k, 0.09, 0.2, metalTex(134, '#111', 1), [x - Math.sin(Math.atan2(-x, -z)) * -0.35, 1.6, z - Math.cos(Math.atan2(-x, -z)) * -0.35]);
	});
	// ограждение вокруг ринга
	const fence = signTex('ТУРНИР · ФИНАЛ · ТУРНИР · ФИНАЛ', 6, 0.9, {bg: '#7a1e2a', fg: '#ffe0a0', seed: 7});
	for (let i = 0; i < 4; i++) { const yaw = (i * PI) / 2; const d = RW + 4.5; const m = new THREE.Mesh(new THREE.BoxGeometry(2 * d, 0.9, 0.08), toon('#ffffff', {map: fence})); m.position.set(Math.sin(yaw) * d, 0.45, Math.cos(yaw) * d); m.rotation.y = yaw; m.castShadow = true; k.add(m); }
	// трибуны: 4 стороны, ярусы ступенями
	const sm = toon('#ffffff', {map: standTex()});
	const seats: number[][] = [];
	for (let s = 0; s < 4; s++) {
		const yaw = (s * PI) / 2;
		for (let row = 0; row < 14; row++) {
			const d = RW + 6 + row * 0.9, h = 0.45 + row * 0.55, w = 2 * d + 2;
			const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, 0.9), sm); m.position.set(Math.sin(yaw) * d, h / 2, Math.cos(yaw) * d); m.rotation.y = yaw; m.receiveShadow = true; k.add(m);
			const n = Math.floor(w / 0.62);
			for (let i = 0; i < n; i++) {
				if ((i * 7 + row * 3 + s) % 11 === 0) continue;   // проходы и пустые места
				const lx = -w / 2 + 0.31 + i * 0.62 + ((row % 2) * 0.2);
				if (Math.abs(lx) > d + 0.4) continue;
				seats.push([Math.sin(yaw) * d + Math.cos(yaw) * lx, h, Math.cos(yaw) * d - Math.sin(yaw) * lx, yaw + PI, row]);
			}
		}
		// экран над трибуной
		const scr = new THREE.Mesh(new THREE.PlaneGeometry(9, 5), new THREE.MeshBasicMaterial({map: screenTex(), toneMapped: false}));
		const sd = RW + 6 + 14 * 0.9 + 1; scr.position.set(Math.sin(yaw) * sd, 11.5, Math.cos(yaw) * sd); scr.rotation.y = yaw + PI; k.add(scr);
		tbox(k, 9.6, 5.6, 0.4, metalTex(140 + s, '#1a1a22', 3), [Math.sin(yaw) * (sd + 0.25), 8.7, Math.cos(yaw) * (sd + 0.25)], yaw);
		// мачта со светом
		for (const side of [-1, 1]) {
			const ox = Math.sin(yaw) * (sd + 1) + Math.cos(yaw) * side * 14, oz = Math.cos(yaw) * (sd + 1) - Math.sin(yaw) * side * 14;
			tcyl(k, 0.25, 16, metalTex(150, '#6a6e78', 4), [ox, 0, oz]);
			for (let j = 0; j < 6; j++) { const L = new THREE.Mesh(new THREE.BoxGeometry(0.6, 0.45, 0.2), new THREE.MeshBasicMaterial({color: '#fff6d8', toneMapped: false})); L.position.set(ox + Math.cos(yaw) * (j - 2.5) * 0.7, 16.3 + (j % 2) * 0.5, oz - Math.sin(yaw) * (j - 2.5) * 0.7); L.rotation.y = yaw; k.add(L); }
		}
		// флаги на трибуне
		for (let f = 0; f < 4; f++) { const lx = -10 + f * 6.5, d = RW + 6 + 13 * 0.9; tbox(k, 1.4, 0.9, 0.05, clothTex(160 + s * 4 + f, ['#c23a3a', '#2a6ac2', '#e0b030', '#2fa8a2'][f], ''), [Math.sin(yaw) * d + Math.cos(yaw) * lx, 7.8, Math.cos(yaw) * d - Math.sin(yaw) * lx], yaw); }
	}
	// зрители: инстансы (тело, голова, две руки)
	const N = seats.length; const r = rng(77);
	const shirts = ['#c23a3a', '#2a6ac2', '#e0b030', '#2fa8a2', '#e8e0d0', '#6a3d9a', '#3a3a44', '#d86a2a', '#4a8a3a', '#a8a8b0'];
	const skins = ['#f2d2b6', '#e3b08a', '#c98e6a', '#a86f4a', '#7a4a2e'];
	const body = new THREE.InstancedMesh(new THREE.CapsuleGeometry(0.2, 0.42, 3, 8), toon('#ffffff'), N);
	const head = new THREE.InstancedMesh(new THREE.SphereGeometry(0.13, 10, 8), toon('#ffffff'), N);
	const arm = new THREE.InstancedMesh(new THREE.CapsuleGeometry(0.06, 0.4, 2, 6), toon('#ffffff'), N * 2);
	const col = new THREE.Color(); const ph: number[] = [];
	for (let i = 0; i < N; i++) {
		const sh = shirts[Math.floor(r() * shirts.length)], sk = skins[Math.floor(r() * skins.length)];
		body.setColorAt(i, col.set(shade(sh, (r() - 0.5) * 0.3))); head.setColorAt(i, col.set(sk));
		arm.setColorAt(2 * i, col.set(sh)); arm.setColorAt(2 * i + 1, col.set(sh)); ph.push(r() * 6.28);
	}
	k.add(body); k.add(head); k.add(arm);
	const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), E = new THREE.Euler(), P = new THREE.Vector3(), S1 = new THREE.Vector3(1, 1, 1);
	let last = -1;
	const tick = (T: number) => {
		if (T === last) return; last = T;
		const ch = TOURN.cheer;
		for (let i = 0; i < N; i++) {
			const [x, y, z, yaw] = seats[i]; const p = ph[i];
			const jump = ch > 0.6 ? Math.max(0, Math.sin(T * 7 + p)) * 0.12 * ch : Math.sin(T * 1.5 + p) * 0.01;
			P.set(x, y + 0.42 + jump, z); Q.setFromEuler(E.set(0, yaw, 0)); M.compose(P, Q, S1); body.setMatrixAt(i, M);
			P.set(x, y + 0.88 + jump, z); M.compose(P, Q, S1); head.setMatrixAt(i, M);
			const up = Math.min(1, ch * (0.6 + 0.4 * Math.sin(T * 5 + p * 2)));
			for (const sd of [-1, 1]) {
				const ax = x + Math.cos(yaw) * sd * 0.24, az = z - Math.sin(yaw) * sd * 0.24;
				const ang = (PI - 0.3) * up * (sd * 0.15 + 0.92);
				P.set(ax, y + 0.62 + jump + Math.cos(PI - ang) * -0.0, az);
				Q.setFromEuler(E.set(0, yaw, sd * ang, 'YXZ')); M.compose(P.set(ax + Math.cos(yaw) * sd * Math.sin(ang) * 0.2, y + 0.6 + jump - Math.cos(ang) * 0.2, az - Math.sin(yaw) * sd * Math.sin(ang) * 0.2), Q, S1);
				arm.setMatrixAt(2 * i + (sd > 0 ? 1 : 0), M);
			}
		}
		body.instanceMatrix.needsUpdate = true; head.instanceMatrix.needsUpdate = true; arm.instanceMatrix.needsUpdate = true;
	};
	k.loc.tick = tick;
});
