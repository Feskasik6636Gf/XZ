// «1000 лет за один день» — первая минута (0–59.6 с). Озвучка английская, мел — по-русски.
// Акт 1: лаборатория (капсула), арена симуляции (бои, века, цивилизации), снова лаборатория (дверь открывается).
// Акт 2: флешбэк — уличный зал во дворе (талантлив, но не настолько).
import * as THREE from 'three';
import type {Shot} from './common';
import {put, pr, ry, PI, P2, bracket, wline} from './common';
import {cam, driftWrap} from './drift';
import {qaWrap} from './qa';
import {V, eOut, eIO, eIn, clamp, lerp, back} from '../engine/core';
import {FACES} from '../engine/face';
import type {Stage} from '../engine/stage';
import type {Char} from '../engine/char';
import {keepHead} from '../kit/frame';
import {at, cut} from '../kit/words';
import {impactSeq} from '../engine/fx';
import {useLab, LAB, POD} from '../film/sets/lab';
import {useArena, CIV} from '../film/sets/arena';
import {useYard, BAG, BAGS} from '../film/sets/yardgym';

const l3 = (a: number[], b: number[], k: number) => [lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k)];
const yawTo = (a: number[], b: number[]) => Math.atan2(b[0] - a[0], b[1] - a[1]);
const blink = (T: number, ph = 0) => ((T + ph) % 3.1 < 0.11 ? 1 : 0);
const lit = (c: Char) => { c.root.userData.impactLight = true; c.head.userData.impactLight = true; };
/** крупный план лица: голова ≈ share высоты кадра (по рамке головы), глаза ≈ на 40 % от верха.
 *  dir — откуда смотрит камера (мир, относительно головы), side — сдвиг лица по горизонтали (доля полукадра, + вправо) */
function camFace(st: Stage, c: Char, dir: number[], fov: number, T: number, share = 0.38, sh = 0, side = 0) {
	c.root.updateMatrixWorld(true);
	const hp = c.headPos(), sc = c.root.scale.y, ball = !!(c.look as any)?.ball;
	const hk = sc * ((c.look as any)?.shape?.head ?? 1);
	const Hh = ball ? 0.62 * sc : 0.32 * hk, crown = ball ? hp.y + 0.36 * sc : hp.y + 0.21 * hk;
	const ey = crown - (ball ? 0.68 : 0.5) * Hh;
	const tn = Math.tan((fov * PI) / 360), d = Hh / (2 * share * tn);
	const n = Math.hypot(dir[0], dir[1], dir[2]) || 1; const ux = dir[0] / n, uy = dir[1] / n, uz = dir[2] / n;
	const p = [hp.x + ux * d, ey + uy * d, hp.z + uz * d];
	const rx = -uz, rz = ux; const rl = Math.hypot(rx, rz) || 1;
	const sx = -side * tn * (16 / 9) * d / rl;
	cam(st, p, [hp.x + rx * sx, ey - 0.2 * tn * d, hp.z + rz * sx], fov, 0, sh, T);
}
/** мел, который не вылезает за край кадра (x — центр надписи) */
function ctext(st: Stage, str: string, x: number, y: number, size: number, prog: number, o: any = {}) {
	const room = 1920 * 0.9, w0 = str.length * size * 1.22 * 0.56; if (w0 > room) size *= room / w0;   // long English words: shrink to fit
	const s = size * 1.22, w = str.length * s * 0.56;
	const lo = 1920 * 0.045 + w / 2, hi = 1920 * 0.955 - w / 2;
	st.ov.chalkText(str, lo > hi ? 960 : clamp(x, lo, hi), clamp(y, 1080 * 0.055 + s * 0.6, 1080 * 0.945 - s * 0.45), size, prog, o);
}

// ---------------------------------------------------------------- лаборатория
const LX = 1000;
const lab = (st: Stage, T: number, preset: 'overcast_break' | 'break_close' = 'overcast_break', fx = 0, fz = 0) => {
	st.lightShot(preset, {focus: V(LX + fx, 0, fz)}); st.gobo({on: false});
	st.pipe.post.hazeNear = 4; st.pipe.post.hazeFar = 60;
	return useLab(st, T);
};
const PROF = [-3.3, 1.4], DOC = [3.2, 1.2];
const podHero = (st: Stage, L: ReturnType<typeof useLab>, T: number, face: any, clip = 'Idle_Loop') =>
	put(st, 'you', L.w(POD[0], 0.7, POD[1]), {clip, ct: T * 0.4, yaw: 0, face});
const prof = (st: Stage, L: ReturnType<typeof useLab>, T: number, face: any, o: {clip?: string; p?: number[]; yaw?: number; turn?: number[]} = {}) => {
	const p = o.p ?? PROF; return put(st, 'prof', L.w(p[0], 0, p[1]), {clip: o.clip ?? 'Idle_Loop', ct: T, yaw: o.yaw ?? yawTo(p, POD), face: {blink: blink(T), ...face}, turn: o.turn});
};
const doc = (st: Stage, L: ReturnType<typeof useLab>, T: number, face: any, o: {clip?: string; p?: number[]; yaw?: number; turn?: number[]} = {}) => {
	const p = o.p ?? DOC; return put(st, 'doc', L.w(p[0], 0, p[1]), {clip: o.clip ?? 'Idle_Loop', ct: T + 0.7, yaw: o.yaw ?? yawTo(p, POD), face: {blink: blink(T, 1.3), ...face}, turn: o.turn});
};

// ---------------------------------------------------------------- арена
const AX = 1200, AY = 0.15;
const arena = (st: Stage, T: number, preset: 'sunset_side_long' | 'sunset_front_warm' | 'sunset_rim_closeup' | 'sunset_low_back' = 'sunset_side_long', o: any = {}) => {
	st.lightShot(preset, {focus: V(AX, 0, 0), ...o});
	return useArena(st, T);
};
const H0 = [-0.6, 0.6], F0 = [0.6, 0.6];      // бой: герой слева, боец справа (лицом друг к другу по x)

// ---------------------------------------------------------------- двор (флешбэк)
const YX = 1400, RY0 = 0.12;
const yard = (st: Stage, T: number, preset: 'overcast_soft_key' | 'overcast_close' | 'overcast_leaves' = 'overcast_soft_key', fx = 0, fz = 0) => {
	st.lightShot(preset, {focus: V(YX + fx, 0, fz)});
	return useYard(st, T);
};
const RH = [4.4, 0.6], RR = [5.6, 0.6];      // ринг: герой и соперник

const shots: Shot[] = [
	// 1 — 0.00 капсула, крупно: герой спит в свечении, мел «17»
	{a: 0, f: ({st, t, u, T}) => {
		LAB.glow = 1; LAB.panic = 0; LAB.door = 0;
		const L = lab(st, T, 'break_close', 0, -1.2); L.parts.hinge.visible = false;
		const c = podHero(st, L, T, {eye: 'closed', mouth: 'flat', brow: 0.1});
		camFace(st, c, [0.25, 0.04, 1], 32, T, lerp(0.35, 0.40, eIO(u)), 0, -0.32);
		ctext(st, '17', 1380, 380, 270, back(pr(T, at('17') - 0.05, 0.25)), {rot: -0.06});
		void t;
	}},
	// 2 — «как записали врачи»: врач и учёный у пульта смотрят на капсулу, врач говорит
	{a: cut('at'), f: ({st, t, u, T}) => {
		LAB.glow = 1; LAB.panic = 0; LAB.door = 0;
		const L = lab(st, T, 'overcast_break', 0, 0); L.parts.hinge.visible = true;
		podHero(st, L, T, {eye: 'closed'});
		const d = doc(st, L, T, {mouth: 'smile', talk: pr(t, 0.2, 0.2) * (1 - pr(t, 2.2, 0.2)) * 0.8, look: [-0.2, 0]}, {clip: 'Idle_Talking_Loop', p: [1.9, 0.5], yaw: yawTo([1.9, 0.5], [0.2, 4.2])});
		prof(st, L, T, {...FACES.calm, look: [0.5, 0]}, {p: [-1.9, 0.7], yaw: yawTo([-1.9, 0.7], [-0.2, 4.2]), turn: [0, 0.45, 0]});
		cam(st, l3(L.w(0.9, 1.5, 5.4), L.w(0.6, 1.45, 4.9), eIO(u)), L.w(0.1, 1.3, -0.3), 38, 0, 0, T);
		const q = P2(st, d.headPos().toArray());
		ctext(st, '17 years?', clamp(q[0] + 330, 300, 1640), clamp(q[1] - 120, 160, 900), 150, eOut(pr(T, at('doctors'), 0.35)), {rot: 0.05});
	}},
	// 3 — арена, общий: герой один отрабатывает удары в каменном круге, камера поднимается
	{a: cut('but'), f: ({st, u, T}) => {
		CIV.k = 1; CIV.sink = 0;
		const L = arena(st, T, 'sunset_side_long');
		const c = put(st, 'you', L.w(0, AY, 0), {clip: T % 2 < 1 ? 'Punch_Jab' : 'Punch_Cross', ct: (T % 1) * 0.95, yaw: -0.5, face: {...FACES.determined, blink: 0}});
		lit(c);
		cam(st, l3(L.w(-7.5, 1.2, 9.5), L.w(-6.2, 3.4, 8.0), eIO(u)), L.w(0, 1.0, 0), 38, 0, 0, T);
	}},
	// 4 — средний: серия ударов в камеру, мел «1000 лет», затем «больше всех»
	{a: cut('training'), f: ({st, t, u, T}) => {
		const L = arena(st, T, 'sunset_front_warm');
		const c = put(st, 'you', L.w(0, AY, 0), {clip: Math.floor(t / 0.55) % 2 ? 'Punch_Cross' : 'Punch_Jab', ct: (t % 0.55) * 1.6, yaw: 0.35, face: {...FACES.angry, blink: 0}});
		lit(c);
		const hp = c.headPos();
		cam(st, [hp.x + 0.9, hp.y - 0.35, hp.z + lerp(2.6, 2.2, u)], [hp.x, hp.y - 0.4, hp.z], 40, 0.02, 0.01, T);
		const hit = (t % 0.55) / 0.55; if (hit > 0.35 && hit < 0.6) st.ov.streaks(0, 0.35);
		ctext(st, '1000 years', 1450, 300, 190, back(pr(T, at('every') - 0.1, 0.25)), {rot: -0.05});
		ctext(st, 'more than any human', 1430, 520, 120, eOut(pr(T, at('human'), 0.5)), {rot: -0.03});
	}},
	// 5 — бой: громила замахивается, герой уходит и отвечает
	{a: cut('you', 3), f: ({st, t, u, T}) => {
		const L = arena(st, T, 'sunset_side_long');
		const f = put(st, 'foe', L.w(F0[0], AY, F0[1]), {clip: 'Punch_Cross', ct: t * 0.9, yaw: -PI / 2, face: {...FACES.angry, blink: 0}});
		const h = put(st, 'you', L.w(H0[0] - 0.15 * eOut(pr(t, 0.3, 0.25)), AY, H0[1]), {clip: t < 0.55 ? 'Idle_Loop' : 'Punch_Jab', ct: t < 0.55 ? T : (t - 0.55) * 1.2, yaw: PI / 2, face: {...FACES.determined, blink: 0}});
		lit(h); void f;
		cam(st, l3(L.w(0.2, 1.35, 4.2), L.w(-0.3, 1.3, 3.8), eIO(u)), L.w(0, 1.25, 0.6), 40, 0, 0, T);
	}},
	// 6 — УДАР: кулак героя попадает, карты, ударная волна; мел «века»
	{a: cut('centuries'), f: ({st, t, T}) => {
		const L = arena(st, T, 'sunset_front_warm');
		const fr = Math.floor(t * 30 + 1e-3), card = fr < 3;
		const h = put(st, 'you', L.w(H0[0], AY, H0[1]), {clip: 'Punch_Cross', ct: 0.32 + t * 0.4, yaw: PI / 2, face: {...FACES.angry, blink: 0}}); lit(h);
		const kb = eOut(pr(t, 0.1, 0.4));
		put(st, 'foe', L.w(F0[0] + 0.5 * kb, AY, F0[1]), {clip: 'Hit_Head', ct: Math.min(0.42, t * 0.9), yaw: -PI / 2, face: {...FACES.shocked}});
		if (card) cam(st, L.w(-0.4 - fr * 0.1, 1.0, 2.4), L.w(0.2, 1.4 + fr * 0.1, 0.6), 52 - fr * 4, 0.12 - fr * 0.1, 0, T);
		else cam(st, L.w(-1.8, 0.9, 3.2), L.w(0.4, 1.4, 0.6), 44, -0.03, 0.06 * Math.exp(-(t - 0.1) * 5), T);
		const fp = st.ov.P(L.v(F0[0] - 0.1, 1.55, F0[1]));
		const ph = impactSeq(st, t, {x: fp[0], y: fp[1], cards: 3, seed: 6, rays: 1.2});
		if (ph !== 'card') {
			const G = L.v(F0[0], AY, F0[1]);
			st.ov.shock(G, t - 0.1, {radius: 5, life: 0.55});
			st.ov.dust(G, t - 0.1, {radius: 1.6, size: 0.17, life: 1.0, seed: 4});
			ctext(st, 'centuries', 420, 330, 230, back(pr(t, 0.3, 0.25)), {rot: 0.06});
		}
	}},
	// 7 — герой пропускает удар и падает
	{a: cut('you', 4), f: ({st, t, u, T}) => {
		const L = arena(st, T, 'sunset_side_long');
		put(st, 'foe', L.w(F0[0] + 0.4, AY, F0[1]), {clip: 'Punch_Cross', ct: 0.1 + t * 1.1, yaw: -PI / 2, face: {...FACES.angry, blink: 0}});
		const fall = pr(t, 0.35, 0.5);
		const h = put(st, 'you', L.w(H0[0] - 0.7 * eOut(fall), AY, H0[1]), {clip: t < 0.35 ? 'Idle_Loop' : 'Hit_Knockback', ct: t < 0.35 ? T : (t - 0.35) * 0.9, yaw: PI / 2, face: t < 0.35 ? FACES.determined : {...FACES.strain}});
		lit(h);
		cam(st, l3(L.w(-0.6, 0.6, 3.8), L.w(-0.9, 0.55, 3.5), eIO(u)), L.w(-0.4, 1.0, 0.6), 42, 0, t > 0.4 ? 0.04 * Math.exp(-(t - 0.4) * 6) : 0, T);
		if (t > 0.6) st.ov.dust(L.v(H0[0] - 0.8, AY, H0[1]), t - 0.6, {radius: 1.4, size: 0.18, life: 1.0, seed: 7, rise: 0.15});
	}},
	// 8 — крупно: боль, встаёт снова; мел «x1000»
	{a: cut('bone'), f: ({st, t, u, T}) => {
		const L = arena(st, T, 'sunset_rim_closeup');
		const c = put(st, 'you', L.w(H0[0] - 0.7, AY, H0[1]), {clip: 'LayToIdle', ct: 0.15 + t * 0.7, yaw: PI / 2, face: t < 0.9 ? {...FACES.strain} : {...FACES.determined, blink: blink(T)}});
		lit(c);
		const hp = c.headPos();
		cam(st, [hp.x + 1.0, hp.y + 0.1, hp.z + lerp(1.3, 1.1, u)], [hp.x, hp.y - 0.05, hp.z], 36, 0, 0, T);
		keepHead(st, c, 0.07);
		st.ov.crack(L.v(H0[0] - 0.9, AY + 0.01, H0[1] - 0.2), 1, {radius: 0.9, n: 6, seed: 3});
		ctext(st, 'x1000', 1470, 330, 240, back(pr(T, at('thousands'), 0.25)), {rot: -0.07});
	}},
	// 9 — замах громилы и уклон героя в замедлении (кулак проходит мимо)
	{a: cut('you', 5), f: ({st, t, u, T}) => {
		const L = arena(st, T, 'sunset_side_long');
		const slow = T > at('dodge') ? 0.35 : 1;
		const pt = t < 0.9 ? t * 0.9 : 0.81 + (t - 0.9) * 0.35;
		put(st, 'foe', L.w(F0[0], AY, F0[1]), {clip: t < 0.9 ? 'Punch_Enter' : 'Punch_Cross', ct: t < 0.9 ? pt : (t - 0.9) * 0.42, yaw: -PI / 2, face: {...FACES.angry, blink: 0}});
		const duck = eIO(pr(t, 0.95, 0.45));
		const h = put(st, 'you', L.w(H0[0] - 0.1 * duck, AY, H0[1] + 0.35 * duck), {clip: 'Idle_Loop', ct: T, yaw: PI / 2, face: {...FACES.calm, look: [0.2, 0.1], blink: 0}, pre: (c) => { c.play('Idle_Loop', T, 'Crouch_Idle_Loop', 0.4, 0.55 * duck); }});
		lit(h);
		cam(st, l3(L.w(-0.1, 1.3, 3.0), L.w(0.3, 1.25, 2.6), eIO(u)), L.w(0, 1.3, 0.6), 40, 0, 0, T);
		if (slow < 1) st.ov.streaks(PI, 0.3 * (1 - pr(t, 2.0, 0.4)));
	}},
	// 10 — громила бьёт в пустоту и в шоке; герой уже за спиной, ухмыляется
	{a: cut('even'), f: ({st, t, u, T}) => {
		const L = arena(st, T, 'sunset_front_warm');
		const f = put(st, 'foe', L.w(F0[0] - 0.2, AY, F0[1]), {clip: 'Punch_Cross', ct: 0.35 + t * 0.6, yaw: -PI / 2, face: t > 0.7 ? {...FACES.shocked} : {...FACES.angry, blink: 0}, turn: t > 0.7 ? [0, -0.6 * eOut(pr(t, 0.7, 0.3)), 0] : undefined});
		const h = put(st, 'you', L.w(F0[0] + 1.1, AY, F0[1] + 0.5), {clip: 'Idle_Loop', ct: T, yaw: -PI / 2 - 0.3, face: {...FACES.smug, blink: blink(T)}});
		lit(h);
		const fp = f.headPos();
		cam(st, [fp.x - 2.0, fp.y - 0.1, fp.z + lerp(2.2, 1.9, u)], [fp.x + 0.55, fp.y - 0.2, fp.z + 0.2], 38, 0, 0, T);
		if (t > 0.7) { const q = P2(st, fp.toArray()); st.ov.shockMarks(q[0] - 60, q[1] - 170, 110, {n: 3}); }
	}},
	// 11 — за спиной героя: горизонт, башни цивилизаций вырастают
	{a: cut('you', 6), f: ({st, u, T}) => {
		CIV.k = eIO(pr(T, at('civilizations'), 1.6)); CIV.sink = 0;
		const L = arena(st, T, 'sunset_low_back');
		const c = put(st, 'you', L.w(0.4, AY, -4.8), {clip: 'Idle_Loop', ct: T, yaw: PI, face: {...FACES.calm}});
		void c;
		cam(st, l3(L.w(1.6, 1.4, -1.6), L.w(1.2, 1.7, -1.9), eIO(u)), L.w(-2, 4.5, -40), 42, 0, 0, T);
		st.pipe.post.hazeNear = 20; st.pipe.post.hazeFar = 180;
	}},
	// 12 — общий горизонт: башни поднимаются, на «исчезают» уходят в пыль
	{a: cut('rise'), f: ({st, t, u, T}) => {
		CIV.k = 1; CIV.sink = eIn(pr(T, at('disappear') - 0.2, 0.9));
		const L = arena(st, T, 'sunset_low_back');
		put(st, 'you', L.w(0.4, AY, -4.8), {clip: 'Idle_Loop', ct: T, yaw: PI, face: {...FACES.calm}});
		cam(st, l3(L.w(-6, 0.8, 2), L.w(-5, 1.0, 1), eIO(u)), L.w(0, 8, -50), 30, 0, 0, T);
		st.pipe.post.hazeNear = 20; st.pipe.post.hazeFar = 180;
		const up = pr(T, at('rise'), 0.4) * (1 - pr(T, at('disappear') - 0.2, 0.3));
		if (up > 0) { const a = P2(st, L.w(-30, 4, -50)), b = P2(st, L.w(-30, 26, -50)); st.ov.chalk([a, b], eOut(up), {w: 9, seed: 4}); st.ov.chalk([[b[0] - 40, b[1] + 50], b, [b[0] + 40, b[1] + 50]], eOut(up), {w: 9, seed: 5}); }
		const s = T - (at('disappear') - 0.1);
		if (s > 0) for (let i = 0; i < 4; i++) st.ov.dust(L.v(-40 + i * 25, 0, -52 - (i % 2) * 9), s - i * 0.08, {radius: 14, size: 3.5, life: 1.4, seed: 9 + i, rise: 3});
		void t;
	}},
	// 13 — крупно: лицо героя спокойно, не постарел; мел «всё ещё 17», затем «+0 лет»
	{a: cut('and', 2), f: ({st, t, u, T}) => {
		CIV.k = 0; CIV.sink = 0;
		const L = arena(st, T, 'sunset_rim_closeup');
		const c = put(st, 'you', L.w(0.4, AY, -4.8), {clip: 'Idle_Loop', ct: T, yaw: PI - 0.4 + 0.5 * eIO(pr(t, 0.6, 1.0)), face: {...FACES.calm, blink: blink(T), mouth: t > 2.2 ? 'smirk' : 'flat'}});
		lit(c);
		camFace(st, c, ry(-0.35, 0.03, 1, PI - 0.2).toArray(), 32, T, lerp(0.35, 0.40, u), 0, 0.3);
		ctext(st, 'still 17', 520, 330, 170, eOut(pr(T, at('single') - 0.1, 0.4)), {rot: 0.05});
		ctext(st, '+0 years', 560, 560, 210, back(pr(T, at('year'), 0.25)), {rot: 0.04});
	}},
	// 14 — лаборатория, утро «вчера»: герой идёт к капсуле, учёные у пультов
	{a: cut('because'), f: ({st, t, u, T}) => {
		LAB.glow = 0.3; LAB.panic = 0; LAB.door = 1;
		const L = lab(st, T, 'overcast_break', 0, 0);
		const z = lerp(4.6, 1.2, t / 2.0);
		const h = put(st, 'you', L.w(0.2, 0, z), {clip: 'Walk_Loop', ct: t, yaw: PI, face: {...FACES.determined, blink: blink(T)}});
		prof(st, L, T, {mouth: 'smile', look: [0.3, 0]}, {p: PROF, turn: [0, 0.3, 0]});
		doc(st, L, T, {mouth: 'flat', look: [-0.2, 0]}, {p: DOC});
		cam(st, l3(L.w(1.8, 1.5, 7.0), L.w(1.2, 1.6, 6.6), eIO(u)), L.w(0, 1.4, -1.0), 38, 0, 0, T);
		void h;
	}},
	// 15 — герой в капсуле, дверь закрывается, свечение; мел «1000 лет»
	{a: cut('entered'), f: ({st, t, u, T}) => {
		LAB.door = 1 - eIO(pr(t, 0.2, 0.9)); LAB.glow = 0.3 + 0.7 * eIO(pr(T, at('1'), 0.8)); LAB.panic = 0;
		const L = lab(st, T, 'overcast_break', 0, -1.2);
		const c = podHero(st, L, T, {...FACES.determined, blink: T > at('1') + 0.3 ? 1 : blink(T)});
		lit(c);
		cam(st, l3(L.w(-1.8, 1.7, 3.6), L.w(-1.5, 1.75, 3.0), eIO(u)), L.w(0, 1.65, -1.2), 38, 0, 0, T);
		ctext(st, '1000 years', 1430, 330, 190, back(pr(T, at('1') - 0.05, 0.25)), {rot: -0.05});
	}},
	// 16 — капсула светится; скобка «= 1 день»
	{a: cut('experience'), f: ({st, t, u, T}) => {
		LAB.door = 0; LAB.glow = 1; LAB.panic = 0;
		const L = lab(st, T, 'overcast_break', 0, -1.2);
		podHero(st, L, T, {eye: 'closed'});
		prof(st, L, T, {...FACES.happy}, {p: [-2.2, 0.8]});
		cam(st, l3(L.w(2.8, 1.2, 3.6), L.w(2.4, 1.3, 3.2), eIO(u)), L.w(-0.4, 1.6, -1.2), 40, 0, 0, T);
		bracket(st, L.w(1.2, 0.7, -1.2), L.w(1.2, 3.0, -1.2), eOut(pr(T, at('in', 2), 0.45)), '= 1 day', {dx: 230, size: 150});
		void t;
	}},
	// 17 — учёные довольны, кивают: «выйдешь сильнее»
	{a: cut('the', 2), f: ({st, t, u, T}) => {
		LAB.door = 0; LAB.glow = 1; LAB.panic = 0;
		const L = lab(st, T, 'overcast_break', 0, 1);
		const p = prof(st, L, T, {...FACES.happy}, {clip: 'Yes', p: [-1.0, 1.6], yaw: yawTo([-1.0, 1.6], [1.0, 2.0]) + 0.6});
		doc(st, L, T, {...FACES.grin}, {clip: 'Yes', p: [0.6, 2.0], yaw: yawTo([0.6, 2.0], [-1.0, 1.6]) - 0.4});
		cam(st, l3(L.w(-0.4, 1.55, 5.0), L.w(-0.1, 1.55, 4.6), eIO(u)), L.w(-0.2, 1.45, 1.6), 36, 0, 0, T);
		const q = P2(st, p.headPos().toArray());
		ctext(st, 'stronger!', clamp(q[0] + 520, 400, 1600), 300, 200, back(pr(T, at('stronger'), 0.25)), {rot: -0.06});
		void t;
	}},
	// 18 — тревога: экраны красные, врач в ужасе смотрит на монитор
	{a: cut('they'), f: ({st, t, u, T}) => {
		LAB.door = 0; LAB.glow = 1; LAB.panic = pr(t, 0.4, 0.1);
		const L = lab(st, T, 'break_close', 4.6, 0.6);
		const d = doc(st, L, T, t < 0.5 ? {...FACES.calm} : {...FACES.worried}, {p: [3.6, 0.6], yaw: PI / 2 + 0.15});
		camFace(st, d, [-0.6, 0.05, 1.2], 34, T, lerp(0.35, 0.39, u));
		if (LAB.panic > 0.5) { const q = P2(st, d.headPos().toArray()); st.ov.sweat(q[0] + 90, q[1] - 40, 30, t - 0.5); }
	}},
	// 19 — капсула крупно: веки дёргаются, лицо в напряжении; мел «1000 лет боёв»
	{a: cut('1', 2), f: ({st, t, u, T}) => {
		LAB.door = 0; LAB.glow = 1; LAB.panic = 1;
		const L = lab(st, T, 'break_close', 0, -1.2); L.parts.hinge.visible = false;
		const c = podHero(st, L, T, {...FACES.strain, vein: 0.4 + 0.4 * Math.sin(T * 7)});
		const sh = 0.004 * (1 + Math.sin(T * 23));
		camFace(st, c, [-0.2, 0.03, 1], 32, T, lerp(0.36, 0.41, u), sh, -0.3);
		ctext(st, '1000 years of fighting', 1340, 330, 160, eOut(pr(T, at('fighting'), 0.45)), {rot: -0.04});
		void t;
	}},
	// 20 — мониторы горят красным, учёные отходят; дверь начинает открываться
	{a: cut('mind'), f: ({st, t, u, T}) => {
		LAB.panic = 1; LAB.glow = 1; LAB.door = 0.35 * eIn(pr(T, at('door'), 0.4));
		const L = lab(st, T, 'overcast_break', 0, -1.2);
		podHero(st, L, T, {eye: 'closed'});
		prof(st, L, T, {...FACES.scared}, {p: [-1.8 - 0.4 * eOut(pr(t, 0.2, 0.8)), 2.0], turn: [0, 0, 0]});
		doc(st, L, T, {...FACES.scared}, {p: [1.7 + 0.3 * eOut(pr(t, 0.3, 0.8)), 2.2]});
		cam(st, l3(L.w(0.4, 1.3, 6.4), L.w(0.2, 1.2, 5.8), eIO(u)), L.w(0, 1.6, -1.2), 38, 0, 0.005, T);
		if (T > at('door')) st.ov.dust(L.v(POD[0], 0.32, POD[1] + 0.9), T - at('door'), {radius: 1.8, size: 0.2, life: 1.4, seed: 8, rise: 0.5, color: '#e8f4f8'});
		void t;
	}},
	// 21 — дверь распахнута, из пара выходит герой и идёт к камере
	{a: cut('opening'), f: ({st, t, u, T}) => {
		LAB.panic = 0.3; LAB.glow = 1 - 0.5 * pr(t, 0.2, 1.0); LAB.door = 0.35 + 0.65 * eOut(pr(t, 0, 0.5));
		const L = lab(st, T, 'overcast_break', 0, -1.2);
		const walk = pr(t, 0.35, 1.6);
		const z = lerp(-1.2, 1.4, walk); const y = walk < 0.25 ? 0.7 * (1 - eIO(walk / 0.25)) : 0;
		const h = put(st, 'you', L.w(POD[0], y, z), {clip: t < 0.35 ? 'Idle_Loop' : 'Walk_Loop', ct: t, yaw: 0, face: {...FACES.determined, eye: 'half', blink: 0}});
		lit(h);
		cam(st, l3(L.w(0.5, 0.75, 5.2), L.w(0.4, 0.8, 4.6), eIO(u)), L.w(0, 1.5, -0.4), 40, 0, 0, T);
		st.ov.dust(L.v(POD[0], 0.32, POD[1] + 1.0), t + 0.8, {radius: 2.0, size: 0.2, life: 2.0, seed: 8, rise: 0.6, color: '#e8f4f8'});
	}},
	// 22 — крупно: глаза другие — тяжёлый, спокойный взгляд
	{a: cut('what', 3), f: ({st, t, u, T}) => {
		LAB.panic = 0.3; LAB.glow = 0.4; LAB.door = 1;
		const L = lab(st, T, 'break_close', 0, 1.4);
		const c = put(st, 'you', L.w(0, 0, 1.4), {clip: 'Idle_Loop', ct: T, yaw: 0, face: {brow: -0.9, eye: 'half', mouth: 'flat', blink: 0, look: [0, 0]}});
		lit(c);
		camFace(st, c, [0.15, 0.02, 1], 30, T, lerp(0.35, 0.41, eIO(u)));
		void t;
	}},
	// 23 — учёные вжимаются в пульт
	{a: cut('you', 11), f: ({st, t, u, T}) => {
		LAB.panic = 0.3; LAB.glow = 0.4; LAB.door = 1;
		const L = lab(st, T, 'break_close', 0, 3);
		const p = prof(st, L, T, {...FACES.scared}, {p: [-0.5, 3.2], yaw: PI - 0.25});
		doc(st, L, T, {...FACES.jawdrop}, {p: [0.4, 3.4], yaw: PI + 0.3});
		const hp = p.headPos();
		cam(st, [hp.x + 0.3, hp.y + 0.05, hp.z - lerp(2.0, 1.8, u)], [hp.x + 0.45, hp.y - 0.1, hp.z], 36, 0, 0, T);
		keepHead(st, p, 0.07);
		void t;
	}},
	// 24 — герой смотрит на свой кулак; наезд и уход в прошлое
	{a: cut('why'), f: ({st, t, u, T}) => {
		LAB.panic = 0.3; LAB.glow = 0.4; LAB.door = 1;
		const L = lab(st, T, 'break_close', 0, 1.4);
		const c = put(st, 'you', L.w(0, 0, 1.4), {clip: 'Idle_Loop', ct: T, yaw: 0.3, face: {...FACES.calm, look: [0.1, -0.5], blink: blink(T)},
			pre: (ch) => { const k = eOut(pr(t, 0.1, 0.5)); ch.arm('R', ry(-0.1, -0.2, 0.95, 0.3), ry(-0.4, 0.8, 0.3, 0.3)); ch.hand('R', 'fist', k); }, turn: [0.35, 0, 0]});
		lit(c);
		const hp = c.headPos();
		cam(st, [hp.x + 0.9, hp.y - 0.1, hp.z + lerp(1.4, 1.0, eIn(u))], [hp.x + 0.1, hp.y - 0.25, hp.z + 0.2], 34, 0, 0, T);
		if (u > 0.8) st.ov.speed(960, 540, (u - 0.8) * 4, {inner: 0.3});
	}},
	// 25 — ФЛЕШБЭК, двор: герой бьёт мешок
	{a: cut('it', 2), in: 'zoom', f: ({st, t, u, T}) => {
		BAG.swing = 0.12;
		const L = yard(st, T, 'overcast_soft_key', -3, -3);
		const hp0 = [BAGS[0][0] - 0.75, BAGS[0][1] + 0.35];
		const c = put(st, 'you', L.w(hp0[0], 0, hp0[1]), {clip: Math.floor(t / 0.6) % 2 ? 'Punch_Cross' : 'Punch_Jab', ct: (t % 0.6) * 1.5, yaw: yawTo(hp0, BAGS[0]), face: {...FACES.determined, blink: 0}});
		lit(c);
		cam(st, l3(L.w(-4.1, 1.45, 1.4), L.w(-3.8, 1.4, 0.9), eIO(u)), L.w(-3.3, 1.2, -2.8), 38, 0, 0, T);
		ctext(st, '17 years', 1450, 300, 180, eOut(pr(t, 0.3, 0.4)), {rot: -0.05});
	}},
	// 26 — спарринг на ринге: соперник быстрее
	{a: cut('you', 13), f: ({st, t, u, T}) => {
		const L = yard(st, T, 'overcast_soft_key', 5, 0.5);
		const h = put(st, 'you', L.w(RH[0], RY0, RH[1]), {clip: 'Punch_Jab', ct: t * 0.9, yaw: PI / 2, face: {...FACES.strain}});
		put(st, 'rival', L.w(RR[0] + 0.1 * Math.sin(T * 5), RY0, RR[1]), {clip: 'Idle_Loop', ct: T, yaw: -PI / 2, face: {...FACES.smug, blink: blink(T)}, pre: (c) => { c.play('Idle_Loop', T, 'Crouch_Idle_Loop', 0.3, 0.35 * eIO(pr(t, 0.3, 0.3))); }});
		lit(h);
		cam(st, l3(L.w(5.0, 1.3, 4.3), L.w(4.6, 1.3, 3.9), eIO(u)), L.w(5.0, 1.2, 0.6), 40, 0, 0, T);
		bracket(st, L.w(3.3, 0.2, 1.6), L.w(3.3, 1.6, 1.6), eOut(pr(T, at('talented'), 0.4)), 'almost', {dx: -170, size: 130});
	}},
	// 27 — УДАР: соперник отправляет героя на пол; мел «не хватило»
	{a: cut('talented', 2), f: ({st, t, T}) => {
		const L = yard(st, T, 'overcast_close', 5, 0.5);
		const fr = Math.floor(t * 30 + 1e-3), card = fr < 3;
		const r = put(st, 'rival', L.w(RR[0], RY0, RR[1]), {clip: 'Punch_Cross', ct: 0.3 + t * 0.5, yaw: -PI / 2, face: {...FACES.angry, blink: 0}});
		const kb = eOut(pr(t, 0.1, 0.5));
		const h = put(st, 'you', L.w(RH[0] - 0.6 * kb, RY0, RH[1]), {clip: 'Hit_Knockback', ct: Math.min(0.82, t * 0.8), yaw: PI / 2, face: {...FACES.strain}});
		lit(r); void h;
		if (card) cam(st, L.w(5.6 - fr * 0.1, 1.0, 2.6), L.w(4.9, 1.4 + fr * 0.08, 0.6), 50 - fr * 4, -0.12 + fr * 0.1, 0, T);
		else cam(st, L.w(6.6, 0.9, 3.2), L.w(4.6, 1.2, 0.6), 44, 0.03, 0.06 * Math.exp(-(t - 0.1) * 5), T);
		const hp = st.ov.P(L.v(RH[0] + 0.05, 1.55, RH[1]));
		const ph = impactSeq(st, t, {x: hp[0], y: hp[1], cards: 3, seed: 11, rays: 1.1});
		if (ph !== 'card') {
			st.ov.dust(L.v(RH[0] - 0.7, RY0, RH[1]), t - 0.3, {radius: 1.3, size: 0.15, life: 0.9, seed: 5});
			ctext(st, 'not enough', 470, 330, 170, eOut(pr(T, at('enough'), 0.4)), {rot: 0.05});
		}
	}},
	// 28 — встаёт с пола: снова «17», упрямо
	{a: cut('at', 2), f: ({st, t, u, T}) => {
		const L = yard(st, T, 'overcast_close', 4, 0.5);
		const c = put(st, 'you', L.w(RH[0] - 0.6, RY0, RH[1]), {clip: 'LayToIdle', ct: 0.2 + t * 0.55, yaw: PI / 2 + 0.3, face: t < 1.4 ? {...FACES.strain} : {...FACES.determined, blink: blink(T)}});
		lit(c);
		const hp = c.headPos();
		cam(st, [hp.x - 0.4, hp.y + 0.15, hp.z + lerp(1.6, 1.3, u)], [hp.x, hp.y - 0.1, hp.z], 38, 0, 0, T);
		keepHead(st, c, 0.07);
		ctext(st, '17', 1420, 330, 270, back(pr(T, at('17', 2) - 0.05, 0.25)), {rot: -0.06});
	}},
	// 29 — бой с тенью у плакатов турнира: «один из лучших»; мел «ТОП»
	{a: cut('promising'), f: ({st, t, u, T}) => {
		const L = yard(st, T, 'overcast_soft_key', 2, -5);
		const c = put(st, 'you', L.w(2.4, 0, -4.6), {clip: Math.floor(t / 0.5) % 2 ? 'Punch_Jab' : 'Punch_Cross', ct: (t % 0.5) * 1.8, yaw: 0.25, face: {...FACES.determined, blink: 0}});
		lit(c);
		cam(st, l3(L.w(0.4, 1.1, -0.8), L.w(0.8, 1.2, -1.1), eIO(u)), L.w(2.4, 1.4, -5.6), 40, 0, 0, T);
		ctext(st, 'TOP', 520, 320, 250, back(pr(T, at('world') - 0.1, 0.25)), {rot: 0.06});
		const a = P2(st, L.w(2.5, 2.05, -6.9)); st.ov.circle(a[0], a[1], 120, 150, eOut(pr(T, at('fighters'), 0.4)), {w: 7});
	}},
	// 30 — реакция: соперник бьёт быстро, герой ловит удар блоком
	{a: cut('you', 15), f: ({st, t, u, T}) => {
		const L = yard(st, T, 'overcast_soft_key', 5, 0.5);
		put(st, 'rival', L.w(RR[0], RY0, RR[1]), {clip: 'Punch_Jab', ct: 0.1 + t * 0.8, yaw: -PI / 2, face: {...FACES.angry, blink: 0}});
		const blk = eOut(pr(t, 0.45, 0.15));
		const h = put(st, 'you', L.w(RH[0], RY0, RH[1]), {clip: 'Idle_Loop', ct: T, yaw: PI / 2, face: {...FACES.determined, look: [0.3, 0], blink: 0},
			pre: (c) => { if (blk > 0) { c.arm('L', ry(0.1, 0.35, 0.9, PI / 2), ry(0.0, 0.95, 0.1, PI / 2), blk); c.hand('L', 'open', blk); } }});
		lit(h);
		const hp = h.headPos();
		cam(st, [hp.x - 1.1, hp.y - 0.1, hp.z + lerp(1.9, 1.6, u)], [hp.x + 0.5, hp.y - 0.15, hp.z], 38, 0, t > 0.5 ? 0.02 * Math.exp(-(t - 0.5) * 8) : 0, T);
		if (t > 0.5) st.ov.sparks(P2(st, [hp.x + 0.4, hp.y - 0.05, hp.z]), t - 0.5, {n: 14, speed: 1200, life: 0.3});
		ctext(st, 'reflexes', 1400, 300, 170, eOut(pr(T, at('reflexes'), 0.4)), {rot: -0.05});
	}},
	// 31 — дисциплина: пробежка по двору ранним утром
	{a: cut('incredible'), f: ({st, t, u, T}) => {
		const L = yard(st, T, 'overcast_leaves', 0, 2);
		const x = lerp(-7, 2, t / 1.3);
		const c = put(st, 'you', L.w(x, 0, 3.0), {clip: 'Jog_Fwd_Loop', ct: t, yaw: PI / 2, face: {...FACES.determined, blink: blink(T)}});
		lit(c);
		cam(st, l3(L.w(x - 1.6, 1.1, 6.6), L.w(x - 0.6, 1.2, 6.4), u), L.w(x + 0.2, 1.1, 3.0), 38, 0, 0, T);
		ctext(st, 'every day', 1380, 300, 150, eOut(pr(T, at('discipline'), 0.4)), {rot: -0.04});
	}},
	// 32 — крупно: герой «читает» соперника, мел рисует траекторию будущего удара
	{a: cut('and', 4), f: ({st, t, u, T}) => {
		const L = yard(st, T, 'overcast_close', 5, 0.5);
		const r = put(st, 'rival', L.w(RR[0], RY0, RR[1]), {clip: 'Idle_Loop', ct: T, yaw: -PI / 2, face: {...FACES.smug, blink: blink(T)}});
		const h = put(st, 'you', L.w(RH[0], RY0, RH[1]), {clip: 'Idle_Loop', ct: T + 1, yaw: PI / 2, face: {...FACES.determined, eye: 'half', blink: 0, look: [0.4, -0.1]}});
		lit(h);
		const hp = h.headPos();
		cam(st, [hp.x - 0.75, hp.y + 0.02, hp.z + lerp(1.15, 0.95, eIO(u))], [hp.x + 0.25, hp.y - 0.05, hp.z], 34, 0, 0, T);
		keepHead(st, h, 0.07);
		const rp = r.headPos();
		const k = eOut(pr(T, at('read') - 0.1, 0.6));
		wline(st, [[rp.x + 0.1, rp.y - 0.35, rp.z + 0.2], [rp.x - 0.4, rp.y - 0.15, rp.z + 0.35], [hp.x + 0.25, hp.y - 0.05, hp.z + 0.1]], k, {w: 6, seed: 9});
		void t;
	}},
];

export const kaiShots: Shot[] = shots.map(driftWrap({}, {})).map(qaWrap);
