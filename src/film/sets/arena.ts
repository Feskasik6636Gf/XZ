// Арена симуляции: каменный круг на песчаном плато, колонны, обломки, знамёна; на горизонте — «цивилизации»,
// башни которых растут и уходят в землю (CIV.k: 0 = нет, 1 = выросли, CIV.sink: 0..1 — рушатся). Закат.
import * as THREE from 'three';
import {defineLocation, paintedWall, signTex, decalPlane, tiledPlane, tiles, Batch, toon} from '../../kit/location';
import {gravel, facade, FACADES} from '../../engine/sets/paint';
import {stoneTex, crateTex, clothTex, metalTex, tbox, tcyl} from './detail';

export const CIV = {k: 1, sink: 0};
export const RING = 6;   // радиус круга, м

export const useArena = defineLocation('arena', [1200, 0, 0], (k) => {
	const PI = Math.PI;
	k.ground('#c49a72');
	k.mesh(tiledPlane(120, 120, 8), toon('#ffffff', {map: gravel(21, 512, '#c9a27a')}), [0, 0.0, 0], [-PI / 2, 0, 0], false);
	// каменный круг
	k.mesh(new THREE.CylinderGeometry(RING, RING + 0.3, 0.3, 48), toon('#ffffff', {map: tiles(23, '#a89a8c', 10)}), [0, 0.0, 0]);
	k.mesh(new THREE.TorusGeometry(RING + 0.05, 0.12, 6, 64), toon('#ffffff', {map: stoneTex(24, '#8a7a6e')}), [0, 0.3, 0], [PI / 2, 0, 0]);
	// колонны по кругу (часть сломаны)
	for (let i = 0; i < 10; i++) {
		const a = (i / 10) * PI * 2 + 0.2, r = RING + 1.6; const x = Math.sin(a) * r, z = Math.cos(a) * r;
		const h = i % 3 === 1 ? 1.2 + (i % 2) * 0.6 : 4.2;
		const cm = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.48, h, 14), toon('#ffffff', {map: stoneTex(40 + i, '#c8b8a2')})); cm.position.set(x, h / 2, z); cm.castShadow = true; cm.receiveShadow = true; k.add(cm);
		tbox(k, 1.2, 0.3, 1.2, stoneTex(52, '#a89a8a'), [x, 0, z]);
		if (h > 3) tbox(k, 1.1, 0.3, 1.1, stoneTex(53, '#a89a8a'), [x, h, z]);
		else for (let j = 0; j < 3; j++) tbox(k, 0.6, 0.4, 0.5, stoneTex(54 + j, '#b0a090'), [x + (j - 1) * 0.7 + 0.4, 0, z + (j % 2) * 0.6 - 0.3], j);
	}
	// камни и обломки вокруг (с фактурой кладки)
	for (let i = 0; i < 30; i++) { const a = i * 2.39, r = RING + 3 + (i % 7) * 1.7; tbox(k, 0.5 + (i % 3) * 0.3, 0.4 + (i % 4) * 0.15, 0.4 + (i % 5) * 0.2, stoneTex(60 + (i % 6), i % 2 ? '#a08a74' : '#8c7864'), [Math.sin(a) * r, 0, Math.cos(a) * r], i); }
	// стойки с оружием, деревянные манекены, ящики, бочки, верёвки
	const wood = crateTex(71, '#8a5a34');
	for (const [x, z, yaw] of [[-8.6, 3.5, 1.2], [8.4, 4.2, -1.1], [-3.5, 9.0, 0.2]] as number[][]) {
		const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = yaw; k.add(g);
		for (const sx of [-0.8, 0.8]) { const post = new THREE.Mesh(new THREE.BoxGeometry(0.1, 1.6, 0.1), toon('#ffffff', {map: wood})); post.position.set(sx, 0.8, 0); g.add(post); }
		const bar = new THREE.Mesh(new THREE.BoxGeometry(1.8, 0.08, 0.1), toon('#ffffff', {map: wood})); bar.position.y = 1.45; g.add(bar);
		for (let j = 0; j < 5; j++) { const st = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 1.7, 6), toon('#ffffff', {map: metalTex(72 + j, j % 2 ? '#8a6a4a' : '#9aa2aa', 1, 128)})); st.position.set(-0.6 + j * 0.3, 0.85, 0.08); st.rotation.z = 0.12; g.add(st); }
		g.traverse((o: any) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
	}
	for (const [x, z] of [[-9.5, -2.5], [9.2, -3.2], [2.5, 9.6]]) {
		tcyl(k, 0.12, 1.7, wood, [x, 0, z]);
		const arm = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.1, 0.1), toon('#ffffff', {map: wood})); arm.position.set(x, 1.3, z); arm.rotation.y = x; arm.castShadow = true; k.add(arm);
		const hd = new THREE.Mesh(new THREE.SphereGeometry(0.18, 12, 8), toon('#ffffff', {map: crateTex(73, '#c9a87a')})); hd.position.set(x, 1.85, z); hd.castShadow = true; k.add(hd);
	}
	for (const [x, z, s2] of [[-10, 6, 0], [-9.3, 6.6, 1], [10.5, 1.5, 2], [6.5, 9.5, 3]]) tbox(k, 0.7, 0.6, 0.7, crateTex(74 + s2, '#a8784a', s2 % 2 ? 'WATER' : ''), [x, 0, z], s2 * 0.7);
	for (const [x, z] of [[-10.6, 5.2], [10.9, 2.4], [7.2, 10.1]]) tcyl(k, 0.32, 0.85, crateTex(78, '#7a5030'), [x, 0, z]);
	// пучки сухой травы
	const grassM = new THREE.MeshToonMaterial({color: '#a89a5a', side: THREE.DoubleSide});
	for (let i = 0; i < 60; i++) { const a = i * 1.7, r = RING + 2 + (i * 7.3) % 18; const gm = new THREE.Mesh(new THREE.ConeGeometry(0.18, 0.35 + (i % 3) * 0.1, 5), grassM); gm.position.set(Math.sin(a) * r, 0.17, Math.cos(a) * r); k.add(gm); }
	const b = new Batch();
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
		const f = decalPlane(clothTex(30 + i, '#8a2a3a', txt), 0.8, 1.6); f.position.set(x * 0.93, 3.1, z * 0.93); f.lookAt(0, 3.1, 0); k.add(f);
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
	for (let i = 0; i < 4; i++) k.mesh(new THREE.ConeGeometry(10 + i * 2, 12 + i * 3, 4), toon('#ffffff', {map: stoneTex(90 + i, '#d9b88a')}), [-50 + i * 34, (12 + i * 3) / 2, -110 - (i % 2) * 20], [0, PI / 4, 0], false);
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
