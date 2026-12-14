// Лаборатория «Кронос»: большой зал 16×14 м, в центре капсула-камера на подиуме, пульты, кабели, экраны с графиками.
// Свет — уличное настроение (большой зал, §5.9), потолок без тени. Живые части: экраны (графики), свечение капсулы, дверь капсулы.
import * as THREE from 'three';
import {defineLocation, paintedWall, signTex, decalPlane, tiledPlane, tiles, Batch, toon, canvas, tex} from '../../kit/location';
import {poster} from '../../engine/sets/dress';
import {metalTex, rackTex, crateTex, boardTex, ventTex, tbox, tcyl, extinguisher, clutter} from './detail';

/** состояние лаборатории на кадр: шоты задают до useLab(st, T) */
export const LAB = {panic: 0, glow: 0.4, door: 0};
export const POD: [number, number] = [0, -1.2];   // центр капсулы (локально)

type Scr = {ctx: CanvasRenderingContext2D; t: THREE.CanvasTexture; w: number; h: number; seed: number};
const SCR: Scr[] = [];
function screen(w: number, h: number, seed: number) {
	const [c, x] = canvas(256, Math.round(256 * h / w)); const t = tex(c, {repeat: false}) as THREE.CanvasTexture;
	SCR.push({ctx: x, t, w: c.width, h: c.height, seed});
	return new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({map: t, toneMapped: false}));
}
function drawScreens(T: number) {
	for (const s of SCR) {
		const x = s.ctx, W = s.w, H = s.h, p = LAB.panic;
		x.fillStyle = p > 0.5 ? '#3a1420' : '#0f2a34'; x.fillRect(0, 0, W, H);
		x.strokeStyle = 'rgba(140,220,230,0.25)'; x.lineWidth = 1;
		for (let i = 1; i < 6; i++) { x.beginPath(); x.moveTo(0, i * H / 6); x.lineTo(W, i * H / 6); x.stroke(); }
		x.lineWidth = 3; x.strokeStyle = p > 0.5 ? '#ff6a6a' : '#7ff0d8'; x.beginPath();
		for (let i = 0; i <= 64; i++) {
			const u = i / 64; const a = Math.sin(u * 18 + T * 4 + s.seed) * 0.18 + Math.sin(u * 47 - T * 9 + s.seed * 2) * (0.05 + p * 0.3);
			const y = H * (0.55 - a); if (i) x.lineTo(u * W, y); else x.moveTo(0, y);
		}
		x.stroke();
		x.fillStyle = p > 0.5 ? '#ffb0b0' : '#bff8ee'; x.font = '700 22px Montserrat';
		x.fillText(p > 0.5 ? 'ОШИБКА' : 'ГОД ' + Math.floor(Math.min(1000, T * 27 + s.seed * 7) % 1000), 12, 28);
		s.t.needsUpdate = true;
	}
}

export const useLab = defineLocation('lab', [1000, 0, 0], (k) => {
	const PI = Math.PI;
	k.ground('#5a6070');
	// пол: светлая плитка 16×14
	k.mesh(tiledPlane(16, 14, 4), toon('#ffffff', {map: tiles(31, '#b9c2cc', 8)}), [0, 0, 0], [-PI / 2, 0, 0], false);
	// стены: задняя z=-6, боковые x=±8, передняя z=7 (за камерой на общих)
	const wallM = (seed: number, w: number) => toon('#ffffff', {map: paintedWall(seed, w, 4.4, {base: '#c9d0d6', plinth: '#5f6a78', plinthH: 0.5, ppm: 80})});
	k.mesh(new THREE.PlaneGeometry(16, 4.4), wallM(41, 16), [0, 2.2, -6], [0, 0, 0], false);
	k.mesh(new THREE.PlaneGeometry(14, 4.4), wallM(42, 14), [-8, 2.2, 0.5], [0, PI / 2, 0], false);
	k.mesh(new THREE.PlaneGeometry(14, 4.4), wallM(43, 14), [8, 2.2, 0.5], [0, -PI / 2, 0], false);
	k.mesh(new THREE.PlaneGeometry(16, 4.4), wallM(44, 16), [0, 2.2, 7.5], [0, PI, 0], false);
	const ceil = k.mesh(tiledPlane(16, 14, 2.4), toon('#ffffff', {map: tiles(77, '#9aa3ae', 4)}), [0, 4.4, 0.5], [PI / 2, 0, 0], false); ceil.castShadow = false;
	// полосы-светильники на потолке
	for (let i = 0; i < 4; i++) for (const x of [-4, 0, 4]) k.mesh(new THREE.BoxGeometry(2.2, 0.06, 0.3), new THREE.MeshBasicMaterial({color: '#f4fbff'}), [x, 4.36, -4.5 + i * 3.5], [0, 0, 0], false).castShadow = false;
	// подиум и капсула
	const [px, pz] = POD;
	k.mesh(new THREE.CylinderGeometry(1.6, 1.75, 0.28, 40), toon('#7c8796'), [px, 0.14, pz]);
	k.mesh(new THREE.CylinderGeometry(1.35, 1.35, 0.05, 40), toon('#d8dee6'), [px, 0.305, pz]);
	k.mesh(new THREE.CylinderGeometry(0.95, 0.95, 0.4, 32), toon('#e8ecf0'), [px, 0.5, pz]);                     // основание
	k.mesh(new THREE.CylinderGeometry(0.95, 0.95, 0.35, 32), toon('#e8ecf0'), [px, 3.35, pz]);                    // крышка
	k.mesh(new THREE.SphereGeometry(0.95, 32, 12, 0, PI * 2, 0, PI / 2), toon('#d6dce4'), [px, 3.52, pz]);
	k.mesh(new THREE.TorusGeometry(0.97, 0.05, 8, 40), toon('#c23b3b'), [px, 3.2, pz], [PI / 2, 0, 0]);         // красное кольцо
	k.mesh(new THREE.TorusGeometry(0.97, 0.05, 8, 40), toon('#c23b3b'), [px, 0.72, pz], [PI / 2, 0, 0]);
	// задняя половина корпуса (непрозрачная) и внутреннее свечение
	k.mesh(new THREE.CylinderGeometry(0.93, 0.93, 2.5, 32, 1, true, PI / 2, PI), toon('#b9c4cf', {side: THREE.DoubleSide}), [px, 1.95, pz]);
	const glowM = new THREE.MeshBasicMaterial({color: '#9fe8ff', transparent: true, opacity: 0.35, depthWrite: false, toneMapped: false});
	const glow = k.mesh(new THREE.CylinderGeometry(0.88, 0.88, 2.48, 32, 1, true, PI / 2, PI), glowM, [px, 1.95, pz], [0, 0, 0], false); glow.renderOrder = 2;
	// дверь: передняя полусфера-стекло на шарнире (x = +0.93)
	const hinge = new THREE.Group(); hinge.position.set(px + 0.93, 1.95, pz); k.add(hinge);
	const glassM = new THREE.MeshToonMaterial({color: '#bfe6f4', transparent: true, opacity: 0.32, depthWrite: false, side: THREE.DoubleSide});
	const door = new THREE.Mesh(new THREE.CylinderGeometry(0.93, 0.93, 2.5, 32, 1, true, -PI / 2, PI), glassM); door.position.set(-0.93, 0, 0); door.renderOrder = 3; hinge.add(door);
	const frame = new THREE.Mesh(new THREE.TorusGeometry(0.93, 0.03, 6, 32, PI), toon('#5f6a78')); frame.rotation.set(PI / 2, 0, PI); frame.position.set(-0.93, 1.23, 0); hinge.add(frame);
	const frame2 = frame.clone(); frame2.position.y = -1.23; hinge.add(frame2);
	k.loc.parts.hinge = hinge; k.loc.parts.glow = glow;
	// кабели от капсулы к пультам (трубки по полу)
	const cab = (pts: number[][], r: number, col: string) => k.mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts.map((p) => new THREE.Vector3(p[0], p[1], p[2]))), 40, r, 6), toon(col), [0, 0, 0]);
	cab([[px - 0.8, 0.35, pz - 0.6], [-2, 0.04, -2.4], [-3.6, 0.04, -1.2], [-4.4, 0.04, 0.4]], 0.05, '#2a2a33');
	cab([[px - 0.6, 0.35, pz - 0.8], [-1.6, 0.04, -3.0], [-4.2, 0.04, -2.6], [-6.4, 0.04, -3.2]], 0.04, '#3a4a6a');
	cab([[px + 0.8, 0.35, pz - 0.6], [2.2, 0.04, -2.2], [3.8, 0.04, -1.0], [4.4, 0.04, 0.4]], 0.05, '#2a2a33');
	cab([[px + 0.5, 0.35, pz - 0.85], [1.8, 0.04, -3.2], [4.4, 0.04, -3.6], [6.6, 0.04, -3.0]], 0.035, '#a8483a');
	// пульты слева и справа: стол, ноутбук, стул, мониторы на стойках
	for (const sx of [-1, 1]) {
		const cx = sx * 4.6, cz = 0.6;
		k.prop('furn_desk', 0.78, cx, cz, sx > 0 ? -PI / 2 : PI / 2);
		k.prop('furn_laptop', 0.25, cx, cz - 0.2, sx > 0 ? -PI / 2 : PI / 2, {y: 0.78});
		k.prop('furn_chairDesk', 0.95, cx + sx * 0.9, cz + 0.3, sx > 0 ? PI / 2 + 0.4 : -PI / 2 - 0.4);
		for (let j = 0; j < 2; j++) {
			const m = screen(0.9, 0.55, j + (sx > 0 ? 3 : 0)); m.position.set(cx - sx * 0.1, 1.35, cz - 0.55 + j * 0.95); m.rotation.y = sx > 0 ? -PI / 2 : PI / 2; k.add(m);
			k.box(0.95, 0.62, 0.05, '#2a2d38', [cx + sx * 0.03, 1.04, cz - 0.55 + j * 0.95], PI / 2);
		}
	}
	// большой экран на задней стене + вывеска проекта
	const big = screen(3.6, 1.6, 9); big.position.set(-3.8, 2.4, -5.96); k.add(big);
	k.box(3.8, 1.8, 0.08, '#2a2d38', [-3.8, 1.5, -6.0]);
	const sg = decalPlane(signTex('ПРОЕКТ «ВЕЧНОСТЬ»', 3.4, 0.5, {bg: '#2a3a52', fg: '#e8f2ff', seed: 3}), 3.4, 0.5); sg.position.set(2.6, 3.4, -5.95); k.add(sg);
	const sg2 = decalPlane(signTex('КРОНОС', 1.6, 0.42, {bg: '#c23b3b', fg: '#fff6e0', seed: 4}), 1.6, 0.42); sg2.position.set(-6.0, 3.3, -5.95); k.add(sg2);
	const ps = decalPlane(poster(12, 'ТЕХНИКА БЕЗОПАСНОСТИ', 'не входить без допуска', '#efe6c8', '#2a2230'), 0.7, 1.0); ps.position.set(5.9, 1.6, -5.95); k.add(ps);
	const ps2 = decalPlane(poster(15, 'ВРЕМЯ ×1000', 'режим ускорения', '#d8e8f0', '#203040'), 0.7, 1.0); ps2.position.set(-7.95, 1.6, -2.5); ps2.rotation.y = PI / 2; k.add(ps2);
	// серверные стойки вдоль боковых стен (рисованные фасады)
	for (let i = 0; i < 5; i++) { tbox(k, 0.8, 2.3, 1.1, rackTex(60 + i), [-7.5, 0, -5 + i * 1.3], PI / 2); tbox(k, 0.8, 2.3, 1.1, rackTex(70 + i), [7.5, 0, -5 + i * 1.3], -PI / 2); }
	// баллоны, ящики, тележка, стол с инструментами — всё с фактурой
	for (let i = 0; i < 3; i++) tcyl(k, 0.14, 1.3, metalTex(80 + i, '#6a8aa8', 1, 256), [6.4 + i * 0.35, 0, 3.6]);
	tbox(k, 1.0, 0.8, 0.7, crateTex(5, '#a8784a', 'КРОНОС'), [-6.2, 0, 4.2], 0.1); tbox(k, 0.8, 0.5, 0.6, crateTex(6, '#9a6a40', 'ХРУПКО'), [-6.2, 0.8, 4.2], -0.2);
	tbox(k, 0.6, 0.6, 0.6, crateTex(7, '#b08050'), [-5.3, 0, 4.6], 0.5);
	tbox(k, 1.6, 1.0, 0.8, metalTex(83, '#5f6a78', 2), [3.4, 0, -4.8]); tbox(k, 1.4, 0.06, 0.7, metalTex(84, '#7c8796', 1), [3.4, 1.0, -4.8]);
	clutter(k, 3.2, 1.06, -4.8, 3, 0.5);
	for (const sx of [-1, 1]) { clutter(k, sx * 4.6 + sx * 0.05, 0.78, 1.05, 10 + sx, 0.3); k.prop('furn_books', 0.2, sx * 4.6, 1.3, 0.4, {y: 0.78}); k.prop('furn_radio', 0.22, sx * 4.55, -0.1, sx > 0 ? -1.2 : 1.2, {y: 0.78}); }
	// трубы вдоль задней стены и в углах, кронштейны
	const pipeM = toon('#ffffff', {map: metalTex(85, '#8a939e', 1, 256)}); const pipeR = toon('#ffffff', {map: metalTex(86, '#b5543f', 1, 256)});
	for (const [y, r, m] of [[3.75, 0.08, pipeM], [3.98, 0.05, pipeR], [4.12, 0.06, pipeM]] as [number, number, THREE.Material][]) { const pp = new THREE.Mesh(new THREE.CylinderGeometry(r, r, 16, 12), m); pp.rotation.z = PI / 2; pp.position.set(0, y, -5.85); pp.castShadow = true; k.add(pp); }
	for (let i = -7; i <= 7; i += 2) k.box(0.06, 0.5, 0.2, '#4a5260', [i, 3.65, -5.9]);
	for (const [x, z] of [[-7.85, -5.85], [7.85, -5.85], [-7.85, 7.3], [7.85, 7.3]]) { const v = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.07, 4.4, 12), pipeM); v.position.set(x, 2.2, z); k.add(v); }
	// воздуховод под потолком
	const duct = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.5, 13), toon('#ffffff', {map: metalTex(87, '#a9b1ba', 4, 512)})); duct.position.set(-2.2, 4.1, 0.5); duct.castShadow = false; k.add(duct);
	// вентрешётки, доска с формулами, часы, ещё плакаты
	for (const [x, y, z, ry] of [[-5.5, 3.2, -5.94, 0], [5.2, 0.6, -5.94, 0], [-7.94, 3.3, 3.5, PI / 2], [7.94, 3.3, 3.5, -PI / 2]]) { const v = new THREE.Mesh(new THREE.PlaneGeometry(0.7, 0.5), toon('#ffffff', {map: ventTex(Math.round(x * 10))})); v.position.set(x, y, z); v.rotation.y = ry; v.layers.set(1); k.add(v); }
	const wb = new THREE.Mesh(new THREE.PlaneGeometry(2.6, 1.5), toon('#ffffff', {map: boardTex(3, ['t × 1000 = 1 день', '1 день = 1000 лет', 'риск: психика?', 'v = 365 000 ч'])})); wb.position.set(-7.94, 1.8, 1.0); wb.rotation.y = PI / 2; wb.layers.set(1); k.add(wb);
	k.box(0.05, 1.6, 2.7, '#7c8796', [-7.97, 1.8, 1.0]);
	const ps3 = decalPlane(poster(21, 'НЕ ОТКЛЮЧАТЬ', 'питание капсулы', '#e8c25a', '#2a2230'), 0.6, 0.85); ps3.position.set(7.95, 1.7, 1.6); ps3.rotation.y = -PI / 2; k.add(ps3);
	const ps4 = decalPlane(poster(24, 'ГРАФИК ДЕЖУРСТВ', 'смена 3', '#f2ecd8', '#203040'), 0.6, 0.85); ps4.position.set(4.6, 1.7, -5.95); k.add(ps4);
	extinguisher(k, 7.6, 2.6); extinguisher(k, -7.6, 5.6); extinguisher(k, 1.9, -5.7);
	// жёлто-чёрная разметка кольцом вокруг подиума
	const ring = new THREE.Mesh(new THREE.RingGeometry(1.85, 2.0, 48), new THREE.MeshBasicMaterial({color: '#e8c25a'})); ring.rotation.x = -PI / 2; ring.position.set(px, 0.01, pz); ring.layers.set(1); k.add(ring);
	// кабельные короба по полу
	for (const z of [-3.6, 3.2]) tbox(k, 12, 0.06, 0.3, metalTex(88, '#5f6a78', 4, 256), [0, 0, z]);
	k.prop('furn_boxClosed', 0.45, -5.6, 5.2, 0.3); k.prop('furn_boxOpen', 0.4, -5.0, 5.4, 1.1);
	k.prop('furn_trashcan', 0.5, 5.6, 2.6); k.prop('furn_pottedPlant', 1.1, -7.2, 6.4); k.prop('furn_plant1', 0.5, 3.4, -4.4, 0, {y: 1.06});
	k.prop('furn_coatRack', 1.8, 7.2, 6.4, -0.6); k.prop('furn_lampFloor', 1.6, -7.2, 3.0);
	// разметка на полу вокруг подиума
	const mark = decalPlane(signTex('ОПАСНАЯ ЗОНА', 2.4, 0.3, {bg: '#e8c25a', fg: '#2a2230', seed: 8}), 2.4, 0.3); mark.position.set(px, 0.012, pz + 2.1); mark.rotation.x = -PI / 2; k.add(mark);
	k.loc.tick = (T) => {
		drawScreens(T);
		hinge.rotation.y = LAB.door * 1.9;
		glowM.opacity = 0.18 + 0.5 * LAB.glow * (0.8 + 0.2 * Math.sin(T * 9));
		glowM.color.set(LAB.panic > 0.5 ? '#ffb0a0' : '#9fe8ff');
	};
});
