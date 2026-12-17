// Акт 2 (17.5 – 33.4 с): пять лет назад. Обувной магазин (яркий день) и воспоминание о школьном забеге (пасмурно, прорыв солнца).
import type {Shot} from './common';
import {put, pr, stext, P2, ry} from './common';
import {cam, driftWrap, freeze} from './drift';
import {qaWrap} from './qa';
import {V, clamp, lerp, eOut, eIO, eIn} from '../engine/core';
import {FACES} from '../engine/face';
import type {Stage} from '../engine/stage';
import {impactSeq} from '../engine/fx';
import {useShoes} from '../film/sets/shoes';
import {useTrack} from '../film/sets/track';
import {cash, dog, yBox, binocs, gull} from '../film/props';
import {daySign, yawToward} from './daysign';
import {keepHead} from '../kit/frame';
import {frameHead} from './framehead';
import {at, cut} from '../kit/words';

type LS = ReturnType<typeof useShoes>;
type LT = ReturnType<typeof useTrack>;
const PI = Math.PI;
const DAY = {haze: 0.3, hazeColor: '#cfe6ff'};

/** идёт пешком из a в b со скоростью v (м/с), фаза шага по пути */
function walk(st: Stage, id: string, L: {w: (x: number, y: number, z: number) => number[]}, a: number[], b: number[], t: number, v: number, o: any = {}) {
	const len = Math.hypot(b[0] - a[0], b[1] - a[1]); const s = Math.min(len, t * v); const k = len ? s / len : 1;
	const x = lerp(a[0], b[0], k), z = lerp(a[1], b[1], k); const yaw = Math.atan2(b[0] - a[0], b[1] - a[1]);
	const moving = s < len - 1e-3;
	return put(st, id, L.w(x, 0, z), {clip: moving ? 'Walk_Loop' : 'Idle_Loop', ct: moving ? s / 1.1 : t, yaw: o.yaw ?? yaw, ...o});
}
// магазин: продавец за прилавком, подросток перед прилавком
const CLERK = [2.65, 0, -2.3], KIDP = [2.35, 0, -0.62];
function clerk(st: Stage, L: LS, T: number, face: any = {}, turn = [0.3, 0, 0], talk = 0) {
	return put(st, 'clerk', L.w(CLERK[0], 0, CLERK[2]), {clip: 'Idle_Loop', ct: T * 0.6, yaw: 0, turn,
		face: {eye: 'half', mouth: 'flat', look: [0, 0.7], blink: 0.35, ...face, talk},
		pre: (c) => { c.arm('L', ry(0.25, -0.75, 0.55, 0), ry(-0.15, 0.1, 1, 0)); c.arm('R', ry(-0.25, -0.75, 0.55, 0), ry(0.15, 0.1, 1, 0)); c.hand('L', 'grip'); c.hand('R', 'grip'); c.bend(/^spine_0[23]$/, 0.12, 0, 0); }});
}
function kidAt(st: Stage, L: {w: (x: number, y: number, z: number) => number[]}, p: number[], yaw: number, T: number, face: any, o: any = {}) {
	return put(st, 'kid', L.w(p[0], 0, p[2]), {clip: 'Idle_Loop', ct: T, yaw, face, ...o});
}
/** газета в руках продавца — прямоугольник рисуем мелом поверх? нет: настоящая газета лежит на прилавке (часть декорации) */

const shots: Shot[] = [
	// 11a. «Five years ago»: r4 — the street outside the shoe store; the hero (ball head, yellow shirt) walks up to the door in 3/4;
	// «5 YEARS AGO» is a small chalkboard hung on the shop's pillar (in the world, ≤ 8% of the frame); a passer-by with a dog behind
	{a: cut('five'), in: 'whipR', f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...DAY, az: -40, focus: V(1200, 0, 5)});
		st.pipe.post.vivid = 1.5;
		const L = useShoes(st, T);
		walk(st, 'kid', L, [3.0, 7.4], [0.3, 3.7], t + 0.2, 1.3, {face: {...FACES.determined, brow: -0.4, look: [-0.3, 0]}, turn: [0, -0.3, 0]});
		walk(st, 'rep2', L, [8.0, 5.6], [4.2, 5.6], t + 1.2, 0.9, {face: {...FACES.happy, look: [0.4, 0.2]}, turn: [0, 0.4, 0]});
		const dx = 8.0 - Math.min(3.8, (t + 1.2) * 0.9) + 1.0;
		dog(st, L.w(dx, 0, 6.1), PI, T, 0.65, {s: 1.0});
		const cp = L.w(lerp(-3.6, -3.1, eIO(u)), lerp(1.55, 1.7, u), lerp(10.6, 10.0, eIO(u)));
		cam(st, cp, L.w(lerp(0.2, 0.5, u), 1.5, 4.2), 42, 0, 0, T);
		keepHead(st, st.chars.kid, 0.12);
		const sp = L.w(-2.35, 2.05, 3.68);
		daySign(st, '5 YEARS AGO', sp, Math.min(0.5, yawToward(sp, cp)), 0.95, {prog: eOut(pr(t, 0.05, 0.4)), swing: Math.sin(T * 3) * 0.03, maxA: 0.08});
	}},
	// 12a. «into a shoe store»: внутри, из-за прилавка: подросток входит, продавец не поднимает глаз
	{a: cut('kid', 2), f: ({st, t, u, T}) => {
		st.lightShot('break_close', {...DAY, az: -50, focus: V(1201.5, 0, 0)}); st.pipe.post.vivid = 1.5;
		st.gobo({on: false});
		const L = useShoes(st, T);
		clerk(st, L, T);
		walk(st, 'kid', L, [1.2, 1.9], [KIDP[0], KIDP[2]], t, 1.25, {face: {...FACES.determined, brow: -0.5, look: [0, -0.1]}});
		cam(st, L.w(lerp(3.7, 3.5, u), 1.75, -3.25), L.w(1.4, 1.0, 0.8), 46, 0, 0, T);
	}},
	// 12b. «with eleven dollars and a coupon»: деньги и купон шлёпаются на прилавок; мел «$11», стрелка к купону
	{a: at('with') - 0.05, f: ({st, t, u, T}) => {
		st.lightShot('break_close', {...DAY, az: 40, focus: V(1202, 0, -1.4)}); st.pipe.post.vivid = 1.5;
		st.gobo({on: false});
		const L = useShoes(st, T);
		const k = eOut(pr(t, 0.05, 0.25));
		clerk(st, L, T); const kd = kidAt(st, L, KIDP, PI, T, FACES.determined, {pre: (c: any) => { c.arm('R', ry(0.1, -0.3, -0.95, 0), ry(0.05, -0.25, -1, 0)); c.hand('R', 'open'); }});
		cash(st, L.w(2.25, 1.09 + (1 - k) * 0.25, lerp(-0.95, -1.35, k)), 0.25 - k * 0.15, 1.6);
		cam(st, L.w(lerp(1.05, 1.35, eIO(u)), lerp(1.85, 1.7, u), lerp(-0.35, -0.6, u)), L.w(2.4, 1.06, -1.35), 40, 0, k < 1 && t > 0.05 ? 0.012 * (1 - k) : 0, T);
		const m = P2(st, L.w(2.18, 1.12, -1.32));
		stext(st, '$11', m[0] - 300, m[1] - 210, 150, {prog: eOut(pr(T, at('11') - 0.05, 0.3)), rot: -0.08, color: '#9ef08a'});
		const cp = eOut(pr(T, at('coupon') - 0.1, 0.3));
		const c2 = P2(st, L.w(2.58, 1.1, -1.3));
		st.ov.chalk([[c2[0] + 330, c2[1] - 180], [c2[0] + 60, c2[1] - 25]], cp, {w: 8, seed: 3});
		stext(st, 'COUPON!', c2[0] + 420, c2[1] - 220, 96, {prog: clamp((cp - 0.5) * 2)});
		void kd;
	}},
	// 13. «How much for the yellow ones?»: двойной план, подросток показывает на жёлтое; продавец читает газету
	{a: cut('how'), f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...DAY, az: -70, focus: V(1202.5, 0, -1.2)}); st.pipe.post.vivid = 1.5;
		const L = useShoes(st, T);
		const pt = eOut(pr(T, at('yellow', 2) - 0.25, 0.3));
		const talk = T > at('how') && T < at('ones', 2) + 0.2 ? 0.5 + 0.5 * Math.sin(T * 22) : 0;
		kidAt(st, L, KIDP, PI - 0.25 * pt, T, {...FACES.happy, talk, eye: 'dot', look: [0.5 * pt, 0]}, {turn: [0, 0.5 * pt, 0],
			pre: (c: any) => { if (pt > 0) { c.arm('R', V(0.85, 0.05 + 0.25 * pt, 0.3), V(0.9, 0.3, 0.25), pt); c.hand('R', 'point', pt); } }});
		const ck = clerk(st, L, T);
		cam(st, L.w(lerp(3.55, 3.75, eIO(u)), 1.8, lerp(-3.3, -3.1, u)), L.w(2.3, 1.3, -0.6), 40, 0, 0, T);
		keepHead(st, st.chars.kid, 0.1);
		void ck;
	}},
	// 14a. «Those are the boxes»: продавец, не поднимая глаз
	{a: cut('those'), f: ({st, t, u, T}) => {
		st.lightShot('break_close', {...DAY, focus: V(1202.6, 0, -2.3)}); st.pipe.post.vivid = 1.5;
		st.gobo({on: false});
		const L = useShoes(st, T);
		const talk = T < at('boxes') + 0.4 ? 0.45 + 0.45 * Math.sin(T * 20) : 0;
		const c = clerk(st, L, T, {}, [0.3, 0, 0], talk);
		kidAt(st, L, KIDP, PI, T, FACES.happy);
		const hp = c.headPos();
		cam(st, [hp.x - 0.6, hp.y + 0.05, hp.z + lerp(1.25, 1.15, u)], [hp.x, hp.y - 0.08, hp.z], 38, 0, 0, T); // r4: in front of the hero's head (it was in the lens)
		keepHead(st, c, 0.08);
	}},
	// 14b. раскрытие: жёлтые — это коробки; верхняя коробка съезжает и падает
	{a: at('boxes') + 0.12, f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...DAY, az: -30, focus: V(1203.5, 0, 0.5)}); st.pipe.post.vivid = 1.5;
		const L = useShoes(st, T);
		const k = clamp((t - 0.3) / 0.45);
		const y = 2.95 - 2.82 * eIn(k); const z = 0.55 + 0.6 * k;
		yBox(st, L.w(4.0 - 0.5 * k, Math.max(0.13, y), z), [k * 2.2, 0.1, k * 1.4]);
		const land = t - 0.75;
		if (land > 0) st.ov.dust(L.v(3.5, 0, 1.15), land, {n: 10, radius: 0.7, size: 0.12, life: 0.8, seed: 5, color: '#f4e6c8'});
		kidAt(st, L, [1.6, 0, 0.5], PI / 2 + 0.3, T, k > 0.6 ? {...FACES.shocked, look: [0, 0.3]} : {...FACES.worried, look: [0.3, -0.3]}, {turn: [-0.2 + 0.4 * k, 0, 0]});
		clerk(st, L, T);
		cam(st, L.w(0.9, 1.35, 2.6), L.w(3.6, 1.3, 0.3), 44, 0, land > 0 && land < 0.3 ? 0.02 : 0, T);
		const p = eOut(pr(t, 0.0, 0.18)); // r4: on the word «boxes», not after it
		const b = P2(st, L.w(3.9, 2.4, 0.3));
		stext(st, 'BOXES', b[0] - 260, b[1] - 60, 110, {prog: p, rot: 0.05});
		st.ov.chalk([[b[0] - 140, b[1] - 20], [b[0] - 20, b[1] + 30]], p, {w: 7, seed: 2});
	}},
	// 15. «You're 15»: r4 — close-up by the bar (head 0.37, eyes on the 40% line); the «15» lands, then a played hold:
	// he swallows and freezes, wide-eyed (camera and body fully still) — declared to measure via --holds
	{a: cut("you're", 2), f: ({st, t, u, T}) => {
		const H0 = 0.2; const th = Math.min(t, H0); const Th = T - t + th;   // from H0 on everything is frozen
		st.lightShot('break_close', {...DAY, focus: V(1201.6, 0, 0.5)}); st.pipe.post.vivid = 1.5;
		st.gobo({on: false});
		const L = useShoes(st, Th);
		const c = kidAt(st, L, [1.6, 0, 0.5], PI / 2 + 0.3, Th, {...FACES.worried, eye: 'wide', look: [0, 0.2], sweat: 1}, {turn: [0.15, 0, 0]});
		clerk(st, L, Th);
		freeze(() => frameHead(st, c, ry(0.35, 0.05, 1, PI / 2 + 0.3).toArray(), {head: 0.37, eye: 0.4, fov: 34, T: Th}));
		const p = eOut(pr(t, 0.0, 0.12));
		stext(st, '15', 1450, 360, 210, {prog: p, rot: -0.05});
		if (p > 0.3) st.ov.chalk(Array.from({length: 25}, (_, i) => { const a = i / 24 * PI * 2.1; return [1450 + Math.cos(a) * 170, 350 + Math.sin(a) * 120] as [number, number]; }), clamp((t - 0.05) / 0.15), {w: 7, seed: 4});
	}},
	// 16. «Tomorrow is the school mile»: стадион, растяжка над финишем, флажки, одноклассники разминаются
	{a: cut('tomorrow'), in: 'whipR', f: ({st, t, u, T}) => {
		st.lightShot('overcast_soft_key', {az: 130, el: 13, k: 4.3, ambK: 1.15, haze: 0.04, fogH: 0.04, focus: V(1400, 0, 0)}); // r4: low sun through a cloud break: long shadows
		const L = useTrack(st, T);
		put(st, 'mate1', L.w(2.5, Math.abs(Math.sin(T * 6)) * 0.08, -1.0), {clip: 'Jog_Fwd_Loop', ct: T * 0.6, yaw: -PI / 2 + 0.3, face: FACES.happy});
		put(st, 'mate2', L.w(3.4, 0, 1.6), {clip: 'Idle_Loop', ct: T, yaw: -PI / 2 - 0.4, face: {...FACES.grin}, pre: (c: any) => { const yw = -PI / 2 - 0.4; c.arm('L', ry(0.55, 0.8, 0.15, yw)); c.arm('R', ry(-0.55, 0.8, 0.15, yw)); }});
		put(st, 'kid', L.w(6.0, 0, 0.4), {clip: 'Idle_Loop', ct: T, yaw: 0.35, face: {...FACES.worried, sweat: 2, wobT: T, look: [0.3, 0]}, turn: [0, 0.3, 0]}); // r4: 3/4 to the lens
		cam(st, L.w(lerp(9.6, 8.6, eIO(u)), lerp(1.7, 2.2, u), lerp(6.6, 5.6, u)), L.w(lerp(3.2, 2.4, u), 1.6, 0), 44, 0, 0, T);
		keepHead(st, st.chars.kid, 0.1);
	}},
	// 17a. «Last year, the gym teacher»: финиш, все давно прибежали; физрук смотрит на секундомер
	{a: cut('last'), f: ({st, t, u, T}) => {
		st.lightShot('overcast_soft_key', {az: 60, el: 13, k: 4.3, ambK: 1.15, haze: 0.04, fogH: 0.04, focus: V(1399, 0, 0)});
		const L = useTrack(st, T);
		const c = put(st, 'coach', L.w(-1.2, 0, -2.4), {clip: 'Idle_Loop', ct: T, yaw: PI / 2 - 0.3, face: {...FACES.smug, mouth: 'frown', eye: 'half', look: [0, 0.5]},
			pre: (ch: any) => { ch.arm('R', ry(-0.3, -0.4, 0.85, PI / 2 - 0.3), ry(-0.4, 0.55, 0.75, PI / 2 - 0.3)); ch.hand('R', 'grip'); }});
		put(st, 'mate1', L.w(-3.0, 0, -0.6), {clip: 'Idle_Loop', ct: T + 1, yaw: PI / 2 + 0.6, face: {...FACES.laugh, sweat: 2}, pre: (ch: any) => ch.bend(/^spine_0[123]$/, 0.2, 0, 0)});
		put(st, 'mate2', L.w(-3.6, 0, 1.3), {clip: 'Idle_Talking_Loop', ct: T, yaw: PI / 2 + 1.2, face: {...FACES.happy, talk: 0.5 + 0.5 * Math.sin(T * 18)}});
		put(st, 'buddy', L.w(-2.2, 0, 2.4), {clip: 'Idle_Loop', ct: T + 2, yaw: PI / 2 + 0.4, face: {eye: 'sleepy', mouth: 'o'}});
		const hp = c.headPos();
		cam(st, L.w(lerp(3.0, 2.1, eIO(u)), lerp(1.45, 1.7, u), lerp(-0.2, -1.1, u)), [hp.x, hp.y - 0.4, hp.z + 0.6], 40, 0, 0, T);
		const sw = P2(st, [c.handPos('R').x, c.handPos('R').y + 0.15, c.handPos('R').z]);
		void sw; // r4: the invented time is gone (not in the voice-over)
	}},
	// 17b. «sent somebody back to look for you»: одноклассника с биноклем отправляют назад по дорожке
	{a: cut('sent'), f: ({st, t, u, T}) => {
		st.lightShot('overcast_soft_key', {az: -50, el: 13, k: 4.3, ambK: 1.15, haze: 0.04, fogH: 0.04, focus: V(1396, 0, 0)});
		const L = useTrack(st, T);
		const c = put(st, 'coach', L.w(-1.2, 0, -2.4), {clip: 'Idle_Loop', ct: T, yaw: PI / 2 + 0.6, face: {...FACES.determined, mouth: 'shout', jaw: 0.4},
			pre: (ch: any) => { ch.arm('L', ry(0.9, 0.35, -0.2, 0), ry(1, 0.3, -0.1, 0)); ch.hand('L', 'point'); }});
		const bx = 0.2 + t * 2.4;
		const b = put(st, 'buddy', L.w(bx, 0, 0.3), {clip: 'Jog_Fwd_Loop', ct: (bx - 0.2) / 3, yaw: PI / 2, face: {...FACES.worried, sweat: 1, wobT: T}});
		binocs(st, b);
		cam(st, L.w(lerp(-4.5, -4.0, u), 1.5, 3.4), L.w(1.4, 1.0, -0.2), 42, 0, 0, T);
		void c;
	}},
	// 17c. «look for you»: through the binoculars — far off, the hero has stopped, bent over and panting, 3/4 to us, long low-sun shadow;
	// r4: the binocular view is locked and the scene frozen (a held look, declared via --holds)
	{a: at('look') - 0.1, f: ({st, t, T}) => {
		st.lightShot('overcast_soft_key', {az: 150, el: 12, k: 4.3, ambK: 1.15, haze: 0.03, fogH: 0.03, focus: V(1460, 0, 0)});
		const T0 = T - t;
		const L = useTrack(st, T0);
		const kx = 59.6;
		put(st, 'kid', L.w(kx, 0, -0.4), {clip: 'Idle_Loop', ct: 0.4, yaw: -PI / 2 + 0.5, face: {...FACES.strain, eye: 'half', sweat: 3}, turn: [0.25, 0, 0]});
		freeze(() => cam(st, L.w(60 - 20, 1.7, 14), L.w(60 - 0.3, 1.0, -0.4), 8.5, 0, 0, T0));
		const k = P2(st, L.w(kx, 2.0, -0.4));
		stext(st, 'YOU', k[0], k[1] - 140, 110, {prog: eOut(pr(t, 0.0, 0.1))});
		st.ov.chalk([[k[0], k[1] - 90], [k[0], k[1] - 10]], eOut(pr(t, 0.03, 0.1)), {w: 7, seed: 6});
	}},
	// 18. «This year, you've got a plan»: r4 — first a played hold (31.66–32.40: camera, body and track frozen, asymmetric stance:
	// weight on one leg, fists, head tilted — declared via --holds); then the chalk plan writes itself fast, he crouches (squash,
	// 5 frames) and the WIN slams in the speech pause at ~33.28 with 13 frames of aftermath (sparks, flying sheets, ring, dust)
	{a: cut('this'), f: ({st, t, T}) => {
		const t0 = T - t, H1 = 32.4 - t0;                       // hold ends at 32.40 film time
		const tm = Math.max(0, t - H1), Tm = t < H1 ? t0 + 0.05 : t0 + 0.05 + tm;
		st.lightShot('break_close', {az: -45, el: 14, k: 4.2, ambK: 1.15, focus: V(1405, 0, 0)});
		st.gobo({on: false});
		const L = useTrack(st, Tm);
		const hit = at('plan') + 0.35 - t0;                     // ≈ 33.29
		const q = t - hit;                                       // squash 5 frames before, stretch 4 frames after
		const sq = q > -0.13 && q < 0 ? 1 - 0.16 * Math.sin((q + 0.13) / 0.13 * PI / 2) : q >= 0 && q < 0.1 ? 0.84 + 0.26 * (q / 0.1) : q >= 0.1 && q < 0.25 ? 1.1 - 0.1 * ((q - 0.1) / 0.15) : 1;
		const c = put(st, 'kid', L.w(5, 0, 0), {clip: 'Idle_Loop', ct: 0.9 + tm, yaw: -PI / 2 + 0.35,
			face: {...FACES.determined, brow: -1, eye: 'angry', look: [-0.3, 0]}, turn: [0.12, 0.1, 0.16],
			pre: (ch: any) => { ch.hand('L', 'fist'); ch.hand('R', 'fist'); ch.root.rotation.z = 0.06; ch.root.scale.y *= sq; ch.root.scale.x /= Math.sqrt(sq); ch.root.scale.z /= Math.sqrt(sq); }});
		const hp = c.headPos();
		const um = clamp(tm / 1.3);
		const off = ry(-0.45, 0.1, lerp(2.5, 2.1, eIO(um)), -PI / 2 + 0.35);
		const doCam = () => cam(st, [hp.x + off.x, hp.y + off.y, hp.z + off.z], [hp.x, hp.y - 0.32, hp.z], 36, 0, q > 0 && q < 0.2 ? 0.02 * (1 - q / 0.2) : 0, Tm);
		if (t < H1) freeze(doCam); else doCam();
		keepHead(st, c, 0.12);
		const p = (d: number) => eOut(pr(t, H1 + 0.03 + d, 0.18));
		stext(st, 'PLAN:', 1360, 230, 130, {prog: p(0)});
		stext(st, '1. $11', 1390, 390, 112, {prog: p(0.12), align: 'left'});
		stext(st, '2. ???', 1390, 525, 112, {prog: p(0.24), align: 'left'});
		const wb = q > 0 ? 1 + 0.35 * Math.exp(-q * 9) * Math.cos(q * 30) : 1;   // WIN bounces on the hit
		stext(st, '3. WIN', 1390, 660, 112 * wb, {prog: p(0.36), align: 'left', color: q > 0 ? '#ffe25a' : undefined});
		impactSeq(st, q, {x: 1520, y: 640, cards: 3, seed: 12, burst: true});
		if (q > 0) {
			st.ov.sparks([1520, 640], q, {n: 16, speed: 900, seed: 31, life: 0.5});
			const hq = P2(st, [hp.x, hp.y, hp.z]); if (q < 0.6) st.ov.shockMarks(hq[0], hq[1], 230, {n: 6, seed: 32});
			st.ov.debris(L.v(4.6, 1.5, 0.3), q, {n: 8, speed: 3, up: 3, size: 0.12, life: 1.2, seed: 35, color: '#f4efe2'}); // flying plan sheets
			st.ov.dust(L.v(5, 0, 0), q, {n: 16, radius: 1.0, size: 0.14, life: 0.9, seed: 33, rise: 0.4, color: '#f0e2c8'});
			st.ov.ring(L.v(5, 0.02, 0), 0.4 + q * 2.4, clamp(1 - q * 1.8), {w: 8, seed: 34});
		}
	}},
];
export const act2: Shot[] = shots.map(driftWrap({}, {[cut('kid', 2)]: [['post', {x: 0.9, y: 0.1}]]})).map(qaWrap);
