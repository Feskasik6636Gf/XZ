// Уличный зал (флешбэк): асфальтовая площадка за гаражами, рама с боксёрскими мешами, самодельный ринг, покрышки,
// гантели, лавки, плакат турнира. Пасмурно. MESH.swing — качание мешка (шоты задают до useYard).
import * as THREE from 'three';
import {defineLocation, paintedWall, signTex, decalPlane, tiledPlane, Batch, toon} from '../../kit/location';
import {asphalt} from '../../engine/sets/paint';
import {graffiti, poster, laundryLine, catenary} from '../../engine/sets/dress';
import {crateTex, metalTex, tbox, tcyl, clutter} from './detail';

export const BAG = {swing: 0};
export const BAGS: [number, number][] = [[-3, -3], [-0.6, -3]];

export const useYard = defineLocation('yard', [1400, 0, 0], (k) => {
	const PI = Math.PI;
	k.ground('#77745f');
	k.mesh(tiledPlane(40, 30, 6), toon('#ffffff', {map: asphalt(7, 1024, '#615e6a')}), [0, 0, 0], [-PI / 2, 0, 0], false);
	// стена гаражей сзади (z = -7)
	const cols = ['#6f8a9a', '#8a6a5a', '#7a8a6a', '#9a8a5a', '#6a6a8a'];
	for (let i = 0; i < 5; i++) {
		const x = -8.4 + i * 4.2;
		k.box(4.1, 2.8, 5, '#b8ab95', [x, 0, -9.5]);
		k.box(4.3, 0.18, 5.4, '#5a5560', [x, 2.8, -9.5]);
		k.mesh(new THREE.PlaneGeometry(3.1, 2.3), toon('#ffffff', {map: paintedWall(60 + i, 3.1, 2.3, {base: cols[i], plinth: '#4a4048', plinthH: 0.25, ppm: 140})}), [x, 1.15, -6.99], [0, 0, 0], false);
	}
	const gr = decalPlane(graffiti(9, 'СИЛА'), 3.0, 1.2); gr.position.set(-4.2, 1.5, -6.96); k.add(gr);
	const ps = decalPlane(poster(21, 'ТУРНИР', 'юниоры до 18', '#e8c25a', '#2a2230'), 0.6, 0.85); ps.position.set(2.1, 1.6, -6.96); k.add(ps);
	const ps2 = decalPlane(poster(22, 'ТУРНИР', 'финал в субботу', '#e8c25a', '#2a2230'), 0.6, 0.85); ps2.position.set(2.9, 1.6, -6.96); k.add(ps2);
	// рама для мешков
	const b = new Batch();
	b.box('#3a4048', -4.2, 1.35, -3, 0.12, 2.7, 0.12); b.box('#3a4048', 0.6, 1.35, -3, 0.12, 2.7, 0.12); b.box('#3a4048', -1.8, 2.7, -3, 5.0, 0.12, 0.12);
	// самодельный ринг справа: столбы + канаты
	const R = [[3, -1.5], [7, -1.5], [7, 2.5], [3, 2.5]];
	for (const [x, z] of R) b.cyl('#c23b3b', x, 0.65, z, 0.07, 0.07, 1.3, 8);
	b.box('#8a7a6a', 5, 0.06, 0.5, 4.2, 0.12, 4.2);
	// покрышки, гантели, лавки
	for (let i = 0; i < 4; i++) b.cyl('#2a2830', -6.5, 0.12 + i * 0.24, 1.5, 0.42, 0.42, 0.22, 16);
	for (let i = 0; i < 3; i++) b.cyl('#2a2830', -5.6, 0.12, 2.6 + i * 0.1, 0.42, 0.42, 0.22, 16, PI / 2 - 0.3);
	for (let i = 0; i < 3; i++) { b.box('#4a4048', -2 + i * 0.5, 0.06, 1.8, 0.35, 0.12, 0.12); b.cyl('#3a3440', -2.17 + i * 0.5, 0.1, 1.8, 0.1, 0.1, 0.08, 10, 0, PI / 2); b.cyl('#3a3440', -1.83 + i * 0.5, 0.1, 1.8, 0.1, 0.1, 0.08, 10, 0, PI / 2); }
	for (let i = 0; i < 20; i++) b.box('#9a948a', -19 + i * 2, 0.06, -6.7, 1.95, 0.12, 0.25);
	k.add(b.build({}, {cast: true}));
	// канаты (тонкие трубки)
	const rope = (a: number[], c: number[], y: number) => { const g = new THREE.CylinderGeometry(0.025, 0.025, Math.hypot(c[0] - a[0], c[1] - a[1]), 6); g.rotateX(PI / 2);
		return k.mesh(g, toon('#f0ece0'), [(a[0] + c[0]) / 2, y, (a[1] + c[1]) / 2], [0, Math.atan2(c[0] - a[0], c[1] - a[1]), 0]); };
	for (let i = 0; i < 4; i++) for (const y of [0.6, 1.0]) rope(R[i], R[(i + 1) % 4], y);
	// мешки: группы с шарниром у рамы, качание в tick
	const bagM = toon('#a8483a'), bandM = toon('#2a2830');
	const bags: THREE.Group[] = [];
	for (const [x, z] of BAGS) {
		const g = new THREE.Group(); g.position.set(x, 2.64, z); k.add(g);
		const chain = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.015, 0.5, 4), bandM); chain.position.y = -0.25; g.add(chain);
		const bag = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.24, 1.1, 18), bagM); bag.position.y = -1.05; bag.castShadow = true; bag.receiveShadow = true; g.add(bag);
		for (const y of [-0.62, -1.48]) { const band = new THREE.Mesh(new THREE.CylinderGeometry(0.25, 0.25, 0.06, 18), bandM); band.position.y = y; g.add(band); }
		bags.push(g);
	}
	k.loc.parts.bag0 = bags[0];
	k.prop('bench', 0.85, -6.8, -1.5, PI / 2);
	k.prop('bench', 0.85, 1.2, 4.2, 0);
	k.prop('trash', 1.0, 8.6, -5.8);
	k.prop('pole', 9, -12, -5.2, 0); k.prop('pole', 9, 12, -5.2, 0);
	k.prop('streetLight', 6, 9.5, 3, -PI / 2);
	k.prop('cone', 0.7, -3.8, 4.4, 0.4);
	k.prop('furn_boxOpen', 0.5, 8.0, -4.6, 0.6);
	// мелочь двора: мусорный контейнер, барьер, указатель, ящики, бутылки воды, канистры, провода и бельё
	k.prop('dumpster', 1.3, -9.5, -5.6, 0.1); k.prop('barrier', 0.9, 0.2, 5.6, 0.2); k.prop('streetSign', 3, -10.5, 2.5, 1.2);
	k.prop('trafficLight', 4.5, 13, 5, -PI / 2); k.prop('awning', 1.2, -1.5, -6.6, 0);
	for (const [x, z, sd] of [[7.6, -4.9, 1], [8.3, -4.2, 2], [-8.2, -4.6, 3], [-7.6, -3.9, 4]]) tbox(k, 0.6, 0.5, 0.6, crateTex(80 + sd, '#a8784a', sd % 2 ? 'ИНВЕНТАРЬ' : ''), [x, 0, z], sd);
	for (const [x, z, sd] of [[2.6, -1.9, 1], [2.75, -2.05, 2], [2.5, -2.15, 3]]) tcyl(k, 0.04, 0.25, metalTex(90 + sd, '#7ab8d8', 1, 64), [x, 0.12, z]);
	tcyl(k, 0.18, 0.5, metalTex(94, '#c23b3b', 1, 128), [-8.8, 0, -3.2]); tcyl(k, 0.18, 0.5, metalTex(95, '#3a7a4a', 1, 128), [-8.4, 0, -3.4]);
	tbox(k, 1.2, 0.75, 0.6, metalTex(96, '#5f6a78', 2), [2.2, 0, -2.4], 0.1); clutter(k, 2.2, 0.75, -2.4, 7, 0.35);
	laundryLine(k.g, new THREE.Vector3(-12, 3.6, -6.4), new THREE.Vector3(-4, 3.4, -6.4), 5);
	for (const z of [-6.9, -7.1]) catenary(k.g, new THREE.Vector3(-12, 8.6, z), new THREE.Vector3(12, 8.6, z), 0.9);
	for (let i = 0; i < 7; i++) k.prop('trees', 7 + (i % 3), -16 + i * 5.5, -15 - (i % 2) * 3, i * 1.3, {node: 'NormalTree_' + ((i % 5) + 1), toon: {sat: 0.55, light: 0.95, tint: i % 2 ? '#b9d39a' : '#a9c98c'}, ink: false});
	const sg = decalPlane(signTex('СЕКЦИЯ БОКСА', 2.2, 0.4, {bg: '#2c6f9a', fg: '#fff6e0', seed: 5}), 2.2, 0.4); sg.position.set(-1.8, 3.05, -2.98); k.add(sg);
	k.horizon({keep: [[-30, -30, 30, 30]], seed: 11});
	k.loc.tick = (T) => { bags.forEach((g, i) => { g.rotation.x = BAG.swing * (i === 0 ? 1 : 0.2) * Math.sin(T * 5.2 + i); g.rotation.z = 0.02 * Math.sin(T * 1.3 + i * 2); }); };
});
