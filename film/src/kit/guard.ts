// Сторож подписей: любая надпись оверлея (text / chalkText / stext / bracket), вылезающая из безопасной зоны кадра
// (4 % по бокам, 5 % сверху и снизу), пишет в лог рендера QA_TEXT — tools/check.py qa считает это браком.
import type {Stage} from '../engine/stage';

const W = 1920, H = 1080, MX = W * 0.04, MY = H * 0.05;
export function installTextGuard(st: Stage) {
	const ov: any = st.ov;
	if (ov.__guard) return; ov.__guard = true;
	const text0 = ov.text.bind(ov);
	ov.text = (str: string, x: number, y: number, size: number, o: any = {}) => {
		if ((o.prog ?? 1) > 0.5 && str.trim()) {
			const s = Math.max(size * (ov.textScale ?? 1), 56), w = s * 0.56 * str.length;
			const al = o.align ?? 'center'; const x0 = al === 'left' || al === 'start' ? x : al === 'right' || al === 'end' ? x - w : x - w / 2;
			// r2: slide the caption back inside the safe zone (it follows a tracked point that can drift to the edge); report only if it cannot fit
			if (w > W - 2 * MX || s * 1.05 > H - 2 * MY) console.warn(`QA_TEXT "${str}" x=${Math.round(x)} y=${Math.round(y)} size=${Math.round(s)}`);
			else {
				if (x0 < MX) x += MX - x0; else if (x0 + w > W - MX) x -= x0 + w - (W - MX);
				if (y - s * 0.6 < MY) y += MY - (y - s * 0.6); else if (y + s * 0.45 > H - MY) y -= y + s * 0.45 - (H - MY);
			}
		}
		return text0(str, x, y, size, o);
	};
}
