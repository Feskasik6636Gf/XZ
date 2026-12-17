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
import {frameHead} from './framehead';
import {at, cut, end} from '../kit/words';

type L = ReturnType<typeof useBridge>;
const PI = Math.PI;
// r4: the milky haze is gone (reviewer: V 0.57 / p10 0.51); the fog lives far away, as a wall the copies burst out of
const FOG = {haze: 0.34, hazeColor: '#f4bcc4', fogH: 0.1};
// герой: трусцой 3 м/с по центру-справа, середина пролёта (z = 0) — на 1-й секунде
const HX = 0.9, HV = 3.0, Z0 = -2.6;
export const zY = (T: number) => Z0 + HV * T;
/** герой в любой момент акта; фаза шага привязана к пройденному пути (без скольжения) */
export function hero(st: Stage, L: L, T: number, face: any = FACES.determined, turn?: number[]) {
	const z = zY(T);
	return put(st, 'you', L.w(HX, 0, z), {clip: 'Jog_Fwd_Loop', ct: (z - Z0) / HV, yaw: 0, face, turn});
}
// копии: [id, x, отставание в начале, скорость сближения, минимальное отставание]
// r4: the pack is close from the hook on (reviewer: the copies were dots at the horizon at 2.1-2.7)
const COPIES: [string, number, number, number, number][] = [
	['eGown', -0.6, 6.0, 0.55, 1.6], ['eTooth', -1.7, 7.0, 0.4, 4.6], ['eDog', 2.3, 8.0, 0.4, 6.2], ['eCap', -2.9, 9.0, 0.3, 7.5],
	['eRain', 1.4, 10.5, 0.3, 9.0], ['ePjs', -0.8, 12, 0.3, 10.5], ['ePom', 3.0, 13, 0.3, 11.5], ['eTux', -2.2, 14.5, 0.3, 13],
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
	const zb = zY(T) - Math.max(15, 17 - 0.3 * Math.max(0, T - 1.6));
	const base = L.w(0, 0, zb);
	fogCrowd(st, {x0: base[0], w: 3.6, z0: zb - 30, z1: zb, n: 70, v: 6, T, seed: 11});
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
	{a: cut('when'), f: ({st, t, u, T}) => {
		st.lightShot('sunset_rim_closeup', {...FOG, haze: 0.28, focus: V(1000, 0, zY(T))});
		st.gobo({on: false});
		const L = useBridge(st, T);
		const c = hero(st, L, T, {...FACES.determined, look: [t > 0.35 ? -0.7 : 0, 0], brow: t > 0.35 ? 0.4 : -0.7, sweat: 2 + t * 2, wobT: T}, [0, t > 0.35 ? -0.35 * eOut(pr(t, 0.35, 0.25)) : 0]);
		const hp = c.headPos();
		cam(st, [hp.x + 0.75, hp.y + 0.12, hp.z + lerp(2.45, 2.15, u)], [hp.x, hp.y - 0.3, hp.z], 34, 0, 0.004, T);
		keepHead(st, c, 0.12);
	}},
	// 3. «copies of you»: разворот назад, в тумане вырастает стена бегущих силуэтов; мел «×1000»
	{a: cut('copies'), f: ({st, t, u, T}) => {
		// r4: the pack bursts out of a pink fog wall right behind the hero and fills the frame; the hero whole, 3/4 to the lens, no post over him
		st.lightShot('sunset_low_back', {...FOG, haze: 0.9, az: 170, focus: V(1000, 0, zY(T) - 6)});
		st.pipe.post.hazeNear = 9; st.pipe.post.hazeFar = 40;
		const L = useBridge(st, T);
		hero(st, L, T, {...FACES.shocked, look: [-0.5, 0]}, [0, -0.45, 0]);
		copies(st, L, T);
		const z = zY(T);
		cam(st, L.w(lerp(-0.2, 0.1, u), lerp(1.0, 1.15, u), z + 6.2), L.w(0.5, 1.45, z - 12), 36, -0.02, 0.006 * u, T);
		keepHead(st, st.chars.you, 0.08);
		const ap = P2(st, L.w(0.6, 3.6, copyZ('eGown', T) - 12));
		stext(st, '×1000', ap[0], ap[1], 150, {prog: eOut(pr(t, 0.3, 0.4)), rot: -0.08});
	}},
	// 4. «come screaming out of the fog»: низко у настила, лавина ног на камеру; кадр-удар
	{a: cut('come'), f: ({st, t, u, T}) => {
		st.lightShot('sunset_low_back', {...FOG, haze: 0.4, az: 160, focus: V(1000, 0, zY(T) - 6)});
		const L = useBridge(st, T);
		hero(st, L, T, FACES.scared);
		copies(st, L, T, {faces: {eTooth: {...FACES.angry, mouth: 'shout', jaw: 1}}});
		const zc = copyZ('eGown', T);
		cam(st, L.w(0.9, 0.32, zc + lerp(5.2, 3.4, u)), L.w(0.2, 1.3, zc - 4), 50, 0.04, 0.03 * clamp(t * 2), T);
		const hit = end('fog') + 0.03 - (T - t);
		const G = L.v(0.4, 0, zc + 0.5);
		st.ov.dust(G, t - 0.1, {n: 22, radius: 2.4, size: 0.13, life: 1.9, seed: 6, rise: 0.06, color: '#f2d6d6'}); // r4: below the knee, fades out slowly
		st.ov.debris(G, t - hit, {n: 10, speed: 3, up: 2.5, size: 0.06, seed: 3, color: '#6a6478'});
		impactSeq(st, t - hit, {x: 960, y: 560, cards: 3, seed: 4});
	}},
	// 5. «One of them has a broken front tooth»: копия со сколотым зубом скалится в камеру; мел-стрелка к зубу
	{a: cut('One'), f: ({st, t, u, T}) => {
		st.lightShot('sunset_front_warm', {...FOG, haze: 0.3, focus: V(1000, 0, copyZ('eTooth', T))});
		const L = useBridge(st, T);
		copies(st, L, T, {faces: {eTooth: {...FACES.grin, mouth: 'grin', chip: 1, brow: -0.8, eye: 'angry', look: [0.2, 0]}}});
		hero(st, L, T);
		const c = st.chars.eTooth; const hp = c.headPos();
		frameHead(st, c, [0.3, 0.02, 1], {head: 0.36, eye: 0.4, fov: 36, T, sh: 0.004}); // r4: head 0.36-0.39 of the frame, eyes on the 40% line
		const m = P2(st, [hp.x + 0.02, hp.y - 0.15, hp.z + 0.27]);
		const p = eOut(pr(T, at('broken') - 0.05, 0.35)); // r4: the arrow and caption land on «broken»
		st.ov.chalk([[m[0] + 470, m[1] + 140], [m[0] + 230, m[1] + 70], [m[0] + 40, m[1] + 18]], p, {w: 8, seed: 4});
		if (p > 0.9) st.ov.chalk([[m[0] + 40, m[1] + 18], [m[0] + 88, m[1] + 12]], 1, {w: 8, seed: 5}), st.ov.chalk([[m[0] + 40, m[1] + 18], [m[0] + 78, m[1] + 52]], 1, {w: 8, seed: 6});
		stext(st, 'BROKEN TOOTH', Math.min(m[0] + 560, 1500), m[1] + 210, 88, {prog: clamp(p * 2)});
	}},
	// 6. «One's dressed as a hot dog»: сбоку, проезд вместе с хот-догом; за горчицей пикирует чайка
	{a: cut("One's"), f: ({st, t, u, T}) => {
		st.lightShot('sunset_side_long', {...FOG, haze: 0.32, gobo: 'none', focus: V(1002, 0, copyZ('eDog', T))});
		const L = useBridge(st, T);
		copies(st, L, T, {faces: {eDog: {...FACES.determined, mouth: 'gritted', sweat: 2 + t * 3, wobT: T}}});
		hero(st, L, T);
		const z = copyZ('eDog', T);
		cam(st, L.w(lerp(4.6, 4.2, u), 1.45, z + 3.4), L.w(2.0, 1.25, z - 0.1), 40, 0, 0.004, T);
		const k = clamp(t / 1.4);
		gull(st, L.w(lerp(4.4, 2.4, k), lerp(4.2, 2.2, eOut(k)), z + lerp(-2, 0.2, k)), PI * 0.1, T * 24, 1.0);
	}},
	// 7a. «The one in the hospital gown»: r4 — from the left of the pack, side-on: the gown copy whole, gown flapping, IV pole rattling; the hero a step ahead
	{a: cut('the', 2), f: ({st, t, u, T}) => {
		st.lightShot('sunset_side_long', {...FOG, haze: 0.3, gobo: 'none', az: -100, focus: V(1000, 0, copyZ('eGown', T))});
		const L = useBridge(st, T);
		hero(st, L, T, {...FACES.determined, sweat: 2, wobT: T});
		copies(st, L, T, {faces: {eGown: {...FACES.grin, eye: 'happy', mouth: 'smile_open', blush: 0.3, look: [0.6, 0]}}});
		const zg = copyZ('eGown', T); const gw = st.chars.eGown;
		cam(st, L.w(-4.4, lerp(1.25, 1.4, u), zg + lerp(0.2, 0.9, u)), L.w(0.0, 1.05, zg + 1.1), 40, 0, 0.003, T);
		keepHead(st, gw, 0.08);
		const gp = gw.headPos(); const gq = P2(st, [gp.x, gp.y + 0.55, gp.z]);
		const pg = eOut(pr(T, at('hospital') - 0.05, 0.35));
		st.ov.chalk([[gq[0] - 260, gq[1] - 150], [gq[0] - 120, gq[1] - 70], [gq[0] - 30, gq[1] - 10]], pg, {w: 7, seed: 12});
		stext(st, 'HOSPITAL GOWN', Math.max(gq[0] - 300, 360), Math.max(gq[1] - 210, 150), 84, {prog: clamp((pg - 0.4) * 2), rot: -0.04});
	}},
	// 7b. «is gaining on you»: from ahead, the hero glances back in shock; the gown copy right at his shoulder, beside him (not behind him)
	{a: at('gaining') - 0.12, f: ({st, t, u, T}) => {
		st.lightShot('sunset_low_back', {...FOG, haze: 0.3, az: 150, focus: V(1000, 0, zY(T) - 2)});
		const L = useBridge(st, T);
		const look = eOut(pr(t, 0.02, 0.18));
		const h = hero(st, L, T, {...FACES.shocked, look: [-0.7, 0], sweat: 3, wobT: T}, [0, -0.5 * look, 0.08 * look]);
		copies(st, L, T, {faces: {eGown: {...FACES.grin, eye: 'happy', mouth: 'smile_open', blush: 0.3}}});
		const z = zY(T); const hp = h.headPos();
		cam(st, [hp.x + 0.9, hp.y + 0.05, z + lerp(3.6, 3.2, u)], L.w(-0.15, 1.3, z - 1.0), 40, 0.02, 0.004, T);
		keepHead(st, h, 0.08);
		if (look > 0.5) { const q = P2(st, [hp.x + 0.25, hp.y + 0.5, hp.z]); stext(st, '!', q[0], q[1], 130, {prog: 1}); }
	}},
	// 8. «And the skinny kid in the yellow shirt»: наезд сквозь толпу: позади всех худой подросток в жёлтом, спотыкается о шнурок
	{a: cut('And'), f: ({st, t, u, T}) => {
		st.lightShot('sunset_front_warm', {...FOG, haze: 0.32, focus: V(1000, 0, zK(T))});
		const L = useBridge(st, T);
		const tr = Math.sin(clamp((t - 0.9) / 0.5) * PI);
		const c = kid(st, L, T, tr > 0.2 ? {...FACES.scared, look: [0, 0.4]} : {...FACES.strain, eye: 'half', sweat: 3, wobT: T}, tr);
		const z = zK(T);
		cam(st, L.w(-0.1, lerp(2.4, 1.45, eIO(u)), z + lerp(11, 4.2, eIO(u))), L.w(KX, 1.0, z), lerp(34, 38, u), 0, 0, T);
		keepHead(st, c, 0.1);
		void t;
	}},
	// 9. «the slowest runner you've ever been»: сбоку; подростка обгоняет голубь пешком; мел «SLOWEST»
	{a: cut('the', 6), f: ({st, t, u, T}) => {
		st.lightShot('sunset_side_long', {...FOG, haze: 0.3, gobo: 'none', focus: V(999.6, 0, zK(T))});
		const L = useBridge(st, T);
		kid(st, L, T, {...FACES.strain, eye: 'half', mouth: 'o', jaw: 0.4, sweat: 4, wobT: T});
		const z = zK(T);
		cam(st, L.w(3.4, 1.1, z + 3.3), L.w(KX, 0.95, z + 0.2), 40, 0, 0.003, T); // r4: 3/4 front: his face, not a blank profile ball
		keepHead(st, st.chars.kid, 0.2);
		// чайка лениво летит над настилом рядом с ним и легко его обгоняет
		gull(st, L.w(KX - 0.9, 1.35 + Math.sin(T * 5) * 0.08, z - 1.8 + t * 4.2), -PI / 2, T * 14, 0.9); // r3b: side-on, flying the way it faces, so the wings flap open toward the lens
		const p = eOut(pr(t, at('slowest') - (T - t) + 0.05, 0.35));
		const k = P2(st, L.w(KX, 2.1, z)); k[1] = Math.min(k[1] - 70, 250);
		stext(st, 'SLOWEST', k[0], k[1] - 40, 120, {prog: p, rot: -0.05});
		if (p > 0.8) st.ov.chalk([[k[0] - 220, k[1] + 30], [k[0] + 220, k[1] + 22]], clamp((p - 0.8) * 5), {w: 7, seed: 9});
	}},
	// 10a. «is about to cost you»: his face: the strain turns into resolve
	{a: cut('is', 2), f: ({st, t, u, T}) => {
		st.lightShot('sunset_rim_closeup', {...FOG, haze: 0.25, focus: V(999.6, 0, zK(T))});
		st.gobo({on: false});
		const L = useBridge(st, T);
		const d = pr(T, at('cost') - 0.1, 0.4);
		const c = kid(st, L, T, d > 0 ? {...FACES.determined, brow: -1, eye: 'angry', mouth: 'gritted', sweat: 2, vein: 0.5 * d} : {...FACES.strain, eye: 'half', sweat: 3, wobT: T});
		frameHead(st, c, [-0.3, 0.05, 1], {head: 0.36, eye: 0.4, fov: 34, T, sh: 0.004});
	}},
	// 10b. «a million dollars»: r4 — low, in front of him: he charges at the lens, «$1,000,000» in the sky; the hit crosses the sum out
	{a: at('million') - 0.15, f: ({st, t, u, T}) => {
		st.lightShot('sunset_front_warm', {...FOG, haze: 0.28, focus: V(999.6, 0, zK(T))});
		const L = useBridge(st, T);
		const c = kid(st, L, T, {...FACES.determined, brow: -1, eye: 'angry', mouth: 'gritted', sweat: 3, wobT: T});
		const z = zK(T);
		cam(st, L.w(KX + 0.9, 0.38, z + lerp(4.4, 3.6, u)), L.w(KX - 0.1, 1.45, z), 46, 0.03, 0.004, T);
		keepHead(st, c, 0.3);
		const hp = c.headPos();
		const pm = eOut(pr(T, at('million') - 0.05, 0.3));
		stext(st, '$1,000,000', 960, 230, 150, {prog: pm, rot: -0.04, color: '#ffe25a'});
		const hit = end('dollars') + 0.04 - (T - t);
		impactSeq(st, t - hit, {x: 960, y: 230, cards: 2, seed: 8});
		if (t > hit) { // after the hit: the sum is crossed out in chalk, sparks, shock marks, dust at his feet, a ring
			const s2 = t - hit;
			st.ov.chalk([[560, 300], [1360, 170]], eOut(clamp(s2 / 0.15)), {w: 14, color: '#ff5a4a', seed: 41});
			st.ov.chalk([[580, 170], [1340, 290]], eOut(clamp((s2 - 0.08) / 0.15)), {w: 14, color: '#ff5a4a', seed: 42});
			st.ov.sparks([960, 230], s2, {n: 16, speed: 900, seed: 21, life: 0.5});
			if (s2 < 0.6) { const q = P2(st, [hp.x, hp.y, hp.z]); st.ov.shockMarks(q[0], q[1], 220, {n: 6, seed: 22}); }
			const G = L.v(KX, 0, z); st.ov.dust(G, s2, {n: 14, radius: 1.2, size: 0.12, life: 1.0, seed: 23, rise: 0.06, color: '#f2d6d6'});
			st.ov.ring(V(hp.x, hp.y, hp.z), 0.5 + s2 * 1.6, clamp(1 - s2 * 2), {w: 8, seed: 24});
		}
		void wline; void wtext; void THREE;
	}},
];
export const act1: Shot[] = shots.map(driftWrap({[cut('when')]: 0.6})).map(qaWrap);
