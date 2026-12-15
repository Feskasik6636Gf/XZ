// Акты 2–16 (с 59.6 с до конца озвучки): шоты строятся из таблицы src/film/beats.json (её пишет tools/beats.py
// по распознанной речи). Каждый бит = шот: локация, шаблон, соперник, вариант, мел. Шаблоны ниже.
import * as THREE from 'three';
import type {Shot} from './common';
import {put, pr, PI} from './common';
import {cam, driftWrap} from './drift';
import {qaWrap} from './qa';
import {V, eOut, eIO, eIn, clamp, lerp, back} from '../engine/core';
import {FACES} from '../engine/face';
import type {Stage} from '../engine/stage';
import type {Char} from '../engine/char';
import {impactSeq} from '../engine/fx';
import {useLab, LAB, POD} from '../film/sets/lab';
import {useArena, CIV} from '../film/sets/arena';
import {useYard, BAG} from '../film/sets/yardgym';
import {useTourn, TOURN, RINGY} from '../film/sets/tourn';
import BEATS from '../film/beats.json';

type Beat = {t: number; loc: string; k: string; o?: string; v?: number; lp?: string; ex?: number; civ?: number; fc?: string; ofc?: string; ch?: string; ca?: number; slow?: number; cheer?: number; d?: number};

const l3 = (a: number[], b: number[], k: number) => [lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k)];
const yawTo = (a: number[], b: number[]) => Math.atan2(b[0] - a[0], b[1] - a[1]);
const blink = (T: number, ph = 0) => ((T + ph) % 3.1 < 0.11 ? 1 : 0);
const lit = (c: Char) => { c.root.userData.impactLight = true; c.head.userData.impactLight = true; };
const rnd = (n: number) => { const x = Math.sin(n * 12.9898 + 78.233) * 43758.5453; return x - Math.floor(x); };
const F = (n?: string) => (n && (FACES as any)[n]) ? (FACES as any)[n] : FACES.determined;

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
function ctext(st: Stage, str: string, x: number, y: number, size: number, prog: number, o: any = {}) {
	const room = 1920 * 0.9, w0 = str.length * size * 1.22 * 0.56; if (w0 > room) size *= room / w0;   // long English words: shrink to fit
	const s = size * 1.22, w = str.length * s * 0.56;
	const lo = 1920 * 0.045 + w / 2, hi = 1920 * 0.955 - w / 2;
	st.ov.chalkText(str, lo > hi ? 960 : clamp(x, lo, hi), clamp(y, 1080 * 0.055 + s * 0.6, 1080 * 0.945 - s * 0.45), size, prog, o);
}
/** мел бита: появляется к своему слову, сторона — противоположная герою на экране */
function chalk(st: Stage, b: Beat, T: number, hero?: Char) {
	if (!b.ch) return;
	let left = (b.v ?? 0) % 2 === 0;
	if (hero) { const q = st.ov.P(hero.headPos()); left = q[0] > 960; }
	const n = b.ch.length, size = n <= 4 ? 210 : n <= 9 ? 160 : n <= 16 ? 124 : 112;
	const y = 250 + ((b.v ?? 0) % 3) * 40;
	ctext(st, b.ch, left ? 480 : 1440, y, size, n <= 6 ? back(pr(T, b.ca ?? b.t + 0.2, 0.25)) : eOut(pr(T, b.ca ?? b.t + 0.2, 0.5)), {rot: left ? 0.05 : -0.05});
}

// ---------------------------------------------------------------- локации
type Ctx = {L: any; y: number; cx: number; cz: number};
function place(st: Stage, b: Beat, T: number): Ctx {
	const ex = b.ex ? {expo: b.ex} : {};
	if (b.loc === 'arena') {
		CIV.k = b.civ ?? 1; CIV.sink = 0;
		st.lightShot((b.lp ?? 'sunset_side_long') as any, {focus: V(1200, 0, 0), ...ex});
		return {L: useArena(st, T), y: 0.15, cx: 0, cz: 0.6};
	}
	if (b.loc === 'yard') {
		BAG.swing = 0.3;
		st.lightShot((b.lp ?? 'overcast_soft_key') as any, {focus: V(1405, 0, 0.6), ...ex});
		return {L: useYard(st, T), y: 0.12, cx: 5.0, cz: 0.6};
	}
	if (b.loc === 'tourn') {
		TOURN.cheer = b.cheer ?? 0.6;
		st.lightShot((b.lp ?? 'sunset_front_warm') as any, {focus: V(1800, 0, 0), ...ex});
		st.pipe.post.hazeNear = 15; st.pipe.post.hazeFar = 120;
		return {L: useTourn(st, T), y: RINGY, cx: 0, cz: 0};
	}
	LAB.glow = b.civ ?? 1; LAB.panic = 0; LAB.door = b.o === 'open' ? 1 : 0;
	st.lightShot((b.lp ?? 'overcast_break') as any, {focus: V(1000, 0, 0), ...ex}); st.gobo({on: false});
	st.pipe.post.hazeNear = 4; st.pipe.post.hazeFar = 60;
	const L = useLab(st, T); L.parts.hinge.visible = true;
	return {L, y: 0, cx: 0, cz: 0};
}
// бойцы: герой слева (смотрит в +x), соперник справа
const hpos = (c: Ctx, dx = 0, dz = 0) => c.L.w(c.cx - 0.6 + dx, c.y, c.cz + dz);
const opos = (c: Ctx, dx = 0, dz = 0) => c.L.w(c.cx + 0.6 + dx, c.y, c.cz + dz);
const W = (c: Ctx, x: number, y: number, z: number) => c.L.w(c.cx + x, c.y + y, c.cz + z);
const PUN = ['Punch_Jab', 'Punch_Cross'];
function hero(st: Stage, c: Ctx, T: number, o: {clip?: string; ct?: number; dx?: number; dz?: number; yaw?: number; face?: any; pre?: any; turn?: number[]} = {}) {
	const h = put(st, 'you', hpos(c, o.dx, o.dz), {clip: o.clip ?? 'Idle_Loop', ct: o.ct ?? T, yaw: o.yaw ?? PI / 2, face: o.face ?? {...FACES.determined, blink: blink(T)}, pre: o.pre, turn: o.turn});
	lit(h); return h;
}
function opp(st: Stage, b: Beat, c: Ctx, T: number, o: {clip?: string; ct?: number; dx?: number; dz?: number; yaw?: number; face?: any; turn?: number[]} = {}) {
	const id = b.o ?? 'foe';
	const cl = o.clip ?? 'Idle_Loop';
	return put(st, id, opos(c, o.dx, o.dz), {clip: cl, ct: o.ct ?? T + 0.4, yaw: o.yaw ?? -PI / 2, face: o.face ?? {...F(b.ofc ?? 'angry'), blink: blink(T, 0.8)}, turn: o.turn});
}
const side = (v: number) => (v % 2 ? -1 : 1);

// ---------------------------------------------------------------- шаблоны
type Fn = (b: Beat) => Shot['f'];
const TPL: Record<string, Fn> = {
	// общий план боя: обмен ударами, камера облетает
	fw: (b) => ({st, t, u, T}) => {
		const c = place(st, b, T); const v = b.v ?? 0, fast = b.slow ? 0.4 : 1;
		const ph = Math.floor((t * fast) / 0.6) % 2;
		const h = hero(st, c, T, {clip: ph ? 'Idle_Loop' : PUN[v % 2], ct: ph ? T : ((t * fast) % 0.6) * 1.5, face: {...F(b.fc), blink: 0}});
		opp(st, b, c, T, {clip: ph ? PUN[(v + 1) % 2] : 'Hit_Chest', ct: ph ? ((t * fast) % 0.6) * 1.5 : Math.min(0.4, ((t * fast) % 0.6) * 0.8)});
		const a0 = 0.5 + v * 0.7, a = a0 + 0.35 * u * side(v), R = 5.4 + (v % 3) * 0.8;
		cam(st, W(c, Math.sin(a) * R, 1.3 + (v % 2) * 0.9, Math.cos(a) * R), W(c, 0, 1.15, 0), 38, 0, 0, T);
		chalk(st, b, T, h);
	},
	// средний: герой бьёт, соперник получает (на ударе — вспышка, волна)
	hp: (b) => ({st, t, u, T}) => {
		const c = place(st, b, T); const v = b.v ?? 0;
		const h = hero(st, c, T, {clip: PUN[v % 2], ct: 0.15 + t * (b.slow ? 0.3 : 0.75), face: {...F(b.fc ?? 'angry'), blink: 0}});
		const hitT = b.slow ? 0.9 : 0.35, kb = eOut(pr(t, hitT, 0.4));
		opp(st, b, c, T, {clip: t < hitT ? 'Idle_Loop' : 'Hit_Head', ct: t < hitT ? T : Math.min(0.45, (t - hitT) * 0.9), dx: 0.4 * kb, face: t < hitT ? undefined : {...FACES.shocked}});
		const sd = side(v);
		cam(st, l3(W(c, -0.9 * sd, 1.0 + (v % 3) * 0.15, 2.6), W(c, -0.6 * sd, 1.05, 2.3), eIO(u)), W(c, 0.25, 1.35, 0), 42, 0, t > hitT ? 0.05 * Math.exp(-(t - hitT) * 6) : 0, T);
		if (v % 3 !== 2) {
			const q = st.ov.P(V(...(opos(c, -0.1, 0) as [number, number, number])).add(V(0, 1.55, 0)));
			impactSeq(st, t - hitT + 0.05, {x: q[0], y: q[1], cards: 2, seed: v, rays: 1.0});
			st.ov.shock(V(...(opos(c) as [number, number, number])), t - hitT, {radius: 4, life: 0.5});
		}
		chalk(st, b, T, h);
	},
	// уклон: соперник бьёт, герой уходит вниз-в сторону (замедление по slow)
	dg: (b) => ({st, t, u, T}) => {
		const c = place(st, b, T); const v = b.v ?? 0; const s = b.slow ? 0.35 : 0.8;
		opp(st, b, c, T, {clip: 'Punch_Cross', ct: 0.05 + t * s, face: {...F(b.ofc ?? 'angry'), blink: 0}});
		const duck = eIO(pr(t * s, 0.2, 0.25));
		const h = hero(st, c, T, {dx: -0.12 * duck, dz: 0.3 * duck * side(v), face: {...F(b.fc ?? 'calm'), look: [0.2, 0.1], blink: 0}, pre: (ch: Char) => { ch.play('Idle_Loop', T, 'Crouch_Idle_Loop', 0.4, 0.55 * duck); }});
		cam(st, l3(W(c, -0.2, 1.25, 3.0 * side(v)), W(c, 0.2, 1.2, 2.6 * side(v)), eIO(u)), W(c, 0, 1.25, 0), 40, 0, 0, T);
		if (b.slow) st.ov.streaks(PI, 0.25);
		chalk(st, b, T, h);
	},
	// герой пропускает и падает
	kd: (b) => ({st, t, u, T}) => {
		const c = place(st, b, T); const v = b.v ?? 0;
		opp(st, b, c, T, {clip: 'Punch_Cross', ct: 0.1 + t * 1.0, dx: -0.2});
		const hitT = 0.32, fall = pr(t, hitT, 0.5);
		const h = hero(st, c, T, {clip: t < hitT ? 'Idle_Loop' : 'Hit_Knockback', ct: t < hitT ? T : (t - hitT) * 0.9, dx: -0.7 * eOut(fall), face: t < hitT ? {...FACES.determined, blink: 0} : {...FACES.strain}});
		cam(st, l3(W(c, -0.8, 0.6, 3.6 * side(v)), W(c, -1.0, 0.55, 3.3 * side(v)), eIO(u)), W(c, -0.5, 1.0, 0), 42, 0, t > hitT ? 0.05 * Math.exp(-(t - hitT) * 6) : 0, T);
		if (t > hitT + 0.3) st.ov.dust(V(...(hpos(c, -0.8) as [number, number, number])), t - hitT - 0.3, {radius: 1.2, size: 0.15, life: 1.0, seed: v, rise: 0.15});
		chalk(st, b, T, h);
	},
	// герой поднимается: крупно
	up: (b) => ({st, t, u, T}) => {
		const c = place(st, b, T); const v = b.v ?? 0;
		const h = hero(st, c, T, {clip: 'LayToIdle', ct: 0.15 + t * 0.6, dx: -0.7, face: t < 1.0 ? {...FACES.strain} : {...F(b.fc ?? 'determined'), blink: blink(T)}});
		if (b.o) opp(st, b, c, T, {dx: 0.3, face: {...F(b.ofc ?? 'smug'), blink: blink(T, 1)}});
		const hp = h.headPos();
		cam(st, [hp.x + 1.1 * side(v), hp.y + 0.15, hp.z + lerp(1.4, 1.2, u)], [hp.x, hp.y - 0.05, hp.z], 36, 0, 0, T);
		chalk(st, b, T, h);
	},
	// крупно лицо героя
	fc: (b) => ({st, u, T}) => {
		const c = place(st, b, T); const v = b.v ?? 0;
		let h: Char;
		if (b.loc === 'lab') h = put(st, 'you', c.L.w(POD[0] + 1.4, 0, POD[1] + 1.6), {clip: 'Idle_Loop', ct: T, yaw: 0.3, face: {...F(b.fc ?? 'calm'), blink: blink(T)}});
		else { h = hero(st, c, T, {face: {...F(b.fc ?? 'determined'), blink: blink(T)}, yaw: PI / 2 - 0.5 * side(v)}); if (b.o) opp(st, b, c, T); }
		lit(h);
		camFace(st, h, [0.5 * side(v) + 0.2, 0.04 + (v % 3) * 0.03, 1], 32, T, lerp(0.35, 0.39, eIO(u)), 0, -0.3 * side(v));
		chalk(st, b, T, h);
	},
	// крупно соперник
	oc: (b) => ({st, u, T}) => {
		const c = place(st, b, T); const v = b.v ?? 0;
		hero(st, c, T);
		const o = opp(st, b, c, T, {clip: b.ofc === 'laugh' || b.ofc === 'smug' ? 'Idle_Talking_Loop' : 'Idle_Loop', face: {...F(b.ofc ?? 'angry'), blink: blink(T, 0.8)}, yaw: -PI / 2 + 0.5 * side(v)});
		lit(o);
		camFace(st, o, [-0.5 * side(v) - 0.2, 0.05, 1], 32, T, lerp(0.35, 0.39, eIO(u)), 0, 0.3 * side(v));
		chalk(st, b, T, o);
	},
	// через плечо героя на соперника
	os: (b) => ({st, u, T}) => {
		const c = place(st, b, T); const v = b.v ?? 0;
		const h = hero(st, c, T, {face: {...F(b.fc ?? 'determined'), blink: blink(T)}});
		opp(st, b, c, T, {clip: (v % 2) ? 'Idle_Talking_Loop' : 'Idle_Loop', face: {...F(b.ofc ?? 'smug'), blink: blink(T, 0.8)}});
		const hp = h.headPos();
		cam(st, l3([hp.x - 0.9, hp.y + 0.1, hp.z + 0.55], [hp.x - 0.8, hp.y + 0.08, hp.z + 0.45], eIO(u)), W(c, 0.6, 1.4 + (c.y > 0.5 ? 0 : 0), 0), 36, 0, 0, T);
		chalk(st, b, T);
	},
	// соперник падает от удара героя (победа)
	kn: (b) => ({st, t, u, T}) => {
		const c = place(st, b, T); const v = b.v ?? 0; const hitT = b.slow ? 0.7 : 0.3;
		const h = hero(st, c, T, {clip: 'Punch_Cross', ct: 0.2 + t * (b.slow ? 0.35 : 0.8), face: {...F(b.fc ?? 'angry'), blink: 0}});
		const fall = pr(t, hitT, 0.5);
		opp(st, b, c, T, {clip: t < hitT ? 'Idle_Loop' : 'Hit_Knockback', ct: t < hitT ? T : (t - hitT) * 0.85, dx: 0.8 * eOut(fall), face: t < hitT ? undefined : {...FACES.shocked}});
		cam(st, l3(W(c, 1.6 * side(v), 0.7, 3.4), W(c, 1.9 * side(v), 0.75, 3.1), eIO(u)), W(c, 0.4, 1.0, 0), 44, 0, t > hitT ? 0.06 * Math.exp(-(t - hitT) * 5) : 0, T);
		const q = st.ov.P(V(...(opos(c, 0.2) as [number, number, number])).add(V(0, 1.5, 0)));
		impactSeq(st, t - hitT, {x: q[0], y: q[1], cards: 3, seed: v + 3, rays: 1.2});
		st.ov.shock(V(...(opos(c, 0.6) as [number, number, number])), t - hitT, {radius: 5, life: 0.55});
		if (t > hitT + 0.45) st.ov.dust(V(...(opos(c, 0.9) as [number, number, number])), t - hitT - 0.45, {radius: 1.3, size: 0.15, life: 1.0, seed: v, rise: 0.15});
		chalk(st, b, T, h);
	},
	// бой с тенью: герой один отрабатывает удары
	tr: (b) => ({st, t, u, T}) => {
		const c = place(st, b, T); const v = b.v ?? 0;
		const per = b.slow ? 1.2 : 0.55;
		const h = hero(st, c, T, {clip: PUN[Math.floor(t / per) % 2], ct: (t % per) * (0.9 / per), yaw: PI / 2 - 0.6 * side(v), face: {...F(b.fc ?? 'determined'), blink: 0}});
		const hp = h.headPos();
		const a = 0.8 * side(v) + 0.3 * u * side(v);
		cam(st, [hp.x + Math.sin(a) * 2.6, hp.y - 0.3 + (v % 3) * 0.15, hp.z + Math.cos(a) * 2.6], [hp.x, hp.y - 0.35, hp.z], 40, 0, 0, T);
		if (!b.slow && ((t % per) / per) > 0.35 && ((t % per) / per) < 0.6) st.ov.streaks(0, 0.25);
		chalk(st, b, T, h);
	},
	// один: стоит/сидит, камера с краном, общий план локации
	al: (b) => ({st, u, T}) => {
		const c = place(st, b, T); const v = b.v ?? 0;
		const sit = (v % 3) === 1;
		const h = hero(st, c, T, {clip: sit ? 'Crouch_Idle_Loop' : 'Idle_Loop', yaw: PI / 2 + v * 0.9, face: {...F(b.fc ?? 'worried'), blink: blink(T)}});
		const a = 0.4 + v * 1.1;
		const R = 7.5 + (v % 2) * 2;
		cam(st, l3(W(c, Math.sin(a) * R, 1.2, Math.cos(a) * R), W(c, Math.sin(a) * (R - 1.2), 2.6, Math.cos(a) * (R - 1.2)), eIO(u)), W(c, -0.6, 0.9, 0), 38, 0, 0, T);
		chalk(st, b, T, h);
	},
	// идёт: камера сбоку ведёт героя
	wk: (b) => ({st, t, u, T}) => {
		const c = place(st, b, T); const v = b.v ?? 0; const sd = side(v);
		const x = -2.5 * sd + t * 1.1 * sd;
		const h = put(st, 'you', c.L.w(c.cx + x, c.y, c.cz + 1.5), {clip: 'Walk_Loop', ct: t * 1.0, yaw: sd > 0 ? PI / 2 : -PI / 2, face: {...F(b.fc ?? 'calm'), blink: blink(T)}});
		lit(h);
		const hp = h.headPos();
		cam(st, [hp.x - 0.6 * sd, hp.y - 0.2, hp.z + 3.2], [hp.x + 0.5 * sd, hp.y - 0.45, hp.z], 40, 0, 0, T);
		chalk(st, b, T, h);
	},
	// бой с двойником/соперником в замедлении — блок и встречный
	bl: (b) => ({st, t, u, T}) => {
		const c = place(st, b, T); const v = b.v ?? 0;
		const s = b.slow ? 0.4 : 0.9;
		const hc = v % 2 ? 'Punch_Jab' : 'Idle_Loop', oc = v % 2 ? 'Idle_Loop' : 'Punch_Jab';
		const h = hero(st, c, T, {clip: hc, ct: 0.1 + t * s, face: {...F(b.fc ?? 'strain'), blink: 0}, pre: hc === 'Idle_Loop' ? (ch: Char) => { ch.play('Idle_Loop', T, 'Punch_Enter', 0.3, 0.8); } : undefined});
		opp(st, b, c, T, {clip: oc, ct: 0.1 + t * s, face: {...F(b.ofc ?? 'strain'), blink: 0}});
		const a = PI / 2 * side(v) + (u - 0.5) * 0.5;
		cam(st, W(c, Math.sin(a) * 2.8, 1.45, Math.cos(a) * 2.8 + 0.2), W(c, 0, 1.4, 0), 40, 0, 0, T);
		const q = st.ov.P(V(...(W(c, 0, 1.45, 0) as [number, number, number])));
		if (pr(t * s, 0.25, 0.05) > 0 && t * s < 0.45) st.ov.sparks([q[0], q[1]], t * s - 0.25, {n: 10, seed: v});
		if (b.slow) st.ov.streaks(0, 0.2);
		chalk(st, b, T, h);
	},
	// большой мел на общем плане (числа, годы)
	ch: (b) => ({st, u, T}) => {
		const c = place(st, b, T); const v = b.v ?? 0;
		const h = hero(st, c, T, {clip: (v % 2) ? 'Idle_Loop' : 'Crouch_Idle_Loop', yaw: PI / 2 - 0.8, face: {...F(b.fc ?? 'calm'), blink: blink(T)}});
		if (b.o) opp(st, b, c, T, {dx: 0.6});
		const a = -0.6 + v * 0.8;
		cam(st, l3(W(c, Math.sin(a) * 6, 1.0, Math.cos(a) * 6), W(c, Math.sin(a) * 5.2, 1.5, Math.cos(a) * 5.2), eIO(u)), W(c, -0.3, 1.0, 0), 40, 0, 0, T);
		if (b.ch) { const left = st.ov.P(h.headPos())[0] > 960; const n = b.ch.length; ctext(st, b.ch, left ? 560 : 1360, 420, n <= 5 ? 230 : n <= 10 ? 170 : 124, back(pr(T, b.ca ?? b.t + 0.15, 0.3)), {rot: left ? 0.05 : -0.05}); }
	},
	// лаборатория: общий план (капсула, учёный, директор)
	lw: (b) => ({st, t, u, T}) => {
		const c = place(st, b, T); const L = c.L; const v = b.v ?? 0;
		const inPod = b.o === 'pod' || b.o === 'open';
		const h = inPod ? put(st, 'you', L.w(POD[0], 0.7, POD[1]), {clip: 'Idle_Loop', ct: T * 0.4, yaw: 0, face: {...F(b.fc ?? 'calm'), eye: b.o === 'pod' ? 'closed' : undefined}})
			: put(st, 'you', L.w(POD[0] + 1.4, 0, POD[1] + 1.8), {clip: 'Idle_Loop', ct: T, yaw: yawTo([1.4, 1.8], [-1.9, 1.0]), face: {...F(b.fc ?? 'determined'), blink: blink(T)}});
		lit(h);
		const talkD = (v % 2) === 0;
		put(st, 'doc', L.w(1.9 + (inPod ? 0 : 0.6), 0, 0.5 + (inPod ? 0 : 1.3)), {clip: talkD ? 'Idle_Talking_Loop' : 'Idle_FoldArms_Loop', ct: T + 0.7, yaw: inPod ? yawTo([1.9, 0.5], [POD[0], POD[1]]) : yawTo([2.5, 1.8], [1.4, 1.8]), face: {...F(b.ofc ?? 'calm'), talk: talkD ? 0.6 : 0, blink: blink(T, 1.3)}});
		put(st, 'prof', L.w(-1.9, 0, 1.0), {clip: talkD ? 'Idle_Loop' : 'Idle_Talking_Loop', ct: T, yaw: yawTo([-1.9, 1.0], inPod ? [POD[0], POD[1]] : [1.4, 1.8]), face: {...FACES.calm, talk: talkD ? 0 : 0.6, blink: blink(T)}});
		const a = -0.5 + (v % 4) * 0.33;
		cam(st, l3(L.w(Math.sin(a) * 6.2, 1.6, 5.6), L.w(Math.sin(a) * 5.6, 1.5, 5.0), eIO(u)), L.w(0.2, 1.3, 0.2), 40, 0, 0, T);
		void t; chalk(st, b, T, h);
	},
	// лаборатория: крупно говорящий (директор/учёный)
	lt: (b) => ({st, u, T}) => {
		const c = place(st, b, T); const L = c.L; const v = b.v ?? 0;
		const who = b.o === 'prof' ? 'prof' : 'doc';
		const p = who === 'doc' ? [2.2, 1.6] : [-1.6, 1.6];
		put(st, 'you', L.w(POD[0] + 0.2, 0, POD[1] + 2.8), {clip: 'Idle_Loop', ct: T, yaw: yawTo([0.2, 2.8], p), face: {...FACES.calm}});
		const s = put(st, who, L.w(p[0], 0, p[1]), {clip: 'Idle_Talking_Loop', ct: T + 0.3, yaw: yawTo(p, [0.2, 2.8]) , face: {...F(b.ofc ?? 'calm'), talk: 0.75, blink: blink(T, 1.1)}});
		lit(s);
		const sd = who === 'doc' ? -1 : 1;
		camFace(st, s, [0.55 * sd, 0.04, 1], 32, T, lerp(0.35, 0.39, eIO(u)), 0, 0.3 * sd);
		void v; chalk(st, b, T, s);
	},
	// капсула крупно: свечение, крышка, мел-отсчёт
	pd: (b) => ({st, u, T}) => {
		const c = place(st, b, T); const L = c.L; const v = b.v ?? 0;
		const h = put(st, 'you', L.w(POD[0], 0.7, POD[1]), {clip: 'Idle_Loop', ct: T * 0.4, yaw: 0, face: {...F(b.fc ?? 'calm'), blink: b.fc === 'closed' ? 0 : blink(T), eye: b.fc === 'closed' ? 'closed' : undefined}});
		camFace(st, h, [0.3 * side(v), 0.05, 1], 32, T, lerp(0.34, 0.39, eIO(u)), 0, -0.3 * side(v));
		chalk(st, b, T, h);
	},
	// медики проверяют героя после выхода: герой быстро бьёт по цели, врач и учёный смотрят
	ts: (b) => ({st, t, u, T}) => {
		const c = place(st, b, T); const L = c.L; const v = b.v ?? 0;
		const hp0 = [0.6, 2.2];
		const h = put(st, 'you', L.w(hp0[0], 0, hp0[1]), {clip: v % 2 ? PUN[v % 2] : 'Idle_Loop', ct: v % 2 ? 0.2 + (t % 0.7) * 1.2 : T, yaw: PI / 2, face: {...F(b.fc ?? 'calm'), blink: blink(T)}});
		lit(h);
		put(st, 'doc', L.w(2.6, 0, 2.6), {clip: 'Idle_FoldArms_Loop', ct: T, yaw: yawTo([2.6, 2.6], hp0), face: {...F(b.ofc ?? 'shocked'), blink: blink(T, 1)}});
		put(st, 'prof', L.w(-1.4, 0, 2.8), {clip: 'Idle_Talking_Loop', ct: T, yaw: yawTo([-1.4, 2.8], hp0), face: {...FACES.happy, talk: 0.5, blink: blink(T)}});
		put(st, 'c3', L.w(1.8, 0, 3.6), {clip: 'Idle_Loop', ct: T + 1, yaw: yawTo([1.8, 3.6], hp0), face: {...FACES.calm}});
		const a = 0.3 * side(v) + 0.2 * u;
		cam(st, L.w(0.6 + Math.sin(a) * 4.6, 1.5, 2.2 + Math.cos(a) * 4.6), L.w(0.8, 1.2, 2.4), 40, 0, 0, T);
		chalk(st, b, T, h);
	},
	// медсестра тянется к плечу — герой рефлекторно отшатывается
	ns: (b) => ({st, t, u, T}) => {
		const c = place(st, b, T); const L = c.L;
		const back_ = eOut(pr(t, 0.5, 0.3));
		const h = put(st, 'you', L.w(0.6 - 0.5 * back_, 0, 2.2), {clip: 'Idle_Loop', ct: T, yaw: PI / 2 + 0.3, face: t > 0.5 ? {...FACES.shocked} : {...FACES.calm, blink: blink(T)}, pre: (ch: Char) => { ch.play('Idle_Loop', T, 'Punch_Enter', 0.2, 0.7 * back_); }});
		lit(h);
		put(st, 'c3', L.w(1.5, 0, 2.3), {clip: 'Idle_Loop', ct: T, yaw: -PI / 2, face: t > 0.6 ? {...FACES.scared} : {...FACES.calm}, pre: (ch: Char) => { if (t < 0.6) ch.arm('R', V(-1, 0.1, 0.1)); }});
		cam(st, l3(L.w(1.0, 1.45, 4.6), L.w(0.9, 1.4, 4.2), eIO(u)), L.w(1.0, 1.35, 2.2), 40, 0, t > 0.5 ? 0.03 * Math.exp(-(t - 0.5) * 6) : 0, T);
		if (t > 0.55) { const q = st.ov.P(h.headPos()); st.ov.shockMarks(q[0] - 70, q[1] - 160, 100, {n: 3}); }
		chalk(st, b, T, h);
	},
	// «запись»: соперник Маркус тренируется во дворе, в меловой рамке экрана
	vd: (b) => ({st, t, u, T}) => {
		const c = place(st, b, T); const v = b.v ?? 0;
		const r = put(st, 'rival', opos(c), {clip: PUN[Math.floor(t / 0.5) % 2], ct: (t % 0.5) * 1.8, yaw: -PI / 2 + 0.5, face: {...FACES.determined, blink: 0}});
		lit(r);
		const hp = r.headPos();
		cam(st, [hp.x - 2.0, hp.y - 0.3, hp.z + 2.2 + 0.3 * u], [hp.x, hp.y - 0.4, hp.z], 40, 0, 0, T);
		const m = 70; st.ov.chalk([[m, m], [1920 - m, m], [1920 - m, 1080 - m], [m, 1080 - m], [m, m]], 1, {w: 10});
		ctext(st, 'REC', 260, 150, 112, 1, {rot: -0.03});
		void v; chalk(st, b, T);
	},
	// трибуны: зрители, кричат
	cr: (b) => ({st, u, T}) => {
		const c = place(st, b, T); const v = b.v ?? 0;
		const a = (v % 4) * (PI / 2) + 0.3, R = 6.5;
		const hcs = hero(st, c, T); void hcs; opp(st, b, c, T);
		cam(st, l3(W(c, Math.sin(a) * R, 1.6, Math.cos(a) * R), W(c, Math.sin(a) * (R - 0.4), 2.0, Math.cos(a) * (R - 0.4)), eIO(u)), W(c, Math.sin(a) * 16, 3.2, Math.cos(a) * 16), 44, 0, 0, T);
		chalk(st, b, T);
	},
	// руки героя (смотрит на ладони)
	hd: (b) => ({st, u, T}) => {
		const c = place(st, b, T);
		const h = hero(st, c, T, {yaw: 0, face: {...F(b.fc ?? 'worried'), look: [0, -0.6], blink: blink(T)}, pre: (ch: Char) => { const q = ch.root.quaternion; ch.arm('R', V(-0.2, -0.3, 1).applyQuaternion(q), V(0.1, 0.4, 1).applyQuaternion(q)); ch.arm('L', V(0.2, -0.3, 1).applyQuaternion(q), V(-0.1, 0.4, 1).applyQuaternion(q)); }, turn: [-0.5, 0, 0]});
		const hp = h.headPos();
		cam(st, [hp.x + 0.35, hp.y + 0.25, hp.z + lerp(1.5, 1.3, u)], [hp.x, hp.y - 0.5, hp.z + 0.35], 36, 0, 0, T);
		chalk(st, b, T, h);
	},
};

const B = BEATS as Beat[];
const shots: Shot[] = B.map((b) => ({a: b.t, f: (TPL[b.k] ?? TPL.fw)(b)}));
export const actShots: Shot[] = shots.map(driftWrap({}, {})).map(qaWrap);
void eIn; void THREE;
