// Акт 3 (33.4 – 62.7 с): река и трасса Echo. Яркий солнечный день. Трасса вдоль +x, река — к +z, набережная — к −z.
import * as THREE from 'three';
import type {Shot} from './common';
import {put, pr, stext, P2, ry, bracket} from './common';
import {cam, driftWrap, freeze} from './drift';
import {qaWrap} from './qa';
import {V, clamp, lerp, eOut, eIO, eIn} from '../engine/core';
import {FACES} from '../engine/face';
import type {Stage} from '../engine/stage';
import {impactSeq} from '../engine/fx';
import {useTrail, TL} from '../film/sets/trail';
import {cash, dog, gull, press} from '../film/props';
import {keepHead} from '../kit/frame';
import {frameHead} from './framehead';
import {at, cut, end} from '../kit/words';

type L = ReturnType<typeof useTrail>;
const PI = Math.PI;
const SUN = {haze: 0.32, hazeColor: '#cfe8ff'};
/** бегунья трусцой по трассе 3 м/с; её эхо отстаёт, потом догоняет и обгоняет */
const J0 = -6, JS = cut('run');
/** r3: the dog breaks the ribbon right as «Everybody's» starts, so «just ran through» is already true */
const TB = at('dog', 2) + 0.15; // r4: the break happens inside 28b, so it is seen
const dogX = (T: number) => TL.startX + 0.4 + (T - TB) * 6.0;
function soft(m: THREE.Mesh, amp: number, T: number, ph: number, fixedTop: boolean) {
	const a = (m.geometry as THREE.BufferGeometry).attributes.position as THREE.BufferAttribute; const n = a.count, len = 1.85;
	for (let i = 0; i < n; i++) { const y = a.getY(i); const f = fixedTop ? (len / 2 - y) / len : (y + len / 2) / len; a.setZ(i, amp * f * f * Math.sin(y * 7 + T * 19 + ph)); }
	a.needsUpdate = true;
}
function ribbon(L: L, T: number) {
	const rL = (L.parts as any).ribL as THREE.Mesh, rR = (L.parts as any).ribR as THREE.Mesh;
	const k = clamp((T - TB) / 0.45);
	if (T <= TB) { soft(rL, 0.02, T, 0, true); soft(rR, 0.02, T, 1, false); return; }
	rL.position.set(TL.startX + 0.4 + 0.1 * k, 1.0 - 0.45 * k, -(TL.half + 0.35) / 2 - 0.35 * k); rL.rotation.set(-PI / 2 + k * 1.2, 0, 0); soft(rL, 0.06 + 0.12 * k, T, 0, true);
	const dx = dogX(T); rR.position.set(dx - 0.75, 0.82, 0.1); rR.rotation.set(-PI / 2 + 0.25 * Math.sin(T * 9), 0, PI / 2); rR.scale.set(2.6, 0.75, 1); soft(rR, 0.16, T, 1, false);
}
const jx = (T: number) => J0 + 3.0 * (T - JS);
const ex = (T: number) => { const d = T - at('remembers'); return d < 0 ? -99 : jx(T) - 3.2 + Math.max(0, d) * 0.85; };
/** светятся шапки столбиков позади бегущих (след «трасса запомнила») */
function glow(st: Stage, L: L, xs: number[]) {
	const caps = (L.parts as any).caps as THREE.Mesh[];
	for (const c of caps) {
		const x = c.position.x; if (x <= -12 || x >= 80) continue;
		let k = 0; for (const r of xs) { const d = r - x; if (d > -0.4 && d < 9) k = Math.max(k, d < 0.6 ? 1 : Math.exp(-(d - 0.6) * 0.35)); }
		(c.material as THREE.MeshBasicMaterial).color.set(k > 0.02 ? new THREE.Color('#8fdcef').lerp(new THREE.Color('#ffffff'), k) : '#8fdcef');
		c.scale.setScalar(1 + 0.5 * k);
	}
}
/** части локации, которые шоты двигают: вернуть в исходное (кадры рендерятся в любом порядке) */
function useT(st: Stage, T: number) {
	const L = useTrail(st, T); const p = L.parts as any;
	for (const c of p.caps as THREE.Mesh[]) { if (c.position.x > -12 && c.position.x < 80) (c.material as THREE.MeshBasicMaterial).color.set('#8fdcef'); c.scale.setScalar(1); }
	p.ribL.position.set(TL.startX + 0.4, 1.0, -(TL.half + 0.35) / 2); p.ribL.rotation.set(-PI / 2, 0, 0); p.ribL.visible = true; p.ribR.visible = true; p.ribR.scale.set(1, 1, 1); soft(p.ribL, 0.02, T, 0, true); soft(p.ribR, 0.02, T, 1, false);
	p.ribR.position.set(TL.startX + 0.4, 1.0, (TL.half + 0.35) / 2); p.ribR.rotation.set(-PI / 2, 0, 0);
	p.check.rotation.set(0, 0, 0); p.check.position.set(-4.0, 1.75, -5.6); p.check.scale.setScalar(1);
	return L;
}
function jogger(st: Stage, L: L, T: number, face: any = FACES.determined) {
	const x = jx(T); return put(st, 'jogger', L.w(x, 0, -0.35), {clip: 'Jog_Fwd_Loop', ct: (x - J0) / 3, yaw: PI / 2, face});
}
function echo(st: Stage, L: L, T: number, face: any = FACES.smug) {
	const x = ex(T); if (x < -50) return null;
	return put(st, 'joggerE', L.w(x, 0, 0.5), {clip: 'Jog_Fwd_Loop', ct: (x - J0) / 3 + 0.3, yaw: PI / 2, face});
}
// старт: сцена с женщиной в серебряной куртке, репортёры, чек
const REP: [string, number, number, number, string][] = [['rep1', -6.1, -1.3, PI - 0.15, 'Idle_Talking_Loop'], ['rep2', -4.6, -0.7, PI + 0.1, 'Idle_TalkingPhone_Loop'], ['rep3', -3.2, -1.5, PI + 0.35, 'Idle_Loop']];
function reporters(st: Stage, L: L, T: number, look = 0) {
	REP.forEach(([id, x, z, yaw, clip], i) => {
		const f: any = look > 0 ? {...FACES.shocked, eye: 'wide', mouth: 'o', jaw: 0.4, look: [-0.6, 0]} :
			i === 0 ? {eye: 'happy', mouth: 'flat', talk: 0.5 + 0.5 * Math.sin(T * 14)} : i === 1 ? {...FACES.laugh, talk: 0.5 + 0.5 * Math.sin(T * 17)} : {eye: 'sleepy', mouth: 'o', jaw: 0.5 + 0.3 * Math.sin(T * 2)};
		const y = yaw - (PI / 2 + 0.25) * look + 0.15 * i * look;
		const c = put(st, id, L.w(x, 0, z), {clip: look > 0.5 || i !== 1 ? 'Idle_Loop' : clip, ct: T + i, yaw: y, face: f, turn: [0, -0.5 * look, 0],
			pre: (ch: any) => { // r3: each reporter holds their kit: mic held out, notepad and pen, TV camera on the shoulder
				ch.bend(/^spine_0[23]$/, [0.12, -0.08, 0.04][i] * (1 - look), 0, [0.05, -0.1, 0.12][i] * (1 - look)); // r4: lean in / lean back / slouch
				if (i === 0) { ch.arm('R', ry(-0.3, -0.2, 0.9, y), ry(-0.1, 0.55, 0.8, y)); ch.hand('R', 'grip'); }
				if (i === 1) { ch.arm('L', ry(0.35, -0.6, 0.7, y), ry(0.1, 0.35, 0.93, y)); ch.hand('L', 'grip'); }
				if (i === 2) { ch.arm('R', ry(-0.55, 0.55, 0.35, y), ry(0.25, 0.2, 0.95, y)); ch.arm('L', ry(0.2, -0.4, 0.85, y), ry(-0.35, 0.25, 0.9, y)); ch.hand('R', 'grip'); ch.hand('L', 'grip'); }
			}});
		if (i === 0) { const h = c.handPos('R'); press(st, 0, [h.x, h.y - 0.05, h.z], y, 0.25 * Math.sin(T * 3)); }
		if (i === 1) { const h = c.handPos('L'); press(st, 1, [h.x, h.y + 0.04, h.z], y + PI / 2 - 0.3, 0.3); }
		if (i === 2) { const hp = c.headPos(); const o = ry(-0.2, -0.17, 0.12, y); press(st, 2, [hp.x + o.x, hp.y + o.y, hp.z + o.z], y - PI / 2); }
	});
}
function silver(st: Stage, L: L, T: number, mode: 'wave' | 'check', face?: any) {
	const yaw = 0.25;
	return put(st, 'silver', L.w(-5.9, 0.52, -6.4), {clip: 'Idle_Loop', ct: T, yaw,
		face: face ?? {...FACES.happy, mouth: 'shout', jaw: 0.3, talk: 0.5 + 0.5 * Math.sin(T * 16), brow: 0.4},
		pre: (c: any) => {
			if (mode === 'wave') { const w = 0.5 + 0.5 * Math.sin(T * 9); c.arm('R', ry(-0.8, 0.55, 0.2, yaw), ry(-0.2 - 0.45 * w, 0.95, 0.15, yaw)); c.arm('L', ry(0.8, 0.55, 0.2, yaw), ry(0.2 + 0.45 * (1 - w), 0.95, 0.15, yaw)); c.hand('R', 'open'); c.hand('L', 'open'); }
			else { c.arm('R', ry(-0.2, 0.42, 0.88, yaw), ry(0.05, 0.5, 0.86, yaw)); c.arm('L', ry(0.35, 0.3, 0.88, yaw), ry(0.25, 0.5, 0.83, yaw)); c.hand('R', 'grip'); c.hand('L', 'grip'); c.bend(/^spine_0[123]$/, -0.08, 0, 0.1 * Math.sin(T * 5)); }
		}});
}
function check(L: L, T: number, wob = 0, sc = 1) {
	const g = (L.parts as any).check as THREE.Group; g.scale.setScalar(sc); g.rotation.set(0, 0.25, wob * Math.sin(T * 5.5) * 0.12); g.position.y = 1.75 + wob * Math.sin(T * 7) * 0.04;
}

const shots: Shot[] = [
	// 19. «You take the money down to the river»: r4 — starts after the WIN hit's aftermath (J-cut over «You»), whip in
	{a: 33.6, in: 'whipR', f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...SUN, az: -40, focus: V(1576, 0, -8)});
		const L = useT(st, T);
		const z = -10.4 + (t + 0.15) * 2.6; const y = Math.max(0, 3 - (z - (TL.wall + 0.15)) / 0.3 * 0.25);
		const c = put(st, 'kid', L.w(TL.stairX, y, z), {clip: 'Jog_Fwd_Loop', ct: t * 1.1, yaw: 0, face: {...FACES.determined, sweat: 1, wobT: T}, pre: (ch: any) => { ch.hand('R', 'fist'); }});
		for (let i = 0; i < 3; i++) { const k = clamp((t - 0.2 - i * 0.15) / 1.1); gull(st, L.w(TL.stairX + (i === 1 ? 2.2 : (i - 1) * 1.8) + k * (i === 1 ? 2.5 : (i - 1) * 2.5), 0.3 + k * (3 + i), -12.5 - k * 2.5), PI + (i - 1) * 0.6, T * (k > 0 ? 24 : 0), 1.1); }
		cam(st, L.w(TL.stairX + 2.4, 0.5, lerp(-3.4, -3.8, u)), L.w(TL.stairX, Math.max(1.0, y + 0.9), z), 46, 0, 0.003, T);
		keepHead(st, c, 0.1);
	}},
	// 20a. «where a company called Echo»: high wide: the trail along the river, the ECHO board, the boat, ducks
	{a: cut('where'), f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...SUN, az: -60, focus: V(1605, 0, -2)});
		const L = useT(st, T);
		const kx = -1.0 + t * 3.0;
		put(st, 'kid', L.w(kx, 0, -0.4), {clip: 'Jog_Fwd_Loop', ct: (kx + 1) / 3, yaw: PI / 2, face: FACES.happy});
		const jx2 = 16 - t * 3.0;
		put(st, 'jogger', L.w(jx2, 0, 0.5), {clip: 'Jog_Fwd_Loop', ct: (16 - jx2) / 3, yaw: -PI / 2, face: FACES.determined});
		cam(st, L.w(lerp(12, 10.2, eIO(u)), lerp(7.5, 5.8, u), 11), L.w(kx + 2.5, 1.0, -1.5), 42, 0, 0, T);
	}},
	// 20a2. «has just built»: r4 — low by the railing: ducks paddle in the foreground water, the boat drifts behind, the hero jogs past
	{a: 36.35, f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...SUN, az: 150, focus: V(1603, 0, 4)});
		const L = useT(st, T);
		const kx = 2.75 + t * 3.0;
		const c = put(st, 'kid', L.w(kx, 0, -0.4), {clip: 'Jog_Fwd_Loop', ct: (kx + 1) / 3, yaw: PI / 2, face: {...FACES.happy, look: [0.4, 0]}, turn: [0, 0.3, 0]});
		cam(st, L.w(lerp(1.0, 2.2, eIO(u)), 0.55, lerp(7.2, 6.9, u)), L.w(lerp(4.6, 6.2, eIO(u)), 0.9, -0.6), 40, 0, 0, T);
		keepHead(st, c, 0.12);
		const g = P2(st, L.w(kx, 2.0, -0.4));
		stext(st, 'JUST BUILT', g[0] + 260, 200, 96, {prog: eOut(pr(T, at('built') - 0.1, 0.25)), rot: -0.05, color: '#7ff0ff'});
	}},
	// 20b. «the most expensive»: crane down along the trail, chalk «$$$»
	{a: at('the', 13) - 0.05, f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...SUN, az: -100, focus: V(1610, 0, 0)});
		const L = useT(st, T);
		const jx3 = 15 - t * 3.0;
		put(st, 'jogger', L.w(jx3, 0, 0.45), {clip: 'Jog_Fwd_Loop', ct: (15 - jx3) / 3 + 0.4, yaw: -PI / 2, face: FACES.happy});
		glow(st, L, [jx3]);
		cam(st, L.w(lerp(-3, 2, eIO(u)), lerp(6.5, 2.4, eIO(u)), 6.5), L.w(14, 0.6, -1.0), 44, 0, 0, T);
		const p = eOut(pr(T, at('expensive') - 0.1, 0.3));
		stext(st, '$$$', 1330, 260, 180, {prog: p, color: '#9ef08a', rot: -0.06});
	}},
	// 20b2. «running trail on Earth»: r4 — worm's-eye: the hero leaps right over the lens against a huge sky, «ON EARTH»
	{a: 38.55, f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...SUN, az: -20, focus: V(1612, 0, 0)});
		const L = useT(st, T);
		const kx = 10.0 + t * 3.4;
		const hop = Math.max(0, Math.sin(clamp((t - 0.3) / 0.6) * PI)) * 0.7;
		const c = put(st, 'kid', L.w(kx, hop, -0.1), {clip: 'Jog_Fwd_Loop', ct: (kx - 8.5) / 3, yaw: PI / 2, face: {...FACES.happy, eye: 'star', mouth: 'smile_open'},
			pre: (ch: any) => { if (hop > 0.05) { ch.arm('R', ry(-0.7, 0.5, 0.2, PI / 2), ry(-0.6, 0.75, 0.15, PI / 2)); ch.arm('L', ry(0.7, 0.5, 0.2, PI / 2), ry(0.6, 0.75, 0.15, PI / 2)); ch.hand('R', 'open'); ch.hand('L', 'open'); } }});
		cam(st, L.w(14.4, 0.2, 0.9), L.w(lerp(11.4, 12.8, u), 1.7, -0.3), 50, 0, 0, T);
		void c;
		stext(st, 'ON EARTH', 1300, 300, 130, {prog: eOut(pr(T, at('earth') - 0.1, 0.25)), rot: -0.04});
	}},
	// 21a. «Five kilometers»: low run over the black rubber, bracket «5 KM» high above the ground
	{a: cut('five', 2), f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...SUN, az: 80, focus: V(1612, 0, 0)});
		const L = useT(st, T);
		const x = 4 + t * 4, kx = 8.5 + t * 3.0;
		put(st, 'kid', L.w(kx, 0, -0.1), {clip: 'Jog_Fwd_Loop', ct: (kx - 8.5) / 3, yaw: PI / 2, face: {...FACES.happy, eye: 'wide'}});
		cam(st, L.w(x, 0.7, 0.6), L.w(x + 12, 0.75, -0.2), 52, 0, 0.002, T);
		keepHead(st, st.chars.kid, 0.06);
		bracket(st, L.w(x + 3, 2.6, -1.2), L.w(x + 40, 2.6, -1.2), eOut(pr(t, 0.1, 0.4)), '5 KM', {dy: -90, dx: 0, size: 120});
	}},
	// 21a2. «of black rubber»: r4 — macro at ground level: his sneakers slap the jet-black rubber, a little dust kicks up
	{a: at('black') - 0.1, f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...SUN, az: 100, focus: V(1615, 0, 0)});
		const L = useT(st, T);
		const kx = 12.0 + t * 3.0;
		put(st, 'kid', L.w(kx, 0, -0.1), {clip: 'Jog_Fwd_Loop', ct: (kx - 8.5) / 3, yaw: PI / 2, face: FACES.happy});
		cam(st, L.w(kx + 2.6, 0.12, 0.55), L.w(kx, 0.3, -0.1), 32, 0, 0.002, T);
		st.ov.dust(L.v(kx, 0, -0.1), (t * 2.5) % 0.6, {n: 6, radius: 0.35, size: 0.06, life: 0.6, seed: 40 + Math.floor(t * 2.5), color: '#d8d4e4'});
		stext(st, 'BLACK RUBBER', 1260, 250, 110, {prog: eOut(pr(T, at('black') - 0.05, 0.25)), rot: -0.04});
	}},
	// 21b. «lined on both sides»: the camera runs ahead of him looking back, posts streaming past
	{a: at('lined') - 0.05, f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...SUN, az: 120, focus: V(1615, 0, 1.9)});
		const L = useT(st, T);
		const x = 10 + t * 2.2, kx = x + 4.2;
		put(st, 'kid', L.w(kx, 0, 0.6), {clip: 'Jog_Fwd_Loop', ct: (kx - 14.2) / 3, yaw: PI / 2, face: {...FACES.happy, eye: 'star', mouth: 'smile_open'}, turn: [0, 0.35, 0]});
		glow(st, L, [kx]);
		cam(st, L.w(kx + 3.4, 1.05, 2.9), L.w(kx - 0.4, 0.95, 0.9), 42, 0.03, 0, T);
		keepHead(st, st.chars.kid, 0.06);
	}},
	// 21b2. «with little glass posts»: r4 — close on one glass post; it lights up as he runs past behind it, «GLASS»
	{a: at('little') - 0.05, f: ({st, t, u, T}) => {
		st.lightShot('break_close', {...SUN, az: 60, focus: V(1620, 0, 1.95)});
		st.gobo({on: false});
		const L = useT(st, T);
		const px = 20;
		const kx = px - 3.0 + t * 3.0;
		put(st, 'kid', L.w(kx, 0, 0.9), {clip: 'Jog_Fwd_Loop', ct: (kx - 14.2) / 3, yaw: PI / 2, face: {...FACES.happy, eye: 'star'}});
		glow(st, L, [kx]);
		cam(st, L.w(px + 1.3, 0.85, -0.6), L.w(px - 0.1, 0.9, 1.95), 40, 0, 0, T); // r4: toward the river: blue water behind the glass post
		const g = P2(st, L.w(px, 1.0, 1.95));
		const p = eOut(pr(T, at('glass') - 0.1, 0.25));
		stext(st, 'GLASS', g[0] - 60, Math.max(170, g[1] - 330), 120, {prog: p, color: '#7ff0ff'});
		st.ov.chalk([[g[0] - 60, Math.max(220, g[1] - 280)], [g[0] - 15, g[1] - 70]], p, {w: 7, seed: 3});
	}},
	// 22a. «Run between them»: the jogger, posts flaring behind her
	{a: cut('run'), f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...SUN, az: -70, focus: V(1600 + jx(T), 0, 0)});
		const L = useT(st, T);
		const c = jogger(st, L, T, {...FACES.determined, sweat: 1, wobT: T});
		glow(st, L, [jx(T)]);
		const x = jx(T);
		cam(st, L.w(x + lerp(3.2, 2.6, eIO(u)), 4.6, 1.4), L.w(x - 1.2, 0.2, -0.3), 46, 0, 0, T); // r4: from above: her on the black rubber, the lit posts behind
		void c;
	}},
	// 22a2. «once»: r4 — low front: she runs straight at us, the lit posts trail off behind her
	{a: at('once') - 0.1, f: ({st, t, u, T}) => {
		st.lightShot('break_close', {...SUN, az: 30, focus: V(1600 + jx(T), 0, 0)});
		st.gobo({on: false});
		const L = useT(st, T);
		const c = jogger(st, L, T, {...FACES.determined, sweat: 2, wobT: T});
		glow(st, L, [jx(T)]);
		const x = jx(T);
		cam(st, L.w(x + 3.2, 0.55, -0.15), L.w(x - 0.5, 1.2, -0.35), 44, 0, 0.003, T);
		keepHead(st, c, 0.08);
	}},
	// 22b. «and the trail remembers you»: behind her, her blue copy assembles out of the lights
	{a: at('remembers') - 0.3, f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...SUN, az: 150, focus: V(1600 + jx(T) - 2, 0, 0)});
		const L = useT(st, T);
		jogger(st, L, T, {...FACES.determined, sweat: 2, wobT: T});
		const e = echo(st, L, T, {...FACES.smug, eye: 'happy'});
		glow(st, L, [jx(T), ex(T)]);
		const x = jx(T);
		cam(st, L.w(x - 7.5, 1.3, -1.8), L.w(x - 1.6, 1.0, 0.2), 38, 0, 0, T);
		if (e) { const d = T - at('remembers'); st.ov.sparks(e.headPos(), d, {n: 16, speed: 1.2, color: '#7ff0ff', hot: '#ffffff', seed: 4, life: 0.6}); }
	}},
	// 23a. «Come back tomorrow and you can»: she and her echo side by side, the echo pulls a face and pulls ahead
	{a: cut('come', 2), f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...SUN, az: -40, focus: V(1600 + jx(T), 0, 0)});
		const L = useT(st, T);
		const k = eOut(pr(t, 0.3, 0.8));
		const c = jogger(st, L, T, {...FACES.strain, sweat: 3, wobT: T});
		const e = put(st, 'joggerE', L.w(jx(T) - 1.6 + 2.2 * k, 0, 0.55), {clip: 'Jog_Fwd_Loop', ct: (jx(T) - J0) / 3 + 0.3 + k, yaw: PI / 2,
			face: {...FACES.smug, mouth: 'tongue', eye: 'happy', look: [0.6, 0]}, turn: [0, -0.4, 0]});
		glow(st, L, [jx(T), e.root.position.x - L.origin.x]);
		const x = jx(T);
		cam(st, L.w(x + 6.2, 1.25, 2.4), L.w(x + 0.2, 1.0, 0.1), 38, 0, 0.003, T);
		keepHead(st, c, 0.1);
	}},
	// 23b. «race yourself»: the two faces close: she is furious, the echo laughs; a big «VS» between them
	{a: at('race') - 0.1, f: ({st, t, u, T}) => {
		st.lightShot('break_close', {...SUN, az: -50, focus: V(1600 + jx(T), 0, 0)});
		st.gobo({on: false});
		const L = useT(st, T);
		const c = jogger(st, L, T, {...FACES.angry, sweat: 3, wobT: T, look: [0.6, 0]});
		const e = put(st, 'joggerE', L.w(jx(T) + 0.25, 0, 0.6), {clip: 'Jog_Fwd_Loop', ct: (jx(T) - J0) / 3 + 0.8, yaw: PI / 2, face: {...FACES.laugh, look: [-0.6, 0]}, turn: [0, -0.3, 0]});
		const hp = c.headPos(), he = e.headPos(); const mid = hp.clone().add(he).multiplyScalar(0.5);
		cam(st, [mid.x + 1.9, mid.y + 0.05, mid.z + lerp(0.15, 0.25, u)], [mid.x, mid.y - 0.1, mid.z], 36, 0, 0.004, T);
		const m = P2(st, [mid.x, mid.y + 0.05, mid.z]);
		const vk = eOut(pr(t, 0.1, 0.15)); const vb = 1 + 0.25 * Math.exp(-Math.max(0, t - 0.25) * 8);
		stext(st, 'VS', m[0], m[1] - 20, 230 * vb, {prog: vk, color: '#7ff0ff'});
	}},
	// 24. «First run's free»: the FIRST RUN FREE sign, the hero pops in beside it; r4: ends in a played hold (51.12–51.47)
	{a: cut('first'), f: ({st, t, T}) => {
		const t0 = T - t, HS = 51.12 - t0; const Tf = Math.min(T, 51.12);
		const tt = Math.min(t, HS);
		st.lightShot('overcast_break', {...SUN, az: -30, focus: V(1597.6, 0, -2.4)});
		const L = useT(st, Tf);
		const k = eOut(pr(tt, 0.3, 0.3));
		const bob = Math.abs(Math.sin(Tf * 7)) * 0.05 * k;
		put(st, 'kid', L.w(-3.3 + 0.35 * k, bob, -1.5), {clip: 'Idle_Loop', ct: Tf, yaw: 1.15, face: {...FACES.happy, eye: 'star', mouth: 'smile_open', blush: 0.3, talk: t < HS ? 0.4 * k : 0}, turn: [0.1, 0.3 * k, -0.25 * k],
			pre: (ch: any) => {
				const y = 1.15, w = Math.sin(Tf * 8);
				ch.arm('R', ry(-0.35, 0.25 * k - 0.6 * (1 - k), 0.85, y), ry(-0.25, 0.3 * k, 0.95, y), k); ch.hand('R', 'point', k);
				ch.arm('L', ry(0.55, -0.1 + 0.3 * k, 0.2, y), ry(0.2, 0.8 + 0.15 * w, 0.2, y), k); ch.hand('L', 'fist', k);
				ch.bend(/^spine_0[23]$/, 0.06 * w * k, 0, 0.05 * k);
			}});
		const ue = clamp(tt / 0.9);
		const doCam = () => cam(st, L.w(lerp(-0.25, -0.85, eIO(ue)), lerp(1.4, 1.55, ue), lerp(-0.6, -1.0, ue)), L.w(-2.9, 1.3, -2.0), 46, 0, 0, Tf);
		if (t >= HS) freeze(doCam); else doCam();
		keepHead(st, st.chars.kid, 0.06);
		const p = eOut(pr(T, at('free') - 0.4, 0.2));
		if (p > 0) { const s = P2(st, L.w(-2.4, 1.2, -2.33)); st.ov.chalk(Array.from({length: 25}, (_, i) => { const a = i / 24 * PI * 2.1; return [s[0] + Math.cos(a) * 440, s[1] + Math.sin(a) * 200] as [number, number]; }), p, {w: 8, seed: 7}); }
	}},
	// 25a. «You put your $11»: r4 — his face close (head 0.37, eyes on the 40% line), crouched, sly look down at his hands
	{a: cut('you', 8), f: ({st, t, u, T}) => {
		st.lightShot('break_close', {...SUN, az: -45, focus: V(1597, 0, -1)});
		st.gobo({on: false});
		const L = useT(st, T);
		const y = PI / 2 + 0.4;
		const c = put(st, 'kid', L.w(-3, 0, -1.2), {clip: 'Crouch_Idle_Loop', ct: T, yaw: y, face: {...FACES.determined, eye: 'half', look: [0.2, 0.7], blush: 0.2}, turn: [0.3, 0, 0],
			pre: (ch: any) => { ch.arm('R', ry(-0.25, -0.6, 0.75, y), ry(-0.1, -0.9, 0.3, y)); ch.arm('L', ry(0.25, -0.6, 0.75, y), ry(0.1, -0.9, 0.3, y)); ch.hand('R', 'grip'); ch.hand('L', 'grip'); }});
		const hand = c.handPos('R');
		cash(st, [hand.x, Math.max(0.08, hand.y - 0.05), hand.z], y, 0.9);
		frameHead(st, c, ry(0.25, 0.08, 1, y).toArray(), {head: 0.37, eye: 0.4, fov: 34, T, push: lerp(1, 0.94, eIO(u))});
		stext(st, '$11', 380, 300, 150, {prog: eOut(pr(T, at('$11') - 0.1, 0.25)), color: '#9ef08a'});
	}},
	// 25b. «back in your sock»: r4 — insert from above: the folded bills slide into his sock (no post in the foreground)
	{a: 52.75, f: ({st, t, u, T}) => {
		st.lightShot('break_close', {...SUN, az: -45, focus: V(1597, 0, -1)});
		st.gobo({on: false});
		const L = useT(st, T);
		const y = PI / 2 + 0.4;
		const c = put(st, 'kid', L.w(-3, 0, -1.2), {clip: 'Crouch_Idle_Loop', ct: T, yaw: y, face: {...FACES.determined, look: [0, 0.8]}, turn: [0.35, 0, 0],
			pre: (ch: any) => { ch.arm('R', ry(-0.25, -0.6, 0.75, y), ry(-0.1, -0.9, 0.3, y)); ch.arm('L', ry(0.25, -0.6, 0.75, y), ry(0.1, -0.9, 0.3, y)); ch.hand('R', 'grip'); ch.hand('L', 'grip'); }});
		const k = eIn(pr(T, at('sock') - 0.45, 0.4));
		const hand = c.handPos('R');
		cash(st, [hand.x, Math.max(0.08, hand.y - 0.05 - 0.14 * k), hand.z], y, 0.9 * (1 - 0.6 * k));
		const f = ry(0, 0, 1, y), sd = ry(1, 0, 0, y);
		cam(st, [hand.x + f.x * 0.75 + sd.x * 0.25, lerp(0.95, 0.85, u), hand.z + f.z * 0.75 + sd.z * 0.25], [hand.x, Math.max(0.12, hand.y - 0.15), hand.z], 38, 0, 0, T);
		stext(st, '→ SOCK', 430, 860, 120, {prog: eOut(pr(T, at('sock') - 0.15, 0.25))});
	}},
	// 26a. «At the starting line»: whip in; the stage, the START arch, the silver-jacket woman waving and the reporters, all in view at once
	{a: cut('at', 1), in: 'whipR', f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...SUN, az: -60, focus: V(1596, 0, -3)});
		const L = useT(st, T);
		check(L, T); reporters(st, L, T); silver(st, L, T, 'wave');
		put(st, 'kid', L.w(-1.4, 0, 0.6), {clip: 'Idle_Loop', ct: T, yaw: -PI / 2 - 0.6, face: {...FACES.happy}});
		cam(st, L.w(lerp(0.4, -0.3, eIO(u)), 2.1, lerp(3.6, 3.2, u)), L.w(-4.9, 1.35, -3.6), 42, 0, 0, T);
	}},
	// 26b. «a woman in a silver jacket is trying to get»: she waves from the stage
	{a: at('silver') - 0.35, f: ({st, t, u, T}) => {
		st.lightShot('break_close', {...SUN, az: -40, focus: V(1594, 0, -6)});
		st.gobo({on: false});
		const L = useT(st, T);
		check(L, T);
		const c = silver(st, L, T, 'wave');
		const hp = c.headPos();
		cam(st, [hp.x + 0.7, hp.y - 0.15, hp.z + lerp(2.6, 2.2, eIO(u))], [hp.x, hp.y - 0.25, hp.z], 38, 0, 0, T);
		keepHead(st, c, 0.12, 0.6);
	}},
	// 26c. «a bunch of reporters»: reporters chew, chat on the phone, yawn, each in a different pose
	{a: at('bunch') - 0.1, f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...SUN, az: 40, focus: V(1595.4, 0, -1)});
		const L = useT(st, T);
		reporters(st, L, T);
		cam(st, L.w(lerp(-3.9, -5.0, eIO(u)), lerp(1.8, 1.65, u), lerp(-5.1, -4.8, u)), L.w(-4.6, 1.2, -1.1), 46, 0, 0, T);
	}},
	// 27. «to look at an enormous check»: low and close under the giant cheque, she can barely hold it up; chalk «ENORMOUS»
	{a: at('look', 2) - 0.1, f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...SUN, az: -50, focus: V(1595, 0, -6)});
		const L = useT(st, T);
		check(L, T, 1, 1.3);
		silver(st, L, T, 'check', {...FACES.strain, sweat: 3, wobT: T});
		cam(st, L.w(lerp(-7.4, -7.7, eIO(u)), 1.15, lerp(-3.0, -3.3, eIO(u))), L.w(-5.0, 2.0, -6.0), 50, 0, 0, T);
		stext(st, 'ENORMOUS', 960, 170, 130, {prog: eOut(pr(T, at('enormous') - 0.05, 0.3)), rot: -0.04});
	}},
	// 28a. «Everybody's looking at the dog»: close on the reporters: every head snaps round at once
	{a: cut('everybodys'), f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...SUN, az: 30, focus: V(1595, 0, -2)});
		const L = useT(st, T);
		const lk = eOut(pr(t, 0.25, 0.18));
		reporters(st, L, T, lk);
		check(L, T, 1);
		silver(st, L, T, 'check', lk > 0.5 ? {...FACES.angry, mouth: 'gritted', sweat: 2} : {...FACES.strain, sweat: 3, wobT: T});
		cam(st, L.w(lerp(-2.0, -2.3, eIO(u)), 1.65, lerp(1.6, 1.4, u)), L.w(-4.7, 1.5, -1.2), 40, 0, 0, T);
		if (lk > 0.3 && lk < 0.98) st.ov.speed(960, 420, 0.6 * (1 - lk), {n: 8, seed: 17});
	}},
	// 28b. «that just ran through the ribbon»: from inside the lane, ahead of him: the dog bursts through the ribbon and runs at us with a scrap as a cape
	{a: at('dog', 2) - 0.15, f: ({st, t, u, T}) => {
		st.lightShot('overcast_break', {...SUN, az: -70, focus: V(1600, 0, 0)});
		const L = useT(st, T);
		const dx = dogX(T);
		dog(st, L.w(dx, 0, 0.1), 0, T, 1, {s: 1.5});
		ribbon(L, T);
		reporters(st, L, T, 1);
		cam(st, L.w(Math.max(dx + 2.2, lerp(2.6, 4.2, u)), lerp(0.7, 0.8, u), 0.85), L.w(dx - 0.2, 0.6, 0.0), 42, 0, 0.004, T);
		if (T > TB) { st.ov.dust(L.v(TL.startX + 0.4, 0, 0), T - TB, {n: 14, radius: 1.1, size: 0.16, life: 0.9, seed: 9, color: '#f4e6c8'}); st.ov.sparks(P2(st, L.w(TL.startX + 0.4, 1.0, 0)), T - TB, {n: 10, speed: 600, seed: 19, life: 0.4}); }
		st.ov.dust(L.v(dx - 0.6, 0, 0.1), 0.25 + (T * 3) % 0.6, {n: 6, radius: 0.5, size: 0.1, life: 0.7, seed: 10 + Math.floor(T * 3), color: '#f4e6c8'});
	}},
];
export const act3: Shot[] = shots.map(driftWrap({}, {[cut('where')]: [['branch', {x: -0.9, y: 0.85, roll: -0.3, seed: 5}]]})).map(qaWrap);
