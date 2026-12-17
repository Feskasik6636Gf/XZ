// Обувной магазин «5 лет назад»: открытая коробка 9 × 7 м (вход — сторона +z, туда смотрит камера с улицы), без потолка,
// дневной свет через витрину. Стены коробок до потолка, жёлтые коробки горкой, прилавок с кассой, примерочная лавка, зеркало,
// плакаты, лампы, ковёр, мерка для стопы, кот. Улица перед входом: тротуар, вывеска, табличка «5 YEARS AGO» ставит шот.
import * as THREE from 'three';
import {defineLocation, tiles, paintedWall, signTex, decalPlane, Batch, toon, canvas, tex, rng, inkLine, grain, shade} from '../../kit/location';
import {poster} from '../../engine/sets/dress';
import {pavers} from '../../engine/sets/paint';

const PI = Math.PI;
export const SH = {w: 9, d: 7, h: 3.4, counter: [2.6, 0, -1.6] as number[], hero: [-0.6, 0, 0.6] as number[]};
const BOX = ['#e8503a', '#2f8ad8', '#36b86e', '#8a5ad8', '#f08a2a', '#2fb8b8', '#d8d0c0', '#3a3a4a', '#ff7aa8', '#b88a5a'];

export const useShoes = defineLocation('shoes', [1200, 0, 0], (k) => {
	const {w, d, h} = SH;
	k.ground('#9a96a0');
	// пол: плитка в шашку
	k.mesh(new THREE.PlaneGeometry(w, d), toon('#ffffff', {map: tiles(4, '#e8dcc0', 10)}), [0, 0.001, 0], [-PI / 2, 0, 0], false);
	// улица перед входом
	const pv = pavers(9, 512, '#b8b0b8'); pv.repeat.set(10, 3);
	k.mesh(new THREE.PlaneGeometry(40, 10), toon('#ffffff', {map: pv}), [0, 0.0, d / 2 + 5], [-PI / 2, 0, 0], false);
	// стены: задняя и боковые (крашеные), фасад с витриной по краям входа
	const wall = (W: number, col: string, seed: number) => toon('#ffffff', {map: paintedWall(seed, W, h, {base: col, plinth: shade(col, -0.25), plinthH: 0.3})});
	k.mesh(new THREE.PlaneGeometry(w, h), wall(w, '#f4c8a8', 21), [0, h / 2, -d / 2], [0, 0, 0], false);
	k.mesh(new THREE.PlaneGeometry(d, h), wall(d, '#a8d8c8', 22), [-w / 2, h / 2, 0], [0, PI / 2, 0], false);
	k.mesh(new THREE.PlaneGeometry(d, h), wall(d, '#a8d8c8', 23), [w / 2, h / 2, 0], [0, -PI / 2, 0], false);
	const b = new Batch();
	const B = (c: string, x: number, y0: number, z: number, W: number, H: number, D: number, ry = 0) => b.box(c, x, y0 + H / 2, z, W, H, D, ry);
	const r = rng(7);
	// фасад: простенки, козырёк, рама витрины
	B('#2f6a9a', -w / 2 + 1.2, 0, d / 2, 2.4, h, 0.25); B('#2f6a9a', w / 2 - 1.2, 0, d / 2, 2.4, h, 0.25);
	B('#2f6a9a', 0, h - 0.6, d / 2, w, 0.6, 0.25);
	B('#e8503a', 0, h - 0.7, d / 2 + 0.6, w + 0.4, 0.12, 1.2);
	for (let i = 0; i < 9; i++) B(i % 2 ? '#ffffff' : '#e8503a', -w / 2 - 0.1 + i * 1.15, h - 0.95, d / 2 + 1.15, 1.15, 0.26, 0.06);   // полосатый край маркизы
	// стеллажи с коробками вдоль задней стены и левой стены
	for (let sx = -3.9; sx <= 3.9; sx += 1.3) {
		B('#8a5a3a', sx, 0, -d / 2 + 0.25, 1.24, 0.06, 0.5);
		for (let row = 0; row < 7; row++) {
			const y = 0.08 + row * 0.42; B('#7a4a2e', sx, y + 0.36, -d / 2 + 0.25, 1.24, 0.04, 0.5);
			for (let c = 0; c < 3; c++) { const col = BOX[Math.floor(r() * BOX.length)]; B(col, sx - 0.4 + c * 0.4, y, -d / 2 + 0.27, 0.36, 0.2 + r() * 0.1, 0.44); }
		}
	}
	for (let sz = -2.8; sz <= 1.6; sz += 1.1) for (let row = 0; row < 6; row++) {
		const y = 0.1 + row * 0.45; B('#7a4a2e', -w / 2 + 0.3, y + 0.38, sz, 0.5, 0.04, 1.05);
		// на боковой полке — образцы обуви (носок вперёд)
		for (let c = 0; c < 2; c++) { const col = BOX[Math.floor(r() * BOX.length)]; B(col, -w / 2 + 0.32, y + 0.42, sz - 0.25 + c * 0.5, 0.26, 0.1, 0.12); B('#ffffff', -w / 2 + 0.32, y + 0.42, sz - 0.25 + c * 0.5 + 0.04, 0.27, 0.03, 0.13); }
	}
	// горка жёлтых коробок у правой стены (до потолка) — «те жёлтые»
	for (let row = 0; row < 11; row++) for (let c = 0; c < 6 - Math.floor(row / 3); c++) {
		const y = row * 0.27, z = -0.6 + c * 0.46 - row * 0.03; B(row % 4 === 3 ? '#ffe46a' : '#ffd23a', w / 2 - 0.45 - (row % 2) * 0.04, y, z, 0.6, 0.26, 0.44, (r() - 0.5) * 0.1);
		B('#e8a82a', w / 2 - 0.45 - (row % 2) * 0.04 - 0.31, y + 0.1, z, 0.02, 0.06, 0.3);
	}
	// прилавок с кассой
	const [cx, , cz] = SH.counter;
	B('#c0502a', cx, 0, cz, 2.4, 1.0, 0.8); B('#f4e6c8', cx, 1.0, cz, 2.5, 0.06, 0.9);
	B('#3a3a4a', cx + 0.6, 1.06, cz - 0.1, 0.5, 0.22, 0.4); B('#5a5a6a', cx + 0.6, 1.28, cz - 0.2, 0.42, 0.18, 0.08); B('#9ae0a8', cx + 0.6, 1.33, cz - 0.15, 0.32, 0.08, 0.02);
	B('#e8e0d0', cx - 0.7, 1.06, cz, 0.35, 0.02, 0.25);              // газета продавца
	B('#ffd23a', cx - 0.2, 1.06, cz + 0.2, 0.18, 0.12, 0.12);         // стаканчик с ручками
	// примерочная лавка, коврик, зеркало, мерка для стопы
	B('#2f8ad8', -1.6, 0, 1.2, 2.0, 0.45, 0.5); B('#ff7aa8', -1.6, 0.45, 1.2, 2.0, 0.08, 0.5);
	B('#d8c8a8', -1.6, 0, 2.2, 2.8, 0.01, 1.4);
	B('#c9e6f0', -w / 2 + 0.05, 0.3, 2.2, 0.04, 1.6, 0.6);           // зеркало
	B('#8a8a9a', -0.2, 0, 1.6, 0.22, 0.03, 0.38); B('#b8b8c8', -0.2, 0.03, 1.5, 0.08, 0.04, 0.18);
	// лампы-шары на шнурах
	for (const [x, z] of [[-2.5, -1], [0, -1], [2.2, -0.2], [-1.5, 1.4], [1.5, 1.4]]) { B('#2a2230', x, 2.5, z, 0.02, 0.9, 0.02); }
	k.add(b.build({}, {cast: true}));
	for (const [x, z] of [[-2.5, -1], [0, -1], [2.2, -0.2], [-1.5, 1.4], [1.5, 1.4]]) { const m = k.mesh(new THREE.SphereGeometry(0.17, 16, 12), new THREE.MeshBasicMaterial({color: '#fff2c8'}), [x, 2.45, z]); m.castShadow = false; }
	k.prop('furn_pottedPlant', 1.2, -w / 2 + 0.5, d / 2 - 0.6, 0.3);
	k.prop('furn_trashcan', 0.4, cx + 1.4, cz + 0.55, 0);
	k.prop('furn_coatRack', 1.8, -w / 2 + 0.5, -0.2, 0.5);
	k.prop('furn_boxOpen', 0.45, 0.8, 0.2, 0.7); k.prop('furn_boxClosed', 0.4, 1.2, -0.3, 0.2);
	// плакаты и вывески
	const add = (m: THREE.Mesh, p: number[], ry = 0) => { m.position.set(p[0], p[1], p[2]); m.rotation.y = ry; k.add(m); };
	add(decalPlane(poster(11, 'SALE', 'EVERYTHING -10%', '#ffd23a', '#c0302a'), 0.8, 1.1), [-1.6, 1.9, -d / 2 + 0.02]);
	add(decalPlane(poster(12, 'RUN!', 'NEW SEASON', '#2fb8d8', '#ffffff'), 0.7, 1.0), [1.6, 2.0, -d / 2 + 0.02]);
	add(decalPlane(signTex("STAN'S SHOES", 3.2, 0.5, {bg: '#ffd23a', fg: '#c0302a', seed: 4}), 3.2, 0.5), [0, h - 0.3, d / 2 + 0.14]);
	add(decalPlane(signTex('NO REFUNDS', 0.7, 0.22, {bg: '#ffffff', fg: '#c0302a', seed: 6}), 0.7, 0.22), [cx, 0.7, cz + 0.41]);
	add(decalPlane(signTex('COUPONS ACCEPTED*', 1.0, 0.2, {bg: '#36b86e', fg: '#ffffff', seed: 8}), 1.0, 0.2), [-w / 2 + 0.02, 2.0, -1.5], PI / 2);
	// витрина снаружи: две «стеклянные» плоскости и выставленная обувь
	const glass = toon('#bfe6f2', {transparent: true, opacity: 0.25, depthWrite: false});
	for (const s of [-1, 1]) { const g = k.mesh(new THREE.PlaneGeometry(2.2, 2.2), glass, [s * (w / 2 - 1.2), 1.4, d / 2 + 0.14], [0, 0, 0], false); g.layers.set(1); }
	// улица: фонарь, урна, велосипедная стойка, гидрант
	k.prop('streetLight', 5, -6.5, d / 2 + 2.6, PI / 2);
	k.prop('hydrant', 0.7, 5.6, d / 2 + 1.6, 0);
	k.prop('trash', 0.9, -5.4, d / 2 + 1.4, 0.3);
	// соседние фасады слева и справа от магазина
	const nb = new Batch();
	nb.box('#c98a6a', -w / 2 - 3.5, 2.5, 0.5, 7, 5, 7); nb.box('#8ab8d8', w / 2 + 3.5, 3, 0.5, 7, 6, 7);
	k.add(nb.build({}, {cast: true}));
	k.horizon({keep: [[-14, -10, 14, 18]], seed: 12});
});
export {grain, inkLine, canvas, tex};
