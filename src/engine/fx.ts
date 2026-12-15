import * as THREE from 'three';
import {getInputProps} from 'remotion';
import {Post, hooks, Pipeline, W, H, clamp, rnd} from './core';
import {Overlay} from './overlay';
import {POSES, poseAt, blendPose} from './chalkfig';

/* Impact kit + fxdemo debug renderer.
 * impactSeq reproduces the original's hit: 2–3 single-frame two-tone cards (dark background, light/dark figures, radial rays from the
 * hit point, the middle card inverted), then 3–5 frames of washed/ghosted smear that dissolve back to the shot. */

type StageLike = {pipe: {post: Post}; ov: Overlay};
export type ImpactOpts = {
	/** hit point in screen px */ x: number; y: number;
	/** number of card frames (default 3) */ cards?: number;
	/** invert the middle card (dark↔light swap, default true) */ swap?: boolean;
	/** frames of washed ghost dissolve after the cards (default 4) */ wash?: number;
	/** smear direction px per echo (default [22, 0]) */ ghostDir?: [number, number];
	seed?: number; rays?: number; star?: boolean;
	/** drawn burst (ring + shards + sparks + smoke) after the cards (default true); glass = pale glass shards */ burst?: boolean; glass?: boolean;
};
/** call every frame from the shot with t = seconds since the hit. Returns the phase so the shot can e.g. switch camera on 'wash'. */
export function impactSeq(st: StageLike, t: number, o: ImpactOpts): 'card' | 'wash' | 'none' {
	if (t < 0) return 'none';
	const p = st.pipe.post, ov = st.ov;
	const f = Math.floor(t * 30 + 1e-3);
	const cards = o.cards ?? 3, wash = o.wash ?? 4, seed = o.seed ?? 3;
	if (f < cards) {
		const inv = (o.swap ?? true) && cards >= 2 && f === Math.floor(cards / 2) && cards !== 2 ? true : (o.swap ?? true) && cards === 2 && f === 1;
		p.impact = 1; p.impactInvert = inv; p.impactCentre.set(o.x / W, 1 - o.y / H); p.impactRays = o.rays ?? 1; p.impactSeed = seed;
		p.vig = 0; p.blur.set(0, 0); p.radial = 0; p.grain = 0.004;
		if (o.star ?? true) ov.star(o.x, o.y, 46, {fill: inv ? '#141a2e' : '#fbf1d6', ink: inv ? '#fbf1d6' : '#141a2e', seed, lw: 3});
		return 'card';
	}
	// after the cards: hard return to the full-contrast frame (no bleached dissolve) with layered drawn FX at the hit point:
	// a broken flash ring, a burst of shards, sparks and short-lived smoke masses (about 0.6 s)
	const s = t - cards / 30;
	if ((o.burst ?? true) && s < 0.7) ov.burst(o.x, o.y, s, {seed: seed + 5, glass: o.glass});
	if (f < cards + wash) {
		const k = (f - cards) / wash;
		void k; p.wash = 0; p.ghost = 0;   // r7: no wash / ghost (bleached 3 frames after every card): hard return to a normally exposed frame
		p.ghostDir.set(o.ghostDir?.[0] ?? 22, o.ghostDir?.[1] ?? 0);
		return 'wash';
	}
	return 'none';
}

// ---------- fxdemo (debug: "fxdemo:<chalk|figure|fx|lines|impact>:<t seconds>") ----------
function groundAt(cam: THREE.PerspectiveCamera, sx: number, sy: number, y = 0) {
	const v = new THREE.Vector3((sx / W) * 2 - 1, -(sy / H) * 2 + 1, 0.5).unproject(cam).sub(cam.position).normalize();
	const k = (y - cam.position.y) / (v.y || -1e-3);
	return cam.position.clone().add(v.multiplyScalar(k > 0 ? k : 8));
}
let DEBUG = '';
try { DEBUG = String((getInputProps() as any)?.debug ?? ''); } catch (e) { DEBUG = ''; }
if (DEBUG.startsWith('fxdemo')) {
	const [, kind, ts] = DEBUG.split(':');
	const t = Number(ts ?? 0.5);
	(globalThis as any).__ovProbe = true;
	hooks.pre = (pipe: Pipeline) => {
		if (kind === 'impact') {
			const ov = Overlay.last!;
			impactSeq({pipe, ov}, t, {x: 1100, y: 520});
		}
		if (kind === 'dof') { pipe.post.dof = 10; }
	};
	hooks.post = () => {
		const ov = Overlay.last!;
		const cam = ov.cam; if (kind !== 'impact') ov.begin(cam, ov.time);
		const lab = (s: string, x: number, y: number) => ov.text(s, x, y, 30, {font: 'Montserrat', weight: 800, chalk: false, color: '#ffe066', stroke: '#000', sw: 6});
		if (kind === 'chalk') {
			const p = clamp(t / 1.2);
			ov.chalk([[120, 160], [420, 120], [560, 260], [760, 200]], p, {w: 7});
			lab('chalk() prog=' + p.toFixed(2), 440, 80);
			ov.circle(300, 420, 150, 110, clamp(t / 0.9), {w: 7, seed: 3});
			lab('circle()', 300, 260);
			ov.text('+1 inch', 300, 700, 120, {prog: clamp(t / 0.8), stroke: '#241a26', sw: 14});
			lab('text() wipe', 300, 600);
			ov.chalkText('3 650', 860, 520, 170, clamp((t - 0.2) / 0.8));
			lab('chalkText()', 860, 400);
			ov.chalkShape('car', 1150, 120, 650, 330, clamp(t / 1.6), {w: 7});
			lab('chalkShape(car) prog', 1450, 90);
			ov.chalkShape('car', 1150, 600, 650, 330, 1, {w: 7, burst: clamp((t - 0.3) / 1.2), seed: 5});
			lab('burst=' + clamp((t - 0.3) / 1.2).toFixed(2), 1450, 960);
		} else if (kind === 'figure') {
			const y = 900, hgt = 520;
			ov.chalkFigure(POSES.stand, 220, y, hgt, 1, {bulk: 1.35, face: 'calm'}); lab('stand', 220, 1000);
			ov.chalkFigure(POSES.squat, 600, y, hgt, 1, {bulk: 1.35, face: 'angry', barbell: true}); lab('squat+barbell', 600, 1000);
			ov.chalkFigure(POSES.strain, 1000, y, hgt, 1, {bulk: 1.35, face: 'strain', barbell: {bend: -0.015}}); lab('strain', 1000, 1000);
			const keys: [number, typeof POSES.stand][] = [[0, POSES.stand], [0.5, POSES.squat], [1.0, POSES.strain], [1.4, POSES.lift], [2.0, POSES.overhead]];
			const pp = poseAt(keys, t % 2.2);
			ov.chalkFigure(pp, 1400, y, hgt, clamp(t / 0.6), {bulk: 1.35, face: t % 2.2 > 0.7 ? 'strain' : 'calm', barbell: t % 2.2 > 0.4}); lab('poseAt(t) + draw-on', 1400, 1000);
			ov.chalkFigure(blendPose(POSES.lift, POSES.cheer, 0.3), 1760, y, hgt * 0.8, 1, {bulk: 1.0, face: 'happy', burst: clamp((t - 0.5) / 1.2), seed: 4}); lab('burst', 1760, 1000);
		} else if (kind === 'fx') {
			for (let i = 0; i < 5; i++) { const l = 0.1 + i * 0.2; ov.cloud(200 + i * 230, 170, 80, l, {seed: i + 1}); lab('cloud life ' + l.toFixed(1), 200 + i * 230, 290); }
			const g1 = groundAt(cam, 420, 820), g2 = groundAt(cam, 960, 760), g3 = groundAt(cam, 1500, 820);
			ov.crack(g1, clamp(t / 0.5), {radius: 2.2}); ov.dust(g1, t, {radius: 2.6}); lab('crack + dust', 420, 1010);
			ov.shock(g2, t * 0.6, {radius: 5}); ov.debris(g2, t, {n: 16}); lab('shock + debris', 960, 1010);
			ov.sparks(g3, t * 0.4, {n: 22}); ov.puffs(g3, clamp(t / 1.2), {n: 9, size: 0.3, spread: 1.6, up: 0.6}); ov.smoke(groundAt(cam, 1750, 700), t, {}); lab('sparks + puffs + smoke', 1500, 1010);
		} else if (kind === 'lines') {
			ov.speed(480, 300, 0.9, {inner: 0.12}); lab('speed()', 480, 300);
			ov.streaks(-0.3, 0.8, {n: 30}); ov.wind(0.1, t, 1, {n: 10});
			ov.impact(1450, 300, 1, {inner: 120}); lab('impact() + star', 1450, 300);
			ov.sweat(400, 800, 50, t); ov.shockMarks(800, 820, 90); ov.anger(1200, 800, 70); lab('sweat / shockMarks / anger', 800, 960);
		} else if (kind === 'wall') {
			// depth-tested drawn FX around whatever stands in the middle of this frame (pass a film frame with characters)
			const sx = Number(DEBUG.split(':')[3] ?? 960), sy = Number(DEBUG.split(':')[4] ?? 900);
			const g0 = groundAt(cam, sx, sy);
			const V3 = (x: number, y: number, z: number) => g0.clone().add(new THREE.Vector3(x, y, z));
			ov.crack(g0, clamp(t / 0.3), {radius: 3, n: 9, seed: 4});
			ov.shock(g0, t, {radius: 6, life: 0.7});
			ov.dust(g0, t, {radius: 5, size: 1.1, n: 22, life: 1.8, seed: 3, rise: 0.5});
			ov.debris(V3(0, 0.1, 0), t, {n: 22, speed: 4, up: 5, size: 0.14, life: 1.6, seed: 9});
			ov.debris(V3(0, 1.5, 0), t, {n: 18, speed: 3, up: 3, size: 0.09, color: '#dfe8f4', seed: 5, life: 1.4});
			ov.sparks(V3(0, 1, 0), t * 0.4, {n: 26, seed: 2});
			ov.smoke(V3(-3, 0, -2), t, {height: 6, size: 1.2, period: 2.4});
			ov.splash(V3(2.5, 0, 1.5), t * 0.6, {size: 0.6});
			ov.cloud(300, 300, 220, clamp(t / 2, 0.01, 0.99), {seed: 3, glow: '#fff1c4'});
			lab('wall t=' + t.toFixed(2), 960, 60);
		} else if (kind === 'impact') {
			lab('impactSeq frame ' + Math.floor(t * 30), 960, 60);
		}
	};
}
void rnd;
