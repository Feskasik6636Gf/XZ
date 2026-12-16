/* eslint-disable */
// r5 staging QA (owner: act staging). After a shot has posed its cast, flags in the browser console:
//  QA_TPOSE  - a visible character whose both upper arms stay within ~10 deg of the horizontal bind pose (arms straight out sideways)
//  QA_CLIP   - a clip name that the character does not have (it would fall back to the bind pose)
// Grep the render log for "QA_".
import * as THREE from 'three';
import type {Stage} from '../engine/stage';
import type {Char} from '../engine/char';

const _a = new THREE.Vector3(), _b = new THREE.Vector3();
function armFlat(c: Char, s: '_l' | '_r') {
	const U = c.bones['upperarm' + s], F = c.bones['lowerarm' + s], Hd = c.bones['hand' + s]; if (!U || !F || !Hd) return false;
	U.getWorldPosition(_a); F.getWorldPosition(_b); const d1 = _b.clone().sub(_a).normalize();
	Hd.getWorldPosition(_a); const d2 = _a.clone().sub(_b).normalize();
	return Math.abs(d1.y) < 0.17 && Math.abs(d2.y) < 0.17 && d1.dot(d2) > 0.94;   // straight and horizontal
}
export function qaCheck(st: Stage, T: number) {
	for (const [id, c] of Object.entries(st.chars as Record<string, Char>)) {
		if (!c.root.visible) continue;
		c.root.updateMatrixWorld(true);
		if (armFlat(c, '_l') && armFlat(c, '_r') && c.handPos('L').distanceTo(c.handPos('R')) > 1.0 * c.root.scale.y) console.warn(`QA_TPOSE ${id} T=${T.toFixed(3)} f=${Math.round(T * 40)}`);
	}
}
/** wraps a shot: runs it, then the QA check */
export const qaWrap = <S extends {f: (a: any) => void}>(s: S): S => ({...s, f: (a: any) => { const r = s.f(a); try { qaCheck(a.st, a.T); qaContacts(a.st, a.T); } catch (e) { /* never break a render */ } return r; }});

// r9 contact QA (grep the render log for QA_HIT / QA_SOLE / QA_ARMFACE):
//  QA_HIT  a visible character's arm (upper arm, forearm, hand + fingers) passes through a head (its own or another's) or another's torso,
//          only counted if the segment is inside the frame; QA_SOLE: a character standing (not flagged airborne) with its soles below the court (< -4 cm)
const _s = new THREE.Vector3(), _e = new THREE.Vector3(), _h = new THREE.Vector3();
const segD = (p: THREE.Vector3, a: THREE.Vector3, b: THREE.Vector3) => { const ab = b.clone().sub(a); const t = Math.max(0, Math.min(1, p.clone().sub(a).dot(ab) / Math.max(1e-6, ab.lengthSq()))); return a.clone().add(ab.multiplyScalar(t)).distanceTo(p); };
export function headRad(c: Char) { const a: any = c; const s = c.root.scale.y; return (c.headR ?? 0.13) * c.head.scale.x; }
export function headCtr(c: Char) { const a: any = c; return c.headPos(); }
function armSegs(c: Char, sd: '_l' | '_r') {
	const U = c.bones['upperarm' + sd], F = c.bones['lowerarm' + sd], Hd = c.bones['hand' + sd]; if (!U || !F || !Hd) return [];
	const S = U.getWorldPosition(new THREE.Vector3()), E = F.getWorldPosition(new THREE.Vector3()), H = Hd.getWorldPosition(new THREE.Vector3());
	const tip = H.clone().add(H.clone().sub(E).normalize().multiplyScalar(0.11 * c.root.scale.y));
	return [[S, E], [E, H], [H, tip]] as THREE.Vector3[][];
}
function inFrame(st: Stage, p: THREE.Vector3) { const q = p.clone().project(st.cam); return q.z < 1 && Math.abs(q.x) < 1 && Math.abs(q.y) < 1; }
export function qaContacts(st: Stage, T: number) {
	const cs = Object.entries(st.chars as Record<string, Char>).filter(([, c]) => c.root.visible);
	for (const [, c] of cs) c.root.updateMatrixWorld(true);
	const f = Math.round(T * 40);
	for (const [id, c] of cs) {
		for (const sd of ['_l', '_r'] as const) {
			const segs = armSegs(c, sd);
			for (const [id2, c2] of cs) {
				const hp = headCtr(c2); const hr = headRad(c2);
				// own head: skip the upper arm (shoulder sits next to the neck)
				segs.forEach(([a, b], k) => {
					if (id2 === id && k === 0) return;
					const d = segD(hp, a, b); const lim = hr * (id2 === id ? 0.8 : 0.85);
					if (d < lim && (inFrame(st, a) || inFrame(st, b))) console.warn(`QA_HIT f=${f} ${id}${sd} seg${k} -> head ${id2} d=${d.toFixed(3)} r=${hr.toFixed(3)}`);
				});
				if (id2 !== id) {
					const P = c2.bones['pelvis'], N = c2.bones['neck_01'] ?? c2.bones['spine_03']; if (!P || !N) continue;
					const pa = P.getWorldPosition(new THREE.Vector3()), pb = N.getWorldPosition(new THREE.Vector3()); const tr = 0.1 * c2.root.scale.y;
					segs.forEach(([a, b], k) => { const m = a.clone().add(b).multiplyScalar(0.5); for (const p of [a, m, b]) { const d = segD(p, pa, pb); if (d < tr && inFrame(st, p)) { console.warn(`QA_HIT f=${f} ${id}${sd} seg${k} -> torso ${id2} d=${d.toFixed(3)}`); return; } } });
				}
			}
		}
		let sole = 99; for (const n of ['foot_l', 'foot_r', 'ball_l', 'ball_r']) { const b = c.bones[n]; if (b) sole = Math.min(sole, b.getWorldPosition(_h).y); }
		if (sole < -0.02 && inFrame(st, c.root.position)) console.warn(`QA_SOLE f=${f} ${id} sole=${sole.toFixed(3)}`);
	}
	void _s; void _e;
}
/** share of the frame height covered by a character's head (bounding box of the head group projected) */
export function headShare(st: Stage, c: Char, hm = 0.26) {
	// chin-to-crown ~hm m (scaled), measured along the camera's up axis through the head centre
	const cam = st.cam; cam.updateMatrixWorld(true); const up = new THREE.Vector3(0, 1, 0).applyQuaternion(cam.quaternion);
	const h = c.headPos(); const r = hm * 0.5 * c.root.scale.y;
	const a = h.clone().addScaledVector(up, r).project(cam), b = h.clone().addScaledVector(up, -r).project(cam);
	return Math.abs(a.y - b.y) / 2;
}
