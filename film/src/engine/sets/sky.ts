// Painted anime skies, generated on a large equirectangular canvas (upper hemisphere + a bit below the horizon).
import * as THREE from 'three';
import {canvas, rng, tex, Ctx} from './paint';

export type SkyMood = 'sunset' | 'overcast' | 'day';
export const SKY_E0 = -0.16; // lowest elevation (rad) stored in the texture
const SW = 8192, SH = 2048;
const yOf = (e: number) => SH * (1 - (e - SKY_E0) / (Math.PI / 2 - SKY_E0));
const xOf = (az: number) => ((az / (Math.PI * 2) + 0.5) % 1 + 1) % 1 * SW;
/** azimuth convention used by the sky shader: az = atan(d.x, d.z) */
export const azOf = (v: THREE.Vector3) => Math.atan2(v.x, v.z);

type Pal = {stops: [number, string][]; glow: string; glowA: number; cloud: (dSun: number) => {body: string; lit: string; rim: string; under: string}; shafts: number; haze: string};
const PAL: Record<SkyMood, Pal> = {
	sunset: {
		stops: [[-0.16, '#f6c48f'], [0.0, '#ffd59c'], [0.06, '#f9b48f'], [0.18, '#e59aa8'], [0.38, '#a993c9'], [0.7, '#6f78bd'], [1.57, '#4b5aa6']],
		glow: '#fff1b8', glowA: 0.9,
		cloud: (d) => d < 0.9
			? {body: '#a07aa6', lit: '#f7b58f', rim: '#fff0b8', under: '#8a6c9c'}
			: {body: '#b49cc6', lit: '#ffd6bf', rim: '#fff0dc', under: '#9d8ab8'},
		shafts: 0.1, haze: '#f8c9a6',
	},
	overcast: {
		stops: [[-0.16, '#c7cddc'], [0.0, '#d2d6e2'], [0.12, '#b9c2d8'], [0.4, '#9eabca'], [0.9, '#8796bb'], [1.57, '#7d8cb2']],
		glow: '#f2f0ea', glowA: 0.25,
		cloud: () => ({body: '#a3abc2', lit: '#d6dae6', rim: '#eef0f5', under: '#8c94ad'}),
		shafts: 0.0, haze: '#d0d5e2',
	},
	day: {
		stops: [[-0.16, '#cfe4f6'], [0.0, '#d8ecfa'], [0.1, '#a6d0f2'], [0.35, '#6aa6e6'], [0.8, '#3f7fd6'], [1.57, '#2f68c4']],
		glow: '#ffffff', glowA: 0.5,
		cloud: () => ({body: '#c3cfe6', lit: '#ffffff', rim: '#ffffff', under: '#9fb0d4'}),
		shafts: 0.07, haze: '#e4f1fb',
	},
};

/** one cumulus cluster painted into its own canvas (so filters stay cheap), returned for compositing */
function cumulus(r: () => number, w: number, h: number, col: ReturnType<Pal['cloud']>, sunX: number, flat = 0.25) {
	const pad = 24;
	const [c, x] = canvas(Math.ceil(w + pad * 2), Math.ceil(h + pad * 2));
	const puffs: [number, number, number][] = [];
	const base = h + pad;
	// flat-bottomed base row
	const nb = Math.max(4, Math.round(w / (h * 0.36))) + Math.floor(r() * 3);
	for (let i = 0; i < nb; i++) {
		const t = (i + 0.5) / nb;
		const rad = h * (0.18 + r() * 0.12) * (0.7 + 0.3 * Math.sin(t * Math.PI));
		puffs.push([pad + w * (0.05 + 0.9 * t), base - rad * 0.55, rad]);
	}
	// cauliflower dome, tiers getting smaller toward the top
	const nd = Math.max(3, Math.round(w / (h * 0.5))) + Math.floor(r() * 3);
	for (let i = 0; i < nd; i++) {
		const t = 0.15 + 0.7 * r();
		const dome = Math.sin(t * Math.PI);
		const rad = h * (0.2 + 0.2 * dome + r() * 0.08);
		puffs.push([pad + w * t, base - h * (0.3 + 0.45 * dome * (0.6 + r() * 0.4)) - rad * 0.2, rad]);
	}
	puffs.sort((a, b) => b[1] - a[1]);
	const circles = (dx: number, dy: number, k: number, list = puffs) => {
		x.beginPath();
		for (const [cx, cy, rr] of list) { x.moveTo(cx + dx + rr * k, cy + dy); x.arc(cx + dx, cy + dy, rr * k, 0, Math.PI * 2); }
		x.fill();
	};
	// silhouette (shadow tone)
	x.fillStyle = col.body;
	circles(0, 0, 1);
	// scalloped, lumpy belly instead of a straight cut (r3: no flat-cut bottoms)
	x.globalCompositeOperation = 'destination-out';
	x.beginPath(); x.moveTo(0, c.height);
	const cut = base - h * flat * 0.15;
	for (let xx = 0; xx <= c.width; xx += 6) x.lineTo(xx, cut + h * 0.07 + Math.sin(xx * 0.045 + sunX * 3) * h * 0.05 + Math.sin(xx * 0.13 + 1.3) * h * 0.025);
	x.lineTo(c.width, c.height); x.closePath(); x.fill();
	x.globalCompositeOperation = 'source-atop';
	const sx = sunX * 0.12, sy = -0.1;
	// rim, then lit tone over it leaving a crescent of rim on the sun side
	x.fillStyle = col.rim;
	circles(sx * h * 0.5, sy * h * 0.6, 0.99);
	x.fillStyle = col.lit;
	circles(-sx * h * 0.3, -h * 0.025, 0.94);
	// soft tier shadows under each upper puff (cauliflower read)
	x.filter = `blur(${Math.max(2, h * 0.025)}px)`;
	x.fillStyle = col.body;
	x.globalAlpha = 0.35;
	for (const [cx, cy, rr] of puffs) if (cy < base - h * 0.3) { x.beginPath(); x.ellipse(cx - sx * rr, cy + rr * 0.85, rr * 0.85, rr * 0.22, 0, 0, Math.PI * 2); x.fill(); }
	x.globalAlpha = 1;
	x.filter = 'none';
	// darker flat belly
	const g = x.createLinearGradient(0, base - h * 0.4, 0, base);
	g.addColorStop(0, 'rgba(0,0,0,0)');
	g.addColorStop(0.6, hexA(col.under, 0.35));
	g.addColorStop(1, col.under);
	x.fillStyle = g;
	x.fillRect(0, 0, c.width, c.height);
	// painted volume: soft rounded shadow lobes along the belly and dry-brush strokes in lit / shadow tone
	x.filter = `blur(${Math.max(1.5, h * 0.02)}px)`;
	x.fillStyle = col.under; x.globalAlpha = 0.35;
	for (const [cx, cy, rr] of puffs) if (cy > base - h * 0.4) { x.beginPath(); x.ellipse(cx + sx * rr * 0.3, cy + rr * 0.35, rr * 0.75, rr * 0.4, 0, 0, Math.PI * 2); x.fill(); }
	x.filter = 'none';
	for (let i = 0; i < Math.round(w * h / 900); i++) {
		x.globalAlpha = 0.07 + r() * 0.1;
		x.fillStyle = r() < 0.55 ? col.lit : col.body;
		x.beginPath(); x.ellipse(pad + r() * w, pad + r() * h, 4 + r() * h * 0.12, 1.5 + r() * h * 0.03, (r() - 0.5) * 0.5, 0, Math.PI * 2); x.fill();
	}
	x.globalAlpha = 1;
	x.globalCompositeOperation = 'source-over';
	return c;
}

const cache: Partial<Record<SkyMood, THREE.Texture>> = {};
/** r5: sun azimuth each cached sky was painted with (Stage rotates the dome so the painted glow follows a per-shot key) */
export const skyAz: Partial<Record<SkyMood, number>> = {};
/** paint (once) the sky texture for a mood; sunAz/sunEl in radians in the sky shader convention */
export function paintSky(mood: SkyMood, sunAz: number, sunEl: number, seed = 7): THREE.Texture {
	if (cache[mood]) return cache[mood]!;
	skyAz[mood] = sunAz;
	const P = PAL[mood];
	const [c, x] = canvas(SW, SH);
	const r = rng(seed + mood.length * 31);
	// vertical gradient
	const g = x.createLinearGradient(0, SH, 0, 0);
	for (const [e, col] of P.stops) g.addColorStop((e - SKY_E0) / (Math.PI / 2 - SKY_E0), col);
	x.fillStyle = g;
	x.fillRect(0, 0, SW, SH);
	// r3: dry-brush value variation over the gradient so the sky is never one flat ramp
	x.filter = 'blur(4px)';
	for (let i = 0; i < 900; i++) {
		const yy = SH * (0.4 + 0.6 * Math.pow(r(), 0.7)), xx = r() * SW;   // elevation < ~0.85 rad (no rings at the zenith)
		x.globalAlpha = (0.035 + r() * 0.05) * Math.min(1, (yy / SH - 0.4) / 0.2);
		x.fillStyle = r() < 0.5 ? 'rgba(255,255,255,1)' : 'rgba(40,30,70,1)';
		x.beginPath(); x.ellipse(xx, yy, 60 + r() * 380, 3 + r() * 14, (r() - 0.5) * 0.08, 0, Math.PI * 2); x.fill();
	}
	x.globalAlpha = 1; x.filter = 'none';
	const sx = xOf(sunAz), sy = yOf(Math.max(sunEl, 0.02));
	// big azimuthal glow toward the sun (drawn 3x for wrap)
	for (const off of [-SW, 0, SW]) {
		const rg = x.createRadialGradient(sx + off, sy, 0, sx + off, sy, SW * 0.35);
		rg.addColorStop(0, hexA(P.glow, P.glowA));
		rg.addColorStop(0.25, hexA(P.glow, P.glowA * 0.35));
		rg.addColorStop(1, hexA(P.glow, 0));
		x.save(); x.translate(sx + off, sy); x.scale(1, 0.45); x.translate(-(sx + off), -sy);
		x.fillStyle = rg; x.fillRect(sx + off - SW * 0.4, sy - SW * 0.4, SW * 0.8, SW * 0.8);
		x.restore();
	}
	// horizon haze band
	{
		const hz = x.createLinearGradient(0, yOf(0.12), 0, yOf(-0.02));
		hz.addColorStop(0, hexA(P.haze, 0)); hz.addColorStop(1, hexA(P.haze, 0.55));
		x.fillStyle = hz; x.fillRect(0, yOf(0.12), SW, yOf(-0.16) - yOf(0.12));
	}
	// stratus streaks
	const nStreak = mood === 'overcast' ? 60 : 34;
	x.filter = 'blur(6px)';
	for (let i = 0; i < nStreak; i++) {
		const e = 0.02 + Math.pow(r(), 1.6) * (mood === 'overcast' ? 0.6 : 0.3);
		const az = r() * Math.PI * 2 - Math.PI;
		const dSun = angDist(az, sunAz);
		const col = P.cloud(dSun);
		const cx = xOf(az), cy = yOf(e);
		const len = (200 + r() * 900) / Math.max(0.3, Math.cos(e));
		const th = 6 + r() * (mood === 'overcast' ? 40 : 16);
		x.globalAlpha = mood === 'overcast' ? 0.35 + r() * 0.35 : 0.3 + r() * 0.4;
		x.fillStyle = r() < 0.5 ? col.lit : col.body;
		for (const off of [-SW, 0, SW]) { x.beginPath(); x.ellipse(cx + off, cy, len / 2, th / 2, 0, 0, Math.PI * 2); x.fill(); }
	}
	x.globalAlpha = 1;
	x.filter = 'none';
	// overcast: heavy layered cloud masses
	if (mood === 'overcast') {
		for (let i = 0; i < 70; i++) {
			const e = 0.03 + Math.pow(r(), 1.3) * 0.85;
			const az = r() * Math.PI * 2 - Math.PI;
			const w = 500 + r() * 1300, h = 120 + r() * 220;
			const shade = 0.75 + r() * 0.25;
			const col = {body: mix('#8f98b3', '#b3bacd', (shade - 0.75) * 4), lit: mix('#c7cddc', '#e4e7ef', r()), rim: '#f1f2f6', under: '#7e87a3'};
			const cl = cumulus(r, w, h, col, (r() - 0.5) * 0.6, 0.45);
			const sxx = 1 / Math.max(0.4, Math.cos(e));
			x.filter = 'blur(3px)';
			x.globalAlpha = 0.85;
			for (const off of [-SW, 0, SW]) x.drawImage(cl, xOf(az) + off - cl.width * sxx / 2, yOf(e) - cl.height + 30, cl.width * sxx, cl.height);
			x.globalAlpha = 1;
			x.filter = 'none';
		}
	} else {
		// cumulus clusters, bigger near the horizon on the far side, smaller up high
		const n = mood === 'day' ? 44 : 46;
		for (let i = 0; i < n; i++) {
			const e = 0.02 + Math.pow(r(), 1.8) * 0.36;
			const az = r() * Math.PI * 2 - Math.PI;
			const dSun = angDist(az, sunAz);
			if (mood === 'sunset' && dSun < 0.25 && e < 0.12) continue; // keep the sun clear
			const k = 1.1 - e * 1.6;
			const w = (170 + r() * 430) * k, h = w * (0.3 + r() * 0.18);
			const side = Math.sign(Math.sin(sunAz - az)) || 1;
			const cl = cumulus(r, w, h, P.cloud(dSun), -side * (dSun < 1.6 ? 1 : 0.5), 0.2);
			const sxx = 1 / Math.max(0.5, Math.cos(e));
			x.filter = 'blur(1.4px)';
			for (const off of [-SW, 0, SW]) x.drawImage(cl, xOf(az) + off - cl.width * sxx / 2, yOf(e) - cl.height + 24, cl.width * sxx, cl.height);
			x.filter = 'none';
		}
	}
	// sun disc
	if (mood === 'sunset') {
		for (const off of [-SW, 0, SW]) {
			const rg = x.createRadialGradient(sx + off, sy, 0, sx + off, sy, 260);
			rg.addColorStop(0, 'rgba(255,253,235,1)'); rg.addColorStop(0.12, 'rgba(255,246,205,1)'); rg.addColorStop(0.3, 'rgba(255,220,150,0.45)'); rg.addColorStop(1, 'rgba(255,200,140,0)');
			x.fillStyle = rg; x.fillRect(sx + off - 260, sy - 260, 520, 520);
		}
	}
	// light shafts fanning from the sun
	if (P.shafts > 0 && false) {
		x.globalCompositeOperation = 'lighter';
		x.filter = 'blur(18px)';
		for (let i = 0; i < 14; i++) {
			const a0 = -Math.PI / 2 + (r() - 0.5) * 2.6, wdt = 0.03 + r() * 0.07, len = 900 + r() * 1400;
			x.fillStyle = `rgba(255,240,210,${P.shafts * (0.4 + r() * 0.6)})`;
			for (const off of [-SW, 0, SW]) {
				x.beginPath(); x.moveTo(sx + off, sy);
				x.lineTo(sx + off + Math.cos(a0 - wdt) * len * 1.6, sy + Math.sin(a0 - wdt) * len);
				x.lineTo(sx + off + Math.cos(a0 + wdt) * len * 1.6, sy + Math.sin(a0 + wdt) * len);
				x.fill();
			}
		}
		x.filter = 'none';
		x.globalCompositeOperation = 'source-over';
	}
	const t = tex(c, {mip: false, repeat: false});
	t.wrapS = THREE.RepeatWrapping;
	cache[mood] = t;
	return t;
}
export const skyHaze = (m: SkyMood) => PAL[m].haze;

function angDist(a: number, b: number) { let d = Math.abs(a - b) % (Math.PI * 2); return d > Math.PI ? Math.PI * 2 - d : d; }
function hexA(hex: string, a: number) { const c = new THREE.Color(hex); return `rgba(${Math.round(c.r * 255)},${Math.round(c.g * 255)},${Math.round(c.b * 255)},${a})`; }
function mix(a: string, b: string, t: number) { return '#' + new THREE.Color(a).lerp(new THREE.Color(b), Math.max(0, Math.min(1, t))).getHexString(); }

export const SKY_VERT = `varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.); }`;
export const SKY_FRAG = `varying vec3 vP; uniform sampler2D map; uniform vec3 tint; uniform float lift, e0, rot;
	float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233))) * 43758.5453); }
	void main(){ vec3 d = normalize(vP); float u = fract(atan(d.x, d.z)/6.2831853 + .5 - rot); float e = asin(clamp(d.y,-1.,1.));
	float v = clamp((e - e0)/(1.5707963 - e0), 0.002, 0.998);
	vec3 c = texture2D(map, vec2(u, v)).rgb;
	c = c*tint + lift;
	c += (h(gl_FragCoord.xy) - .5) / 255.;
	gl_FragColor = vec4(c,1.); }`;
