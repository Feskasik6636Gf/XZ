// Новая локация фильма = модуль в src/film/sets/<имя>.ts, построенный из этого набора.
// Локация строится лениво при первом кадре, кэшируется на сцене, стоит далеко от стокового мира (x >= 1000),
// а в каждом кадре своего шота прячет стоковый двор/спальню и показывает себя. Пол локации — строго y = 0.
//
//   export const useGarages = defineLocation('garages', [1000, 0, 0], (k) => { k.ground('#7d7a6e'); k.prop('dumpster', 1.4, 3, -2, 0.3); ... });
//   // в шоте, ПОСЛЕ st.light()/st.lightShot():
//   const L = useGarages(st, T); put(st, 'you', L.w(0, 0, 2), {...}); cam(st, L.w(4, 1.6, 8), L.w(0, 1.2, 0), 40);
import * as THREE from 'three';
import type {Stage} from '../engine/stage';
import {prop, toon, toonify, noOutline, V, Assets} from '../engine/core';
import {canvas, tex, rng, shade, grain} from '../engine/sets/paint';
import {inkLine, stain, drips, crack, dryBrush, chips, INK} from '../engine/sets/painted';
import {Batch, buildCity, skylineRing} from '../engine/sets/city';

export type Tuple = [number, number, number];
export type Loc = {
	key: string; g: THREE.Group; origin: THREE.Vector3;
	/** локальные координаты локации -> мировой кортеж (для cam/put/m3/wline) */
	w: (x: number, y: number, z: number) => Tuple;
	/** то же, но THREE.Vector3 */
	v: (x: number, y: number, z: number) => THREE.Vector3;
	/** вызывается каждый кадр из use() — живые части (вода, флаги, вывески) от времени фильма T */
	tick?: (T: number) => void;
	/** любые ссылки, которые шоты захотят двигать (двери, мяч, табло) */
	parts: Record<string, THREE.Object3D>;
};
type ToonOpts = Parameters<typeof toonify>[1];
export type Kit = {
	st: Stage; a: Assets; loc: Loc; g: THREE.Group;
	/** меш с тенями; p/rot — локальные; cast=false для огромных плоскостей (пол, потолок) */
	mesh: (geo: THREE.BufferGeometry, mat: THREE.Material, p: number[], rot?: number[], cast?: boolean) => THREE.Mesh;
	/** коробка w×h×d, низ на p[1] */
	box: (w: number, h: number, d: number, mat: THREE.Material | string, p: number[], yaw?: number) => THREE.Mesh;
	/** готовая модель по ключу st.a.glb (см. kit/models.ts): h = высота в метрах (ВСЕГДА задавайте), низ на y */
	prop: (name: string, h: number, x: number, z: number, yaw?: number, o?: {y?: number; toon?: ToonOpts; node?: string; ink?: boolean}) => THREE.Group;
	/** земля до горизонта (1400 м), без тени */
	ground: (color: string, size?: number) => THREE.Mesh;
	/** дальний план: кварталы вокруг (keep = свободные прямоугольники [x0,z0,x1,z1] в локальных) + два рисованных кольца горизонта */
	horizon: (o?: {city?: boolean; keep?: number[][]; seed?: number}) => void;
	add: <T extends THREE.Object3D>(o: T) => T;
};

const REG: Record<string, (st: Stage, T?: number) => Loc> = {};
/** все объявленные локации (для отладочного режима view:...:<ключ>) */
export const LOCATIONS = REG;

export function defineLocation(key: string, origin: Tuple, build: (k: Kit) => void) {
	const use = (st: Stage, T = 0): Loc => {
		const s = st as any; s.__locs ??= {};
		let loc: Loc = s.__locs[key];
		if (!loc) {
			const g = new THREE.Group(); g.name = 'loc:' + key; g.position.set(origin[0], origin[1], origin[2]);
			const o = V(origin[0], origin[1], origin[2]);
			loc = {key, g, origin: o, parts: {}, w: (x, y, z) => [o.x + x, o.y + y, o.z + z], v: (x, y, z) => V(o.x + x, o.y + y, o.z + z)};
			const k = makeKit(st, loc);
			build(k);
			st.scene.add(g);
			s.__locs[key] = loc;
			if (!s.__locWrap) {   // одна обёртка reset на все локации: каждый кадр всё спрятано, шот показывает свою
				const reset0 = st.reset.bind(st);
				st.reset = () => { reset0(); for (const l of Object.values(s.__locs) as Loc[]) l.g.visible = false; };
				s.__locWrap = true;
			}
		}
		st.yard.visible = false; st.room.visible = false;
		for (const l of Object.values(s.__locs) as Loc[]) l.g.visible = l === loc;
		loc.tick?.(T);
		return loc;
	};
	REG[key] = use;
	return use;
}

function makeKit(st: Stage, loc: Loc): Kit {
	const g = loc.g, a = st.a;
	const mesh: Kit['mesh'] = (geo, mat, p, rot = [0, 0, 0], cast = true) => {
		const m = new THREE.Mesh(geo, mat); m.position.set(p[0], p[1], p[2]); m.rotation.set(rot[0], rot[1], rot[2]);
		m.castShadow = cast; m.receiveShadow = true; g.add(m); return m;
	};
	const box: Kit['box'] = (w, h, d, mat, p, yaw = 0) => mesh(new THREE.BoxGeometry(w, h, d), typeof mat === 'string' ? toon(mat) : mat, [p[0], p[1] + h / 2, p[2]], [0, yaw, 0]);
	const P: Kit['prop'] = (name, h, x, z, yaw = 0, o = {}) => {
		if (!a.glb[name]) console.warn('[kit] no model', name, '- see src/kit/models.ts');
		let m = prop(a, name, {h, toon: o.toon, node: o.node});
		if (o.ink === false) m = noOutline(m) as THREE.Group; m.position.set(x, o.y ?? 0, z); m.rotation.y = yaw; g.add(m); return m;
	};
	const ground: Kit['ground'] = (color, size = 1400) => mesh(new THREE.PlaneGeometry(size, size), toon(color), [0, -0.03, 0], [-Math.PI / 2, 0, 0], false);
	const horizon: Kit['horizon'] = (o = {}) => {
		// buildCity строит кварталы вокруг точки (0, 10); сдвигаем, чтобы центр совпал с началом локации
		if (o.city !== false) { const keep = (o.keep ?? [[-60, -60, 60, 60]]).map((k) => [k[0], k[1] + 10, k[2], k[3] + 10]); const c = buildCity(keep, o.seed ?? 33); c.position.set(0, 0, -10); g.add(c); }
		g.add(skylineRing(330, 95, (o.seed ?? 3) % 7, '#6f6a8a', 0.18), skylineRing(470, 150, ((o.seed ?? 3) + 1) % 7, '#7d7a98', 0.1));
	};
	return {st, a, loc, g, mesh, box, prop: P, ground, horizon, add: (o) => { g.add(o); return o; }};
}

// ---------------- рисованные поверхности (холст -> текстура). Всё детерминировано от seed. ----------------

/** UV в метрах: повтор текстуры каждые perM метров (плитка, кирпич, доски не растягиваются) */
export function uvScale(geo: THREE.BufferGeometry, su: number, sv: number) {
	const uv = geo.attributes.uv as THREE.BufferAttribute;
	for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * su, uv.getY(i) * sv);
	uv.needsUpdate = true; return geo;
}
/** плоскость w×h м с повтором текстуры каждые perM м */
export const tiledPlane = (w: number, h: number, perM: number) => uvScale(new THREE.PlaneGeometry(w, h), w / perM, h / perM);

/** плитка n×n на холст: швы тушью, блики, пятна, трещины (пол, бортик бассейна, кухня, туалет, метро) */
export function tiles(seed: number, base: string, n = 8, S = 1024) {
	const [c, x] = canvas(S, S); const r = rng(seed); const s = S / n;
	x.fillStyle = shade(base, -0.35); x.fillRect(0, 0, S, S);
	for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
		x.fillStyle = shade(base, (r() - 0.5) * 0.14); x.fillRect(i * s + 3, j * s + 3, s - 6, s - 6);
		x.fillStyle = 'rgba(255,255,255,0.16)'; x.fillRect(i * s + 6, j * s + 6, s - 12, 5);
	}
	grain(x, S, S, 10, seed, 1);
	for (let k = 0; k <= n; k++) { inkLine(x, [[0, k * s], [S, k * s]], 2.2, r, {col: 'rgba(42,31,46,0.5)', wob: 1}); inkLine(x, [[k * s, 0], [k * s, S]], 2.2, r, {col: 'rgba(42,31,46,0.5)', wob: 1}); }
	for (let k = 0; k < 6; k++) stain(x, r() * S, r() * S, 30 + r() * 70, '#2a3440', 0.12, r);
	for (let k = 0; k < 4; k++) crack(x, r() * S, r() * S, 80 + r() * 120, r() * 6.28, 2, r);
	return tex(c);
}

/** крашеная стена wM×hM м: мазки сухой кистью, цоколь, подтёки, трещины, пятна. Текстура НЕ повторяется (по размеру стены). */
export function paintedWall(seed: number, wM: number, hM: number, o: {base?: string; plinth?: string; plinthH?: number; ppm?: number} = {}) {
	const ppm = o.ppm ?? 90; const W = Math.min(4096, Math.round(wM * ppm)), H = Math.min(4096, Math.round(hM * ppm)), k = W / wM;
	const [c, x] = canvas(W, H); const r = rng(seed); const base = o.base ?? '#d9c9ae';
	x.fillStyle = base; x.fillRect(0, 0, W, H);
	dryBrush(x, 0, 0, W, H, [shade(base, -0.08), shade(base, 0.08), shade(base, -0.15)], Math.round(W * 1.2), r, {ang: Math.PI / 2, len: 90, th: 8, alpha: 0.12});
	if (o.plinth) { const ph = (o.plinthH ?? 0.9) * k; x.fillStyle = o.plinth; x.fillRect(0, H - ph, W, ph); inkLine(x, [[0, H - ph], [W, H - ph]], 3, r); dryBrush(x, 0, H - ph, W, ph, [shade(o.plinth, -0.12), shade(o.plinth, 0.1)], Math.round(W * 0.5), r, {len: 60, th: 6, alpha: 0.15}); }
	for (let i = 0; i < Math.max(3, wM * 0.6); i++) stain(x, r() * W, H * (0.4 + r() * 0.6), (0.2 + r() * 0.5) * k, '#5a4a3e', 0.1, r);
	drips(x, 0, W, H * 0.05, 0.9 * k, 'rgba(90,70,60,0.28)', Math.round(wM * 1.5), r, 3);
	for (let i = 0; i < Math.max(2, wM * 0.4); i++) crack(x, r() * W, H * (0.15 + r() * 0.6), (0.25 + r() * 0.5) * k, r() * 6.28, 2, r);
	grain(x, W, H, 8, seed, 1);
	return tex(c, {repeat: false});
}

/** вывеска / табличка с русским текстом: рамка тушью, лёгкая потёртость. Размер в метрах -> правильные пропорции. */
export function signTex(text: string, wM: number, hM: number, o: {bg?: string; fg?: string; font?: string; seed?: number; ppm?: number} = {}) {
	const ppm = o.ppm ?? 220; const W = Math.round(wM * ppm), H = Math.round(hM * ppm); const [c, x] = canvas(W, H); const r = rng(o.seed ?? 7);
	x.fillStyle = o.bg ?? '#2c6f9a'; x.fillRect(0, 0, W, H);
	let fs = Math.round(H * 0.62); x.font = `900 ${fs}px ${o.font ?? 'Montserrat'}`; const tw = x.measureText(text).width; if (tw > W * 0.9) fs = Math.floor(fs * W * 0.9 / tw);
	x.font = `900 ${fs}px ${o.font ?? 'Montserrat'}`; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillStyle = o.fg ?? '#fff6e0'; x.fillText(text, W / 2, H / 2 + fs * 0.04);
	inkLine(x, [[3, 3], [W - 3, 3], [W - 3, H - 3], [3, H - 3], [3, 3]], Math.max(3, H * 0.03), r);
	dryBrush(x, 0, 0, W, H, ['rgba(255,255,255,0.5)', 'rgba(0,0,0,0.4)'], Math.round(W * 0.15), r, {len: 40, th: 4, alpha: 0.08});
	chips(x, [0, 0], [W, H], H * 0.04, 6, r);
	return tex(c, {repeat: false});
}

/** плоская наклейка (плакат, граффити, вывеска на стене): слой 1 = без контура тушью, без «краски» поверх, чуть перед стеной */
export function decalPlane(t: THREE.Texture | HTMLCanvasElement, w: number, h: number) {
	const map = t instanceof HTMLCanvasElement ? tex(t, {repeat: false}) : t;
	const m = toon('#ffffff', {map, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2});
	m.userData.celPaint = 0;
	const me = new THREE.Mesh(new THREE.PlaneGeometry(w, h), m); me.receiveShadow = true; me.renderOrder = 1; me.layers.set(1); return me;
}

export {Batch, canvas, tex, rng, shade, grain, inkLine, stain, drips, crack, dryBrush, chips, INK, toon, toonify, prop, noOutline};
