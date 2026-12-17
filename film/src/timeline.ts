import {Stage} from './engine/stage';
import {clamp} from './engine/core';
import type {Shot, Tr} from './tl/common';
import {SHOTS, DUR} from './film/film';
export {SHOTS, DUR};

/** один кадр фильма: найти шот, вызвать его f({st,t,d,u,T}), наложить переходы (r4: жёсткие склейки; whip — 2 кадра только на смене локации), нарисовать */
export function runShot(st: Stage, T: number) {
	let i = SHOTS.length - 1; while (i > 0 && SHOTS[i].a > T + 1e-6) i--;
	const s = SHOTS[i]; const end = i + 1 < SHOTS.length ? SHOTS[i + 1].a : DUR; const d = end - s.a; const t = T - s.a;
	st.pipe.post.sat = 1.15;
	s.f({st, t, d, u: clamp(t / d), T});
	const p = st.pipe.post;
	const fx = (k: Tr | undefined, a: number) => {
		if (!k || a <= 0) return;
		if (k === 'whipL') p.blur.x -= 300 * a; else if (k === 'whipR') p.blur.x += 300 * a; else if (k === 'whipU') p.blur.y += 240 * a; else if (k === 'whipD') p.blur.y -= 240 * a;
		else if (k === 'flash') p.flash = Math.max(p.flash, a * 0.85); else if (k === 'zoom') p.radial += 0.3 * a;
	};
	// r4: hard cuts everywhere; a shot that keeps `in` (only the 4 location changes) gets a 2-frame whip on its first frames, no tail on the shot before
	if (t < 0.05) fx(s.in, t < 0.025 ? 1 : 0.45);
	st.draw(T);
}
