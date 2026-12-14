// ДЕМО-шоты шаблона (4 с, 3 плана): доказывают, что движок, новая локация и новый персонаж работают.
// В фильме этот файл заменяется актами src/tl/act1.ts ... Приёмы: свет на каждый план, живая камера (driftWrap),
// передний план, приземление с рисованной пылью и трещиной, меловая скоба в мире, сыгранная реакция, qaWrap.
// Время здесь — числа; в настоящем фильме склейки и мел ставятся на слова (src/kit/words.ts: cut('слово'), at('слово')).
import type {Shot} from '../tl/common';
import {put, bracket, ry, pr} from '../tl/common';
import {cam, driftWrap} from '../tl/drift';
import {qaWrap} from '../tl/qa';
import {V, eOut, eIO, clamp, lerp} from '../engine/core';
import {FACES} from '../engine/face';
import type {Stage} from '../engine/stage';
import {useGarages} from './sets/garages';
import {keepHead} from '../kit/frame';

const HERO: [number, number] = [0.4, 0.5];        // место героя в локальных координатах локации (x, z)
const NB: [number, number] = [-2.6, -1.6];         // сосед
const NB_YAW = Math.atan2(HERO[0] - NB[0], HERO[1] - NB[1]);   // смотрит на героя
const TAKE = 0.35, LAND = 1.25;                    // отрыв и приземление, секунды фильма

/** герой в любой момент фильма: присед -> полёт по дуге -> приземление (одна функция на все планы = непрерывность) */
function hero(st: Stage, L: ReturnType<typeof useGarages>, T: number, yaw = -0.5) {
	const ph = clamp((T - TAKE) / (LAND - TAKE)); const h = T > TAKE && T < LAND ? 0.9 * 4 * ph * (1 - ph) : 0;
	// после приземления — обратно в стойку: последний кадр Jump_Land держать нельзя (руки в стороны = QA_TPOSE)
	const clip = T < TAKE ? 'Jump_Start' : T < LAND ? 'Jump_Loop' : T < LAND + 1.0 ? 'Jump_Land' : 'Idle_Loop';
	const ct = T < TAKE ? T * 1.6 : T < LAND ? (T - TAKE) * 0.7 : T < LAND + 1.0 ? (T - LAND) * 0.9 : T;
	const actor=put(st, 'you', L.w(HERO[0], h, HERO[1]), {clip, ct, yaw,
		face: T < LAND ? {...FACES.determined, blink: 0} : {...FACES.grin, look: [-0.3, 0]}});
	// При стартовом приседе клип уводит стопы ниже площадки. Поднимаем только при пересечении.
	if(T<TAKE) {
		let low=0;
		const p=V();
		actor.root.traverseVisible((item:any)=>{
			if(!item.userData.sneaker) return;
			for(let i=0;i<item.geometry.attributes.position.count;i++)
				low=Math.min(low,item.getVertexPosition(i,p).applyMatrix4(item.matrixWorld).y);
		});
		if(low<0){actor.root.position.y-=low;actor.sync()}
	}
	return actor;
}
function neighbour(st: Stage, L: ReturnType<typeof useGarages>, T: number, react: number) {
	return put(st, 'neighbour', L.w(NB[0], 0, NB[1]), {clip: 'Idle_Loop', ct: T, yaw: NB_YAW, turn: [0.04, 0.18, 0.05 * react],
		face: react > 0 ? {...FACES.jawdrop, jaw: 0.25 + 0.4 * eOut(react), sweat: 1 + react * 2, blink: 0, look: [-0.15, 0.05], wobT: T}
			: {eye: 'dot', mouth: 'flat', blink: T % 2.3 < 0.12 ? 1 : 0}});
}

const shots: Shot[] = [
	// 0.0–1.1 общий: герой приседает и уходит вверх, сосед на втором плане; камера плывёт вбок и чуть вверх
	{a: 0, f: ({st, u, T}) => {
		st.lightShot('sunset_side_long', {az: 55, focus: V(1000, 0, 0)});   // свет ПЕРВЫМ: light()/lightShot() включают стоковый двор...
		const L = useGarages(st, T);                                         // ...а локация его прячет
		hero(st, L, T); neighbour(st, L, T, 0);
		cam(st, lerp3(L.w(-3.6, 1.1, 6.4), L.w(-3.0, 1.6, 6.0), eIO(u)), L.w(0.2, 1.3, -0.2), 38, 0, 0, T);
	}},
	// 1.1–2.5 низкий ракурс: приземление (удар камеры, пыль, трещина), меловая скоба высоты прыжка
	{a: 1.1, in: 'whipR', f: ({st, t, T}) => {
		st.lightShot('sunset_front_warm', {focus: V(1000.4, 0, 0.5)});
		const L = useGarages(st, T);
		hero(st, L, T, 0.65);                                              // лицом к камере: реакция должна читаться
		const s = T - LAND;
		cam(st, L.w(2.6, 0.32, 3.4), L.w(0.3, 0.95, 0.4), 44, 0, s > 0 ? 0.06 * Math.exp(-s * 7) : 0, T);
		if (s >= 0) {
			const G = L.v(HERO[0], 0, HERO[1]);
			st.ov.dust(G, s, {radius: 1.6, size: 0.18, life: 1.0, seed: 4, rise: 0.2});
			st.ov.crack(G, s / 0.15, {radius: 0.9, n: 6, seed: 2});
			bracket(st, L.w(-0.7, 0.02, 0.9), L.w(-0.7, 0.92, 0.9), eOut(pr(s, 0.25, 0.35)), '+1 см', {dx: -150, size: 110});
		}
		void t;
	}},
	// 2.5–4.0 реакция соседа крупно (лицо 3/4 к камере, тёплый ключ), отвисшая челюсть, ветка на переднем плане
	{a: 2.5, in: 'whipL', f: ({st, t, u, T}) => {
		st.lightShot('sunset_front_warm', {focus: V(997.4, 0, -1.6)});
		st.gobo({on: false});                                              // пятна гобо на лице крупным планом = «грязное» лицо (PITFALLS 17)
		const L = useGarages(st, T);
		const c = neighbour(st, L, T, pr(t, 0.12, 0.25));
		hero(st, L, T);
		const hp = c.headPos();
		// камера не стоит: равномерный наезд за весь план (eOut к концу замирает -> статичная серия) + толчок на реакции
		const k = lerp(1.0, 0.8, u);
		const off = ry(0.5 * k, 0.02, 1.35 * k, NB_YAW);                 // чуть сбоку от линии взгляда
		cam(st, [hp.x + off.x, hp.y + off.y, hp.z + off.z], [hp.x, hp.y - 0.06, hp.z], 34, 0, t > 0.12 ? 0.03 * Math.exp(-(t - 0.12) * 8) : 0, T);
		keepHead(st, c, 0.08);                                             // кепка не срезается верхом кадра
	}},
];
const lerp3 = (a: number[], b: number[], k: number) => [lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k)];
export const demoShots: Shot[] = shots.map(driftWrap({}, {2.5: [['branch', {x: -0.9, y: 0.9, roll: -0.4, seed: 3}]]})).map(qaWrap);
