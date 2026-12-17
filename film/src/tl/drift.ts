// Round 5 staging: continuous camera life for acts B and C. Every shot's camera keeps moving to its last frame: a slow push (fov eases
// in), a truck sideways (alternating direction shot to shot, so cuts read as one flowing move) and a faint vertical float. Applied
// INSIDE cam(), so everything projected after the camera is set (chalk, labels, day signs) stays glued to the world.
import {cam as cam0} from './common';
import type {Shot} from './common';
import type {Stage} from '../engine/stage';
import type {FgKind, FgOpts} from '../engine/sets/fg';
export type FgList = Record<number, [FgKind, FgOpts][]>;

const S = {t: 0, d: 1, dir: 1, amp: 1, T: 0};
/** drop-in for common.cam with the drift added */
export function cam(st: Stage, p: number[], l: number[], fov = 35, roll = 0, sh = 0, T = 0) {
	const dx = p[0] - l[0], dy = p[1] - l[1], dz = p[2] - l[2]; const dist = Math.hypot(dx, dy, dz) || 1;
	const u = Math.min(1, Math.max(0, S.t / S.d)), a = S.amp;
	// side vector (horizontal, perpendicular to the view)
	const hx = -dz, hz = dx; const hl = Math.hypot(hx, hz) || 1;
	const side = a * S.dir * dist * 0.05 * (u - 0.5);
	const up = a * dist * (0.006 * Math.sin(S.T * 1.3) + 0.012 * (u - 0.5));
	const q = [p[0] + hx / hl * side, p[1] + up, p[2] + hz / hl * side];
	const lq = [l[0] + hx / hl * side * 0.35, l[1] + up * 0.35, l[2] + hz / hl * side * 0.35];
	cam0(st, q, lq, fov * (1 - a * 0.07 * u), roll + a * 0.006 * Math.sin(S.T * 0.9), sh, T);
}
/** wrap a shot so cam() knows the shot clock; amp per shot (0 = off) */
export const driftWrap = (amp: Record<number, number> = {}, fg: FgList = {}) => (s: Shot, i: number): Shot => ({...s, f: (a: any) => {
	S.t = a.t; S.d = a.d || 1; S.T = a.T; S.dir = i % 2 ? -1 : 1; S.amp = amp[s.a] ?? 1;
	const r = (s.f as any)(a); S.amp = 0;
	for (const [k, o] of fg[s.a] ?? []) (a.st as any).foreground?.(k, o);
	return r;
}});
/** r4: a played hold — run the camera call with the drift switched off (pass a constant T to cam for no handheld either) */
export function freeze(fn: () => void) { const a = S.amp; S.amp = 0; try { fn(); } finally { S.amp = a; } }
