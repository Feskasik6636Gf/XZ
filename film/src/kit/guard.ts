// Сторож подписей: любая надпись оверлея (text / chalkText / stext / bracket), вылезающая из безопасной зоны кадра
// (4 % по бокам, 5 % сверху и снизу), пишет в лог рендера QA_TEXT — tools/check.py qa считает это браком.
// r3: подпись не ложится на голову: если прямоугольник подписи задевает голову видимого персонажа (с запасом 3 % кадра),
// подпись сдвигается в ближайшее свободное место (сначала над головой, затем вбок или под неё), внутри безопасной зоны.
import * as THREE from 'three';
import type {Stage} from '../engine/stage';

const W = 1920, H = 1080, MX = W * 0.04, MY = H * 0.05, PAD = H * 0.03;
type Circ = [number, number, number];
function heads(st: Stage): Circ[] {
	const cam: any = (st as any).cam; if (!cam) return [];
	cam.updateMatrixWorld(true);
	const inv = cam.matrixWorldInverse; const out: Circ[] = [];
	const proj = (v: THREE.Vector3) => { const q = v.clone().project(cam); return [(q.x * 0.5 + 0.5) * W, (-q.y * 0.5 + 0.5) * H]; };
	for (const c of Object.values((st as any).chars ?? {}) as any[]) {
		if (!c?.root?.visible) continue;
		const hp: THREE.Vector3 = c.headPos();
		if (hp.clone().applyMatrix4(inv).z > -0.1) continue;
		const R = (c.ball ? (c.headR ?? 0.3) : 0.15) * (c.root.scale?.y ?? 1);
		const a = proj(hp), b = proj(hp.clone().add(new THREE.Vector3(0, R, 0)));
		const r = Math.hypot(a[0] - b[0], a[1] - b[1]) * 1.08;
		if (r < 6 || a[0] < -r || a[0] > W + r || a[1] < -r || a[1] > H + r) continue;
		out.push([a[0], a[1], r]);
	}
	return out;
}
const hit = (x0: number, y0: number, x1: number, y1: number, h: Circ[]) => h.some(([cx, cy, r]) => {
	const nx = Math.max(x0, Math.min(cx, x1)), ny = Math.max(y0, Math.min(cy, y1));
	return Math.hypot(nx - cx, ny - cy) < r + PAD;
});
export function installTextGuard(st: Stage) {
	const ov: any = st.ov;
	if (ov.__guard) return; ov.__guard = true;
	const text0 = ov.text.bind(ov);
	ov.text = (str: string, x: number, y: number, size: number, o: any = {}) => {
		if ((o.prog ?? 1) > 0.05 && str.trim() && !o.noGuard) {
			const s = Math.max(size * (ov.textScale ?? 1), 56), w = s * 0.56 * str.length;
			const al = o.align ?? 'center'; const off = al === 'left' || al === 'start' ? 0 : al === 'right' || al === 'end' ? -w : -w / 2;
			if (w > W - 2 * MX || s * 1.05 > H - 2 * MY) { if ((o.prog ?? 1) > 0.5) console.warn(`QA_TEXT "${str}" x=${Math.round(x)} y=${Math.round(y)} size=${Math.round(s)}`); }
			else {
				const clampXY = (px: number, py: number): [number, number] => {
					const x0 = px + off; if (x0 < MX) px += MX - x0; else if (x0 + w > W - MX) px -= x0 + w - (W - MX);
					if (py - s * 0.6 < MY) py += MY - (py - s * 0.6); else if (py + s * 0.45 > H - MY) py -= py + s * 0.45 - (H - MY);
					return [px, py];
				};
				[x, y] = clampXY(x, y);
				const hs = heads(st);
				const box = (px: number, py: number): [number, number, number, number] => [px + off, py - s * 0.6, px + off + w, py + s * 0.45];
				if (hs.length && hit(...box(x, y), hs)) {
					// candidates: step away from each head (above first), keep the nearest free one inside the frame
					const cands: [number, number, number][] = [];
					for (const [cx, cy, r] of hs) {
						cands.push([x, cy - r - PAD - s * 0.45 - 6, 1], [cx - r - PAD - (off + w) - 6, y, 1.3], [cx + r + PAD - off + 6, y, 1.3], [x, cy + r + PAD + s * 0.6 + 6, 1.8]);
					}
					let best: [number, number] | null = null, bd = 1e9;
					for (const c of cands) {
						const [px, py] = clampXY(c[0], c[1]);
						if (hit(...box(px, py), hs)) continue;
						const d = Math.hypot(px - x, py - y) * c[2]; if (d < bd) { bd = d; best = [px, py]; }
					}
					if (best) [x, y] = best; else if ((o.prog ?? 1) > 0.5) console.warn(`QA_TEXTHEAD "${str}" x=${Math.round(x)} y=${Math.round(y)}`);
				}
			}
		}
		return text0(str, x, y, size, o);
	};
}
