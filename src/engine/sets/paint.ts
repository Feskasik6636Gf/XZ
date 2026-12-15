// Canvas painting helpers for sets: facades, shop fronts, ground textures, posters, wallpaper.
import * as THREE from 'three';

export const rng = (seed: number) => {
	let s = (seed * 9301 + 49297) % 233280 || 1;
	return () => {
		s = (s * 16807) % 2147483647;
		return (s & 0xffffff) / 0x1000000;
	};
};
export type Ctx = CanvasRenderingContext2D;
export function canvas(w: number, h: number): [HTMLCanvasElement, Ctx] {
	const c = document.createElement('canvas');
	c.width = w;
	c.height = h;
	return [c, c.getContext('2d')!];
}
export function tex(c: HTMLCanvasElement, o: {srgb?: boolean; repeat?: boolean; mip?: boolean} = {}) {
	const t = new THREE.CanvasTexture(c);
	if (o.srgb !== false) t.colorSpace = THREE.SRGBColorSpace;
	if (o.repeat !== false) t.wrapS = t.wrapT = THREE.RepeatWrapping;
	t.anisotropy = 8;
	if (o.mip === false) {
		t.generateMipmaps = false;
		t.minFilter = THREE.LinearFilter;
	}
	t.magFilter = THREE.LinearFilter;
	t.needsUpdate = true;
	return t;
}
/** value noise speckle over the whole canvas (adds paint grain) */
export function grain(x: Ctx, w: number, h: number, amp: number, seed = 1, scale = 1) {
	const r = rng(seed);
	const id = x.getImageData(0, 0, w, h);
	const d = id.data;
	if (scale <= 1) {
		for (let i = 0; i < d.length; i += 4) {
			const n = (r() - 0.5) * amp;
			d[i] += n; d[i + 1] += n; d[i + 2] += n;
		}
	} else {
		const gw = Math.ceil(w / scale) + 1, gh = Math.ceil(h / scale) + 1;
		const g = new Float32Array(gw * gh).map(() => r() - 0.5);
		for (let y = 0; y < h; y++) for (let xx = 0; xx < w; xx++) {
			const fx = xx / scale, fy = y / scale, ix = Math.floor(fx), iy = Math.floor(fy), tx = fx - ix, ty = fy - iy;
			const a = g[iy * gw + ix], b = g[iy * gw + ix + 1], c = g[(iy + 1) * gw + ix], e = g[(iy + 1) * gw + ix + 1];
			const n = (a + (b - a) * tx + (c - a) * ty + (a - b - c + e) * tx * ty) * amp;
			const i = (y * w + xx) * 4;
			d[i] += n; d[i + 1] += n; d[i + 2] += n;
		}
	}
	x.putImageData(id, 0, 0);
}
export function shade(hex: string, k: number) {
	const c = new THREE.Color(hex);
	if (k >= 0) c.lerp(new THREE.Color(1, 1, 1), k);
	else c.multiplyScalar(1 + k);
	return '#' + c.getHexString();
}

// ---------- facades ----------
export type FacadeStyle = {wall: string; trim: string; glass: string; brick?: boolean; arch?: boolean; frame?: string};
export const FACADES: FacadeStyle[] = [
	{wall: '#b0574a', trim: '#efe3cf', glass: '#3a4360', brick: true},
	{wall: '#c98f6a', trim: '#f4ead8', glass: '#36405a', brick: true},
	{wall: '#d9c39c', trim: '#8a6a52', glass: '#3a4664'},
	{wall: '#9fb0c4', trim: '#f2efe8', glass: '#33405c'},
	{wall: '#8d5a4a', trim: '#e8dcc6', glass: '#2f3854', brick: true, arch: true},
	{wall: '#e5d5b8', trim: '#6e7f8e', glass: '#3b4868'},
	{wall: '#a6b79a', trim: '#f0ead8', glass: '#36425c'},
	{wall: '#c4a4b8', trim: '#f3ece4', glass: '#384260'},
];
const CURT = ['#e7c46a', '#d8705c', '#7fa6c9', '#f0e6d2', '#9cc38a', '#c98ab4', '#f4a259'];
/**
 * One tile = `bays` window bays by `floors` floors; 1 bay = 3 m wide, 1 floor = 3.1 m.
 * Returns colour map and emissive (lit window) map.
 */
export function facade(st: FacadeStyle, seed: number, bays = 4, floors = 4, px = 192) {
	const W = bays * px, H = Math.round(floors * px * 1.033);
	const fh = H / floors;
	const [c, x] = canvas(W, H);
	const [ce, xe] = canvas(W, H);
	const r = rng(seed);
	x.fillStyle = st.wall;
	x.fillRect(0, 0, W, H);
	if (st.brick) {
		// brick courses
		const bh = px / 22;
		for (let y = 0; y < H; y += bh) {
			const off = (Math.floor(y / bh) % 2) * px * 0.06;
			for (let xx = -off; xx < W; xx += px * 0.12) {
				x.fillStyle = shade(st.wall, (r() - 0.5) * 0.16);
				x.fillRect(xx + 1, y + 1, px * 0.12 - 2, bh - 2);
			}
		}
	}
	grain(x, W, H, 14, seed, 1);
	grain(x, W, H, 26, seed + 7, px * 0.7);
	xe.fillStyle = '#000';
	xe.fillRect(0, 0, W, H);
	for (let f = 0; f < floors; f++) {
		const y0 = f * fh;
		// floor band / string course
		x.fillStyle = shade(st.wall, -0.18);
		x.fillRect(0, y0 + fh - px * 0.05, W, px * 0.05);
		for (let b = 0; b < bays; b++) {
			const ww = px * 0.46, wh = fh * 0.56, wx = b * px + (px - ww) / 2, wy = y0 + fh * 0.2;
			// lintel + sill
			x.fillStyle = st.trim;
			if (st.arch) {
				x.beginPath(); x.ellipse(wx + ww / 2, wy + 2, ww * 0.62, px * 0.12, 0, Math.PI, 0); x.fill();
			} else x.fillRect(wx - px * 0.05, wy - px * 0.07, ww + px * 0.1, px * 0.07);
			x.fillRect(wx - px * 0.06, wy + wh, ww + px * 0.12, px * 0.06);
			x.fillStyle = 'rgba(0,0,0,0.25)';
			x.fillRect(wx - px * 0.05, wy + wh + px * 0.06, ww + px * 0.1, px * 0.03);
			// frame + glass
			x.fillStyle = st.frame ?? '#f3efe6';
			x.fillRect(wx - 4, wy - 4, ww + 8, wh + 8);
			const lit = r() < 0.32;
			const g = x.createLinearGradient(wx, wy, wx + ww, wy + wh);
			g.addColorStop(0, shade(st.glass, 0.25)); g.addColorStop(0.5, st.glass); g.addColorStop(1, shade(st.glass, -0.2));
			x.fillStyle = g;
			x.fillRect(wx, wy, ww, wh);
			// sky reflection streak
			x.fillStyle = 'rgba(200,215,240,0.22)';
			x.beginPath(); x.moveTo(wx + ww * 0.15, wy + wh); x.lineTo(wx + ww * 0.45, wy + wh); x.lineTo(wx + ww * 0.85, wy); x.lineTo(wx + ww * 0.55, wy); x.fill();
			const curt = r();
			const cc = CURT[Math.floor(r() * CURT.length)];
			if (lit) {
				xe.fillStyle = r() < 0.5 ? '#ffcf8a' : '#ffe2a8';
				xe.fillRect(wx, wy, ww, wh);
			}
			if (curt < 0.55) {
				// side curtains
				x.fillStyle = cc;
				const cw = ww * (0.18 + r() * 0.15);
				x.fillRect(wx, wy, cw, wh); x.fillRect(wx + ww - cw, wy, cw, wh);
				x.fillStyle = 'rgba(0,0,0,0.18)';
				x.fillRect(wx + cw - 3, wy, 3, wh); x.fillRect(wx + ww - cw, wy, 3, wh);
				if (lit) { xe.fillStyle = '#4a2a10'; xe.fillRect(wx, wy, cw, wh); xe.fillRect(wx + ww - cw, wy, cw, wh); }
			} else if (curt < 0.75) {
				// blind half down
				const bh = wh * (0.25 + r() * 0.5);
				x.fillStyle = shade(cc, 0.35);
				x.fillRect(wx, wy, ww, bh);
				x.fillStyle = 'rgba(0,0,0,0.12)';
				for (let k = 0; k < bh; k += 6) x.fillRect(wx, wy + k, ww, 1.5);
				if (lit) { xe.fillStyle = '#5a3a18'; xe.fillRect(wx, wy, ww, bh); }
			}
			// mullions
			x.fillStyle = st.frame ?? '#f3efe6';
			x.fillRect(wx + ww / 2 - 2.5, wy, 5, wh);
			x.fillRect(wx, wy + wh * 0.38, ww, 4);
			if (lit) { xe.fillStyle = '#000'; xe.fillRect(wx + ww / 2 - 2.5, wy, 5, wh); xe.fillRect(wx, wy + wh * 0.38, ww, 4); }
		}
	}
	return {map: tex(c), emi: tex(ce)};
}

// ---------- shop fronts (ground floor): `bays` bays of 3 m, 4.4 m tall ----------
const SHOPS = [
	['GROCERY', '#2f7d5b'], ['PHARMACY', '#2c8a6e'], ['CAFE', '#b5482f'], ['TACOS', '#d4892a'], ['FLOWERS', '#c44f7a'], ['BAKERY', '#a8682e'],
	['SHOE REPAIR', '#45628f'], ['SPORTS', '#c23b3b'], ['PRODUCE', '#4f8d3a'], ['PIZZA', '#cc3d2b'], ['BOOKS', '#5a4f8f'], ['TIRE SHOP', '#33424f'],
];
export function shopfront(seed: number, wallCol: string, bays = 4, px = 192) {
	const W = bays * px, H = Math.round(px * 1.47);
	const [c, x] = canvas(W, H);
	const [ce, xe] = canvas(W, H);
	const r = rng(seed);
	x.fillStyle = shade(wallCol, -0.1);
	x.fillRect(0, 0, W, H);
	grain(x, W, H, 16, seed, 1);
	xe.fillStyle = '#000';
	xe.fillRect(0, 0, W, H);
	let b = 0;
	while (b < bays) {
		const n = Math.min(bays - b, 1 + Math.floor(r() * 2));
		const [name, col] = SHOPS[Math.floor(r() * SHOPS.length)];
		const x0 = b * px + 10, w = n * px - 20;
		// sign band
		x.fillStyle = col;
		x.fillRect(x0, H * 0.08, w, H * 0.2);
		x.fillStyle = 'rgba(0,0,0,0.25)';
		x.fillRect(x0, H * 0.28 - 4, w, 4);
		x.fillStyle = '#fff8e8';
		x.font = `900 ${Math.round(Math.min(H * 0.13, (w / Math.max(4, name.length)) * 1.45))}px Montserrat`;
		x.textAlign = 'center'; x.textBaseline = 'middle';
		x.fillText(name, x0 + w / 2, H * 0.185);
		xe.fillStyle = '#6b5a3a';
		xe.fillText(name, x0 + w / 2, H * 0.185);
		// glazing
		const gy = H * 0.34, gh = H * 0.6;
		x.fillStyle = '#2a2f40';
		x.fillRect(x0, gy, w, gh);
		const lit = r() < 0.8;
		const g = x.createLinearGradient(0, gy, 0, gy + gh);
		g.addColorStop(0, '#5f6f8f'); g.addColorStop(1, '#2a3048');
		x.fillStyle = g;
		x.fillRect(x0 + 6, gy + 6, w - 12, gh - 12);
		// interior shelves / goods silhouettes
		for (let k = 0; k < 3; k++) {
			const sy = gy + gh * (0.3 + k * 0.22);
			x.fillStyle = 'rgba(20,20,30,0.55)';
			x.fillRect(x0 + 10, sy, w - 20, 5);
			for (let q = x0 + 14; q < x0 + w - 20; q += 10 + r() * 14) {
				x.fillStyle = CURT[Math.floor(r() * CURT.length)];
				x.globalAlpha = 0.65;
				const hh = 8 + r() * 18;
				x.fillRect(q, sy - hh, 6 + r() * 8, hh);
				x.globalAlpha = 1;
			}
		}
		if (lit) {
			const ge = xe.createLinearGradient(0, gy, 0, gy + gh);
			ge.addColorStop(0, '#ffe3a8'); ge.addColorStop(1, '#c98a40');
			xe.fillStyle = ge;
			xe.fillRect(x0 + 6, gy + 6, w - 12, gh - 12);
		}
		// door
		const dx = x0 + (r() < 0.5 ? 14 : w - px * 0.32 - 14);
		x.fillStyle = '#3b3330';
		x.fillRect(dx, gy + gh * 0.12, px * 0.32, gh * 0.88);
		x.fillStyle = '#7f90ab';
		x.fillRect(dx + 8, gy + gh * 0.18, px * 0.32 - 16, gh * 0.5);
		// reflection streak
		x.fillStyle = 'rgba(220,230,255,0.18)';
		x.beginPath(); x.moveTo(x0 + w * 0.2, gy + gh); x.lineTo(x0 + w * 0.35, gy + gh); x.lineTo(x0 + w * 0.55, gy); x.lineTo(x0 + w * 0.4, gy); x.fill();
		// paper ads stuck on glass
		for (let k = 0; k < 2; k++) if (r() < 0.6) { x.fillStyle = r() < 0.5 ? '#fff6dc' : '#ffd84a'; x.fillRect(x0 + 20 + r() * (w - 60), gy + gh * (0.55 + r() * 0.2), 22, 30); }
		b += n;
	}
	// plinth
	x.fillStyle = shade(wallCol, -0.35);
	x.fillRect(0, H * 0.95, W, H * 0.05);
	return {map: tex(c), emi: tex(ce)};
}

// ---------- ground / material textures ----------
export function gravel(seed = 3, size = 512, base = '#8c8794') {
	const [c, x] = canvas(size, size);
	const r = rng(seed);
	x.fillStyle = base;
	x.fillRect(0, 0, size, size);
	for (let i = 0; i < size * size / 14; i++) {
		x.fillStyle = shade(base, (r() - 0.5) * 0.5);
		const s = 1 + r() * 3;
		x.fillRect(r() * size, r() * size, s, s);
	}
	grain(x, size, size, 30, seed + 1, 64);
	// tar seams
	x.strokeStyle = 'rgba(40,36,48,0.55)';
	x.lineWidth = 3;
	for (let i = 0; i < 3; i++) { x.beginPath(); x.moveTo(0, (i + 0.5) * size / 3); x.lineTo(size, (i + 0.5) * size / 3 + (r() - 0.5) * 20); x.stroke(); }
	return tex(c);
}
export function asphalt(seed = 5, size = 1024, base = '#5d5a68') {
	const [c, x] = canvas(size, size);
	const r = rng(seed);
	x.fillStyle = base;
	x.fillRect(0, 0, size, size);
	grain(x, size, size, 22, seed, 1);
	grain(x, size, size, 30, seed + 2, 90);
	// patches and cracks
	for (let i = 0; i < 6; i++) {
		x.fillStyle = shade(base, (r() - 0.6) * 0.25);
		x.globalAlpha = 0.6;
		x.beginPath();
		const cx = r() * size, cy = r() * size, rw = 40 + r() * 120;
		x.ellipse(cx, cy, rw, rw * (0.4 + r() * 0.6), r() * 3, 0, 7);
		x.fill();
	}
	x.globalAlpha = 1;
	x.strokeStyle = 'rgba(25,22,35,0.6)';
	x.lineWidth = 2;
	for (let i = 0; i < 9; i++) {
		x.beginPath();
		let px = r() * size, py = r() * size;
		x.moveTo(px, py);
		for (let k = 0; k < 8; k++) { px += (r() - 0.5) * 60; py += (r() - 0.5) * 60; x.lineTo(px, py); }
		x.stroke();
	}
	return tex(c);
}
export function pavers(seed = 9, size = 512, base = '#a49fa8') {
	const [c, x] = canvas(size, size);
	const r = rng(seed);
	const n = 8, s = size / n;
	x.fillStyle = shade(base, -0.3);
	x.fillRect(0, 0, size, size);
	for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
		x.fillStyle = shade(base, (r() - 0.5) * 0.14);
		x.fillRect(i * s + 2, j * s + 2, s - 4, s - 4);
	}
	grain(x, size, size, 18, seed, 1);
	return tex(c);
}
export function wallpaper(seed = 11) {
	const S = 512;
	const [c, x] = canvas(S, S);
	x.fillStyle = '#7fa6bf';
	x.fillRect(0, 0, S, S);
	// soft vertical stripes with thin pin lines
	for (let i = 0; i < 8; i++) {
		x.fillStyle = i % 2 ? '#86adc5' : '#789fb8';
		x.fillRect(i * S / 8, 0, S / 8, S);
		x.fillStyle = 'rgba(240,235,220,0.28)';
		x.fillRect(i * S / 8, 0, 2, S);
	}
	grain(x, S, S, 10, seed, 1);
	grain(x, S, S, 14, seed + 1, 80);
	return tex(c);
}
export function woodPlanks(seed = 13, base = '#b9875a') {
	const S = 512;
	const [c, x] = canvas(S, S);
	const r = rng(seed);
	const n = 6, h = S / n;
	for (let i = 0; i < n; i++) {
		x.fillStyle = shade(base, (r() - 0.5) * 0.18);
		x.fillRect(0, i * h, S, h);
		x.strokeStyle = 'rgba(80,45,20,0.18)';
		for (let k = 0; k < 6; k++) { x.beginPath(); const yy = i * h + r() * h; x.moveTo(0, yy); x.bezierCurveTo(S * 0.3, yy + (r() - 0.5) * 8, S * 0.6, yy + (r() - 0.5) * 8, S, yy); x.stroke(); }
		x.fillStyle = 'rgba(60,30,15,0.5)';
		x.fillRect(0, i * h, S, 2);
		const cut = r() * S;
		x.fillRect(cut, i * h, 2, h);
	}
	grain(x, S, S, 10, seed, 1);
	return tex(c);
}
