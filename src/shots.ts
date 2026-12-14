import {Stage} from './engine/stage';
import {V} from './engine/core';
import {SHOTS, DUR, runShot} from './timeline';
import {ensureCast} from './kit/cast';
import {LOCATIONS} from './kit/location';
import {installTextGuard} from './kit/guard';

export const DURATION = DUR;

/** debug-режимы (props Film {"debug": "..."} или строки в Sampler frames):
 *  'anim:ual1:0.5'  — лист клипов (страница = номер кадра, 6 клипов, фаза 0..1)
 *  'view:px,py,pz:lx,ly,lz:fov:mood[:локация]' — свободная камера по декорации (герой в точке взгляда); с ключом локации — координаты локальные */
export function renderFrame(st: Stage, T: number, debug: string) {
	ensureCast(st); installTextGuard(st);
	st.reset();
	st.ov.begin(st.cam, T);
	if (debug.startsWith('anim')) return animSheet(st, Math.round(T * 30), debug);
	if (debug.startsWith('view')) {
		const [, p, l, fov, light, loc] = debug.split(':');
		let pp = p.split(',').map(Number), ll = l.split(',').map(Number);
		st.light((light as any) || 'sunset', V(ll[0], 0, ll[2]));
		if (loc) {
			const L = LOCATIONS[loc]?.(st, T);
			if (!L) throw new Error('нет локации ' + loc + '; есть: ' + Object.keys(LOCATIONS).join(', '));
			pp = L.w(pp[0], pp[1], pp[2]); ll = L.w(ll[0], ll[1], ll[2]);
		}
		st.camera(V(pp[0], pp[1], pp[2]), V(ll[0], ll[1], ll[2]), Number(fov || 40));
		const y = st.chars.you; y.play('Idle_Loop', 0.5); y.place(ll[0], 0, ll[2], 0); y.setFace({}); y.sync();
		st.ov.begin(st.cam, T);
		st.draw(T);
		return;
	}
	runShot(st, T);
}

function animSheet(st: Stage, page: number, debug: string) {
	const lib = debug.split(':')[1] || 'ual1';
	const ids = Object.keys(st.chars).filter((k) => st.chars[k].lib === lib);
	const clips = Object.keys(st.chars[ids[0]].clips);
	const per = 6;
	const phase = Number(debug.split(':')[2] ?? 0.5);
	st.light('day', V(0, 0, 0));
	st.camera(V(0, 1.6, -9.5), V(0, 1.0, 0), 38);
	st.ov.begin(st.cam, 0);
	for (let i = 0; i < per; i++) {
		const name = clips[page * per + i]; if (!name) break;
		const c = st.chars[ids[i % ids.length]];
		c.play(name, c.dur(name) * phase); c.place((i - (per - 1) / 2) * -1.9, 0, 0, Math.PI); c.setFace({}); c.sync();
		const p = st.ov.P(V((i - (per - 1) / 2) * -1.9, 2.25, 0));
		st.ov.text(name, p[0], p[1], 30, {font: 'Montserrat', weight: 800, color: '#fff', stroke: '#000'});
	}
	st.draw(0);
}
export {SHOTS};
