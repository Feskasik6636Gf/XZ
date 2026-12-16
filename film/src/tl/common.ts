import * as THREE from 'three';
import {Stage, BLD, ROOM} from '../engine/stage';
import {V, clamp, lerp, eOut, eIn, eIO, back, rnd} from '../engine/core';
import {Char, Face} from '../engine/char';

// длительность фильма — DUR в src/film/film.ts
export type C = {st: Stage; t: number; d: number; u: number; T: number};
export type Tr = 'whipL' | 'whipR' | 'whipU' | 'whipD' | 'flash' | 'zoom';
export type Shot = {a: number; in?: Tr; f: (c: C) => void};

// ---------- helpers ----------
export const PI = Math.PI;
export const m3 = (a: number[], b: number[], u: number) => [lerp(a[0], b[0], u), lerp(a[1], b[1], u), lerp(a[2], b[2], u)];
export const pr = (t: number, a: number, d: number) => clamp((t - a) / d);
export const ry = (x: number, y: number, z: number, yaw: number) => V(x, y, z).applyAxisAngle(V(0, 1, 0), yaw);
export const gauss = (x: number, s: number) => Math.exp(-(x * x) / (s * s));
export function cam(st: Stage, p: number[], l: number[], fov = 35, roll = 0, sh = 0, T = 0) {
	const sx = sh ? Math.sin(T * 61) * sh : 0, sy = sh ? Math.cos(T * 47) * sh : 0;
	// r2: slow handheld float on every shot (no frozen frames, livelier image); amplitude follows distance and lens
	const d = Math.hypot(p[0] - l[0], p[1] - l[1], p[2] - l[2]), k = 0.007 * d * Math.min(1, 40 / Math.max(fov, 8));
	const hx = (Math.sin(T * 0.83) + 0.45 * Math.sin(T * 2.17 + 1.3)) * k, hy = (Math.sin(T * 1.07 + 0.7) + 0.4 * Math.sin(T * 2.71)) * k * 0.6, hz = Math.sin(T * 0.61 + 2.1) * k * 0.8;
	st.camera(V(p[0] + sx + hx, p[1] + sy + hy, p[2] + hz), V(l[0] + sx * 0.4 + hx * 0.25, l[1] + sy * 0.4 + hy * 0.25, l[2] + hz * 0.25), fov, roll);
}
export type PO = {clip?: string; ct?: number; yaw?: number; s?: number; wide?: number; face?: Partial<Face>; head?: number; turn?: number[]; pre?: (c: Char) => void; rx?: number};
export function put(st: Stage, id: string, p: number[], o: PO = {}) {
	const c = st.chars[id];
	c.play(o.clip ?? (c.lib === 'ual1' ? 'Idle_Loop' : 'Idle_FoldArms_Loop'), o.ct ?? 0);
	c.place(p[0], p[1], p[2], o.yaw ?? 0, o.s ?? 1, o.wide ?? 1);
	if (o.rx) c.root.rotation.x = o.rx;
	if (o.pre) o.pre(c);
	if (o.turn) c.headTurn.set(o.turn[0], o.turn[1], o.turn[2] ?? 0);
	c.setFace(o.face ?? {}); c.sync(o.head ?? 1);
	return c;
}
export function reach(c: Char, y: number, side: 'L' | 'R' | 'both' = 'R', head = 1) {
	const h = side === 'both' ? (c.handPos('L').y + c.handPos('R').y) / 2 : c.handPos(side).y;
	c.root.position.y += y - h; c.sync(head); return c.root.position.y;
}
export function ball(st: Stage, p: number[] | THREE.Vector3, spin = 0, sc = 1) {
	st.ball.visible = true; if (Array.isArray(p)) st.ball.position.set(p[0], p[1], p[2]); else st.ball.position.copy(p);
	st.ballSpin.rotation.set(spin, spin * 0.35, 0); st.ball.scale.setScalar(sc);
}
export const holdPre = (yaw: number) => (c: Char) => { c.arm('R', ry(-0.3, -0.7, 0.62, yaw), ry(0.32, 0.0, 0.95, yaw)); c.arm('L', ry(0.3, -0.7, 0.62, yaw), ry(-0.32, 0.0, 0.95, yaw)); };
export const upPre = (yaw: number, spread = 0.1) => (c: Char) => { c.arm('R', ry(-spread, 1, 0.08, yaw)); c.arm('L', ry(spread, 1, 0.08, yaw)); };
export function ballInHands(st: Stage, c: Char, yaw: number, spin = 0) { const a = c.handPos('L').add(c.handPos('R')).multiplyScalar(0.5).add(ry(0, 0.02, 0.1, yaw)); ball(st, a, spin); }
export const P2 = (st: Stage, p: number[]): [number, number] => { const q = st.ov.P(V(p[0], p[1], p[2])); return [q[0], q[1]]; };
export function wline(st: Stage, pts: number[][], prog: number, o: any = {}) { st.ov.chalk(pts.map((p) => P2(st, p)), prog, o); }
export function wtext(st: Stage, s: string, p: number[], size: number, o: any = {}) { const q = P2(st, p); st.ov.text(s, q[0] + (o.dx ?? 0), q[1] + (o.dy ?? 0), size, {stroke: '#17132a', sw: size * 0.13, ...o}); }
export const INK = '#17132a';
export function stext(st: Stage, s: string, x: number, y: number, size: number, o: any = {}) { st.ov.text(s, x, y, size, {stroke: INK, sw: size * 0.13, ...o}); }
export function bracket(st: Stage, a: number[], b: number[], prog: number, label: string, o: {size?: number; dx?: number; dy?: number; w?: number; color?: string; lp?: number} = {}) {
	const A = P2(st, a), B = P2(st, b); const w = o.w ?? 7;
	st.ov.chalk([A, B], prog, {w, color: o.color, seed: 3});
	if (prog > 0.1) st.ov.chalk([[A[0] - 20, A[1]], [A[0] + 20, A[1]]], 1, {w, color: o.color, seed: 5});
	if (prog > 0.95) st.ov.chalk([[B[0] - 20, B[1]], [B[0] + 20, B[1]]], 1, {w, color: o.color, seed: 7});
	const lp = o.lp ?? 0.5;
	stext(st, label, lerp(A[0], B[0], lp) + (o.dx ?? 120), lerp(A[1], B[1], lp) + (o.dy ?? 0), o.size ?? 96, {prog: clamp((prog - 0.45) * 2.5), color: o.color});
}

// ---------- world constants ----------
export const RY = BLD.h + 0.5;                 // roof top
export const FZ = BLD.z - BLD.depth / 2;       // facade plane
export const Y0 = [0.3, 0, 8.4];               // you, present
export const G0 = [0.2, 0, 11.0];              // the giant
export const GS = 1.22, GW = 1.18;
export const KS = 0.84, KH = 1.12;             // you at 13
export const TS = 1.06, TW = 1.12;             // Shkaf at 13
export const F5 = 4 * BLD.floorH, F9 = 8 * BLD.floorH;
export const CR = [[-6.4, 7.4], [-6.7, 9.0], [-6.3, 10.6], [-6.6, 12.2], [6.4, 7.8], [6.7, 9.4], [6.3, 11.0], [6.6, 12.6]];
export function crowd(st: Stage, T: number, mood: 'cheer' | 'shock' | 'idle') {
	CR.forEach(([x, z], i) => {
		const id = 'c' + (i + 1); const c = st.chars[id]; const u1 = c.lib === 'ual1'; const yaw = x < 0 ? PI / 2 : -PI / 2; const s = 0.93 + rnd(i) * 0.12;
		// r7: a skirt is a rigid cone — the dance clip's lifted thigh poked through it (the "skin patch" on the skirt at 4.0-4.8): skirt wearers hop on straight legs
		const lk: any = (c as any).look; const skirt = /skirt/.test(lk?.outfit?.bottom ?? '') || /skirt/.test(lk?.bottom ?? '');
		const legsDown = skirt ? (ch: Char) => { const q = ch.root.quaternion; ch.leg('L', V(0.05, -1, 0.02).applyQuaternion(q), V(0.04, -1, -0.02).applyQuaternion(q)); ch.leg('R', V(-0.05, -1, 0.02).applyQuaternion(q), V(-0.04, -1, -0.02).applyQuaternion(q)); } : undefined;
		if (mood === 'cheer') put(st, id, [x, Math.abs(Math.sin(T * 9 + i * 1.7)) * 0.14, z], {clip: u1 ? 'Dance_Loop' : 'Yes', ct: T * 1.3 + i, yaw, s, face: {mouth: i % 2 ? 'laugh' : 'grin', eye: 'happy'}, pre: legsDown});
		else if (mood === 'shock') put(st, id, [x, 0, z], {ct: i, yaw, s, face: {eye: 'wide', mouth: 'o', brow: 1, browY: 1}, turn: [-0.8, 0]});
		else put(st, id, [x, 0, z], {ct: T + i, yaw, s, face: {mouth: 'smile'}});
	});
}
export const giantIdle = (st: Stage, T: number, face: Partial<Face> = {brow: -1, mouth: 'grin'}, turn?: number[]) => put(st, 'giant', G0, {ct: T, yaw: PI, s: GS, wide: GW, face, turn});
export const youHold = (st: Stage, T: number, face: Partial<Face> = {brow: -0.7}, spin = 0) => { const c = put(st, 'you', Y0, {ct: T, pre: holdPre(0), face}); ballInHands(st, c, 0, spin); return c; };
// roof
export const YR = [1.5, RY + 0.7, FZ + 0.02];
export const youRoof = (st: Stage, T: number, face: Partial<Face> = {}, pre?: (c: Char) => void, turn?: number[]) => put(st, 'you', YR, {ct: T, yaw: PI, face, pre, turn});
// flashback
export const K0 = [0.3, 0, 10.6];
export const kidsPos = [[-3.6, 10.6], [-2.9, 9.8], [-4.4, 10.1]];
export function kids(st: Stage, T: number, laugh = true, yaw = 1.3) {
	['kidA', 'kidB', 'kidC'].forEach((id, i) => {
		const [x, z] = kidsPos[i]; const bob = laugh ? Math.abs(Math.sin(T * 13 + i * 2)) * 0.06 : 0;
		put(st, id, [x, bob, z], {clip: id === 'kidB' ? 'Idle_Talking_Loop' : id === 'kidC' ? 'Yes' : 'Idle_FoldArms_Loop', ct: T * 1.4 + i, yaw: yaw + (i - 1) * 0.15, s: 0.8, head: 1.1,
			pre: id === 'kidA' && laugh ? (c) => c.arm('R', ry(-0.25, 0.15, 1, yaw)) : undefined,
			face: laugh ? {mouth: 'laugh', eye: 'happy', browY: 0.4} : {mouth: 'smile'}});
	});
}
export const signAt = (st: Stage, s: string) => st.setSign(s, V(9.25, 1.9, 10.8), -PI / 2, 1.5);
export const netY = (st: Stage) => st.rimPos.y - 0.5;
export function kidJump(st: Stage, ph: number, h: number, face: Partial<Face>, yaw = 0, pos = K0, arm = false) {
	// ph 0..1: crouch, air, land
	const o: PO = {yaw, s: KS, head: KH, face};
	if (ph < 0.32) return put(st, 'you', pos, {...o, clip: 'Jump_Start', ct: (ph / 0.32) * 0.3});
	if (ph < 0.74) { const v = (ph - 0.32) / 0.42; return put(st, 'you', [pos[0], h * 4 * v * (1 - v), pos[2]], {...o, clip: 'Jump_Loop', ct: v * 0.6, pre: arm ? (c) => c.arm('R', ry(-0.05, 1, 0.12, yaw)) : undefined}); }
	return put(st, 'you', pos, {...o, clip: 'Jump_Land', ct: ((ph - 0.74) / 0.26) * 0.6});
}
export function roomKid(st: Stage, yMark: number, xMark: number, face: Partial<Face> = {brow: -0.3}) {
	const base = [ROOM.x - 0.36, 0, -1.2];
	return put(st, 'you', base, {yaw: PI, s: KS, head: KH, face, ct: 0.3, pre: (c) => { const d = V(ROOM.x + xMark - (base[0] + 0.17), yMark + 0.1 - 1.22, -1.58 - base[2]); c.arm('R', d, d); }});
}
export function sparkle(st: Stage, p: [number, number], r: number, prog: number, n = 8, seed = 1) {
	for (let i = 0; i < n; i++) { const a = (i / n) * PI * 2 + seed; st.ov.chalk([[p[0] + Math.cos(a) * r * 0.45, p[1] + Math.sin(a) * r * 0.45], [p[0] + Math.cos(a) * r * (0.9 + (i % 2) * 0.35), p[1] + Math.sin(a) * r * (0.9 + (i % 2) * 0.35)]], prog, {w: 7, seed: seed + i}); }
}

// ---------- shots ----------
export {THREE, Stage, BLD, ROOM, V, clamp, lerp, eOut, eIn, eIO, back, rnd, Char};
export type {Face};
