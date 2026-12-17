// Акт 1 (0 – 17.5 с): мост в тумане. Герой на середине моста, из тумана вылетает тысяча его копий из прошлых забегов.
// Свет: розово-золотой рассвет в тумане (sunset + розовая дымка). Бег — вдоль +z локации bridge.
import * as THREE from 'three';
import type {Shot} from './common';
import {put, bracket, pr, wtext, stext, wline, P2} from './common';
import {cam, driftWrap} from './drift';
import {qaWrap} from './qa';
import {V, clamp, lerp, eOut, eIO} from '../engine/core';
import {FACES} from '../engine/face';
import type {Stage} from '../engine/stage';
import {impactSeq} from '../engine/fx';
import {useBridge} from '../film/sets/bridge';
import {hotdog, ivPole, fogCrowd, gull} from '../film/props';
import {keepHead} from '../kit/frame';
import {at, cut, end} from '../kit/words';

type L = ReturnType<typeof useBridge>;
const PI = Math.PI;
const FOG = {haze: 0.82, hazeColor: '#f4bcc4'};
// герой: трусцой 3 м/с по центру-справа, середина пролёта (z = 0) — на 1-й секунде
const HX = 0.9, HV = 3.0, Z0 = -2.6;
export const zY = (T: number) => Z0 + HV * T;
/** герой в любой момент акта; фаза шага привязана к пройденному пути (без скольжения) */
export function hero(st: Stage, L: L, T: number, face: any = FACES.determined, turn?: number[]) {
	const z = zY(T);
	return put(st, 'you', L.w(HX, 0, z), {clip: 'Jog_Fwd_Loop', ct: (z - Z0) / HV, yaw: 0, face, turn});
}
// копии: [id, x, отставание в начале, скорость сближения, минимальное отставание]
const COPIES: [string, number, number, number, number][] = [
	['eGown', 0.1, 27, 3.3, 1.7], ['eTooth', -1.7, 29, 2.6, 4.6], ['eDog', 2.5, 31, 2.6, 6.2], ['eCap', -2.9, 33, 2.5, 7.5],
	['eRain', 1.4, 35, 2.5, 9.0], ['ePjs', -0.8, 37, 2.4, 10.5], ['ePom', 3.0, 38, 2.4, 11.5], ['eTux', -2.2, 40, 2.4, 13],
];
const gap = (c: (typeof COPIES)[number], T: number) => Math.max(c[4], c[2] - c[3] * Math.max(0, T - 1.6));
export const copyZ = (id: string, T: number) => { const c = COPIES.find((x) => x[0] === id)!; return zY(T) - gap(c, T); };
/** все копии + рисованная толпа за ними в тумане */
function copies(st: Stage, L: L, T: number, o: {skip?: string[]; faces?: Record<string, any>} = {}) {
	COPIES.forEach((c, i) => {
		if (o.skip?.includes(c[0])) return;
		const z = zY(T) - gap(c, T); const trav = z - (Z0 - c[2]);
		const ch = put(st, c[0], L.w(c[1] + Math.sin(T * 1.7 + i) * 0.12, 0, z), {clip: 'Sprint_Loop', ct: trav / 5.6 + i * 0.13, yaw: Math.sin(T * 2 + i) * 0.05,
			face: o.faces?.[c[0]] ?? {...FACES.angry, mouth: i % 2 ? 'shout' : 'gritted', jaw: 0.5 + 0.3 * Math.sin(T * 7 + i), wobT: T}});
		if (c[0] === 'eDog') hotdog(st, ch);
		if (c[0] === 'eGown') ivPole(st, ch, T);
	});
	const zb = zY(T) - Math.max(16, 44 - 2.5 * Math.max(0, T - 1.6));
	const base = L.w(0, 0, zb);
	fogCrowd(st, {x0: base[0], w: 3.4, z0: zb - 34, z1: zb, n: 64, v: 6, T, seed: 11});
}
/** подросток в жёлтом — последний, бежит медленнее всех (2.4 м/с) */
const KX = -0.4, KV = 2.4;
export const zK = (T: number) => zY(T) - 30 - (HV - KV) * Math.max(0, T - 8) - 14;
function kid(st: Stage, L: L, T: number, face: any, trip = 0) {
	const z = zK(T);
	return put(st, 'kid', L.w(KX, 0, z), {clip: 'Jog_Fwd_Loop', ct: z / KV, yaw: 0.04 * Math.sin(T * 3), face, turn: [0.25 * trip, 0, 0.12 * trip],
		pre: (c) => { c.root.rotation.x = 0.18 * trip; }});
}

const shots: Shot[] = [
	// 1. 0.00 — «You're halfway across a bridge»: общий сверху-спереди, мост уходит в туман, чайки срываются с троса
	{a: 0, f: ({st, t, u, T}) => {
		st.lightShot('sunset_low_back', {...FOG, focus: V(1000, 0, zY(T))});
		const L = useBridge(st, T);
		hero(st, L, T, {...FACES.determined, sweat: 1 + T});
		const z = zY(T);
		for (let i = 0; i < 3; i++) { const k = clamp((t - 0.35 - i * 0.12) / 0.9); gull(st, L.w(-5.6 + k * (2 + i), 6.5 + i * 0.6 + k * 4 + Math.sin(i) * 0.3, 4 + i * 1.5 + k * 3), 0.9 + i * 0.3, T * (k > 0 ? 22 : 0) + i, 1.6); }
		cam(st, L.w(lerp(5.2, 4.2, eIO(u)), lerp(5.4, 4.6, u), z + 13), L.w(0.2, 1.4, z - 1.5), 40, 0.02, 0, T);
		bracket(st, L.w(-3.4, 0.05, -5.6), L.w(-3.4, 0.05, 0.2), eOut(pr(t, 0.25, 0.45)), 'HALFWAY', {dx: -170, size: 104});
	}},
	// 2. «when a thousand»: крупно лицо на бегу; слышит топот — глаза вбок
	{a: cut('when'), in: 'whipR', f: ({st, t, u, T}) => {
		st.lightShot('sunset_rim_closeup', {...FOG, haze: 0.5, focus: V(1000, 0, zY(T))});
		st.gobo({on: false});
		const L = useBridge(st, T);
		const c = hero(st, L, T, {...FACES.determined, look: [t > 0.35 ? -0.7 : 0, 0], brow: t > 0.35 ? 0.4 : -0.7, sweat: 2 + t * 2, wobT: T}, [0, t > 0.35 ? -0.35 * eOut(pr(t, 0.35, 0.25)) : 0]);
		const hp = c.headPos();
		cam(st, [hp.x + 0.75, hp.y + 0.12, hp.z + lerp(2.45, 2.15, u)], [hp.x, hp.y - 0.3, hp.z], 34, 0, 0.004, T);
		keepHead(st, c, 0.12);
	}},
	// 3. «copies of you»: разворот назад, в тумане вырастает стена бегущих силуэтов; мел «×1000»
	{a: cut('copies'), in: 'whipL', f: ({st, t, u, T}) => {
		st.lightShot('sunset_low_back', {...FOG, az: 170, focus: V(1000, 0, zY(T) - 10)});
		const L = useBridge(st, T);
		hero(st, L, T, {...FACES.shocked, look: [0, 0]});
		copies(st, L, T);
		const z = zY(T);
		cam(st, L.w(-1.6, lerp(1.5, 1.8, u), z + 3.6), L.w(0.4, 1.6, z - 18), 46, -0.02, 0.006 * u, T);
		const ap = P2(st, L.w(0.6, 3.6, copyZ('eGown', T) - 12));
		stext(st, '×1000', ap[0], ap[1], 150, {prog: eOut(pr(t, 0.3, 0.4)), rot: -0.08});
	}},
	// 4. «come screaming out of the fog»: низко у настила, лавина ног на камеру; кадр-удар
	{a: cut('come'), in: 'whipL', f: ({st, t, u, T}) => {
		st.lightShot('sunset_low_back', {...FOG, haze: 0.7, az: 160, focus: V(1000, 0, zY(T) - 6)});
		const L = useBridge(st, T);
		hero(st, L, T, FACES.scared);
		copies(st, L, T, {faces: {eTooth: {...FACES.angry, mouth: 'shout', jaw: 1}}});
		const zc = copyZ('eGown', T);
		cam(st, L.w(0.9, 0.32, zc + lerp(5.2, 3.4, u)), L.w(0.2, 1.3, zc - 4), 50, 0.04, 0.03 * clamp(t * 2), T);
		const hit = end('fog') + 0.03 - (T - t);
		const G = L.v(0.4, 0, zc + 0.5);
		st.ov.dust(G, t - 0.1, {n: 22, radius: 2.4, size: 0.22, life: 1.3, seed: 6, rise: 0.4, color: '#f2d6d6'});
		st.ov.debris(G, t - hit, {n: 10, speed: 3, up: 2.5, size: 0.06, seed: 3, color: '#6a6478'});
		impactSeq(st, t - hit, {x: 960, y: 560, cards: 3, seed: 4});
	}},
	// 5. «One of them has a broken front tooth»: копия со сколотым зубом скалится в камеру; мел-стрелка к зубу
	{a: cut('One'), in: 'whipR', f: ({st, t, u, T}) => {
		st.lightShot('sunset_front_warm', {...FOG, haze: 0.55, focus: V(1000, 0, copyZ('eTooth', T))});
		const L = useBridge(st, T);
		copies(st, L, T, {faces: {eTooth: {...FACES.grin, mouth: 'grin', chip: 1, brow: -0.8, eye: 'angry', look: [0.2, 0]}}});
		hero(st, L, T);
		const c = st.chars.eTooth; const hp = c.headPos();
		cam(st, [hp.x + 0.55, hp.y + 0.02, hp.z + lerp(1.95, 1.7, eIO(u))], [hp.x - 0.05, hp.y - 0.2, hp.z], 36, 0, 0.004, T);
		keepHead(st, c, 0.1);
		const m = P2(st, [hp.x + 0.02, hp.y - 0.15, hp.z + 0.27]);
		const p = eOut(pr(t, at('tooth') - at('One') - 0.15, 0.35));
		st.ov.chalk([[m[0] + 470, m[1] + 140], [m[0] + 230, m[1] + 70], [m[0] + 40, m[1] + 18]], p, {w: 8, seed: 4});
		if (p > 0.9) st.ov.chalk([[m[0] + 40, m[1] + 18], [m[0] + 88, m[1] + 12]], 1, {w: 8, seed: 5}), st.ov.chalk([[m[0] + 40, m[1] + 18], [m[0] + 78, m[1] + 52]], 1, {w: 8, seed: 6});
		stext(st, 'BROKEN TOOTH', Math.min(m[0] + 560, 1500), m[1] + 210, 88, {prog: clamp((p - 0.4) * 2)});
	}},
	// 6. «One's dressed as a hot dog»: сбоку, проезд вместе с хот-догом; за горчицей пикирует чайка
	{a: cut("One's"), in: 'whipL', f: ({st, t, u, T}) => {
		st.lightShot('sunset_side_long', {...FOG, haze: 0.6, gobo: 'none', focus: V(1002, 0, copyZ('eDog', T))});
		const L = useBridge(st, T);
		copies(st, L, T, {faces: {eDog: {...FACES.determined, mouth: 'gritted', sweat: 2 + t * 3, wobT: T}}});
		hero(st, L, T);
		const z = copyZ('eDog', T);
		cam(st, L.w(lerp(4.6, 4.2, u), 1.45, z + 3.4), L.w(2.0, 1.25, z - 0.1), 40, 0, 0.004, T);
		const k = clamp(t / 1.4);
		gull(st, L.w(lerp(4.4, 2.4, k), lerp(4.2, 2.2, eOut(k)), z + lerp(-2, 0.2, k)), PI * 0.1, T * 24, 1.0);
	}},
	// 7. «The one in the hospital gown is gaining on you»: из-за плеча героя; копия с капельницей догоняет, герой оглядывается в шоке
	{a: cut('the', 2), in: 'whipR', f: ({st, t, u, T}) => {
		st.lightShot('sunset_low_back', {...FOG, haze: 0.6, az: 150, focus: V(1000, 0, zY(T) - 2)});
		const L = useBridge(st, T);
		const look = eOut(pr(T, at('gaining') - 0.1, 0.3));
		const h = hero(st, L, T, look > 0.1 ? {...FACES.shocked, look: [-0.7, 0], sweat: 3, wobT: T} : {...FACES.determined, sweat: 2, wobT: T}, [0, -0.45 * look, 0.08 * look]);
		copies(st, L, T, {faces: {eGown: {...FACES.grin, eye: 'happy', mouth: 'smile_open', blush: 0.3}}});
		const z = zY(T); const hp = h.headPos();
		// r3: reverse angle from ahead of the runners — hero's face (not the back of his head) and the gown copy closing in over his shoulder
		cam(st, [hp.x + 1.1, hp.y + 0.15, z + lerp(4.4, 3.9, u)], L.w(0.45, 1.2, z - 1.0), 42, 0.02, 0.004, T);
		keepHead(st, h, 0.1);
		const gw = st.chars.eGown; const gp = gw.headPos();
		const gq = P2(st, [gp.x, gp.y - 0.55, gp.z]);
		const pg = eOut(pr(t, 0.25, 0.4));
		st.ov.chalk([[gq[0] - 330, gq[1] + 150], [gq[0] - 170, gq[1] + 60], [gq[0] - 70, gq[1] + 10]], pg, {w: 7, seed: 12});
		stext(st, 'HOSPITAL GOWN', Math.max(gq[0] - 380, 300), gq[1] + 230, 80, {prog: clamp((pg - 0.4) * 2), rot: -0.04});
		if (look > 0.5) { const q = P2(st, [hp.x, hp.y + 0.5, hp.z]); stext(st, '!', q[0], q[1], 130, {prog: 1}); }
	}},
	// 8. «And the skinny kid in the yellow shirt»: наезд сквозь толпу: позади всех худой подросток в жёлтом, спотыкается о шнурок
	{a: cut('And'), in: 'zoom', f: ({st, t, u, T}) => {
		st.lightShot('sunset_front_warm', {...FOG, haze: 0.62, focus: V(1000, 0, zK(T))});
		const L = useBridge(st, T);
		const tr = Math.sin(clamp((t - 0.9) / 0.5) * PI);
		const c = kid(st, L, T, tr > 0.2 ? {...FACES.scared, look: [0, 0.4]} : {...FACES.strain, eye: 'half', sweat: 3, wobT: T}, tr);
		const z = zK(T);
		cam(st, L.w(-0.1, lerp(2.4, 1.45, eIO(u)), z + lerp(11, 4.2, eIO(u))), L.w(KX, 1.0, z), lerp(34, 38, u), 0, 0, T);
		keepHead(st, c, 0.1);
		void t;
	}},
	// 9. «the slowest runner you've ever been»: сбоку; подростка обгоняет голубь пешком; мел «SLOWEST»
	{a: cut('the', 6), in: 'whipL', f: ({st, t, u, T}) => {
		st.lightShot('sunset_side_long', {...FOG, haze: 0.5, gobo: 'none', focus: V(999.6, 0, zK(T))});
		const L = useBridge(st, T);
		kid(st, L, T, {...FACES.strain, eye: 'half', mouth: 'o', jaw: 0.4, sweat: 4, wobT: T});
		const z = zK(T);
		cam(st, L.w(4.6, 1.05, z + 0.4), L.w(KX, 0.9, z), 40, 0, 0.003, T);
		// чайка лениво летит над настилом рядом с ним и легко его обгоняет
		gull(st, L.w(KX + 1.1, 1.25 + Math.sin(T * 5) * 0.08, z - 1.6 + t * 4.2), -PI / 2, T * 14, 0.9); // r3b: side-on, flying the way it faces, so the wings flap open toward the lens
		const p = eOut(pr(t, at('slowest') - (T - t) + 0.05, 0.35));
		const k = P2(st, L.w(KX, 2.1, z));
		stext(st, 'SLOWEST', k[0], k[1] - 40, 120, {prog: p, rot: -0.05});
		if (p > 0.8) st.ov.chalk([[k[0] - 220, k[1] + 30], [k[0] + 220, k[1] + 22]], clamp((p - 0.8) * 5), {w: 7, seed: 9});
	}},
	// 10. «is about to cost you a million dollars»: лицо подростка решительно; «$1,000,000» и удар
	{a: cut('is', 2), in: 'whipR', f: ({st, t, u, T}) => {
		st.lightShot('sunset_rim_closeup', {...FOG, haze: 0.4, focus: V(999.6, 0, zK(T))});
		st.gobo({on: false});
		const L = useBridge(st, T);
		const d = pr(T, at('million') - 0.1, 0.3);
		const c = kid(st, L, T, d > 0 ? {...FACES.determined, brow: -1, eye: 'angry', mouth: 'gritted', sweat: 2, vein: 0.5 * d} : {...FACES.strain, eye: 'half', sweat: 3, wobT: T});
		const hp = c.headPos();
		const k = lerp(2.0, 1.75, eIO(u));
		cam(st, [hp.x - 0.35 * k, hp.y + 0.08, hp.z + 1.25 * k], [hp.x, hp.y - 0.3, hp.z], 34, 0, 0.004, T);
		keepHead(st, c, 0.12);
		const pm = eOut(pr(T, at('million') - 0.05, 0.35));
		stext(st, '$1,000,000', 1380, 300, 140, {prog: pm, rot: -0.06, color: '#ffe25a'});
		const hit = end('dollars') + 0.04 - (T - t);
		impactSeq(st, t - hit, {x: 1380, y: 300, cards: 2, seed: 8});
		if (t > hit) { // r3: secondary layers after the hit: sparks, shock marks, rising dust at his feet, a ring
			const s2 = t - hit; st.ov.sparks([1380, 300], s2, {n: 14, speed: 900, seed: 21, life: 0.5});
			if (s2 < 0.6) st.ov.shockMarks(hp ? P2(st, [hp.x, hp.y, hp.z])[0] : 900, 380, 260, {n: 6, seed: 22});
			const G = L.v(KX, 0, zK(T)); st.ov.dust(G, s2, {n: 16, radius: 1.4, size: 0.18, life: 1.1, seed: 23, rise: 0.5, color: '#f2d6d6'});
			st.ov.ring(V(hp.x, hp.y, hp.z), 0.5 + s2 * 1.6, clamp(1 - s2 * 2), {w: 8, seed: 24});
		}
		void wline; void wtext; void THREE;
	}},
];
export const act1: Shot[] = shots.map(driftWrap({[cut('when')]: 0.6}, {[cut('copies')]: [['lamp', {x: 0.92, y: 0.2}]]})).map(qaWrap);
