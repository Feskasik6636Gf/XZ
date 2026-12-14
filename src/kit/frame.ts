// Страховка кадра: макушка (с завитком) и руки не срезаются верхом кадра.
// Вызывать в шоте ПОСЛЕ cam(...) и put(...): камера чуть наклоняется вверх, пока все точки не окажутся ниже линии top.
import * as THREE from 'three';
import {V} from '../engine/core';
import type {Stage} from '../engine/stage';
import type {Char} from '../engine/char';

const PI = Math.PI;
/** верх головы персонажа: голова героя с завитком — +0,4 м над центром, спроектированная — +0,22 м × масштаб головы (причёска до 6 см).
 *  Высокая причёска/шапка — передайте свою точку: keepY(st, [c.headPos().add(V(0, 0.3, 0))]) */
export function headTop(c: Char) {
	c.head.updateMatrixWorld(true);
	const b = new THREE.Box3().setFromObject(c.head);
	const ball = !!(c.look as any)?.ball;
	// у спроектированных голов c.head — только якорь (причёска и кепка — отдельные меши), поэтому берём запас от точки головы
	const hk = c.root.scale.y * ((c.look as any)?.shape?.head ?? 1);
	const y = ball ? Math.max(b.max.y, c.headPos().y + 0.4 * c.root.scale.y) : Math.max(b.max.y + 0.03 * c.root.scale.y, c.headPos().y + 0.22 * hk);
	return V((b.min.x + b.max.x) / 2, y, (b.min.z + b.max.z) / 2);
}
/** наклоняет камеру так, чтобы все точки были ниже линии top (доля высоты кадра от верха) */
export function keepY(st: Stage, pts: THREE.Vector3[], top = 0.06) {
	const cm = st.cam; const t = Math.tan((cm.fov * PI) / 360); const lim = Math.atan((1 - 2 * top) * t);
	for (let k = 0; k < 3; k++) {
		cm.updateMatrixWorld(true); const inv = cm.matrixWorld.clone().invert(); let worst = 0;
		for (const p of pts) { const q = p.clone().applyMatrix4(inv); if (q.z > -0.05) continue; const a = Math.atan2(q.y, -q.z); if (a - lim > worst) worst = a - lim; }
		if (worst < 1e-4) break; cm.rotateX(worst); cm.updateMatrixWorld(true);
	}
}
/** extra — запас над головой в метрах для высокой причёски/шапки/пучка (0,1–0,2) */
export const keepHead = (st: Stage, c: Char, top = 0.06, extra = 0) => keepY(st, [headTop(c).add(V(0, extra * c.root.scale.y, 0))], top);
