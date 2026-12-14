// Anime face drawn on a high-resolution canvas (used as a texture on the ball head or on a decal hugging a modelled head).
// Coordinates below are designed for a 1024 px canvas and scaled to the real canvas size.

export type EyeKind = 'dot' | 'wide' | 'closed' | 'happy' | 'half' | 'tiny' | 'x' | 'angry' | 'sad' | 'sleepy' | 'star';
export type MouthKind = 'flat' | 'smile' | 'open' | 'teeth' | 'o' | 'frown' | 'smirk' | 'grin' | 'laugh' | 'none'
	| 'gritted' | 'shout' | 'cat' | 'wavy' | 'pout' | 'tongue' | 'small' | 'smile_open' | 'sneer';

export type Face = {
	brow: number;      // -1 angry .. +1 worried
	browY: number;     // raise
	eye: EyeKind;
	look: [number, number];
	mouth: MouthKind;
	blush: number; sweat: number; talk: number; scale: number;
	blink?: number;    // 0 open .. 1 closed (upper lid)
	vein?: number;     // anger vein 0..1
	tear?: number;     // 0..1
	gloom?: number;    // dread lines on the forehead 0..1
	lines?: number;    // worry / strain creases 0..1 (auto from |brow| if undefined)
	shine?: number;    // extra eye sparkle 0..1
	/** eye drawing: 'ink' = bold simple black almond eyes (medium / action shots), 'anime' = detailed iris + highlights (extreme close-ups),
	 *  'auto' (default) = chosen from the head's on-screen size */
	eyeStyle?: 'auto' | 'ink' | 'anime';
	jaw?: number;      // jaw drop 0..1 (opens 'o' / 'open' / 'shout' / 'laugh' much taller)
	browAsym?: number; // -1..1: raise one brow (smug / sceptical)
	lineK?: number;    // extra line-weight multiplier (default 1)
	// ---- acted holds (round 3) ----
	/** tear welling on the lower lid 0..1 (wet lens + bigger, wobbling highlights) */
	tearWell?: number;
	/** a single tear running down the cheek: 0 = at the lid .. 1 = at the jaw (draw a wet track above it); <= 0 none */
	tearRun?: number;
	/** mouth trembling 0..1 (needs wobT to animate) */
	tremble?: number;
	/** eye highlights wobble / watery eyes 0..1 (needs wobT) */
	shimmer?: number;
	/** time in seconds for tremble / shimmer phase (pass the shot time T) */
	wobT?: number;
	/** lower lids raised 0..1 (squint, held-back crying, pained) */
	lidLow?: number;
	/** pupil size multiplier (0.5 = shocked pinpoints, 1.3 = soft / moved) */
	pupil?: number;
};
export const FACE: Face = {brow: 0, browY: 0, eye: 'dot', look: [0, 0], mouth: 'flat', blush: 0, sweat: 0, talk: 0, scale: 1.22};
/** expression presets: c.setFace({...FACES.shocked, look: [0.2, 0]}) */
export const FACES: Record<string, Partial<Face>> = {
	calm: {},
	determined: {brow: -0.75, eye: 'dot', mouth: 'flat'},
	angry: {brow: -1, eye: 'angry', mouth: 'gritted', vein: 0.8},
	grin: {brow: -0.35, eye: 'half', mouth: 'grin'},
	smug: {brow: -0.25, eye: 'half', mouth: 'smirk', browAsym: 0.7},
	shocked: {brow: 0.9, browY: 0.7, eye: 'wide', mouth: 'o', jaw: 1, sweat: 2, lines: 0.6},
	jawdrop: {brow: 0.8, browY: 0.9, eye: 'tiny', mouth: 'o', jaw: 1, sweat: 3, lines: 0.8},
	laugh: {brow: 0.35, eye: 'happy', mouth: 'laugh', talk: 0.6, blush: 0.25},
	worried: {brow: 0.85, eye: 'sad', mouth: 'wavy', sweat: 1, lines: 0.7},
	scared: {brow: 1, browY: 0.5, eye: 'wide', mouth: 'gritted', sweat: 2, lines: 0.8},
	happy: {brow: 0.2, eye: 'happy', mouth: 'smile_open'},
	strain: {brow: -0.9, eye: 'closed', mouth: 'gritted', sweat: 2, vein: 0.6},
};
/** per-draw level of detail, set by Char from the head's on-screen size: px = screen px per 1024-design canvas px */
export type FaceLod = {px: number; ball?: boolean};
let LW = 1, INK = false, BALL = true, TREM = 0, TREMT = 0, FAR = 1;

/** where features sit on the canvas (1024 px design units) and per-character drawing style */
export type FaceStyle = {
	signature?: boolean;
	cx: number; eyeY: number; eyeDX: number; eyeW: number; eyeH: number; mouthY: number; mouthW: number; browGap: number;
	ink: string; skin: string; skinShade: string; iris: string; irisLight: string; white: string; brow: string; lip?: string;
	browThick: number; browLen: number; browArch: number; lashes: number; lowerLid: number; irisSize: number; teeth: string;
	freckles?: boolean; wrinkles?: boolean; stubble?: string; glasses?: boolean; mouthInk?: string;
	/** 'ink' eye style overrides: eye spacing, mouth height, almond width/height factors */
	inkEyeDX?: number; inkMouthY?: number; inkW?: number; inkH?: number;
	/** uniform scale of the whole mouth drawing around its centre (decal faces: the canvas covers less of the head) */
	mouthScale?: number;
	/** draw a simple ink nose (modelled heads, whose sculpted nose is shaded flat) */
	nose?: number;
	/** full-beard looks: beard colour painted inside the beard shell's mouth opening [cx, cy, rx, ry] (design px) */
	beardFill?: string; beardHole?: number[];
	/** child: no forehead creases (worry = small knit ticks), round soft cheeks, bigger irises in 'tiny' */
	young?: boolean;
	/** resting cheek colour 0..1 (soft round blush, no hatch) */
	cheek?: number;
	/** drawn adult structure: cheekbone ticks + nasolabial folds 0..1 */
	cheekLines?: number;
};
export const HERO_STYLE: FaceStyle = {
	cx: 512, eyeY: 470, eyeDX: 172, eyeW: 90, eyeH: 106, mouthY: 690, mouthW: 1.3, browGap: 1, ink: '#1f1a34', skin: '#f1edfb', skinShade: '#b9aee0',
	iris: '#231d40', irisLight: '#6a5aa8', white: '#fbfaff', brow: '#1f1a34', browThick: 2.0, browLen: 1.1, browArch: 0.22, lashes: 3, lowerLid: 0.6, irisSize: 0.95, teeth: '#ffffff', inkEyeDX: 150, inkMouthY: 665, inkW: 0.5, inkH: 0.72,
};

const TAU = Math.PI * 2;
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));

function rgba(hex: string, a: number) {
	const n = parseInt(hex.slice(1), 16);
	return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
}

/** tapered stroke along a quadratic curve: width w0 at start → w1 at end */
function taper(c: CanvasRenderingContext2D, x0: number, y0: number, qx: number, qy: number, x1: number, y1: number, w0: number, w1: number, col: string) {
	const N = 18; const L: number[][] = [], R: number[][] = [];
	for (let i = 0; i <= N; i++) {
		const t = i / N; const it = 1 - t;
		const x = it * it * x0 + 2 * it * t * qx + t * t * x1, y = it * it * y0 + 2 * it * t * qy + t * t * y1;
		const dx = 2 * it * (qx - x0) + 2 * t * (x1 - qx), dy = 2 * it * (qy - y0) + 2 * t * (y1 - qy);
		const l = Math.hypot(dx, dy) || 1; const w = lerp(w0, w1, t) / 2;
		L.push([x - (dy / l) * w, y + (dx / l) * w]); R.push([x + (dy / l) * w, y - (dx / l) * w]);
	}
	c.fillStyle = col; c.beginPath(); c.moveTo(L[0][0], L[0][1]);
	for (const p of L) c.lineTo(p[0], p[1]);
	for (let i = R.length - 1; i >= 0; i--) c.lineTo(R[i][0], R[i][1]);
	c.closePath(); c.fill();
	c.beginPath(); c.arc(x0, y0, w0 / 2, 0, TAU); c.arc(x1, y1, w1 / 2, 0, TAU); c.fill();
}

// ---------------- eyes ----------------
function eye(c: CanvasRenderingContext2D, f: Face, st: FaceStyle, side: number, x: number, y: number, k: number) {
	const ink = st.ink;
	const w = st.eyeW * k, h = st.eyeH * k;
	const kind = f.eye;
	if(st.signature && kind==='dot' && f.eyeStyle!=='anime'){
		// The oval silhouette remains legible even when the highlights disappear in wide shots.
		const open=(1-clamp(f.blink??0))*(1-.62*clamp(f.lidLow??0));
		const xx=x+f.look[0]*21*k, yy=y+f.look[1]*14*k;
		const rx=54*k, ry=Math.max(6*k,96*k*open);
		c.save();c.translate(xx,yy);c.scale(rx,ry);
		const oval=(x:number,y:number,w:number,h:number,col:string|CanvasGradient)=>{
			c.fillStyle=col;c.beginPath();c.ellipse(x,y,w,h,0,0,TAU);c.fill();
		};
		oval(0,0,1,1,'#210f1a');c.clip();
		if(open>.14){
			const iris=c.createLinearGradient(0,-.6,0,1);
			iris.addColorStop(0,'#23101c');iris.addColorStop(.57,'#3f1926');iris.addColorStop(1,'#ae5540');
			oval(0,.05,.88,.85,iris);
			const size=clamp(f.pupil??1,.48,1.25);
			oval(0,-.12,.7*size,.75*size,'#1e101c');
			const glint=1+.28*(f.shine??0)+.17*(f.shimmer??0)*Math.sin(16*(f.wobT??0));
			oval(-.29,-.47,.295*glint,.177*glint,'#fffaf3');
			oval(.35,-.23,.122,.07,'#fff6f1');
			oval(.31,.61,.13,.06,'#efb299');
			if(f.tearWell)oval(0,.87,.91,.16*clamp(f.tearWell),'#b3dafa');
		}
		c.restore();return;
	}
	const lx = f.look[0], ly = f.look[1];
	c.lineCap = 'round'; c.lineJoin = 'round';
	const lw = LW;
	if (kind === 'closed' || kind === 'happy' || kind === 'x' || kind === 'star') {
		c.strokeStyle = ink;
		if (kind === 'closed') {
			taper(c, x - side * w * 1.0, y + h * 0.05, x, y + h * 0.42, x + side * w * 1.05, y - h * 0.02, 12 * k * lw, 20 * k * lw, ink);
			if (!INK) for (let i = 0; i < st.lashes; i++) taper(c, x + side * w * (0.8 + i * 0.12), y + h * (0.04 - i * 0.05), x + side * w * (1.0 + i * 0.12), y + h * (0.08 - i * 0.06), x + side * w * (1.12 + i * 0.12), y + h * (0.16 - i * 0.04), 7 * k * lw, 1, ink);
		} else if (kind === 'happy') {
			taper(c, x - side * w * 0.95, y + h * 0.3, x, y - h * 0.62, x + side * w * 0.95, y + h * 0.3, 15 * k * lw, 15 * k * lw, ink);
		} else if (kind === 'x') {
			c.lineWidth = 15 * k * lw;
			c.beginPath(); c.moveTo(x - w * 0.6, y - h * 0.45); c.lineTo(x + w * 0.6, y + h * 0.45); c.moveTo(x + w * 0.6, y - h * 0.45); c.lineTo(x - w * 0.6, y + h * 0.45); c.stroke();
		} else {
			c.fillStyle = ink; star(c, x, y, w * 0.85, w * 0.36, 5); c.fill();
			c.fillStyle = '#ffe36a'; star(c, x, y, w * 0.62, w * 0.25, 5); c.fill();
		}
		return;
	}
	if (INK && kind !== 'wide' && kind !== 'tiny') { inkEye(c, f, st, side, x, y, k); return; }
	// open-eye family
	let open = 1, irisK = st.irisSize, pupilK = 0.48, ww = w, hh = h;
	if (kind === 'wide') { ww = w * 1.12; hh = h * 1.12; irisK = 0.52; pupilK = 0.55; }
	if (kind === 'tiny') { ww = w * 1.05; hh = h * 1.08; irisK = st.young ? 0.42 : 0.2; pupilK = st.young ? 0.5 : 1; }
	pupilK *= f.pupil ?? 1;
	const wt = f.wobT ?? 0, shm = clamp((f.shimmer ?? 0) + (f.tearWell ?? 0) * 0.7);
	if (kind === 'half' || kind === 'sleepy') open = kind === 'half' ? 0.52 : 0.38;
	if (kind === 'sad') open = 0.8;
	const blink = clamp(f.blink ?? 0);
	// lid line: an angled cut. angry: inner corner down; worried/sad: outer corner down
	const angry = kind === 'angry' ? 1 : clamp(-f.brow);
	const worried = kind === 'sad' ? 1 : clamp(f.brow);
	const top = y - hh;            // top of the eye white
	const bot = y + hh * 0.92;
	// lid height at inner (i) and outer (o) corners as fraction from top (0 = fully open)
	let li = 1 - open, lo = 1 - open;
	li += angry * 0.42; lo += angry * 0.06;
	lo += worried * 0.26; li -= worried * 0.02;
	li = lerp(li, 1.02, blink); lo = lerp(lo, 1.02, blink);
	const xi = x - side * ww, xo = x + side * ww;             // inner/outer x
	const ylid = (fr: number) => lerp(top, bot, clamp(fr, 0, 1.05));
	// eye-white shape: almond, taller toward outer side
	const shape = () => {
		c.beginPath();
		c.moveTo(xi, y + hh * 0.05);
		c.bezierCurveTo(xi, top - hh * 0.05, xo, top - hh * 0.2, xo, y - hh * 0.05);
		c.bezierCurveTo(xo + side * ww * 0.02, bot, xi, bot + hh * 0.05, xi, y + hh * 0.05);
		c.closePath();
	};
	c.save();
	shape(); c.clip();
	c.fillStyle = st.white; c.fillRect(x - ww * 1.5, top - hh, ww * 3, hh * 3.2);
	// soft shade under the upper lid
	// flat lavender band under the upper lid (cel look, no gradient)
	c.fillStyle = rgba(st.skinShade, 0.7); c.fillRect(x - ww * 1.5, top - hh, ww * 3, hh * 1.0 + (li + lo) * 0.5 * (bot - top) + hh * 0.34);
	// iris
	const ix = x + lx * ww * 0.32, iy = y + 4 * k + ly * hh * 0.22;
	const irx = ww * irisK * 0.82, iry = hh * irisK * 0.86;
	if (kind === 'tiny' && !st.young) {
		c.fillStyle = ink; c.beginPath(); c.ellipse(ix, iy, 11 * k, 13 * k, 0, 0, TAU); c.fill();
	} else {
		if (!BALL) {
			// round 6, designed faces (ref secondary cast): a simple flat iris, a lighter lower part as ONE cel step, thin outline
			c.fillStyle = st.iris; c.beginPath(); c.ellipse(ix, iy, irx, iry, 0, 0, TAU); c.fill();
			c.save(); c.clip(); c.fillStyle = rgba(st.irisLight, 0.55); c.beginPath(); c.ellipse(ix, iy + iry * 0.75, irx * 1.1, iry * 0.62, 0, 0, TAU); c.fill(); c.restore();
			c.strokeStyle = ink; c.lineWidth = 4 * k * lw; c.beginPath(); c.ellipse(ix, iy, irx, iry, 0, 0, TAU); c.stroke();
		} else {
			const g = c.createLinearGradient(0, iy - iry, 0, iy + iry);
			g.addColorStop(0, st.iris); g.addColorStop(0.55, st.iris); g.addColorStop(1, st.irisLight);
			c.fillStyle = g; c.beginPath(); c.ellipse(ix, iy, irx, iry, 0, 0, TAU); c.fill();
			c.strokeStyle = ink; c.lineWidth = 6 * k * lw; c.stroke();
			// inner ring
			c.strokeStyle = rgba(st.irisLight, 0.55); c.lineWidth = 3.5 * k; c.beginPath(); c.ellipse(ix, iy + iry * 0.06, irx * 0.68, iry * 0.7, 0, 0.15 * Math.PI, 0.85 * Math.PI); c.stroke();
		}
		// pupil
		c.fillStyle = ink; c.beginPath(); c.ellipse(ix, iy + iry * 0.04, irx * pupilK, iry * pupilK * 0.95, 0, 0, TAU); c.fill();
		// highlights: big upper, small lower
		const sh = (1 + (f.shine ?? 0) * 0.4 + shm * 0.35) * (1 + 0.12 * shm * Math.sin(wt * 13 + side));
		const jx = shm * irx * 0.07 * Math.sin(wt * 9.3 + side * 1.7), jy = shm * iry * 0.05 * Math.cos(wt * 7.1 + side);
		// watery: a light lens over the bottom of the iris
		if (shm > 0) { c.fillStyle = `rgba(190,225,255,${0.45 * shm})`; c.beginPath(); c.ellipse(ix, iy + iry * 0.55, irx * 0.95, iry * 0.42, 0, 0, Math.PI); c.fill(); }
		c.fillStyle = '#ffffff';
		const hk = BALL ? 1 : 0.8;
		c.beginPath(); c.ellipse(ix + side * irx * 0.18 + irx * 0.12 + jx, iy - iry * 0.42 + jy, irx * 0.26 * sh * hk, iry * 0.22 * sh * hk, 0, 0, TAU); c.fill();
		if (BALL || shm > 0.2) { c.beginPath(); c.arc(ix - irx * 0.32 - jx * 0.6, iy + iry * 0.42 - jy, irx * 0.11 * sh, 0, TAU); c.fill(); }
		if ((f.shine ?? 0) > 0.3 || shm > 0.3) { c.beginPath(); c.arc(ix + irx * 0.4 + jx, iy + iry * 0.2, irx * 0.08 * sh, 0, TAU); c.fill(); }
	}
	// lid fill (skin) above the lid line
	c.fillStyle = st.skin;
	c.beginPath();
	c.moveTo(xi - side * 10, top - hh);
	c.lineTo(xi - side * 10, ylid(li));
	c.quadraticCurveTo(x, lerp(ylid(li), ylid(lo), 0.5) - hh * 0.12 * (1 - Math.max(li, lo)), xo + side * 10, ylid(lo));
	c.lineTo(xo + side * 10, top - hh); c.closePath(); c.fill();
	const ll = clamp(f.lidLow ?? 0);
	if (ll > 0) { const yb = lerp(bot, y, ll * 0.75); c.fillStyle = st.skin; c.beginPath(); c.moveTo(xi - side * 10, bot + hh); c.lineTo(xi - side * 10, yb + hh * 0.1); c.quadraticCurveTo(x, yb - hh * 0.15 * ll, xo + side * 10, yb); c.lineTo(xo + side * 10, bot + hh); c.closePath(); c.fill(); }
	c.restore();
	// welling tear: a wet lens sitting on the lower lid, bulging past it
	const tw = clamp(f.tearWell ?? 0);
	if (tw > 0) {
		const yb = lerp(bot, y, ll * 0.75) - 2 * k;
		c.fillStyle = `rgba(175,220,255,${0.55 + 0.3 * tw})`; c.strokeStyle = rgba(ink, 0.55); c.lineWidth = 3.5 * k * lw;
		c.beginPath(); c.moveTo(x - side * ww * 0.75, yb - hh * 0.05); c.quadraticCurveTo(x, yb + hh * (0.18 + 0.32 * tw), x + side * ww * 0.95, yb - hh * 0.12); c.quadraticCurveTo(x, yb - hh * 0.1 * tw, x - side * ww * 0.75, yb - hh * 0.05); c.fill(); c.stroke();
		c.fillStyle = '#ffffff'; c.beginPath(); c.ellipse(x + side * ww * 0.35 + Math.sin(wt * 8) * 3 * k, yb + hh * 0.08 * tw, 7 * k, 4 * k, 0.2, 0, TAU); c.fill();
	}
	// upper lid line (thick, tapering, lashes at the outer corner)
	const yi = Math.min(ylid(li), y + hh * 0.05 + 2), yo = Math.min(ylid(lo), y + hh);
	const qy = lerp(yi, yo, 0.5) - hh * 0.12 * (1 - Math.max(li, lo));
	if (blink > 0.85) {
		taper(c, xi, y + hh * 0.08, x, y + hh * 0.3, xo, y + hh * 0.02, 11 * k * lw, 19 * k * lw, ink);
	} else {
		taper(c, xi + side * 2, yi, x, qy, xo + side * ww * 0.08, yo, (BALL ? 10 : 7) * k * lw, (BALL ? 25 : 17) * k * lw, ink);
		for (let i = 0; i < st.lashes; i++) {
			const ex = xo + side * ww * 0.06, ey = yo + i * 9 * k;
			taper(c, ex - side * 8 * k, ey, ex + side * 14 * k, ey - 6 * k + i * 4 * k, ex + side * (24 + i * 4) * k, ey - 4 * k + i * 10 * k, 9 * k * lw, 1, ink);
		}
		// lower lid: short light stroke
		if (st.lowerLid > 0 || ll > 0) {
			const yb = lerp(bot, y, ll * 0.75);
			c.strokeStyle = rgba(st.ink, Math.min(1, 0.8 * Math.max(st.lowerLid, ll))); c.lineWidth = (5 + 3 * ll) * k * lw;
			c.beginPath(); c.moveTo(x - side * ww * (0.35 + 0.4 * ll), yb + 3 * k); c.quadraticCurveTo(x + side * ww * 0.3, yb + 8 * k - ll * 10 * k, xo - side * ww * 0.05, Math.min(yb, y + hh * 0.45)); c.stroke();
		}
		// crease above the eye (double lid)
		c.strokeStyle = rgba(st.ink, BALL ? 0.45 : 0.3); c.lineWidth = (BALL ? 4 : 3) * k * lw;
		c.beginPath(); c.moveTo(x - side * ww * 0.55, top - hh * 0.12 + li * hh * 0.4); c.quadraticCurveTo(x + side * ww * 0.25, top - hh * 0.28 + li * hh * 0.3, xo, top + hh * 0.05 + lo * hh * 0.4); c.stroke();
	}
	if (kind === 'wide' || kind === 'tiny') {
		// shock: thin outline around the whole white
		c.strokeStyle = ink; c.lineWidth = 6 * k * lw; shape(); c.stroke();
	}
}
/** bold simple eye of the original's medium shots: a solid black almond, the top cut by the lid line (angry: inner corner down,
 *  worried: outer corner down), one crisp highlight */
function inkEye(c: CanvasRenderingContext2D, f: Face, st: FaceStyle, side: number, x0: number, y0: number, k: number) {
	const ink = st.ink, kind = f.eye;
	const lx = f.look[0], ly = f.look[1];
	const ww = Math.max(1, st.eyeW * k * (st.inkW ?? 0.62)), hh = Math.max(1, st.eyeH * k * (st.inkH ?? 0.72));
	const x = x0 + lx * ww * 0.35, y = y0 + ly * hh * 0.25;
	let open = 1;
	if (kind === 'half' || kind === 'sleepy') open = kind === 'half' ? 0.55 : 0.4;
	if (kind === 'sad') open = 0.85;
	const blink = clamp(f.blink ?? 0);
	const angry = kind === 'angry' ? 1 : clamp(-f.brow);
	const worried = kind === 'sad' ? 1 : clamp(f.brow);
	const top = y - hh, bot = y + hh;
	let li = (1 - open) * 0.9 + angry * 0.4 - worried * 0.02, lo = (1 - open) * 0.9 + angry * 0.04 + worried * 0.3;
	li = lerp(li, 1.02, blink); lo = lerp(lo, 1.02, blink);
	const xi = x - side * ww * 1.25, xo = x + side * ww * 1.25;
	const yl = (fr: number) => lerp(top, bot, clamp(fr, -0.1, 1.05));
	const yi = yl(li), yo = yl(lo);
	const shape = () => {
		c.beginPath();
		// egg: a touch narrower at the top, fuller below
		c.moveTo(x, top);
		c.bezierCurveTo(x + ww * 0.62, top, x + ww, y - hh * 0.45, x + ww, y + hh * 0.05);
		c.bezierCurveTo(x + ww, y + hh * 0.62, x + ww * 0.55, bot, x, bot);
		c.bezierCurveTo(x - ww * 0.55, bot, x - ww, y + hh * 0.62, x - ww, y + hh * 0.05);
		c.bezierCurveTo(x - ww, y - hh * 0.45, x - ww * 0.62, top, x, top);
		c.closePath();
	};
	c.save();
	shape(); c.clip();
	c.fillStyle = ink; c.fillRect(x - ww * 2, top - hh, ww * 4, hh * 4);
	// highlight (below the lid)
	const hy = Math.max(y - hh * 0.32, lerp(yi, yo, 0.5) + hh * 0.3);
	c.fillStyle = '#ffffff';
	c.beginPath(); c.ellipse(x + side * ww * 0.3, hy, ww * 0.24, hh * 0.2, -side * 0.4, 0, TAU); c.fill();
	if ((f.shine ?? 0) > 0.3) { c.beginPath(); c.arc(x - side * ww * 0.3, y + hh * 0.45, ww * 0.12, 0, TAU); c.fill(); }
	// lid: skin above the cut line
	c.fillStyle = st.skin;
	c.beginPath(); c.moveTo(xi, top - hh * 2); c.lineTo(xi, yi); c.lineTo(xo, yo); c.lineTo(xo, top - hh * 2); c.closePath(); c.fill();
	const ll = clamp(f.lidLow ?? 0);
	if (ll > 0) { const yb = lerp(bot, y, ll * 0.7); c.beginPath(); c.moveTo(xi, bot + hh * 2); c.lineTo(xi, yb); c.quadraticCurveTo(x, yb - hh * 0.2, xo, yb); c.lineTo(xo, bot + hh * 2); c.closePath(); c.fill(); }
	c.restore();
	const tw = clamp(f.tearWell ?? 0);
	if (tw > 0) { c.fillStyle = `rgba(175,220,255,${0.6 + 0.3 * tw})`; c.beginPath(); c.ellipse(x, lerp(bot, y, ll * 0.7) - hh * 0.05, ww * 1.05, hh * (0.12 + 0.25 * tw), 0, 0, Math.PI); c.fill(); c.fillStyle = '#fff'; c.beginPath(); c.arc(x + side * ww * 0.4, bot, ww * 0.12, 0, TAU); c.fill(); }
	// the cut edge as a bold lid stroke that overshoots slightly at the outer corner
	if (Math.max(li, lo) > 0.04) {
		const sx = x - side * ww * 0.95, ex = x + side * ww * 1.12;
		const t0 = (sx - xi) / (xo - xi), t1 = (ex - xi) / (xo - xi);
		taper(c, sx, lerp(yi, yo, t0), lerp(sx, ex, 0.5), lerp(yi, yo, (t0 + t1) / 2), ex, lerp(yi, yo, t1), 7 * k * LW, 11 * k * LW, ink);
	}
}
function star(c: CanvasRenderingContext2D, x: number, y: number, r0: number, r1: number, n: number) {
	c.beginPath();
	for (let i = 0; i < n * 2; i++) { const a = -Math.PI / 2 + (i * Math.PI) / n; const r = i % 2 ? r1 : r0; c.lineTo(x + Math.cos(a) * r, y + Math.sin(a) * r); }
	c.closePath();
}

// ---------------- brows ----------------
function brow(c: CanvasRenderingContext2D, f: Face, st: FaceStyle, side: number, x: number, ey: number, k: number) {
	const w = st.eyeW * k * 1.15 * st.browLen, th = 22 * k * st.browThick * lerp(1, LW, 0.6);
	const asym = (f.browAsym ?? 0) * side;
	const by = ey - st.eyeH * k * (INK ? 1.12 : 1.25) * st.browGap - (f.browY + Math.max(0, asym) * 0.8) * 34 * k + (f.eye === 'wide' || f.eye === 'tiny' ? -16 * k : 0);
	const ang = clamp(f.brow - Math.max(0, asym) * 0.5 + Math.max(0, -asym) * 0.25, -1.2, 1.2); // -1 angry: inner end down; +1 worried: inner end up
	const xi = x - side * w * 0.95, xo = x + side * w * 1.05;
	const yi = by - ang * 30 * k + (ang < 0 ? 10 * k : 0), yo = by + ang * 10 * k - 4 * k + (ang < 0 ? -8 * k : 0);
	const arch = st.browArch * (1 - Math.abs(ang) * 0.6);
	const qx = lerp(xi, xo, 0.45), qy = lerp(yi, yo, 0.45) - 22 * k * arch + (ang > 0.4 ? 8 * k : 0);
	if(st.signature){
		const thick=43*k*Math.min(1.22,LW);
		const archY=qy-15*k;
		c.save();
		taper(c,xi,yi+7*k,qx,archY+9*k,xo+side*14*k,yo+7*k,thick,13*k,'rgba(134,47,61,.22)');
		taper(c,xi,yi,qx,archY,xo+side*14*k,yo,thick,14*k,st.brow);
		c.restore();return;
	}
	// thick inner end, thin outer tip; a lighter under-stroke gives the brush look of the original
	taper(c, xi, yi, qx, qy, xo, yo, th * 1.2, th * 0.25, st.brow);
	c.globalAlpha = 0.25; taper(c, xi, yi + th * 0.55, qx, qy + th * 0.5, xo - side * w * 0.2, yo + th * 0.35, th * 0.5, th * 0.1, st.brow); c.globalAlpha = 1;
}

// ---------------- mouths ----------------
function mouth(c: CanvasRenderingContext2D, f: Face, st: FaceStyle, x: number, y: number, k: number) {
	const ink = st.mouthInk ?? st.ink, W = 46 * k * st.mouthW;
	// modelled (decal) heads seen small: a thinner mouth line, the fat ink stroke read as a moustache
	const talk = clamp(f.talk), jaw = clamp(f.jaw ?? 0), MW = (BALL ? LW * (INK ? 2.3 : 1.25) : Math.min(FAR > 1 ? 3.0 * FAR : 3.0, LW * (INK ? 1.35 : 1.1))) * (f.lineK ?? 1);
	let m = f.mouth;
	if (m === 'gritted') m = 'teeth';
	const inside = '#3a1424', tongue = '#e0607a', teeth = st.teeth;
	c.lineCap = 'round'; c.lineJoin = 'round';
	const line = (pts: number[], w0: number, w1: number) => {
		if (TREM > 0.05) { const N = 10; c.strokeStyle = ink; c.lineWidth = (w0 + w1) * 0.5 * MW; c.lineCap = 'round'; c.beginPath(); for (let i = 0; i <= N; i++) { const t = i / N, it = 1 - t; const px = it * it * pts[0] + 2 * it * t * pts[2] + t * t * pts[4], py = it * it * pts[1] + 2 * it * t * pts[3] + t * t * pts[5] + Math.sin(t * 17 + TREMT * 31) * 4 * k * TREM * Math.sin(t * Math.PI); if (i) c.lineTo(px, py); else c.moveTo(px, py); } c.stroke(); return; }
		taper(c, pts[0], pts[1], pts[2], pts[3], pts[4], pts[5], w0 * MW, w1 * MW, ink);
	};
	// open shape helper: top curve + bottom curve, filled dark, with optional teeth rows and tongue
	const openM = (w: number, hTop: number, hBot: number, o: {upper?: number; lower?: number; tongue?: boolean; skew?: number} = {}) => {
		const sk = (o.skew ?? 0) * w;
		c.save();
		c.beginPath();
		c.moveTo(x - w, y + sk * 0.2);
		c.quadraticCurveTo(x, y - hTop * 2 + sk * 0.1, x + w, y - sk * 0.2);
		c.quadraticCurveTo(x, y + hBot * 2, x - w, y + sk * 0.2);
		c.closePath();
		c.fillStyle = inside; c.fill();
		c.clip();
		if (o.tongue) { c.fillStyle = tongue; c.beginPath(); c.ellipse(x + w * 0.1, y + Math.abs(hBot) * 1.35, w * 0.62, Math.abs(hBot) * 0.7 + 2, 0, 0, TAU); c.fill(); }
		const H = Math.abs(hTop + hBot);
		const topY = (t: number) => y - 4 * t * (1 - t) * hTop, botY = (t: number) => y + 4 * t * (1 - t) * hBot;
		const band = (fy: (t: number) => number, th: number) => {
			c.fillStyle = teeth; c.beginPath();
			for (let i = 0; i <= 16; i++) { const t = i / 16; c.lineTo(x - w + 2 * w * t, fy(t) - 4 * Math.sign(th)); }
			for (let i = 16; i >= 0; i--) { const t = i / 16; c.lineTo(x - w + 2 * w * t, fy(t) + th); }
			c.closePath(); c.fill();
			c.strokeStyle = rgba('#8c80b8', 0.7); c.lineWidth = 2.5 * k * MW; c.beginPath();
			for (let i = 1; i < 6; i++) { const t = i / 6; const tx = x - w + 2 * w * t; c.moveTo(tx, fy(t)); c.lineTo(tx, fy(t) + th * 0.95); }
			c.stroke();
		};
		if (o.upper) band(topY, Math.max(7 * k, H * 0.3 * o.upper));
		if (o.lower) band(botY, -Math.max(6 * k, H * 0.22 * o.lower));
		c.restore();
		c.strokeStyle = ink; c.lineWidth = 7 * k * MW;
		c.beginPath(); c.moveTo(x - w, y + sk * 0.2); c.quadraticCurveTo(x, y - hTop * 2 + sk * 0.1, x + w, y - sk * 0.2); c.quadraticCurveTo(x, y + hBot * 2, x - w, y + sk * 0.2); c.closePath(); c.stroke();
	};
	switch (m) {
		case 'none': break;
		case 'flat':
			if (talk > 0.12) openM(W * 0.7, 3 * k, (6 + 22 * talk) * k, {upper: 0.5, tongue: talk > 0.5});
			else if (INK) line([x - W * 1.05, y + 1, x, y - 1 * k, x + W * 1.05, y + 1], 10 * k, 10 * k);
			else { line([x - W * 0.9, y + 1, x, y - 2 * k, x + W * 0.9, y + 1], 10 * k, 10 * k);
				c.strokeStyle = rgba(st.skinShade, 0.9); c.lineWidth = 5 * k * MW; c.beginPath(); c.moveTo(x - W * 0.45, y + 34 * k); c.quadraticCurveTo(x, y + 40 * k, x + W * 0.45, y + 34 * k); c.stroke(); }
			break;
		case 'small':
			line([x - W * 0.45, y, x, y + 4 * k, x + W * 0.45, y], 9 * k, 9 * k); break;
		case 'smile':
			if(st.signature && talk<=.15){
				const r=8*k*Math.min(LW,1.4);
				taper(c,x-W*1.16,y-15*k,x-4*k,y+48*k,x+W*1.17,y-20*k,2.25*r,1.23*r,ink);
				taper(c,x-28*k,y+37*k,x+3*k,y+45*k,x+29*k,y+35*k,4*k,1*k,'rgba(167,72,80,.36)');
				break;
			}
			if (talk > 0.15) { openM(W * 1.1, -6 * k, (16 + 22 * talk) * k, {upper: 0.6, tongue: true}); break; }
			line([x - W * 1.15, y - 12 * k, x, y + 30 * k, x + W * 1.15, y - 12 * k], 8 * k, 8 * k);
			line([x - W * 1.3, y - 18 * k, x - W * 1.22, y - 12 * k, x - W * 1.08, y - 4 * k], 3 * k, 6 * k);
			line([x + W * 1.3, y - 18 * k, x + W * 1.22, y - 12 * k, x + W * 1.08, y - 4 * k], 3 * k, 6 * k);
			break;
		case 'smile_open':
			openM(W * 1.15, -8 * k, (24 + 14 * talk) * k, {upper: 0.7, tongue: true}); break;
		case 'smirk':
			line([x - W * 0.85, y + 6 * k, x + W * 0.1, y + 12 * k, x + W * 1.0, y - 16 * k], 7 * k, 11 * k);
			line([x + W * 1.0, y - 24 * k, x + W * 1.05, y - 17 * k, x + W * 0.94, y - 9 * k], 3 * k, 6 * k);
			c.strokeStyle = rgba(st.skinShade, 0.9); c.lineWidth = 5 * k * MW; c.beginPath(); c.moveTo(x - W * 0.2, y + 36 * k); c.quadraticCurveTo(x + W * 0.15, y + 41 * k, x + W * 0.5, y + 34 * k); c.stroke();
			break;
		case 'sneer':
			openM(W * 0.95, 6 * k, 10 * k, {upper: 1, skew: 0.35}); break;
		case 'frown':
			if (talk > 0.15) { openM(W * 0.9, 14 * k, (2 + 14 * talk) * k, {lower: 0.6}); break; }
			line([x - W * 0.95, y + 14 * k, x, y - 18 * k, x + W * 0.95, y + 14 * k], 8 * k, 8 * k); break;
		case 'o': case 'pout': {
			const r = (m === 'pout' ? 13 : 21 + 10 * talk + 16 * jaw) * k, ry = r * (1.1 + jaw * 1.1), cy = y + 4 * k + jaw * r * 0.9;
			c.fillStyle = inside; c.beginPath(); c.ellipse(x, cy, r * 0.85, ry, 0, 0, TAU); c.fill();
			c.fillStyle = tongue; c.beginPath(); c.ellipse(x, cy + ry * 0.55, r * 0.55, Math.max(1, ry * 0.3), 0, 0, TAU); c.fill();
			if (jaw > 0.3) { c.fillStyle = teeth; c.beginPath(); c.ellipse(x, cy - ry * 0.86, r * 0.5, Math.max(1, ry * 0.12), 0, 0, TAU); c.fill(); }
			c.strokeStyle = ink; c.lineWidth = 7 * k * MW; c.beginPath(); c.ellipse(x, cy, r * 0.85, ry, 0, 0, TAU); c.stroke();
			break;
		}
		case 'open':
			openM(W * 0.95, 8 * k, (22 + 20 * talk + 40 * jaw) * k, {upper: 0.8, tongue: true}); break;
		case 'laugh':
			openM(W * 1.5, -12 * k, (58 + 18 * talk + 30 * jaw) * k, {upper: 1.1, tongue: true}); break;
		case 'shout':
			openM(W * 1.15, 22 * k, (40 + 16 * talk + 44 * jaw) * k, {upper: 0.9, lower: 0.9, tongue: true}); break;
		case 'tongue':
			line([x - W * 1.0, y - 8 * k, x, y + 18 * k, x + W * 1.0, y - 8 * k], 8 * k, 8 * k);
			c.fillStyle = tongue; c.beginPath(); c.ellipse(x + W * 0.25, y + 20 * k, 17 * k, 22 * k, 0.2, 0, Math.PI); c.fill(); c.strokeStyle = ink; c.lineWidth = 6 * k * MW; c.stroke();
			break;
		case 'teeth': case 'grin': {
			const w = (m === 'grin' ? 1.45 : 1.0) * W, h = (m === 'grin' ? 30 : 22) * k;
			const curve = m === 'grin' ? 18 * k : 0;
			c.save();
			c.beginPath();
			c.moveTo(x - w, y - h * 0.5 - curve * 0.4);
			c.quadraticCurveTo(x, y - h * 0.5 + curve * 0.9, x + w, y - h * 0.5 - curve * 0.4);
			c.quadraticCurveTo(x + w * 1.06, y, x + w * 0.95, y + h * 0.3 - curve * 0.2);
			c.quadraticCurveTo(x, y + h * 0.6 + curve * 1.4, x - w * 0.95, y + h * 0.3 - curve * 0.2);
			c.quadraticCurveTo(x - w * 1.06, y, x - w, y - h * 0.5 - curve * 0.4);
			c.closePath();
			c.fillStyle = teeth; c.fill();
			c.clip();
			// gum shadow at the bottom of the upper row, tooth separations
			c.strokeStyle = rgba('#8c80b8', 0.75); c.lineWidth = 3 * k * MW;
			c.beginPath(); c.moveTo(x - w, y + curve * 0.35); c.quadraticCurveTo(x, y + curve * 0.95, x + w, y + curve * 0.35); c.stroke();
			c.beginPath();
			for (let i = -4; i <= 4; i++) { const tx = x + (i / 4.6) * w; const bow = curve * (1 - (i / 4.6) ** 2) * 0.9; c.moveTo(tx, y - h * 0.6 + bow * 0.5); c.lineTo(tx + i * 0.6 * k, y + h * 0.6 + bow); }
			c.stroke();
			c.restore();
			c.strokeStyle = ink; c.lineWidth = 7 * k * MW;
			c.beginPath();
			c.moveTo(x - w, y - h * 0.5 - curve * 0.4);
			c.quadraticCurveTo(x, y - h * 0.5 + curve * 0.9, x + w, y - h * 0.5 - curve * 0.4);
			c.quadraticCurveTo(x + w * 1.06, y, x + w * 0.95, y + h * 0.3 - curve * 0.2);
			c.quadraticCurveTo(x, y + h * 0.6 + curve * 1.4, x - w * 0.95, y + h * 0.3 - curve * 0.2);
			c.quadraticCurveTo(x - w * 1.06, y, x - w, y - h * 0.5 - curve * 0.4);
			c.closePath(); c.stroke();
			// strained corners
			line([x - w * 1.02, y - h * 0.6, x - w * 1.16, y - h * 0.1, x - w * 1.05, y + h * 0.5], 3 * k, 6 * k);
			line([x + w * 1.02, y - h * 0.6, x + w * 1.16, y - h * 0.1, x + w * 1.05, y + h * 0.5], 3 * k, 6 * k);
			break;
		}
		case 'cat':
			c.strokeStyle = ink; c.lineWidth = 8 * k * MW;
			c.beginPath(); c.moveTo(x - W * 0.9, y - 4 * k); c.quadraticCurveTo(x - W * 0.45, y + 22 * k, x, y); c.quadraticCurveTo(x + W * 0.45, y + 22 * k, x + W * 0.9, y - 4 * k); c.stroke(); break;
		case 'wavy':
			c.strokeStyle = ink; c.lineWidth = 8 * k * MW; c.beginPath();
			for (let i = 0; i <= 24; i++) { const t = i / 24; const px = x - W + t * 2 * W, py = y + Math.sin(t * Math.PI * 4) * 8 * k; if (i) c.lineTo(px, py); else c.moveTo(px, py); }
			c.stroke(); break;
	}
}

function drop(c: CanvasRenderingContext2D, x: number, y: number, s: number, ink: string, col = '#9fdcff') {
	c.fillStyle = col; c.strokeStyle = ink; c.lineWidth = 5 * s;
	c.beginPath(); c.moveTo(x, y - 30 * s); c.bezierCurveTo(x + 20 * s, y - 2 * s, x + 20 * s, y + 18 * s, x, y + 18 * s); c.bezierCurveTo(x - 20 * s, y + 18 * s, x - 20 * s, y - 2 * s, x, y - 30 * s); c.fill(); c.stroke();
	c.fillStyle = '#ffffff'; c.beginPath(); c.ellipse(x - 6 * s, y + 4 * s, 4 * s, 7 * s, 0.3, 0, TAU); c.fill();
}

/** draw a full face onto a square canvas of any size */
const GUARDED = new WeakSet<CanvasRenderingContext2D>();
/** negative radii throw in canvas: clamp them once per context */
function guard(ctx: CanvasRenderingContext2D) {
	if (GUARDED.has(ctx)) return; GUARDED.add(ctx);
	const e0 = ctx.ellipse, a0 = ctx.arc;
	(ctx as any).ellipse = function (x: number, y: number, rx: number, ry: number, ...r: any[]) { return (e0 as any).call(this, x, y, Math.max(0, rx), Math.max(0, ry), ...r); };
	(ctx as any).arc = function (x: number, y: number, rr: number, ...r: any[]) { return (a0 as any).call(this, x, y, Math.max(0, rr), ...r); };
}
/** line weight + eye style for a face seen at `lod.px` screen px per design px (undefined = close-up defaults) */
export function faceLodOf(f: Face, lod?: FaceLod) {
	const px = lod?.px ?? 1;
	const ball = lod?.ball ?? true;
	// lines must stay readable when the head is small on screen; detailed anime eyes only in big close-ups of the ball head
	const lw = clamp(Math.sqrt((ball ? 0.75 : 0.28) / Math.max(px, 1e-3)), 1, ball ? 2.2 : px < 0.06 ? 6 : 2.8) * (f.lineK ?? 1);   // round 5: far designed faces keep a drawing (bolder lines)
	const style = f.eyeStyle && f.eyeStyle !== 'auto' ? f.eyeStyle : ball ? (px > 1.2 ? 'anime' : 'ink') : px > 0.3 ? 'anime' : 'ink';
	return {lw: Math.round(lw * 10) / 10, ink: style === 'ink'};
}
export function drawFace(ctx: CanvasRenderingContext2D, f: Face, st: FaceStyle, lod?: FaceLod) {
	guard(ctx);
	const L = faceLodOf(f, lod); LW = L.lw; INK = L.ink; BALL = lod?.ball ?? true;
	if (INK) st = {...st, eyeDX: st.inkEyeDX ?? st.eyeDX, mouthY: st.inkMouthY ?? st.mouthY};
	// round 5: far faces (a few screen px) are never blank: the ink eyes grow so that mip-mapping still leaves two dark dots and a mouth
	FAR = !BALL && (lod?.px ?? 1) < 0.06 ? clamp(Math.sqrt(0.06 / Math.max(lod!.px, 1e-3)), 1, 2.0) : 1;
	if (FAR > 1) st = {...st, inkW: (st.inkW ?? 0.62) * FAR, inkH: (st.inkH ?? 0.72) * FAR};
	const S = ctx.canvas.width;
	ctx.setTransform(1, 0, 0, 1, 0, 0);
	ctx.clearRect(0, 0, S, S);
	ctx.setTransform(S / 1024, 0, 0, S / 1024, 0, 0);
	const k = (f.scale ?? 1.22) / 1.22;
	const cx = st.cx + f.look[0] * 14, cy = f.look[1] * 10;
	const ey = st.eyeY + cy, my = st.mouthY + cy;
	const ink = st.ink;
	if(st.signature){
		// Diffuse reflected colour on the cheeks, slight fringe shadow and a warm lower lip.
		for(const sd of [-1,1]){
			ctx.save();ctx.translate(cx+sd*249*k,ey+119*k);ctx.scale(1,.52);
			const flush=ctx.createRadialGradient(0,0,3,0,0,122*k);
			flush.addColorStop(0,'rgba(240,94,105,.29)');flush.addColorStop(1,'rgba(245,111,114,0)');
			ctx.fillStyle=flush;ctx.fillRect(-130*k,-130*k,260*k,260*k);
			ctx.restore();
		}
		const shade=ctx.createLinearGradient(0,130,0,365);
		shade.addColorStop(0,'rgba(102,32,61,.41)');shade.addColorStop(1,'rgba(132,42,67,0)');
		ctx.fillStyle=shade;ctx.fillRect(0,0,1024,365);
	}
	// blush with hatch lines
	if (f.blush > 0) {
		for (const s of [-1, 1]) {
			const bx = cx + s * (st.eyeDX + 18) * k, by = ey + st.eyeH * 1.35 * k;
			const g = ctx.createRadialGradient(bx, by, 4, bx, by, 70 * k);
			g.addColorStop(0, `rgba(255,118,150,${0.62 * f.blush})`); g.addColorStop(1, 'rgba(255,118,150,0)');
			ctx.fillStyle = g; ctx.beginPath(); ctx.ellipse(bx, by, 74 * k, 40 * k, 0, 0, TAU); ctx.fill();
			ctx.strokeStyle = `rgba(235,80,120,${0.8 * f.blush})`; ctx.lineWidth = 4 * k * LW; ctx.beginPath();
			for (let i = -1; i <= 1; i++) { ctx.moveTo(bx + i * 20 * k - 7 * k, by + 12 * k); ctx.lineTo(bx + i * 20 * k + 7 * k, by - 12 * k); }
			ctx.stroke();
		}
	}
	// resting cheek colour (kids): soft round blush, no hatch
	if (!BALL && (st.cheek ?? 0) > 0 && f.blush <= 0) for (const sd of [-1, 1]) {
		const bx = cx + sd * (st.eyeDX + 10) * k, by = ey + st.eyeH * 1.45 * k;
		const g = ctx.createRadialGradient(bx, by, 2, bx, by, 60 * k); g.addColorStop(0, `rgba(240,120,120,${0.4 * (st.cheek ?? 0)})`); g.addColorStop(1, 'rgba(240,120,120,0)');
		ctx.fillStyle = g; ctx.beginPath(); ctx.ellipse(bx, by, 64 * k, 36 * k, 0, 0, TAU); ctx.fill();
	}
	if (st.freckles) { ctx.fillStyle = rgba('#b0603a', 0.6); for (let i = 0; i < 14; i++) { const s = i % 2 ? 1 : -1; const a = i * 2.39; ctx.beginPath(); ctx.arc(cx + s * (st.eyeDX * 0.8 + Math.cos(a) * 40) * k, ey + st.eyeH * 1.3 * k + Math.sin(a) * 18 * k, 4 * k, 0, TAU); ctx.fill(); } }
	if (st.stubble) { const g = ctx.createRadialGradient(cx, my + 30 * k, 20, cx, my + 30 * k, 200 * k); g.addColorStop(0, rgba(st.stubble, 0.35)); g.addColorStop(1, rgba(st.stubble, 0)); ctx.fillStyle = g; ctx.fillRect(cx - 220 * k, my - 60 * k, 440 * k, 300 * k); }
	if (st.wrinkles) {
		ctx.strokeStyle = rgba(st.ink, 0.35); ctx.lineWidth = 4 * k * LW;
		for (const s of [-1, 1]) { ctx.beginPath(); ctx.moveTo(cx + s * 60 * k, my - 70 * k); ctx.quadraticCurveTo(cx + s * 86 * k, my - 20 * k, cx + s * 72 * k, my + 18 * k); ctx.stroke();
			ctx.beginPath(); ctx.moveTo(cx + s * (st.eyeDX + st.eyeW + 10) * k, ey - 6 * k); ctx.lineTo(cx + s * (st.eyeDX + st.eyeW + 34) * k, ey - 14 * k); ctx.moveTo(cx + s * (st.eyeDX + st.eyeW + 10) * k, ey + 10 * k); ctx.lineTo(cx + s * (st.eyeDX + st.eyeW + 34) * k, ey + 16 * k); ctx.stroke(); }
		ctx.beginPath(); ctx.moveTo(cx - 60 * k, ey - st.eyeH * 2.3 * k); ctx.quadraticCurveTo(cx, ey - st.eyeH * 2.45 * k, cx + 60 * k, ey - st.eyeH * 2.3 * k); ctx.stroke();
	}
	// gloom lines on the forehead
	if ((f.gloom ?? 0) > 0 && st.young) {
		// child dread: a cool shade washing down the forehead (no vertical strokes, they read as wrinkles)
		const eH = Math.max(st.eyeH, 72); const g0 = ey - eH * 3.6 * k, g1 = ey - eH * 1.3 * k;   // round 6: eyes got smaller, the wash stays on the forehead
		ctx.save(); ctx.translate(cx, g0); ctx.scale(1, (g1 - g0) / (230 * k));
		const g = ctx.createRadialGradient(0, 0, 0, 0, 0, 230 * k); g.addColorStop(0, `rgba(80,70,150,${0.5 * (f.gloom ?? 0)})`); g.addColorStop(0.55, `rgba(80,70,150,${0.3 * (f.gloom ?? 0)})`); g.addColorStop(1, 'rgba(80,70,150,0)');
		ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, 0, 230 * k, 0, Math.PI * 2); ctx.fill(); ctx.restore();
	} else if ((f.gloom ?? 0) > 0) {
		ctx.strokeStyle = rgba('#5b4f9a', 0.7 * (f.gloom ?? 0)); ctx.lineWidth = 6 * k * LW;
		for (let i = -4; i <= 4; i++) { const gx = cx + i * 34 * k; ctx.beginPath(); ctx.moveTo(gx, ey - st.eyeH * 3.4 * k); ctx.lineTo(gx, ey - st.eyeH * (2.1 - Math.abs(i) * 0.05) * k); ctx.stroke(); }
	}
	for (const s of [-1, 1]) eye(ctx, f, st, s, cx + s * st.eyeDX * k, ey, k);
	for (const s of [-1, 1]) brow(ctx, f, st, s, cx + s * st.eyeDX * k, ey, k);
	// creases between the brows
	const crease = f.lines ?? clamp((Math.abs(f.brow) - 0.55) / 0.45);
	if (crease > 0 && st.young) {
		// a child does not crease the forehead: two short knit ticks at the inner brow ends instead
		ctx.strokeStyle = rgba(st.ink, 0.55 * crease); ctx.lineWidth = 4 * k * LW; ctx.lineCap = 'round';
		const yb = ey - st.eyeH * (INK ? 1.25 : 1.45) * k - f.browY * 30 * k;
		for (const sd of [-1, 1]) { ctx.beginPath(); ctx.moveTo(cx + sd * 30 * k, yb - (f.brow > 0 ? 22 : 8) * k); ctx.lineTo(cx + sd * 20 * k, yb - (f.brow > 0 ? 6 : 24) * k); ctx.stroke(); }
	} else if (crease > 0) {
		ctx.strokeStyle = rgba(st.ink, 0.6 * crease); ctx.lineWidth = 4.5 * k * LW;
		const yb = ey - st.eyeH * 1.55 * k;
		if (f.brow < 0) for (const s of [-1, 1]) { ctx.beginPath(); ctx.moveTo(cx + s * 9 * k, yb - 26 * k); ctx.quadraticCurveTo(cx + s * 15 * k, yb - 4 * k, cx + s * 8 * k, yb + 16 * k); ctx.stroke(); }
		else for (let i = 0; i < 3; i++) { ctx.beginPath(); ctx.moveTo(cx - 34 * k, yb - 30 * k - i * 14 * k); ctx.quadraticCurveTo(cx, yb - 40 * k - i * 14 * k, cx + 34 * k, yb - 30 * k - i * 14 * k); ctx.stroke(); }
	}
	if (st.nose) drawNose(ctx, f, st, cx, ey, my, k);
	if (!BALL && st.cheekLines) drawCheekLines(ctx, st, cx, ey, my, k, f);
	if (st.beardFill && st.beardHole) {
		const [hx, hy, hrx, hry] = st.beardHole;
		ctx.fillStyle = st.beardFill; ctx.beginPath(); ctx.ellipse(hx, hy, hrx, hry, 0, 0, TAU); ctx.fill();
	}
	// r10: a full beard with the dropped-jaw opening (char.ts swaps the shell index): the gaping mouth fills that opening exactly —
	//      dark mouth, upper teeth row under the moustache, tongue at the bottom, inked lip line
	const BJ = (st as any).beardJaw as number[] | undefined;
	if (BJ && (f.jaw ?? 0) > 0.3 && /^(o|open|shout)$/.test(String(f.mouth))) {
		const [jx, jy, rx, ryT, ryB] = BJ; const g = 0.75 + 0.25 * clamp(f.jaw ?? 0);
		const ell = () => { ctx.beginPath(); ctx.ellipse(jx, jy, rx * 1.15, ryT * 1.12, 0, Math.PI, TAU); ctx.ellipse(jx, jy, rx * 1.15, ryB * 1.12, 0, 0, Math.PI); ctx.closePath(); };
		ctx.save(); ell(); ctx.fillStyle = '#2a0f1c'; ctx.fill(); ctx.clip();
		// throat shadow in the middle, tongue low
		ctx.fillStyle = '#16070f'; ctx.beginPath(); ctx.ellipse(jx, jy + ryB * 0.05, rx * 0.5, ryB * 0.55 * g, 0, 0, TAU); ctx.fill();
		ctx.fillStyle = '#d65a72'; ctx.beginPath(); ctx.ellipse(jx, jy + ryB * 1.05, rx * 0.85, ryB * 0.55, 0, 0, TAU); ctx.fill();
		ctx.fillStyle = '#f0a0b0'; ctx.beginPath(); ctx.ellipse(jx - rx * 0.2, jy + ryB * 0.75, rx * 0.3, ryB * 0.12, 0, 0, TAU); ctx.fill();
		// upper teeth: a white band hanging from the top edge, with a couple of gaps
		const ty = jy - ryT * 1.12; ctx.fillStyle = st.teeth ?? '#ffffff'; ctx.beginPath(); ctx.ellipse(jx, ty, rx * 0.8, ryT * 0.42, 0, 0, Math.PI); ctx.fill();
		ctx.strokeStyle = rgba('#8c80b8', 0.7); ctx.lineWidth = 3; ctx.beginPath(); for (let i = -2; i <= 2; i++) { const tx = jx + i * rx * 0.27; ctx.moveTo(tx, ty); ctx.lineTo(tx, ty + ryT * 0.36 * Math.sqrt(1 - Math.pow(i * 0.27 / 0.8, 2))); } ctx.stroke();
		ctx.restore();
		ctx.strokeStyle = st.mouthInk ?? st.ink; ctx.lineWidth = 9; ell(); ctx.stroke();
	} else {
		const ms = st.mouthScale ?? 1;
		const tr = clamp(f.tremble ?? 0), wt = f.wobT ?? 0;
		ctx.save();
		if (ms !== 1) { ctx.translate(cx, my); ctx.scale(ms, ms); ctx.translate(-cx, -my); }
		if (tr > 0) { ctx.translate(Math.sin(wt * 41) * 3 * tr * k, Math.sin(wt * 33 + 1) * 2.5 * tr * k); ctx.translate(cx, my); ctx.scale(1 + 0.04 * tr * Math.sin(wt * 27), 1 + 0.12 * tr * Math.sin(wt * 37 + 2)); ctx.translate(-cx, -my); }
		TREM = tr; TREMT = wt;
		mouth(ctx, f, st, cx, my, k);
		TREM = 0;
		ctx.restore();
	}
	// anger vein
	if ((f.vein ?? 0) > 0) {
		const vx = cx + 190 * k, vy = ey - st.eyeH * 2.3 * k, s = (0.7 + 0.3 * (f.vein ?? 0)) * k;
		ctx.strokeStyle = '#d8344a'; ctx.lineWidth = 11 * s; ctx.lineCap = 'round';
		for (let i = 0; i < 4; i++) { const a = (i * Math.PI) / 2 + Math.PI / 4; ctx.beginPath(); ctx.moveTo(vx + Math.cos(a) * 12 * s, vy + Math.sin(a) * 12 * s); ctx.quadraticCurveTo(vx + Math.cos(a + 0.5) * 30 * s, vy + Math.sin(a + 0.5) * 30 * s, vx + Math.cos(a) * 44 * s, vy + Math.sin(a) * 44 * s); ctx.stroke(); }
	}
	// running tear: a wet track from the lid + a drop at tearRun along the cheek
	if ((f.tearRun ?? 0) > 0) {
		const tr = clamp(f.tearRun ?? 0);
		for (const sd of [-1, 1]) {
			const tx = cx + sd * (st.eyeDX + st.eyeW * 0.45) * k, ty = ey + st.eyeH * 0.85 * k;
			const L = (st.young ? 210 : 240) * k * tr, dx = sd * 14 * k * tr;
			ctx.strokeStyle = 'rgba(185,225,255,0.75)'; ctx.lineWidth = 9 * k; ctx.lineCap = 'round';
			ctx.beginPath(); ctx.moveTo(tx, ty); ctx.quadraticCurveTo(tx + dx * 0.2, ty + L * 0.5, tx + dx, ty + L); ctx.stroke();
			ctx.strokeStyle = 'rgba(255,255,255,0.8)'; ctx.lineWidth = 3 * k; ctx.beginPath(); ctx.moveTo(tx - 2 * k, ty + 4 * k); ctx.quadraticCurveTo(tx + dx * 0.2 - 2 * k, ty + L * 0.5, tx + dx - 2 * k, ty + L); ctx.stroke();
			drop(ctx, tx + dx, ty + L + 8 * k, 0.75 * k, ink, '#bfe6ff');
		}
	}
	// tears
	if ((f.tear ?? 0) > 0) {
		const t = f.tear ?? 0;
		for (const s of [-1, 1]) {
			const tx = cx + s * (st.eyeDX + st.eyeW * 0.7) * k, ty = ey + st.eyeH * 0.6 * k;
			ctx.fillStyle = 'rgba(150,215,255,0.9)'; ctx.strokeStyle = rgba(ink, 0.7); ctx.lineWidth = 4 * k * LW;
			ctx.beginPath(); ctx.moveTo(tx - 9 * k, ty); ctx.quadraticCurveTo(tx - 12 * k, ty + 120 * t * k, tx, ty + 150 * t * k); ctx.quadraticCurveTo(tx + 12 * k, ty + 120 * t * k, tx + 9 * k, ty); ctx.closePath(); ctx.fill(); ctx.stroke();
		}
	}
	// sweat drops
	if (f.sweat > 0) {
		const n = Math.min(4, Math.ceil(f.sweat));
		const pos = [[245, -150], [-262, -80], [270, 40], [-235, -210]];
		for (let i = 0; i < n; i++) {
			const [dx, dy] = pos[i];
			drop(ctx, cx + dx * k, ey + dy * k + ((f.sweat * 40 + i * 13) % 30) * k, 1.15 * k, ink);
		}
	}
	if (st.glasses) {
		ctx.strokeStyle = '#3a2f4a'; ctx.lineWidth = 9 * k * LW;
		for (const s of [-1, 1]) { ctx.beginPath(); (ctx as any).roundRect(cx + s * st.eyeDX * k - st.eyeW * 1.45 * k, ey - st.eyeH * 1.05 * k, st.eyeW * 2.9 * k, st.eyeH * 2.0 * k, 30 * k); ctx.stroke(); }
		ctx.beginPath(); ctx.moveTo(cx - (st.eyeDX - st.eyeW * 1.45) * k, ey - st.eyeH * 0.4 * k); ctx.quadraticCurveTo(cx, ey - st.eyeH * 0.65 * k, cx + (st.eyeDX - st.eyeW * 1.45) * k, ey - st.eyeH * 0.4 * k); ctx.stroke();
	}
	ctx.setTransform(1, 0, 0, 1, 0, 0);
}

/** drawn nose: a shade wedge on the far side, a thin bridge line, a hooked tip and a nostril tick (ref secondary faces) */
function drawNose(ctx: CanvasRenderingContext2D, f: Face, st: FaceStyle, cx: number, ey: number, my: number, k: number) {
	const nw = st.nose ?? 1, young = !!st.young;
	const ny = lerp(ey, my, young ? 0.6 : 0.64), nx = cx + f.look[0] * 12;
	const len = (young ? 48 : 70) * nw * k, sd = f.look[0] < -0.15 ? -1 : 1;     // shade side follows the look a little
	ctx.save(); ctx.lineCap = 'round'; ctx.lineJoin = 'round';
	if (!INK) {
		// shade wedge under / beside the tip
		ctx.fillStyle = rgba(st.skinShade, young ? 0.45 : 0.6);
		ctx.beginPath(); ctx.moveTo(nx + sd * 6 * k, ny - len * 0.85); ctx.quadraticCurveTo(nx + sd * 26 * nw * k, ny - len * 0.2, nx + sd * 18 * nw * k, ny + 10 * k);
		ctx.quadraticCurveTo(nx, ny + 20 * nw * k, nx - sd * 16 * nw * k, ny + 9 * k); ctx.quadraticCurveTo(nx - sd * 2 * k, ny + 2 * k, nx + sd * 6 * k, ny - len * 0.85); ctx.fill();
		// bridge
		taper(ctx, nx + sd * 6 * k, ny - len, nx + sd * 15 * nw * k, ny - len * 0.4, nx + sd * 17 * nw * k, ny - 4 * k, 2 * k * LW, 4.5 * k * LW, rgba(st.ink, 0.5));
	}
	// tip hook + nostril
	taper(ctx, nx + sd * 17 * nw * k, ny - 6 * k, nx + sd * 14 * nw * k, ny + 12 * nw * k, nx - sd * 2 * k, ny + 11 * nw * k, 5 * k * LW, 3 * k * LW, rgba(st.ink, 0.85));
	if (!young) taper(ctx, nx - sd * 16 * nw * k, ny + 4 * k, nx - sd * 12 * nw * k, ny + 11 * nw * k, nx - sd * 5 * k, ny + 10 * nw * k, 4 * k * LW, 2.5 * k * LW, rgba(st.ink, 0.7));
	ctx.restore();
}
/** adult structure: cheekbone ticks under the outer eye corners and soft nasolabial folds */
function drawCheekLines(ctx: CanvasRenderingContext2D, st: FaceStyle, cx: number, ey: number, my: number, k: number, f: Face) {
	const a = st.cheekLines ?? 0; if (a <= 0) return;
	ctx.save(); ctx.lineCap = 'round';
	const smile = f.mouth === 'grin' || f.mouth === 'laugh' || f.mouth === 'smile_open' || f.mouth === 'smile' ? 1 : 0;
	for (const sd of [-1, 1]) {
		const ox = cx + sd * (st.eyeDX + st.eyeW * 0.55) * k, oy = ey + st.eyeH * 1.25 * k;
		taper(ctx, ox, oy, ox + sd * 14 * k, oy + 12 * k, ox + sd * 8 * k, oy + 30 * k, 3 * k * LW, 1.5 * k * LW, rgba(st.ink, 0.45 * a));
		const nx = cx + sd * 38 * k, ny = lerp(ey, my, 0.72);
		taper(ctx, nx, ny, nx + sd * (18 + 10 * smile) * k, ny + 40 * k, nx + sd * (14 + 14 * smile) * k, my + (10 - 8 * smile) * k, 3.5 * k * LW, 1.5 * k * LW, rgba(st.ink, (0.35 + 0.3 * smile) * a));
	}
	ctx.restore();
}
