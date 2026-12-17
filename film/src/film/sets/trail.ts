// Трасса Echo у реки: чёрная резиновая дорожка вдоль x (бег — в +x), по краям — стеклянные столбики с огоньками.
// Старт (x = 0): арка «START», лента, сцена с огромным чеком, вывеска ECHO. Река — z > 8, город за рекой.
// Сзади (z < −10) — набережная-стенка с лестницей вниз с улицы (x ≈ −24). Живое: лодка, утки, флажки, мигание столбиков.
import * as THREE from 'three';
import {defineLocation, signTex, decalPlane, Batch, toon, canvas, tex, rng, grain, stain, inkLine} from '../../kit/location';
import {poster} from '../../engine/sets/dress';
import {pavers} from '../../engine/sets/paint';

const PI = Math.PI;
export const TL = {half: 1.5, post: 1.95, step: 2.5, river: 8, wall: -11, stairX: -24, startX: 0};

function rubberTex(seed: number) {
	const [c, x] = canvas(256, 1024); const r = rng(seed);
	x.fillStyle = '#18171f'; x.fillRect(0, 0, 256, 1024);
	for (let i = 0; i < 2600; i++) { x.fillStyle = r() > 0.5 ? 'rgba(120,120,150,0.18)' : 'rgba(0,0,0,0.25)'; x.fillRect(r() * 256, r() * 1024, 2, 2); }
	x.fillStyle = 'rgba(120,230,255,0.55)'; x.fillRect(8, 0, 6, 1024); x.fillRect(242, 0, 6, 1024);
	for (let k = 0; k < 4; k++) stain(x, r() * 256, r() * 1024, 30, '#14121c', 0.2, r);
	return tex(c);
}
function grassTex(seed: number) {
	const [c, x] = canvas(512, 512); const r = rng(seed);
	x.fillStyle = '#74c450'; x.fillRect(0, 0, 512, 512);
	for (let i = 0; i < 1800; i++) { x.strokeStyle = r() > 0.5 ? 'rgba(210,245,150,0.35)' : 'rgba(40,120,40,0.3)'; x.lineWidth = 2; const u = r() * 512, v = r() * 512; x.beginPath(); x.moveTo(u, v); x.lineTo(u + (r() - 0.5) * 6, v - 6 - r() * 8); x.stroke(); }
	for (let i = 0; i < 40; i++) { x.fillStyle = ['#ffffff', '#ffd23a', '#ff8ac0'][i % 3]; x.beginPath(); x.arc(r() * 512, r() * 512, 3, 0, 7); x.fill(); }
	return tex(c);
}
function waterTex(seed: number) {
	const [c, x] = canvas(1024, 1024); const r = rng(seed);
	x.fillStyle = '#3fa8d0'; x.fillRect(0, 0, 1024, 1024);
	for (let i = 0; i < 320; i++) { const u = r() * 1024, v = r() * 1024, l = 20 + r() * 70; x.strokeStyle = i % 3 ? 'rgba(255,255,255,0.45)' : 'rgba(20,80,120,0.35)'; x.lineWidth = 3; x.beginPath(); x.moveTo(u, v); x.quadraticCurveTo(u + l / 2, v - 6, u + l, v); x.stroke(); }
	grain(x, 1024, 1024, 8, seed, 1); return tex(c);
}
function logoTex() {
	const [c, x] = canvas(1024, 384); x.clearRect(0, 0, 1024, 384);
	x.fillStyle = '#14121c'; x.fillRect(0, 0, 1024, 384);
	x.font = '900 230px Montserrat'; x.textAlign = 'center'; x.textBaseline = 'middle';
	for (let i = 4; i >= 0; i--) { x.fillStyle = i ? `rgba(80,230,255,${0.12 + 0.08 * (4 - i)})` : '#e8ffff'; x.fillText('ECHO', 512 - i * 26, 200); }
	x.font = '600 44px Montserrat'; x.fillStyle = '#7ff0ff'; x.fillText('RACE  YOURSELF', 512, 340);
	inkLine(x, [[4, 4], [1020, 4], [1020, 380], [4, 380], [4, 4]], 6, rng(2));
	return tex(c, {repeat: false});
}
/** огромный чек: бумага, вязь, сумма */
function checkTex() {
	const [c, x] = canvas(1400, 600); const r = rng(5);
	x.fillStyle = '#f6f2e0'; x.fillRect(0, 0, 1400, 600);
	x.strokeStyle = 'rgba(80,200,230,0.35)'; x.lineWidth = 2; for (let i = 0; i < 40; i++) { x.beginPath(); x.moveTo(0, 40 + i * 14); for (let u = 0; u <= 1400; u += 40) x.lineTo(u, 40 + i * 14 + Math.sin(u * 0.02 + i) * 5); x.stroke(); }
	x.fillStyle = '#14121c'; x.font = '900 70px Montserrat'; x.fillText('ECHO', 60, 110);
	x.font = '600 40px Montserrat'; x.fillText('PAY TO THE ORDER OF', 60, 230); x.fillText('ANYONE WHO BEATS THEMSELF', 60, 290);
	x.strokeStyle = '#14121c'; x.lineWidth = 4; x.strokeRect(880, 190, 460, 120);
	x.font = '900 86px Montserrat'; x.fillStyle = '#c0302a'; x.fillText('$1,000,000', 900, 282);
	x.font = 'italic 600 46px Montserrat'; x.fillStyle = '#14121c'; x.fillText('One million and 00/100', 60, 420);
	inkLine(x, [[60, 440], [1340, 440]], 3, r); inkLine(x, [[900, 540], [1340, 540]], 3, r);
	x.font = 'italic 500 50px Montserrat'; x.fillText('J. Vance', 960, 525);
	inkLine(x, [[6, 6], [1394, 6], [1394, 594], [6, 594], [6, 6]], 8, r);
	return tex(c, {repeat: false});
}

export const useTrail = defineLocation('trail', [1600, 0, 0], (k) => {
	const {half, post, step, river, wall, stairX} = TL;
	const gt = grassTex(4); gt.repeat.set(90, 30);
	k.mesh(new THREE.PlaneGeometry(400, 40), toon('#ffffff', {map: gt}), [40, -0.01, river - 20], [-PI / 2, 0, 0], false);
	const wt = waterTex(6); wt.repeat.set(30, 10);
	const water = k.mesh(new THREE.PlaneGeometry(1400, 400), toon('#ffffff', {map: wt}), [0, -1.2, river + 200], [-PI / 2, 0, 0], false);
	k.loc.parts.water = water;
	const rt = rubberTex(7); rt.repeat.set(1, 60);
	k.mesh(new THREE.PlaneGeometry(half * 2, 300), toon('#ffffff', {map: rt}), [60, 0.01, 0], [-PI / 2, 0, PI / 2], false);
	const b = new Batch();
	const B = (c: string, x: number, y0: number, z: number, W: number, H: number, D: number, ry = 0) => b.box(c, x, y0 + H / 2, z, W, H, D, ry);
	const Cy = (c: string, x: number, y0: number, z: number, r0: number, r1: number, H: number, seg = 10) => b.cyl(c, x, y0 + H / 2, z, r0, r1, H, seg);
	// берег: каменная кромка, перила над водой
	B('#b8a890', 60, -1.2, river, 300, 1.25, 0.6);
	for (let x = -90; x <= 210; x += 2) B('#2f3a5a', x, 0, river - 0.2, 0.07, 1.0, 0.07);
	B('#3a4a7a', 60, 1.0, river - 0.2, 300, 0.07, 0.1);
	// набережная-стенка сзади и улица наверху (y = 3)
	const pv = pavers(11, 512, '#b8b0b8'); pv.repeat.set(60, 3);
	k.mesh(new THREE.PlaneGeometry(300, 14), toon('#ffffff', {map: pv}), [60, 3.0, wall - 7.2], [-PI / 2, 0, 0], false);
	B('#c9b8a0', 60, 0, wall - 0.3, 300, 3.0, 0.6); B('#a89880', 60, 3.0, wall - 0.3, 300, 0.12, 0.7);
	for (let x = -90; x <= 210; x += 2.2) B('#2f3a5a', x, 3.1, wall - 0.3, 0.06, 0.9, 0.06);
	B('#3a4a7a', 60, 3.95, wall - 0.3, 300, 0.07, 0.1);
	// лестница вниз с улицы
	for (let i = 0; i < 12; i++) B(i % 2 ? '#d8c8b0' : '#cdbda4', stairX, 0, wall + 0.15 + i * 0.3, 2.4, 3.0 - i * 0.25, 0.32);
	for (const s of [-1, 1]) B('#3a4a7a', stairX + s * 1.25, 0, wall + 2, 0.08, 3.6, 0.08);
	// клумбы вдоль трассы, скамейки, фонари
	const FL = ['#ff5a8a', '#ffd23a', '#ffffff', '#ff7a2e', '#a86ad8'];
	const r = rng(9);
	for (let x = -30; x <= 120; x += 9) {
		B('#8a5a3a', x, 0, -3.6, 2.6, 0.35, 0.9);
		B('#5a3a2a', x, 0.35, -3.6, 2.5, 0.02, 0.8);
		for (let i = 0; i < 14; i++) { const fx = x - 1.1 + r() * 2.2, fz = -3.6 - 0.32 + r() * 0.64; Cy('#3a8a3a', fx, 0.35, fz, 0.012, 0.012, 0.2, 4); b.box(FL[i % 5], fx, 0.58, fz, 0.1, 0.07, 0.1); }
	}
	for (let x = -26; x <= 120; x += 18) { Cy('#2a2f4a', x + 4.5, 0, -5.2, 0.07, 0.09, 4.5, 8); B('#2a2f4a', x + 4.5, 4.4, -4.9, 0.08, 0.08, 0.7); B('#fff2c8', x + 4.5, 4.15, -4.6, 0.3, 0.25, 0.3); }
	// старт: арка с надписью, стойки ленты
	B('#2b3d7e', TL.startX - 0.3, 0, -half - 1.1, 0.5, 4.2, 0.5); B('#2b3d7e', TL.startX - 0.3, 0, half + 1.1, 0.5, 4.2, 0.5);
	B('#2b3d7e', TL.startX - 0.3, 4.2, 0, 0.5, 0.7, half * 2 + 2.7);
	// r3: the arch posts get stripes and ECHO banners on every face, so they read as a branded arch and not as black voids
	for (const s of [-1, 1]) { const z = s * (half + 1.1);
		B('#7ff0ff', TL.startX - 0.3, 0.25, z, 0.53, 0.08, 0.53); B('#7ff0ff', TL.startX - 0.3, 3.85, z, 0.53, 0.08, 0.53); B('#ffd23a', TL.startX - 0.3, 2.05, z, 0.53, 0.05, 0.53);
		for (const [dx, ry] of [[0.27, PI / 2], [-0.27, -PI / 2]] as [number, number][]) { const b = decalPlane(poster(60 + s, 'ECHO', 'RUN · RACE · REMEMBER', '#14121c', '#7ff0ff'), 0.42, 1.4); b.position.set(TL.startX - 0.3 + dx, 1.25, z); b.rotation.y = ry; k.add(b);
			const b2 = decalPlane(poster(62 + s, '5 KM', 'GRAND OPENING', '#ffd23a', '#14121c'), 0.42, 1.0); b2.position.set(TL.startX - 0.3 + dx, 3.0, z); b2.rotation.y = ry; k.add(b2); }
		for (const [dz, ry] of [[0.27, 0], [-0.27, PI]] as [number, number][]) { const b = decalPlane(poster(64 + s, 'ECHO', 'THE TRAIL REMEMBERS', '#14121c', '#7ff0ff'), 0.42, 1.4); b.position.set(TL.startX - 0.3, 1.25, z + dz); b.rotation.y = ry; k.add(b); }
	}
	for (const s of [-1, 1]) B('#c9cfdc', TL.startX + 0.4, 0, s * (half + 0.35), 0.09, 1.1, 0.09);
	B('#ffffff', TL.startX + 0.4, 0.005, 0, 0.2, 0.01, half * 2);            // белая линия старта
	// сцена с подиумом
	B('#e8503a', -5, 0, -6.4, 6.0, 0.5, 3.0); B('#ffffff', -5, 0.5, -6.4, 6.1, 0.04, 3.1);
	for (let i = 0; i < 4; i++) B('#d8c8b0', -6.4 + i * 0.25, 0, -4.75 + 0.15 - i * 0.12, 1.0, 0.125 * (i + 1), 0.25);
	B('#14121c', -3.4, 0.5, -6.0, 0.7, 1.15, 0.5);
	// мачты с флажками-гирляндой
	for (const x of [-9, 9]) Cy('#d8d0c0', x, 0, -2.6, 0.05, 0.05, 4.5, 8);
	// стенд для камер
	B('#3a3a4a', 4.5, 0, -5.2, 0.06, 1.4, 0.06);
	k.add(b.build({}, {cast: true}));
	// гирлянда флажков между мачтами
	const fl = new THREE.Group(); const flagM = ['#ff5a8a', '#ffd23a', '#2fb8d8', '#36c46e', '#ff7a2e'].map((c) => toon(c, {side: THREE.DoubleSide}));
	for (let i = 0; i < 24; i++) { const u = i / 23; const x = -9 + 18 * u; const y = 4.4 - Math.sin(u * PI) * 0.8; const tri = new THREE.Mesh(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(-0.18, 0, 0), new THREE.Vector3(0.18, 0, 0), new THREE.Vector3(0, -0.4, 0)]), flagM[i % 5]); tri.geometry.computeVertexNormals(); tri.position.set(x, y, -2.6); fl.add(tri); }
	k.add(fl); k.loc.parts.flags = fl;
	// стеклянные столбики: прозрачное тело + светящаяся шапка; у ближних — свои материалы (шоты зажигают их по одному)
	const body = toon('#bfefff', {transparent: true, opacity: 0.55, rim: 0.9});
	const capOff = new THREE.MeshBasicMaterial({color: '#8fdcef'});
	const posts = new THREE.Group(); const caps: THREE.Mesh[] = [];
	const bg = new THREE.CylinderGeometry(0.07, 0.09, 0.8, 12), cg = new THREE.SphereGeometry(0.095, 14, 10);
	for (let x = -40; x <= 200; x += step) for (const s of [-1, 1]) {
		const bo = new THREE.Mesh(bg, body); bo.position.set(x, 0.4, s * post); bo.castShadow = true; posts.add(bo);
		const cp = new THREE.Mesh(cg, x > -12 && x < 80 ? capOff.clone() : capOff); cp.position.set(x, 0.86, s * post); posts.add(cp); caps.push(cp);
		const ring = new THREE.Mesh(new THREE.TorusGeometry(0.1, 0.018, 6, 16), toon('#14121c')); ring.rotation.x = PI / 2; ring.position.set(x, 0.78, s * post); posts.add(ring);
	}
	k.add(posts); (k.loc.parts as any).caps = caps as any;
	// вывеска ECHO на щите, плакаты
	const logo = decalPlane(logoTex(), 6.0, 2.25); logo.position.set(7, 3.2, -6.95); k.add(logo);
	const lb = new Batch(); lb.box('#14121c', 7, 3.2, -7.05, 6.2, 2.45, 0.12); lb.box('#3a3a4a', 5, 1.0, -7.05, 0.15, 2.0, 0.15); lb.box('#3a3a4a', 9, 1.0, -7.05, 0.15, 2.0, 0.15); k.add(lb.build({}, {cast: true}));
	const arch = decalPlane(signTex('START', 3.6, 0.6, {bg: '#14121c', fg: '#7ff0ff', seed: 3}), 3.6, 0.6); arch.position.set(TL.startX - 0.03, 4.55, 0); arch.rotation.y = -PI / 2; k.add(arch);
	const arch2 = decalPlane(signTex('START', 3.6, 0.6, {bg: '#14121c', fg: '#7ff0ff', seed: 4}), 3.6, 0.6); arch2.position.set(TL.startX - 0.57, 4.55, 0); arch2.rotation.y = PI / 2; k.add(arch2);
	const fr = decalPlane(signTex('FIRST RUN FREE', 1.3, 0.5, {bg: '#7ff0ff', fg: '#14121c', seed: 6}), 1.3, 0.5); fr.position.set(-2.4, 1.2, -2.35); k.add(fr);
	const frb = new Batch(); frb.box('#3a3a4a', -2.4, 0.5, -2.42, 0.06, 1.0, 0.06); frb.box('#14121c', -2.4, 1.2, -2.42, 1.36, 0.56, 0.05); k.add(frb.build({}, {cast: true}));
	const km = decalPlane(signTex('5 KM  ·  50 × 100 M', 1.6, 0.35, {bg: '#14121c', fg: '#ffffff', seed: 8}), 1.6, 0.35); km.position.set(14, 0.62, -2.35); k.add(km);
	const p1 = decalPlane(poster(41, 'ECHO', 'THE TRAIL REMEMBERS', '#14121c', '#7ff0ff'), 0.8, 1.15); p1.position.set(-12, 1.9, wall + 0.02); k.add(p1);
	const p2 = decalPlane(poster(42, 'GRAND OPENING', 'TODAY', '#ffd23a', '#14121c'), 0.8, 1.15); p2.position.set(-14, 1.9, wall + 0.02); k.add(p2);
	// огромный чек на подставке (шот двигает k.loc.parts.check)
	const ck = new THREE.Group(); const cm = decalPlane(checkTex(), 2.8, 1.2); cm.layers.set(0); ck.add(cm);
	const back = new THREE.Mesh(new THREE.BoxGeometry(2.86, 1.26, 0.05), toon('#f6f2e0')); back.position.z = -0.03; back.castShadow = true; ck.add(back);
	ck.position.set(-4.0, 1.75, -5.6); k.add(ck); k.loc.parts.check = ck;
	// лента старта (шот рвёт её): две половинки-полосы
	const ribM = toon('#ff3a5a', {side: THREE.DoubleSide});
	const ribL = new THREE.Mesh(new THREE.PlaneGeometry(0.08, half + 0.35, 1, 18), ribM), ribR = new THREE.Mesh(new THREE.PlaneGeometry(0.08, half + 0.35, 1, 18), ribM);
	ribL.position.set(TL.startX + 0.4, 1.0, -(half + 0.35) / 2); ribR.position.set(TL.startX + 0.4, 1.0, (half + 0.35) / 2);
	ribL.rotation.set(-PI / 2, 0, 0); ribR.rotation.set(-PI / 2, 0, 0); ribL.castShadow = ribR.castShadow = true;
	k.add(ribL); k.add(ribR); k.loc.parts.ribL = ribL; k.loc.parts.ribR = ribR;
	// лодка и утки на реке
	const boat = new THREE.Group(); const hb = new Batch();
	hb.box('#ffffff', 0, 0.35, 0, 5.0, 0.7, 1.8); hb.box('#e8503a', 0, 0.75, 0, 5.1, 0.12, 1.9); hb.box('#2f6a9a', -0.6, 1.2, 0, 1.8, 0.9, 1.4); hb.box('#bfe6f2', -0.6, 1.35, 0.71, 1.4, 0.4, 0.02);
	boat.add(hb.build({}, {cast: true})); boat.position.set(30, -1.25, 26); k.add(boat); k.loc.parts.boat = boat;
	const ducks = new THREE.Group(); const dB = toon('#f6f2ea'), dH = toon('#2f8a5a'), dK = toon('#ffb02a');
	for (let i = 0; i < 5; i++) { const d = new THREE.Group(); const bd = new THREE.Mesh(new THREE.SphereGeometry(0.16, 12, 8), dB); bd.scale.set(1.4, 0.8, 1); d.add(bd); const hd = new THREE.Mesh(new THREE.SphereGeometry(0.08, 10, 8), i ? dB : dH); hd.position.set(0.18, 0.14, 0); d.add(hd); const bk = new THREE.Mesh(new THREE.ConeGeometry(0.03, 0.08, 6), dK); bk.rotation.z = -PI / 2; bk.position.set(0.28, 0.13, 0); d.add(bk); d.traverse((o: any) => { if (o.isMesh) o.castShadow = true; }); d.position.set(-4 + i * 0.8, -1.15, river + 2.5 + (i % 2) * 0.5); ducks.add(d); }
	k.add(ducks); k.loc.parts.ducks = ducks;
	// деревья, урны, велопарковка
	for (let i = 0; i < 12; i++) k.prop('trees', 6 + (i % 3), -40 + i * 14, -8.5 + (i % 2) * 0.8, i * 1.7, {node: 'NormalTree_' + ((i % 5) + 1), toon: {sat: 0.75, light: 1.0, tint: i % 2 ? '#c9e39a' : '#a9d98c'}, ink: false});
	k.prop('trash', 0.9, -6.5, -2.6, 0.2); k.prop('bench', 0.85, 12, -2.8, 0); k.prop('bench', 0.85, 30, -2.8, 0);
	k.prop('hydrant', 0.7, -11.5, -2.8, 0);
	// город за рекой
	k.horizon({keep: [[-120, -60, 220, 50]], seed: 21});
	k.loc.tick = (T: number) => {
		boat.position.x = 30 - T * 0.8; boat.rotation.z = Math.sin(T * 1.3) * 0.02;
		ducks.children.forEach((d, i) => { d.position.y = -1.15 + Math.sin(T * 2.2 + i) * 0.03; d.position.x = -4 + i * 0.8 + Math.sin(T * 0.5 + i) * 0.4 + T * 0.15; d.rotation.y = Math.sin(T * 0.7 + i) * 0.3; });
		fl.children.forEach((f, i) => { f.rotation.x = Math.sin(T * 5 + i * 0.7) * 0.35; });
		wt.offset.set(T * 0.01, T * 0.004);
	};
});
