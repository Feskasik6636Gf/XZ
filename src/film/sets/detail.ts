// Детализация локаций: рисованные текстуры для предметов (металл, стойки, камень, ящики, доска с формулами, решётки),
// текстурированные коробки и мелочь на столах. Ни одного предмета, залитого одним цветом.
import * as THREE from 'three';
import {canvas, tex, rng, shade, grain, inkLine, stain, drips, crack, dryBrush, chips, toon} from '../../kit/location';

const CACHE = new Map<string, THREE.Texture>();
const memo = (key: string, f: () => THREE.Texture) => { let t = CACHE.get(key); if (!t) { t = f(); CACHE.set(key, t); } return t; };

/** крашеный металл: панели со швами, заклёпки, царапины, подтёки, пятна */
export function metalTex(seed: number, base: string, panels = 2, S = 512) {
	return memo(`m${seed}${base}${panels}`, () => {
		const [c, x] = canvas(S, S); const r = rng(seed);
		x.fillStyle = base; x.fillRect(0, 0, S, S);
		dryBrush(x, 0, 0, S, S, [shade(base, -0.1), shade(base, 0.1)], 500, r, {ang: Math.PI / 2, len: 70, th: 6, alpha: 0.14});
		const s = S / panels;
		for (let i = 0; i < panels; i++) for (let j = 0; j < panels; j++) {
			x.fillStyle = 'rgba(255,255,255,0.10)'; x.fillRect(i * s + 6, j * s + 6, s - 12, 4);
			for (const [u, v] of [[10, 10], [s - 10, 10], [10, s - 10], [s - 10, s - 10]]) { x.fillStyle = shade(base, -0.35); x.beginPath(); x.arc(i * s + u, j * s + v, 3.5, 0, 7); x.fill(); x.fillStyle = 'rgba(255,255,255,0.4)'; x.beginPath(); x.arc(i * s + u - 1, j * s + v - 1, 1.3, 0, 7); x.fill(); }
		}
		for (let k = 0; k <= panels; k++) { inkLine(x, [[0, k * s], [S, k * s]], 2.4, r, {col: 'rgba(42,31,46,0.55)', wob: 1}); inkLine(x, [[k * s, 0], [k * s, S]], 2.4, r, {col: 'rgba(42,31,46,0.55)', wob: 1}); }
		for (let k = 0; k < 14; k++) { const u = r() * S, v = r() * S, a = r() * 6.28, L = 10 + r() * 40; x.strokeStyle = 'rgba(255,255,255,0.35)'; x.lineWidth = 1; x.beginPath(); x.moveTo(u, v); x.lineTo(u + Math.cos(a) * L, v + Math.sin(a) * L); x.stroke(); }
		for (let k = 0; k < 4; k++) stain(x, r() * S, r() * S, 20 + r() * 50, '#3a2e2a', 0.12, r);
		drips(x, 0, S, S * 0.02, S * 0.3, 'rgba(80,60,50,0.25)', 8, r, 3);
		chips(x, [0, 0], [S, S], 8, 10, r);
		grain(x, S, S, 10, seed, 1);
		return tex(c);
	});
}
/** фасад серверной стойки: блоки, вентиляционные прорези, лампочки, наклейки */
export function rackTex(seed: number) {
	return memo(`r${seed}`, () => {
		const W = 256, H = 640; const [c, x] = canvas(W, H); const r = rng(seed);
		x.fillStyle = '#3a4150'; x.fillRect(0, 0, W, H);
		let y = 16;
		while (y < H - 40) {
			const h = 30 + Math.floor(r() * 4) * 16;
			x.fillStyle = shade('#4c5566', (r() - 0.5) * 0.3); x.fillRect(14, y, W - 28, h - 4);
			for (let v = y + 8; v < y + h - 10; v += 6) { x.fillStyle = 'rgba(20,20,30,0.6)'; x.fillRect(30, v, W * 0.45, 2); }
			for (let k = 0; k < 3; k++) { x.fillStyle = r() < 0.5 ? '#7ff0d8' : r() < 0.5 ? '#e8c25a' : '#ff6a5a'; x.fillRect(W - 60 + k * 12, y + 8, 6, 6); }
			if (r() < 0.3) { x.fillStyle = '#e8e2d0'; x.fillRect(W * 0.6, y + h - 18, 40, 10); }
			inkLine(x, [[14, y], [W - 14, y]], 2, r, {col: 'rgba(20,16,26,0.7)', wob: 0.6});
			y += h;
		}
		inkLine(x, [[6, 6], [W - 6, 6], [W - 6, H - 6], [6, H - 6], [6, 6]], 4, r);
		grain(x, W, H, 10, seed, 1);
		return tex(c, {repeat: false});
	});
}
/** каменная кладка: блоки разного размера, трещины, мох, сколы */
export function stoneTex(seed: number, base = '#b8a58a', S = 512) {
	return memo(`s${seed}${base}`, () => {
		const [c, x] = canvas(S, S); const r = rng(seed);
		x.fillStyle = shade(base, -0.3); x.fillRect(0, 0, S, S);
		const rows = 6; const rh = S / rows;
		for (let j = 0; j < rows; j++) {
			let u = -(j % 2) * 40;
			while (u < S) { const w = 70 + r() * 90; x.fillStyle = shade(base, (r() - 0.5) * 0.22); x.fillRect(u + 3, j * rh + 3, w - 6, rh - 6); dryBrush(x, u, j * rh, w, rh, [shade(base, -0.15), shade(base, 0.12)], 20, r, {len: 30, th: 5, alpha: 0.2}); inkLine(x, [[u + 2, j * rh + 2], [u + w - 2, j * rh + 2], [u + w - 2, (j + 1) * rh - 2], [u + 2, (j + 1) * rh - 2], [u + 2, j * rh + 2]], 2, r, {col: 'rgba(42,31,46,0.55)', wob: 2}); u += w; }
		}
		for (let k = 0; k < 5; k++) crack(x, r() * S, r() * S, 40 + r() * 80, r() * 6.28, 1.6, r);
		for (let k = 0; k < 6; k++) stain(x, r() * S, S * (0.6 + r() * 0.4), 15 + r() * 40, '#5f7a46', 0.18, r);
		grain(x, S, S, 12, seed, 1);
		return tex(c);
	});
}
/** деревянный ящик/доски: волокна, гвозди, штамп */
export function crateTex(seed: number, base = '#a8784a', stamp = '') {
	return memo(`c${seed}${base}${stamp}`, () => {
		const S = 512; const [c, x] = canvas(S, S); const r = rng(seed);
		x.fillStyle = base; x.fillRect(0, 0, S, S);
		for (let j = 0; j < 5; j++) { x.fillStyle = shade(base, (r() - 0.5) * 0.2); x.fillRect(0, j * S / 5 + 2, S, S / 5 - 4); dryBrush(x, 0, j * S / 5, S, S / 5, [shade(base, -0.2), shade(base, 0.15)], 60, r, {ang: 0, len: 120, th: 3, alpha: 0.3}); inkLine(x, [[0, j * S / 5], [S, j * S / 5]], 2.4, r, {col: 'rgba(42,31,46,0.6)'}); }
		x.fillStyle = shade(base, -0.15); x.fillRect(0, 0, 40, S); x.fillRect(S - 40, 0, 40, S);
		for (const u of [20, S - 20]) for (let j = 0; j < 5; j++) { x.fillStyle = '#3a3440'; x.beginPath(); x.arc(u, j * S / 5 + S / 10, 4, 0, 7); x.fill(); }
		if (stamp) { x.save(); x.translate(S / 2, S / 2); x.rotate(-0.08); x.font = '900 60px Montserrat'; x.textAlign = 'center'; x.fillStyle = 'rgba(40,30,40,0.55)'; x.fillText(stamp, 0, 20); x.restore(); }
		grain(x, S, S, 10, seed, 1);
		return tex(c);
	});
}
/** маркерная доска с формулами и графиками */
export function boardTex(seed: number, lines: string[]) {
	return memo(`b${seed}${lines.join('|')}`, () => {
		const W = 1024, H = 600; const [c, x] = canvas(W, H); const r = rng(seed);
		x.fillStyle = '#f2f4f0'; x.fillRect(0, 0, W, H);
		dryBrush(x, 0, 0, W, H, ['rgba(60,70,90,0.5)'], 120, r, {len: 140, th: 10, alpha: 0.05});
		x.font = '400 54px Neucha'; const cols = ['#1f3a8a', '#b02a2a', '#1f6a3a', '#222'];
		lines.forEach((s, i) => { x.fillStyle = cols[i % cols.length]; x.save(); x.translate(40 + r() * 20, 80 + i * 80); x.rotate((r() - 0.5) * 0.05); x.fillText(s, 0, 0); x.restore(); });
		x.strokeStyle = '#1f3a8a'; x.lineWidth = 4; x.beginPath(); x.moveTo(640, 520); x.lineTo(640, 330); x.moveTo(640, 520); x.lineTo(960, 520); x.stroke();
		x.strokeStyle = '#b02a2a'; x.beginPath(); for (let i = 0; i <= 40; i++) { const u = i / 40; const y = 520 - 180 * Math.pow(u, 2.2); i ? x.lineTo(640 + u * 300, y) : x.moveTo(640, y); } x.stroke();
		inkLine(x, [[4, 4], [W - 4, 4], [W - 4, H - 4], [4, H - 4], [4, 4]], 8, r, {col: '#7c8796'});
		return tex(c, {repeat: false});
	});
}
/** вентиляционная решётка */
export function ventTex(seed: number) {
	return memo(`v${seed}`, () => {
		const S = 256; const [c, x] = canvas(S, S); const r = rng(seed);
		x.fillStyle = '#9aa2aa'; x.fillRect(0, 0, S, S);
		for (let v = 24; v < S - 20; v += 14) { x.fillStyle = '#2a2d38'; x.fillRect(22, v, S - 44, 7); x.fillStyle = 'rgba(255,255,255,0.3)'; x.fillRect(22, v + 7, S - 44, 2); }
		stain(x, S * 0.5, S * 0.9, 50, '#3a2e2a', 0.2, r);
		inkLine(x, [[4, 4], [S - 4, 4], [S - 4, S - 4], [4, S - 4], [4, 4]], 5, r);
		return tex(c, {repeat: false});
	});
}
/** ткань знамени/тента: полотно, складки, потёртость, крупный знак */
export function clothTex(seed: number, base: string, mark: string, fg = '#f2e6c8') {
	return memo(`cl${seed}${base}${mark}`, () => {
		const W = 256, H = 512; const [c, x] = canvas(W, H); const r = rng(seed);
		x.fillStyle = base; x.fillRect(0, 0, W, H);
		for (let k = 0; k < 6; k++) { const u = r() * W; const g = x.createLinearGradient(u - 20, 0, u + 20, 0); g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(0.5, 'rgba(0,0,0,0.18)'); g.addColorStop(1, 'rgba(0,0,0,0)'); x.fillStyle = g; x.fillRect(u - 20, 0, 40, H); }
		x.strokeStyle = fg; x.lineWidth = 8; x.strokeRect(18, 18, W - 36, H - 36);
		x.font = '900 150px Montserrat'; x.textAlign = 'center'; x.fillStyle = fg; x.fillText(mark, W / 2, H * 0.56);
		dryBrush(x, 0, 0, W, H, ['rgba(255,255,255,0.4)', 'rgba(0,0,0,0.4)'], 120, r, {ang: Math.PI / 2, len: 60, th: 4, alpha: 0.1});
		x.fillStyle = 'rgba(0,0,0,0)'; for (let u = 10; u < W; u += 26) { x.fillStyle = base; x.beginPath(); x.moveTo(u, H); x.lineTo(u + 13, H - 26); x.lineTo(u + 26, H); x.fill(); }
		grain(x, W, H, 10, seed, 1);
		return tex(c, {repeat: false});
	});
}

type K = {add: (o: THREE.Object3D) => void};
/** коробка с текстурой (низ на y), поворот yaw */
export function tbox(k: K, w: number, h: number, d: number, map: THREE.Texture, p: number[], yaw = 0, o: {cast?: boolean; col?: string} = {}) {
	const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), toon(o.col ?? '#ffffff', {map}));
	m.position.set(p[0], p[1] + h / 2, p[2]); m.rotation.y = yaw; m.castShadow = o.cast ?? true; m.receiveShadow = true; k.add(m); return m;
}
/** цилиндр с текстурой (низ на y) */
export function tcyl(k: K, r: number, h: number, map: THREE.Texture, p: number[], o: {col?: string; seg?: number} = {}) {
	const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, h, o.seg ?? 16), toon(o.col ?? '#ffffff', {map}));
	m.position.set(p[0], p[1] + h / 2, p[2]); m.castShadow = true; m.receiveShadow = true; k.add(m); return m;
}
/** огнетушитель: красный баллон с наклейкой, чёрный вентиль, шланг */
export function extinguisher(k: K, x: number, z: number, y = 0) {
	const g = new THREE.Group(); g.position.set(x, y, z);
	const b = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.5, 14), toon('#ffffff', {map: metalTex(91, '#c23b3b', 1, 128)})); b.position.y = 0.25; g.add(b);
	const t = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.05, 0.1, 10), toon('#2a2a33')); t.position.y = 0.55; g.add(t);
	const lbl = new THREE.Mesh(new THREE.PlaneGeometry(0.1, 0.16), toon('#f2ecd8')); lbl.position.set(0, 0.25, 0.092); g.add(lbl);
	g.traverse((o: any) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } }); k.add(g); return g;
}
/** мелочь на столе: стопка бумаг, кружка, папки, ручки — вокруг точки (x, y, z) */
export function clutter(k: K, x: number, y: number, z: number, seed: number, spread = 0.35) {
	const r = rng(seed); const g = new THREE.Group(); g.position.set(x, y, z);
	const paperM = toon('#f4f1e8'); const cols = ['#c23b3b', '#2c6f9a', '#e8c25a', '#5f8a4a', '#7a5a9a'];
	for (let i = 0; i < 3; i++) { const p = new THREE.Mesh(new THREE.BoxGeometry(0.21, 0.004 * (1 + Math.floor(r() * 6)), 0.29), paperM); p.position.set((r() - 0.5) * spread, 0.01, (r() - 0.5) * spread); p.rotation.y = (r() - 0.5) * 0.8; g.add(p); }
	for (let i = 0; i < 2; i++) { const f = new THREE.Mesh(new THREE.BoxGeometry(0.23, 0.03, 0.31), toon(cols[Math.floor(r() * cols.length)])); f.position.set((r() - 0.5) * spread, 0.02 + i * 0.03, (r() - 0.5) * spread); f.rotation.y = (r() - 0.5) * 0.6; g.add(f); }
	const mug = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.035, 0.09, 12), toon(cols[Math.floor(r() * cols.length)])); mug.position.set((r() - 0.5) * spread, 0.045, (r() - 0.5) * spread); g.add(mug);
	for (let i = 0; i < 2; i++) { const pen = new THREE.Mesh(new THREE.CylinderGeometry(0.005, 0.005, 0.14, 6), toon(cols[i])); pen.rotation.z = PI2; pen.rotation.y = r() * 3; pen.position.set((r() - 0.5) * spread, 0.008, (r() - 0.5) * spread); g.add(pen); }
	g.traverse((o: any) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } }); k.add(g); return g;
}
const PI2 = Math.PI / 2;
