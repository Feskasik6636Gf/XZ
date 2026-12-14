// Арена симуляции: каменный круг на песчаном плато, колонны, обломки, знамёна; на горизонте — «цивилизации»,
// башни которых растут и уходят в землю (CIV.k: 0 = нет, 1 = выросли, CIV.sink: 0..1 — рушатся). Закат.
import * as THREE from 'three';
import {defineLocation, paintedWall, signTex, decalPlane, tiledPlane, tiles, Batch, toon} from '../../kit/location';
import {gravel, facade, FACADES} from '../../engine/sets/paint';

export const CIV = {k: 1, sink: 0};
export const RING = 6;   // радиус круга, м

export const useArena = defineLocation('arena', [1200, 0, 0], (k) => {
	const PI = Math.PI;
	k.ground('#c49a72');
	k.mesh(tiledPlane(120, 120, 8), toon('#ffffff', {map: gravel(21, 512, '#c9a27a')}), [0, 0.0, 0], [-PI / 2, 0, 0], false);
	// каменный круг
	k.mesh(new THREE.CylinderGeometry(RING, RING + 0.3, 0.3, 48), toon('#ffffff', {map: tiles(23, '#a89a8c', 10)}), [0, 0.0, 0]);
	k.mesh(new THREE.TorusGeometry(RING + 0.05, 0.12, 6, 64), toon('#7a6a5e'), [0, 0.3, 0], [PI / 2, 0, 0]);
	// колонны по кругу (часть сломаны)
	const b = new Batch();
	for (let i = 0; i < 10; i++) {
		const a = (i / 10) * PI * 2 + 0.2, r = RING + 1.6; const x = Math.sin(a) * r, z = Math.cos(a) * r;
		const h = i % 3 === 1 ? 1.2 + (i % 2) * 0.6 : 4.2;
		b.cyl('#b8a898', x, h / 2, z, 0.42, 0.48, h, 12);
		b.box('#9a8a7c', x, 0.15, z, 1.2, 0.3, 1.2);
		if (h > 3) b.box('#9a8a7c', x, h + 0.15, z, 1.1, 0.3, 1.1);
		else for (let j = 0; j < 3; j++) b.box('#a89888', x + (j - 1) * 0.7 + 0.4, 0.2, z + (j % 2) * 0.6 - 0.3, 0.6, 0.4, 0.5, j);
	}
	// камни и обломки вокруг
	for (let i = 0; i < 30; i++) { const a = i * 2.39, r = RING + 3 + (i % 7) * 1.7; b.box(i % 2 ? '#a08a74' : '#8c7864', Math.sin(a) * r, 0.2, Math.cos(a) * r, 0.5 + (i % 3) * 0.3, 0.4 + (i % 4) * 0.15, 0.5 + (i % 5) * 0.2, i); }
	// подставки-жаровни
	for (const a of [0.9, 2.5, 4.0, 5.5]) { const x = Math.sin(a) * (RING + 0.8), z = Math.cos(a) * (RING + 0.8); b.cyl('#4a3a34', x, 0.6, z, 0.08, 0.12, 1.2, 8); b.cyl('#5a4038', x, 1.25, z, 0.3, 0.18, 0.2, 10); }
	k.add(b.build({}, {cast: true}));
	// огонь в жаровнях: светящиеся конусы
	const fireM = new THREE.MeshBasicMaterial({color: '#ffb85a', toneMapped: false});
	const fires: THREE.Mesh[] = [];
	for (const a of [0.9, 2.5, 4.0, 5.5]) { const m = k.mesh(new THREE.ConeGeometry(0.2, 0.5, 8), fireM, [Math.sin(a) * (RING + 0.8), 1.6, Math.cos(a) * (RING + 0.8)], [0, 0, 0], false); fires.push(m); }
	// знамёна на высоких колоннах
	for (const [i, txt] of [[0, 'I'], [3, 'X'], [6, 'C'], [9, 'M']] as [number, string][]) {
		const a = (i / 10) * PI * 2 + 0.2, r = RING + 1.6; const x = Math.sin(a) * r, z = Math.cos(a) * r;
		const f = decalPlane(signTex(txt, 0.8, 1.6, {bg: '#8a2a3a', fg: '#f4e2b0', seed: 30 + i}), 0.8, 1.6); f.position.set(x * 0.93, 3.1, z * 0.93); f.lookAt(0, 3.1, 0); k.add(f);
	}
	// деревья-кипарисы и кусты
	for (let i = 0; i < 9; i++) k.prop('trees', 6 + (i % 3), -26 + i * 6.5, -24 - (i % 2) * 4, i * 1.3, {node: 'NormalTree_' + ((i % 5) + 1), toon: {sat: 0.5, tint: '#b9c98c'}, ink: false});
	for (let i = 0; i < 6; i++) k.prop('trees', 5 + (i % 2), 22 + (i % 2) * 3, -10 + i * 6, i, {node: 'NormalTree_' + ((i % 5) + 1), toon: {sat: 0.5, tint: '#c9c98c'}, ink: false});
	// «цивилизации»: башни на дальнем плане (z от -40 до -80), растут/уходят
	const civ = new THREE.Group(); k.add(civ);
	const towers: {m: THREE.Mesh; h: number; d: number}[] = [];
	for (let i = 0; i < 16; i++) {
		const st = FACADES[i % FACADES.length]; const f = facade(st, 50 + i, 2, 6, 128);
		const w = 6 + (i % 3) * 2, h = 18 + ((i * 7) % 5) * 7; const x = -60 + i * 8 + ((i * 13) % 5), z = -45 - ((i * 11) % 4) * 9;
		const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, w), toon('#ffffff', {map: f.map}));
		m.geometry.translate(0, h / 2, 0); m.position.set(x, 0, z); m.castShadow = false; m.receiveShadow = true; civ.add(m);
		towers.push({m, h, d: (i * 0.37) % 1});
	}
	// пирамиды и купола «древних» (всегда стоят, дальше)
	for (let i = 0; i < 4; i++) k.mesh(new THREE.ConeGeometry(10 + i * 2, 12 + i * 3, 4), toon('#d9b88a'), [-50 + i * 34, (12 + i * 3) / 2, -110 - (i % 2) * 20], [0, PI / 4, 0], false);
	k.horizon({city: false, seed: 7});
	k.loc.tick = (T) => {
		for (const t of towers) {
			const grow = Math.min(1, Math.max(0, CIV.k * 1.4 - t.d * 0.4));
			const sink = Math.min(1, Math.max(0, CIV.sink * 1.4 - t.d * 0.4));
			const s = Math.max(0.001, grow * (1 - sink));
			t.m.scale.set(1, s, 1); t.m.visible = s > 0.01;
		}
		fires.forEach((f, i) => { f.scale.set(1, 0.8 + 0.3 * Math.sin(T * 17 + i * 2), 1); });
	};
	void paintedWall;
});
