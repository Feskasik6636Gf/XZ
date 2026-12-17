// Акт 2 (17.5 – 33.4 с): пять лет назад. Обувной магазин (яркий день) и воспоминание о школьном забеге (пасмурно, прорыв солнца).
import type {Shot} from './common';
import {put, pr, stext, P2, ry} from './common';
import {cam, driftWrap} from './drift';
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
	// 11a. «Five years ago»: улица у обувного, вспышка-перемотка, табличка «5 YEARS AGO»; прохожая с собакой
	{a: cut('five'), in: 'zoom', f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...DAY, az: -40, focus: V(1200, 0, 5)});
		const L = useShoes(st, T);
		// r3: the passer-by with the dog crosses the middle of the frame, a second passer-by goes the other way; the camera pushes in
		walk(st, 'rep2', L, [-3.6, 7.2], [8, 7.2], t, 1.15, {face: {...FACES.happy, look: [0.4, 0.2]}, turn: [0, 0.4, 0]});
		const dx = -3.6 + Math.min(11.6, t * 1.15) - 1.0;
		dog(st, L.w(dx, 0, 7.7), 0, T, 0.65, {s: 1.0});
		walk(st, 'rep1', L, [4.2, 5.2], [-6, 5.2], t, 1.05, {face: {...FACES.calm, look: [-0.3, 0]}});
		const cp = L.w(lerp(-1.9, -0.4, eIO(u)), lerp(1.55, 1.75, u), lerp(13.2, 11.2, eIO(u)));
		cam(st, cp, L.w(lerp(-0.6, 0.2, u), 1.9, 3.2), 44, 0, 0, T);
		daySign(st, '5 YEARS AGO', L.w(-1.6, 2.1, 7.4), yawToward(L.w(-1.6, 2.1, 7.4), cp), 2.3, {prog: eOut(pr(t, 0.1, 0.45)), swing: Math.sin(T * 3) * 0.05, maxA: 0.12});
	}},
	// 12a. «into a shoe store»: внутри, из-за прилавка: подросток входит, продавец не поднимает глаз
	{a: cut('kid', 2), in: 'whipL', f: ({st, t, u, T}) => {
		st.lightShot('break_close', {...DAY, az: -50, focus: V(1201.5, 0, 0)});
		st.gobo({on: false});
		const L = useShoes(st, T);
		clerk(st, L, T);
		walk(st, 'kid', L, [1.2, 1.9], [KIDP[0], KIDP[2]], t, 1.25, {face: {...FACES.determined, brow: -0.5, look: [0, -0.1]}});
		cam(st, L.w(lerp(3.7, 3.5, u), 1.75, -3.25), L.w(1.4, 1.0, 0.8), 46, 0, 0, T);
	}},
	// 12b. «with eleven dollars and a coupon»: деньги и купон шлёпаются на прилавок; мел «$11», стрелка к купону
	{a: at('with') - 0.05, in: 'zoom', f: ({st, t, u, T}) => {
		st.lightShot('break_close', {...DAY, az: 40, focus: V(1202, 0, -1.4)});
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
	{a: cut('how'), in: 'whipR', f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...DAY, az: -70, focus: V(1202.5, 0, -1.2)});
		const L = useShoes(st, T);
		const pt = eOut(pr(T, at('yellow', 2) - 0.25, 0.3));
		const talk = T > at('how') && T < at('ones', 2) + 0.2 ? 0.5 + 0.5 * Math.sin(T * 22) : 0;
		kidAt(st, L, KIDP, PI - 0.25 * pt, T, {...FACES.happy, talk, eye: 'dot', look: [0.5 * pt, 0]}, {turn: [0, 0.5 * pt, 0],
			pre: (c: any) => { if (pt > 0) { c.arm('R', V(0.85, 0.05 + 0.25 * pt, 0.3), V(0.9, 0.3, 0.25), pt); c.hand('R', 'point', pt); } }});
		const ck = clerk(st, L, T);
		cam(st, L.w(lerp(2.95, 3.15, eIO(u)), 1.62, lerp(-3.35, -3.2, u)), L.w(2.3, 1.3, -0.6), 40, 0, 0, T);
		keepHead(st, st.chars.kid, 0.1);
		void ck;
	}},
	// 14a. «Those are the boxes»: продавец, не поднимая глаз
	{a: cut('those'), in: 'whipL', f: ({st, t, u, T}) => {
		st.lightShot('break_close', {...DAY, focus: V(1202.6, 0, -2.3)});
		st.gobo({on: false});
		const L = useShoes(st, T);
		const talk = T < at('boxes') + 0.4 ? 0.45 + 0.45 * Math.sin(T * 20) : 0;
		const c = clerk(st, L, T, {}, [0.3, 0, 0], talk);
		kidAt(st, L, KIDP, PI, T, FACES.happy);
		const hp = c.headPos();
		cam(st, [hp.x - 0.55, hp.y + 0.05, hp.z + lerp(1.55, 1.4, u)], [hp.x, hp.y - 0.08, hp.z], 34, 0, 0, T);
		keepHead(st, c, 0.08);
	}},
	// 14b. раскрытие: жёлтые — это коробки; верхняя коробка съезжает и падает
	{a: at('boxes') + 0.12, in: 'whipR', f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...DAY, az: -30, focus: V(1203.5, 0, 0.5)});
		const L = useShoes(st, T);
		const k = clamp((t - 0.3) / 0.45);
		const y = 2.95 - 2.82 * eIn(k); const z = 0.55 + 0.6 * k;
		yBox(st, L.w(4.0 - 0.5 * k, Math.max(0.13, y), z), [k * 2.2, 0.1, k * 1.4]);
		const land = t - 0.75;
		if (land > 0) st.ov.dust(L.v(3.5, 0, 1.15), land, {n: 10, radius: 0.7, size: 0.12, life: 0.8, seed: 5, color: '#f4e6c8'});
		kidAt(st, L, [1.6, 0, 0.5], PI / 2 + 0.3, T, k > 0.6 ? {...FACES.shocked, look: [0, 0.3]} : {...FACES.worried, look: [0.3, -0.3]}, {turn: [-0.2 + 0.4 * k, 0, 0]});
		clerk(st, L, T);
		cam(st, L.w(0.9, 1.35, 2.6), L.w(3.6, 1.3, 0.3), 44, 0, land > 0 && land < 0.3 ? 0.02 : 0, T);
		const p = eOut(pr(t, 0.15, 0.3));
		const b = P2(st, L.w(3.9, 2.4, 0.3));
		stext(st, 'BOXES', b[0] - 260, b[1] - 60, 110, {prog: p, rot: 0.05});
		st.ov.chalk([[b[0] - 140, b[1] - 20], [b[0] - 20, b[1] + 30]], p, {w: 7, seed: 2});
	}},
	// 15. «You're 15»: крупно подросток, мел «15» в кружке
	{a: cut("you're", 2), in: 'zoom', f: ({st, t, u, T}) => {
		st.lightShot('break_close', {...DAY, focus: V(1201.6, 0, 0.5)});
		st.gobo({on: false});
		const L = useShoes(st, T);
		const c = kidAt(st, L, [1.6, 0, 0.5], PI / 2 + 0.3, T, {...FACES.worried, look: [0, 0.2], sweat: 1, wobT: T}, {turn: [0.15, 0, 0]});
		clerk(st, L, T);
		const hp = c.headPos(); const yw = PI / 2 + 0.3;
		const off = ry(0.35, 0.08, lerp(2.15, 1.9, u), yw);
		cam(st, [hp.x + off.x, hp.y + off.y, hp.z + off.z], [hp.x, hp.y - 0.3, hp.z], 34, 0, 0, T);
		keepHead(st, c, 0.12);
		const p = eOut(pr(T, at('15') - 0.05, 0.3));
		stext(st, '15', 1450, 360, 210, {prog: p, rot: -0.05});
		if (p > 0.3) st.ov.chalk(Array.from({length: 25}, (_, i) => { const a = i / 24 * PI * 2.1; return [1450 + Math.cos(a) * 170, 350 + Math.sin(a) * 120] as [number, number]; }), clamp((p - 0.3) * 1.6), {w: 7, seed: 4});
	}},
	// 16. «Tomorrow is the school mile»: стадион, растяжка над финишем, флажки, одноклассники разминаются
	{a: cut('tomorrow'), in: 'whipR', f: ({st, t, u, T}) => {
		st.lightShot('overcast_soft_key', {az: 130, haze: 0.06, focus: V(1400, 0, 0)});
		const L = useTrack(st, T);
		put(st, 'mate1', L.w(2.5, Math.abs(Math.sin(T * 6)) * 0.08, -1.0), {clip: 'Jog_Fwd_Loop', ct: T * 0.6, yaw: -PI / 2 + 0.3, face: FACES.happy});
		put(st, 'mate2', L.w(3.4, 0, 1.6), {clip: 'Idle_Loop', ct: T, yaw: -PI / 2 - 0.4, face: {...FACES.grin}, pre: (c: any) => { const yw = -PI / 2 - 0.4; c.arm('L', ry(0.55, 0.8, 0.15, yw)); c.arm('R', ry(-0.55, 0.8, 0.15, yw)); }});
		put(st, 'kid', L.w(6.0, 0, 0.4), {clip: 'Idle_Loop', ct: T, yaw: -PI / 2, face: {...FACES.worried, sweat: 2, wobT: T}});
		cam(st, L.w(lerp(13.5, 11.2, eIO(u)), lerp(2.0, 2.8, u), lerp(5.4, 3.8, u)), L.w(lerp(0.5, -0.5, u), 2.0, 0), 46, 0, 0, T);
	}},
	// 17a. «Last year, the gym teacher»: финиш, все давно прибежали; физрук смотрит на секундомер
	{a: cut('last'), in: 'whipR', f: ({st, t, u, T}) => {
		st.lightShot('overcast_soft_key', {az: 60, focus: V(1399, 0, 0)});
		const L = useTrack(st, T);
		const c = put(st, 'coach', L.w(-1.2, 0, -2.4), {clip: 'Idle_Loop', ct: T, yaw: PI / 2 - 0.3, face: {...FACES.smug, mouth: 'frown', eye: 'half', look: [0, 0.5]},
			pre: (ch: any) => { ch.arm('R', ry(-0.3, -0.4, 0.85, PI / 2 - 0.3), ry(-0.4, 0.55, 0.75, PI / 2 - 0.3)); ch.hand('R', 'grip'); }});
		put(st, 'mate1', L.w(-3.0, 0, -0.6), {clip: 'Idle_Loop', ct: T + 1, yaw: PI / 2 + 0.6, face: {...FACES.laugh, sweat: 2}, pre: (ch: any) => ch.bend(/^spine_0[123]$/, 0.2, 0, 0)});
		put(st, 'mate2', L.w(-3.6, 0, 1.3), {clip: 'Idle_Talking_Loop', ct: T, yaw: PI / 2 + 1.2, face: {...FACES.happy, talk: 0.5 + 0.5 * Math.sin(T * 18)}});
		put(st, 'buddy', L.w(-2.2, 0, 2.4), {clip: 'Idle_Loop', ct: T + 2, yaw: PI / 2 + 0.4, face: {eye: 'sleepy', mouth: 'o'}});
		const hp = c.headPos();
		cam(st, L.w(lerp(3.0, 2.1, eIO(u)), lerp(1.45, 1.7, u), lerp(-0.2, -1.1, u)), [hp.x, hp.y - 0.4, hp.z + 0.6], 40, 0, 0, T);
		const sw = P2(st, [c.handPos('R').x, c.handPos('R').y + 0.15, c.handPos('R').z]);
		stext(st, '47:12', sw[0] + 170, sw[1] - 80, 100, {prog: eOut(pr(t, 0.4, 0.3)), color: '#ffe25a', rot: -0.06});
	}},
	// 17b. «sent somebody back to look for you»: одноклассника с биноклем отправляют назад по дорожке
	{a: cut('sent'), in: 'whipL', f: ({st, t, u, T}) => {
		st.lightShot('overcast_soft_key', {az: -50, focus: V(1396, 0, 0)});
		const L = useTrack(st, T);
		const c = put(st, 'coach', L.w(-1.2, 0, -2.4), {clip: 'Idle_Loop', ct: T, yaw: PI / 2 + 0.6, face: {...FACES.determined, mouth: 'shout', jaw: 0.4},
			pre: (ch: any) => { ch.arm('L', ry(0.9, 0.35, -0.2, 0), ry(1, 0.3, -0.1, 0)); ch.hand('L', 'point'); }});
		const bx = 0.2 + t * 2.4;
		const b = put(st, 'buddy', L.w(bx, 0, 0.3), {clip: 'Jog_Fwd_Loop', ct: (bx - 0.2) / 3, yaw: PI / 2, face: {...FACES.worried, sweat: 1, wobT: T}});
		binocs(st, b);
		cam(st, L.w(lerp(-4.5, -4.0, u), 1.5, 3.4), L.w(1.4, 1.0, -0.2), 42, 0, 0, T);
		void c;
	}},
	// 17c. «look for you»: в бинокль — где-то очень далеко подросток бредёт пешком; мел-стрелка «YOU»
	{a: at('look') - 0.1, in: 'zoom', f: ({st, t, u, T}) => {
		st.lightShot('overcast_soft_key', {az: 150, haze: 0.03, focus: V(1460, 0, 0)});
		const L = useTrack(st, T);
		const kx = 60 - t * 0.9;
		put(st, 'kid', L.w(kx, 0, -0.4), {clip: 'Walk_Loop', ct: t / 1.0, yaw: -PI / 2, face: {...FACES.strain, eye: 'half', sweat: 3, wobT: T}});
		gull(st, L.w(kx + 2.5 - t * 2.4, 3.1 + Math.sin(T * 3) * 0.2, -3.5), -PI / 2, T * 20, 0.8);
		cam(st, L.w(kx + 5, 1.7, 24), L.w(kx, 1.0, -0.4), 7.6 - u * 0.6, 0, 0.002, T);
		const k = P2(st, L.w(kx, 2.0, -0.4));
		stext(st, 'YOU', k[0], k[1] - 140, 110, {prog: eOut(pr(t, 0.12, 0.25))});
		st.ov.chalk([[k[0], k[1] - 90], [k[0], k[1] - 10]], eOut(pr(t, 0.2, 0.2)), {w: 7, seed: 6});
	}},
	// 18. «This year, you've got a plan»: подросток на пустой дорожке, решительно; меловой план
	{a: cut('this'), in: 'whipL', f: ({st, t, u, T}) => {
		st.lightShot('break_close', {az: -45, focus: V(1405, 0, 0)});
		st.gobo({on: false});
		const L = useTrack(st, T);
		const c = put(st, 'kid', L.w(5, 0, 0), {clip: 'Idle_Loop', ct: T, yaw: -PI / 2 + 0.35, face: {...FACES.determined, brow: -1, eye: 'angry', look: [-0.3, 0]},
			pre: (ch: any) => { ch.hand('L', 'fist'); ch.hand('R', 'fist'); }});
		const hp = c.headPos();
		const off = ry(-0.45, 0.1, lerp(2.5, 2.1, eIO(u)), -PI / 2 + 0.35);
		cam(st, [hp.x + off.x, hp.y + off.y, hp.z + off.z], [hp.x, hp.y - 0.32, hp.z], 36, 0, 0, T);
		keepHead(st, c, 0.12);
		const p = (d: number) => eOut(pr(T, at('plan') - 0.4 + d, 0.3));
		stext(st, 'PLAN:', 1360, 250, 120, {prog: p(0)});
		stext(st, '1. $11', 1400, 390, 86, {prog: p(0.25), align: 'left'});
		stext(st, '2. ???', 1400, 500, 86, {prog: p(0.45), align: 'left'});
		stext(st, '3. WIN', 1400, 610, 86, {prog: p(0.65), align: 'left'});
		const hit = at('plan') + 0.35 - (T - t);
		impactSeq(st, t - hit, {x: 1460, y: 300, cards: 2, seed: 12, burst: true});
		if (t > hit) { // r3: layers after the hit: sparks off the list, shock marks at his head, dust at his feet, a ring on the track
			const s2 = t - hit; st.ov.sparks([1460, 300], s2, {n: 12, speed: 800, seed: 31, life: 0.5});
			const hq = P2(st, [hp.x, hp.y, hp.z]); if (s2 < 0.6) st.ov.shockMarks(hq[0], hq[1], 230, {n: 6, seed: 32});
			st.ov.dust(L.v(5, 0, 0), s2, {n: 14, radius: 1.0, size: 0.14, life: 0.9, seed: 33, rise: 0.4, color: '#f0e2c8'});
			st.ov.ring(L.v(5, 0.02, 0), 0.4 + s2 * 2.2, clamp(1 - s2 * 1.8), {w: 8, seed: 34});
		}
	}},
];
export const act2: Shot[] = shots.map(driftWrap({}, {[cut('kid', 2)]: [['post', {x: 0.9, y: 0.1}]]})).map(qaWrap);
