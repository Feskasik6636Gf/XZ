// Свой каст фильма поверх стокового. Стоковая сцена сама создаёт героя ('you', красное худи) и персонажей ролика-примера;
// новых персонажей фильм объявляет в src/film/cast.ts через defineLook(), а renderFrame() создаёт их при первом кадре (ensureCast).
import {Char, LOOKS, Look} from '../engine/char';
import {HEAD_DESIGNS, HeadDesign} from '../engine/heads';
import type {Stage} from '../engine/stage';

type Entry = {id: string; lib: 'ual1' | 'ual2'};
const CAST: Entry[] = [];

/** новая голова: копия базовой (HEAD_DESIGNS.adultM / adultF / kidA / kidB / kidC / granny ...) с новым УНИКАЛЬНЫМ key и своими сечениями.
 *  Одинаковый key = голова молча возьмётся из кэша старой. */
export function defineHead(d: HeadDesign): string {
	if (HEAD_DESIGNS[d.key] && HEAD_DESIGNS[d.key] !== d) console.warn('[kit] head key already exists, overriding', d.key);
	HEAD_DESIGNS[d.key] = d; return d.key;
}

/** новый облик и персонаж с тем же id. Вызывать на верхнем уровне модуля src/film/cast.ts (до создания сцены).
 *  lib влияет только на стойку по умолчанию в put(): ual1 = Idle_Loop, ual2 = Idle_FoldArms_Loop (клипы обеих библиотек есть у всех). */
export function defineLook(id: string, look: Look, lib: 'ual1' | 'ual2' = 'ual1'): string {
	if (look.design && !HEAD_DESIGNS[look.design]) throw new Error(`[kit] look ${id}: head design "${look.design}" is not defined (defineHead first)`);
	LOOKS[id] = look;
	if (!CAST.some((c) => c.id === id)) CAST.push({id, lib});
	return id;
}

/** перекрасить героя ('you' и его двойника 'you2') — только при явной просьбе сменить облик. Звать до создания сцены. */
export function restyleHero(p: Partial<Look>) {
	const y = LOOKS.you; Object.assign(y, {...p, outfit: {...(y.outfit ?? {}), ...(p.outfit ?? {})}});
}

/** создать недостающих персонажей фильма (идемпотентно, дёшево; renderFrame зовёт каждый кадр) */
export function ensureCast(st: Stage) {
	for (const c of CAST) {
		if (st.chars[c.id]) continue;
		const ch = new Char(st.a, c.lib, LOOKS[c.id], st.scene);
		ch.tag = c.id; ch.hide();
		st.chars[c.id] = ch;
	}
}
export const filmCast = () => CAST.map((c) => c.id);
