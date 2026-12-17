// ДЕМО-локация шаблона: ряд гаражей во дворе (вечер). Показывает приём, а не готовую декорацию для вашего фильма:
// своя локация под каждую тему собирается так же — пол, стены с рисованными текстурами, 20+ предметов, дальний план.
import * as THREE from 'three';
import {defineLocation, paintedWall, signTex, decalPlane, tiledPlane, Batch, toon} from '../../kit/location';
import {asphalt} from '../../engine/sets/paint';
import {graffiti, poster} from '../../engine/sets/dress';

export const useGarages = defineLocation('garages', [1000, 0, 0], (k) => {
	const PI = Math.PI;
	k.ground('#77745f');
	// асфальтовая площадка 40×30 м, повтор текстуры каждые 6 м
	const asph = asphalt(5, 1024, '#5f5c66');
	k.mesh(tiledPlane(40, 30, 6), toon('#ffffff', {map: asph}), [0, 0, 0], [-PI / 2, 0, 0], false);
	// ряд из 6 гаражей вдоль z = -6: коробки + рисованные ворота (каждые со своим цветом, ржавчиной, номером)
	const cols = ['#6f8a9a', '#8a6a5a', '#7a8a6a', '#9a8a5a', '#6a6a8a', '#8a5a5a'];
	for (let i = 0; i < 6; i++) {
		const x = -10.5 + i * 4.2;
		k.box(4.1, 2.8, 6, '#b8ab95', [x, 0, -9]);                                  // корпус
		k.box(4.3, 0.18, 6.4, '#5a5560', [x, 2.8, -9]);                             // крыша-козырёк
		const door = k.mesh(new THREE.PlaneGeometry(3.1, 2.3), toon('#ffffff', {map: paintedWall(20 + i, 3.1, 2.3, {base: cols[i], plinth: '#4a4048', plinthH: 0.25, ppm: 160})}), [x, 1.15, -5.99], [0, 0, 0], false);
		door.userData.door = i;
		const num = decalPlane(signTex(String(11 + i), 0.5, 0.32, {bg: '#efe6d0', fg: '#2a2230', seed: i}), 0.5, 0.32); num.position.set(x + 1.25, 2.45, -5.97); k.add(num);
	}
	// граффити и объявления на стенах (рисуются кодом, текст по-русски)
	const gr = decalPlane(graffiti(4, 'HIGHER'), 3.2, 1.25); gr.position.set(-6.3, 1.4, -5.96); k.add(gr);
	const ps = decalPlane(poster(7, 'GARAGE WANTED', '8-900-...', '#e8d8a8', '#2a2230'), 0.5, 0.7); ps.position.set(4.6, 1.5, -5.96); k.add(ps);
	// готовые модели набора (kit/models.ts): мусорный бак, конусы, барьер, столбы с проводами, фонарь, деревья, лавка, машина
	k.prop('dumpster', 1.5, 9.6, -4.4, -0.3);
	k.prop('cone', 0.7, 2.2, -3.6, 0.4); k.prop('cone', 0.7, 2.9, -3.2, 1.2);
	k.prop('barrier', 1.0, -3.5, -3.8, 0.1);
	k.prop('pole', 9, -14, -3, 0); k.prop('pole', 9, 14, -3, 0);
	k.prop('streetLight', 6, 11.5, 2, -PI / 2);
	k.prop('bench', 0.85, -8.5, 3.5, PI / 2);
	k.prop('trash', 1.0, -7.2, 4.4);
	k.prop('car', 1.5, -9.5, -3.2, 1.4);
	k.prop('furn_boxOpen', 0.5, -1.2, -5.2, 0.5); k.prop('furn_boxClosed', 0.45, -0.6, -5.4, 1.1);
	for (let i = 0; i < 7; i++) k.prop('trees', 7 + (i % 3), -16 + i * 5.5, -16 - (i % 2) * 3, i * 1.3, {node: 'NormalTree_' + ((i % 5) + 1), toon: {sat: 0.55, light: 0.95, tint: i % 2 ? '#b9d39a' : '#a9c98c'}, ink: false});
	// мелочь одной склейкой: бордюр, лужи-пятна, кирпичи, покрышки
	const b = new Batch();
	for (let i = 0; i < 20; i++) b.box('#9a948a', -19 + i * 2, 0.06, -5.7, 1.95, 0.12, 0.25);
	for (let i = 0; i < 4; i++) b.cyl('#2a2830', -2.5 + i * 0.12, 0.12 + i * 0.24, -5.0, 0.36, 0.36, 0.22, 16);
	for (let i = 0; i < 6; i++) b.box('#a8584a', 7 + (i % 3) * 0.25, 0.04 + Math.floor(i / 3) * 0.09, -5.0, 0.24, 0.08, 0.12, i * 0.2);
	k.add(b.build({}, {cast: true}));
	// дальний план: кварталы вокруг (центр двора свободен) + горизонт
	k.horizon({keep: [[-40, -40, 40, 40]], seed: 5});
});
