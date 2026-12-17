// r4: close-up framing by the bar (QUALITY §2): the head takes `head` of the frame height (0.34-0.41), the eyes sit on the `eye` line
// from the top (≈0.40). The camera distance comes from the head size and the lens; `dir` is the direction from the head to the camera.
import * as THREE from 'three';
import {cam} from './drift';
import type {Stage} from '../engine/stage';
import type {Char} from '../engine/char';

export function frameHead(st: Stage, c: Char, dir: number[], o: {head?: number; eye?: number; fov?: number; T?: number; sh?: number; roll?: number; push?: number} = {}) {
	const fov = o.fov ?? 34, head = o.head ?? 0.36, eye = o.eye ?? 0.4;
	const hp = c.headPos(); const s = c.root.scale.y;
	const R = ((c as any).ball ? ((c as any).headR ?? 0.3) : 0.13) * s;
	const frameH = (2 * R) / head;
	const dist = frameH / 2 / Math.tan((fov * Math.PI) / 360) * (o.push ?? 1);
	const ty = hp.y - (0.5 - eye) * frameH;
	const d = new THREE.Vector3(dir[0], dir[1], dir[2]).normalize();
	const p = [hp.x + d.x * dist, ty + d.y * dist, hp.z + d.z * dist];
	cam(st, p, [hp.x, ty, hp.z], fov, o.roll ?? 0, o.sh ?? 0, o.T ?? 0);
	return {p, dist};
}
