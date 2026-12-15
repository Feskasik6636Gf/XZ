// Сторож подписей: любая надпись оверлея (text / chalkText / stext / bracket), вылезающая из безопасной зоны кадра
// (4 % по бокам, 5 % сверху и снизу), пишет в лог рендера QA_TEXT — tools/check.py qa считает это браком.
import type {Stage} from '../engine/stage';

const W = 1920, H = 1080, MX = W * 0.04, MY = H * 0.05;
export function installTextGuard(st: Stage) {
	const ov: any = st.ov;
	if (ov.__guard) return; ov.__guard = true;
	const text0 = ov.text.bind(ov);
	ov.text = (str: string, x: number, y: number, size: number, o: any = {}) => {
		if (str.trim() && (o.align ?? 'center') === 'center') {      // fit: shrink and slide the label so it stays inside the safe zone
			const sc = ov.textScale ?? 1, w0 = size * sc * 0.56 * str.length, room = W - 2 * MX - 20;
			if (w0 > room) size *= room / w0;
			const hw = size * sc * 0.56 * str.length / 2;
			x = Math.min(Math.max(x, MX + 10 + hw), W - MX - 10 - hw);
		}
		if ((o.prog ?? 1) > 0.5 && str.trim()) {
			const s = Math.max(size * (ov.textScale ?? 1), 56), w = s * 0.56 * str.length;
			const al = o.align ?? 'center'; const x0 = al === 'left' || al === 'start' ? x : al === 'right' || al === 'end' ? x - w : x - w / 2;
			if (x0 < MX || x0 + w > W - MX || y - s * 0.6 < MY || y + s * 0.45 > H - MY)
				console.warn(`QA_TEXT "${str}" x=${Math.round(x)} y=${Math.round(y)} size=${Math.round(s)}`);
		}
		return text0(str, x, y, size, o);
	};
}
