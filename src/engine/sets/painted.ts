// r5: hand-painted-looking set textures, painted by code on canvases: brush strokes, worn paint, stains, drips, chipped edges
// and inner ink lines drawn by hand (wobbly, varying pressure). Used by dress.ts on the court, hoop, roof, street level and bedroom.
import * as THREE from 'three';
import {canvas, tex, rng, shade, Ctx} from './paint';

export const INK = '#2a1f2e';
type R = () => number;

// ---------- drawing primitives ----------
/** hand-drawn ink line: wobble + pressure (width varies), optional light edge on one side */
export function inkLine(x: Ctx, pts: [number, number][], w: number, r: R, o: {col?: string; light?: string; wob?: number; alpha?: number} = {}) {
	if (pts.length < 2) return;
	const wob = o.wob ?? w * 0.35;
	const q = pts.map(([u, v]) => [u + (r() - 0.5) * wob, v + (r() - 0.5) * wob] as [number, number]);
	x.save(); x.lineCap = 'round'; x.lineJoin = 'round'; x.globalAlpha = o.alpha ?? 1;
	if (o.light) { x.strokeStyle = o.light; x.lineWidth = w * 0.7; x.beginPath(); q.forEach(([u, v], i) => (i ? x.lineTo(u + w * 0.9, v + w * 0.9) : x.moveTo(u + w * 0.9, v + w * 0.9))); x.stroke(); }
	x.strokeStyle = o.col ?? INK;
	for (let i = 1; i < q.length; i++) {
		const t = i / (q.length - 1);
		x.lineWidth = w * (0.55 + 0.6 * Math.sin(t * Math.PI) * (0.7 + 0.3 * r()));
		x.beginPath(); x.moveTo(q[i - 1][0], q[i - 1][1]); x.lineTo(q[i][0], q[i][1]); x.stroke();
	}
	x.restore();
}
/** branching crack from a point */
export function crack(x: Ctx, u: number, v: number, len: number, ang: number, w: number, r: R, depth = 0) {
	const pts: [number, number][] = [[u, v]];
	let a = ang, pu = u, pv = v;
	const n = 6 + Math.floor(r() * 6);
	for (let i = 0; i < n; i++) { a += (r() - 0.5) * 0.9; pu += Math.cos(a) * len / n; pv += Math.sin(a) * len / n; pts.push([pu, pv]); if (depth < 2 && r() < 0.18) crack(x, pu, pv, len * 0.45, a + (r() < 0.5 ? 0.9 : -0.9), w * 0.7, r, depth + 1); }
	inkLine(x, pts, w, r, {col: 'rgba(30,22,36,0.85)', light: 'rgba(255,245,225,0.22)'});
}
/** dry brush: many semi-transparent elongated strokes in a direction (painted texture, not noise) */
export function dryBrush(x: Ctx, x0: number, y0: number, w: number, h: number, cols: string[], n: number, r: R, o: {ang?: number; len?: number; th?: number; alpha?: number} = {}) {
	x.save(); x.beginPath(); x.rect(x0, y0, w, h); x.clip(); x.lineCap = 'round';
	for (let i = 0; i < n; i++) {
		const u = x0 + r() * w, v = y0 + r() * h, a = (o.ang ?? 0) + (r() - 0.5) * 0.12, L = (o.len ?? 60) * (0.4 + r());
		x.globalAlpha = (o.alpha ?? 0.12) * (0.4 + r());
		x.strokeStyle = cols[Math.floor(r() * cols.length)]; x.lineWidth = (o.th ?? 6) * (0.4 + r());
		x.beginPath(); x.moveTo(u, v); x.lineTo(u + Math.cos(a) * L, v + Math.sin(a) * L); x.stroke();
	}
	x.restore();
}
/** stain: irregular blob with a darker stepped tide ring (painted, crisp) */
export function stain(x: Ctx, u: number, v: number, rad: number, col: string, a: number, r: R) {
	const blob = (k: number) => { x.beginPath(); const n = 18; for (let i = 0; i <= n; i++) { const t = (i / n) * Math.PI * 2; const rr = rad * k * (0.75 + 0.35 * Math.sin(t * 3 + u) * r() + 0.15 * r()); const px = u + Math.cos(t) * rr, py = v + Math.sin(t) * rr * 0.8; i ? x.lineTo(px, py) : x.moveTo(px, py); } x.closePath(); };
	x.save(); x.fillStyle = col; x.globalAlpha = a; blob(1); x.fill(); x.globalAlpha = a * 0.8; blob(0.62); x.fill();
	x.globalAlpha = a * 1.3; x.strokeStyle = col; x.lineWidth = Math.max(1.5, rad * 0.05); blob(1); x.stroke(); x.restore();
}
/** drips running down from a line (paint / rust / rain) */
export function drips(x: Ctx, x0: number, x1: number, y: number, maxLen: number, col: string, n: number, r: R, w = 4) {
	x.save(); x.strokeStyle = col; x.fillStyle = col; x.lineCap = 'round';
	for (let i = 0; i < n; i++) {
		const u = x0 + r() * (x1 - x0), L = maxLen * (0.2 + r() * 0.8), ww = w * (0.5 + r());
		const g = x.createLinearGradient(0, y, 0, y + L); g.addColorStop(0, col); g.addColorStop(1, 'rgba(0,0,0,0)');
		x.strokeStyle = g; x.lineWidth = ww; x.beginPath(); x.moveTo(u, y); x.lineTo(u + (r() - 0.5) * 3, y + L); x.stroke();
		x.globalAlpha = 0.6; x.beginPath(); x.arc(u, y + L * 0.92, ww * 0.6, 0, 7); x.fill(); x.globalAlpha = 1;
	}
	x.restore();
}
/** chipped edge: knock small irregular bites out of the current paint (destination-out) along a segment */
export function chips(x: Ctx, a: [number, number], b: [number, number], size: number, n: number, r: R) {
	x.save(); x.globalCompositeOperation = 'destination-out';
	for (let i = 0; i < n; i++) { const t = r(); const u = a[0] + (b[0] - a[0]) * t, v = a[1] + (b[1] - a[1]) * t; x.beginPath(); x.ellipse(u + (r() - 0.5) * size, v + (r() - 0.5) * size, size * (0.2 + r() * 0.6), size * (0.15 + r() * 0.4), r() * 3, 0, 7); x.fill(); }
	x.restore();
}
/** chalk scribble (kid drawings on the court): grainy, broken stroke */
function chalkStroke(x: Ctx, pts: [number, number][], w: number, r: R, col = 'rgba(250,246,236,0.75)') {
	x.save(); x.strokeStyle = col; x.lineCap = 'round'; x.lineJoin = 'round';
	for (let pass = 0; pass < 3; pass++) {
		x.lineWidth = w * (0.5 + pass * 0.3); x.globalAlpha = 0.35 + 0.15 * pass;
		x.beginPath(); pts.forEach(([u, v], i) => { const pu = u + (r() - 0.5) * w * 0.5, pv = v + (r() - 0.5) * w * 0.5; i ? x.lineTo(pu, pv) : x.moveTo(pu, pv); }); x.stroke();
	}
	x.globalCompositeOperation = 'destination-out'; x.globalAlpha = 0.5;
	for (let i = 0; i < pts.length * 6; i++) { const [u, v] = pts[Math.floor(r() * pts.length)]; x.fillRect(u + (r() - 0.5) * w * 2, v + (r() - 0.5) * w * 2, 1 + r() * 2, 1 + r() * 2); }
	x.restore();
}

// =====================================================================================
// COURT: worn painted lines, patched asphalt, cracks, skid marks, chalk drawings, stains, litter, a drain
// =====================================================================================
/** decal for the court plane. world size wM x hM metres centred on the court; px per metre `ppm`. rims at z = ±rimZ */
export function courtDecal(wM = 18.6, hM = 32, ppm = 104, rimZ = 12.45) {
	const W = Math.round(wM * ppm), H = Math.round(hM * ppm);
	const [c, x] = canvas(W, H);
	const r = rng(91);
	// world (x, z) -> canvas: canvas +u = world +x, canvas +v = world -z (plane rotated -90° about x: uv v grows toward -z)
	const P = (wx: number, wz: number): [number, number] => [(wx + wM / 2) * ppm, (hM / 2 - wz) * ppm];
	x.clearRect(0, 0, W, H);
	// --- big painted value patches (sun-faded / resurfaced), crisp edges, very low alpha
	for (let i = 0; i < 14; i++) {
		const [u, v] = P((r() - 0.5) * wM, (r() - 0.5) * hM); const w = (1.5 + r() * 4) * ppm, h = (1 + r() * 3) * ppm;
		x.save(); x.translate(u, v); x.rotate((r() - 0.5) * 0.3);
		x.fillStyle = r() < 0.5 ? 'rgba(255,248,232,0.07)' : 'rgba(40,30,55,0.07)'; x.fillRect(-w / 2, -h / 2, w, h);
		x.restore();
	}
	dryBrush(x, 0, 0, W, H, ['#3a2e44', '#fff4de', '#5a4a5c'], 2600, r, {ang: 0.05, len: 140, th: 10, alpha: 0.05});
	// --- asphalt patches with drawn outlines (repairs)
	for (let i = 0; i < 9; i++) {
		const [u, v] = P((r() - 0.5) * (wM - 2), (r() - 0.5) * (hM - 2)); const w = (0.6 + r() * 1.6) * ppm, h = (0.5 + r() * 1.2) * ppm, a = (r() - 0.5) * 0.4;
		const pts: [number, number][] = []; const n = 7;
		for (let k = 0; k <= n; k++) { const t = (k / n) * Math.PI * 2; pts.push([u + Math.cos(t + a) * w * (0.5 + r() * 0.12) * (Math.abs(Math.cos(t)) > 0.5 ? 1 : 0.9), v + Math.sin(t + a) * h * (0.5 + r() * 0.12)]); }
		x.beginPath(); pts.forEach(([pu, pv], k) => (k ? x.lineTo(pu, pv) : x.moveTo(pu, pv))); x.closePath();
		x.fillStyle = 'rgba(52,44,62,0.42)'; x.fill();
		x.save(); x.clip(); dryBrush(x, u - w, v - h, w * 2, h * 2, ['#2a2236', '#6a5e70'], 120, r, {ang: a, len: 50, th: 5, alpha: 0.2}); x.restore();
		inkLine(x, pts, 3.2, r, {col: 'rgba(28,20,34,0.8)', light: 'rgba(255,240,220,0.25)'});
	}
	// --- court lines (worn white paint): baselines, sidelines, centre, keys, free-throw circles, 3-pt arcs
	const LW = 0.06 * ppm;
	x.save(); x.strokeStyle = 'rgba(246,238,218,0.9)'; x.lineWidth = LW; x.lineCap = 'butt';
	const seg = (a: [number, number], b: [number, number]) => { x.beginPath(); x.moveTo(a[0], a[1]); x.lineTo(b[0], b[1]); x.stroke(); };
	const arc = (cx: number, cz: number, rad: number, a0: number, a1: number) => { x.beginPath(); for (let k = 0; k <= 64; k++) { const t = a0 + (a1 - a0) * (k / 64); const [pu, pv] = P(cx + Math.cos(t) * rad, cz + Math.sin(t) * rad); k ? x.lineTo(pu, pv) : x.moveTo(pu, pv); } x.stroke(); };
	const SX = 7.6, BZ = 14.6;
	seg(P(-SX, -BZ), P(SX, -BZ)); seg(P(-SX, BZ), P(SX, BZ)); seg(P(-SX, -BZ), P(-SX, BZ)); seg(P(SX, -BZ), P(SX, BZ)); seg(P(-SX, 0), P(SX, 0));
	arc(0, 0, 1.8, 0, Math.PI * 2);
	for (const s of [-1, 1]) {
		const ft = s * (BZ - 5.8);
		seg(P(-2.45, s * BZ), P(-2.45, ft)); seg(P(2.45, s * BZ), P(2.45, ft)); seg(P(-2.45, ft), P(2.45, ft));
		arc(0, ft, 1.8, 0, Math.PI * 2);
		// 3-pt: straight parts then the arc around the rim
		const rz = s * rimZ, R3 = 6.75, a = Math.acos(6.6 / R3);
		seg(P(-6.6, s * BZ), P(-6.6, rz - s * Math.sin(a) * R3)); seg(P(6.6, s * BZ), P(6.6, rz - s * Math.sin(a) * R3));
		if (s > 0) arc(0, rz, R3, Math.PI + a, Math.PI * 2 - a); else arc(0, rz, R3, a, Math.PI - a);
		// lane hash marks
		for (const lz of [1.75, 2.85, 3.95]) for (const lx of [-1, 1]) seg(P(lx * 2.45, s * (BZ - lz)), P(lx * 2.62, s * (BZ - lz)));
	}
	x.restore();
	// wear the paint: chips along everything + faded sections (destination-out on the lines only happens where lines are)
	x.save(); x.globalCompositeOperation = 'destination-out';
	for (let i = 0; i < 2600; i++) { x.globalAlpha = 0.5 + r() * 0.5; x.beginPath(); x.ellipse(r() * W, r() * H, 2 + r() * 9, 1 + r() * 5, r() * 3, 0, 7); x.fill(); }
	for (let i = 0; i < 40; i++) { x.globalAlpha = 0.35 + r() * 0.4; const [u, v] = P((r() - 0.5) * wM, (r() - 0.5) * hM); x.beginPath(); x.ellipse(u, v, (0.3 + r() * 0.8) * ppm, (0.2 + r() * 0.5) * ppm, r() * 3, 0, 7); x.fill(); }
	x.restore();
	// --- cracks (ink + light edge), a few long ones across, short ones near the patches
	for (let i = 0; i < 26; i++) { const [u, v] = P((r() - 0.5) * wM, (r() - 0.5) * hM); crack(x, u, v, (0.6 + r() * 2.4) * ppm, r() * 6.28, 2.6 + r() * 1.6, r); }
	// --- rubber skid marks near both keys
	for (const s of [-1, 1]) for (let i = 0; i < 26; i++) {
		const [u, v] = P((r() - 0.5) * 7, s * (BZ - 2 - r() * 7)); const a = r() * 6.28, L = (0.3 + r() * 0.7) * ppm;
		x.save(); x.strokeStyle = 'rgba(24,18,30,0.22)'; x.lineWidth = 5 + r() * 6; x.lineCap = 'round'; x.beginPath(); x.moveTo(u, v); x.quadraticCurveTo(u + Math.cos(a) * L * 0.6 + 12, v + Math.sin(a) * L * 0.6, u + Math.cos(a + 0.4) * L, v + Math.sin(a + 0.4) * L); x.stroke(); x.restore();
	}
	// --- stains (oil, spilled soda, water tide marks)
	for (let i = 0; i < 16; i++) { const [u, v] = P((r() - 0.5) * wM, (r() - 0.5) * hM); stain(x, u, v, (0.15 + r() * 0.55) * ppm, r() < 0.7 ? '#2a2034' : '#5a3a2a', 0.13 + r() * 0.1, r); }
	// --- chalk: hopscotch, a heart, "23", a stick figure dunking, arrows, "ВЫШЕ!"
	{
		const [hx, hz] = [5.4, -3.5];
		const cell = 0.5 * ppm; const [u0, v0] = P(hx, hz);
		const box = (u: number, v: number) => chalkStroke(x, [[u, v], [u + cell, v], [u + cell, v + cell], [u, v + cell], [u, v]], 5, r);
		for (let k = 0; k < 6; k++) { if (k === 2 || k === 4) { box(u0 - cell, v0 - k * cell); box(u0, v0 - k * cell); } else box(u0 - cell / 2, v0 - k * cell); }
		x.save(); x.fillStyle = 'rgba(250,246,236,0.7)'; x.font = `${Math.round(cell * 0.6)}px Neucha`; x.textAlign = 'center';
		for (let k = 0; k < 6; k++) x.fillText(String(k + 1), u0, v0 - k * cell + cell * 0.7); x.restore();
		const [hu, hv] = P(-5.2, 3.8); const hs = 0.35 * ppm;
		chalkStroke(x, Array.from({length: 30}, (_, k) => { const t = (k / 29) * Math.PI * 2; return [hu + 16 * Math.pow(Math.sin(t), 3) * hs / 16, hv - (13 * Math.cos(t) - 5 * Math.cos(2 * t) - 2 * Math.cos(3 * t) - Math.cos(4 * t)) * hs / 16] as [number, number]; }), 6, r, 'rgba(255,190,200,0.7)');
		const [tu, tv] = P(-3.2, -6.5);
		x.save(); x.translate(tu, tv); x.rotate(0.15); x.fillStyle = 'rgba(250,246,236,0.65)'; x.font = `${Math.round(0.9 * ppm)}px Neucha`; x.fillText('HIGHER!', 0, 0); x.restore();
		const [su, sv] = P(3.6, 4.6); const k = 0.012 * ppm;
		chalkStroke(x, [[su, sv], [su, sv - 40 * k]], 5, r); chalkStroke(x, [[su - 18 * k, sv + 26 * k], [su, sv], [su + 16 * k, sv + 24 * k]], 5, r);
		chalkStroke(x, [[su - 20 * k, sv - 52 * k], [su, sv - 34 * k], [su + 22 * k, sv - 58 * k]], 5, r);
		chalkStroke(x, Array.from({length: 16}, (_, q) => [su + Math.cos(q / 15 * 6.3) * 8 * k, sv - 48 * k + Math.sin(q / 15 * 6.3) * 8 * k] as [number, number]), 5, r);
		chalkStroke(x, Array.from({length: 16}, (_, q) => [su + 34 * k + Math.cos(q / 15 * 6.3) * 7 * k, sv - 70 * k + Math.sin(q / 15 * 6.3) * 7 * k] as [number, number]), 4, r, 'rgba(255,170,110,0.75)');
		const [au, av] = P(-6.4, -1.2); x.save(); x.fillStyle = 'rgba(250,246,236,0.6)'; x.font = `${Math.round(0.7 * ppm)}px Neucha`; x.translate(au, av); x.rotate(-0.3); x.fillText('23', 0, 0); x.restore();
	}
	// --- litter: leaves blown into the corners, bottle caps, gum spots
	for (let i = 0; i < 90; i++) {
		const corner = r() < 0.6; const wx = corner ? Math.sign(r() - 0.5) * (wM / 2 - r() * 1.6) : (r() - 0.5) * wM, wz = (r() - 0.5) * hM;
		const [u, v] = P(wx, wz); const s = (0.05 + r() * 0.05) * ppm;
		x.save(); x.translate(u, v); x.rotate(r() * 6.28); x.fillStyle = ['#b8743a', '#c99a3e', '#8a5a34', '#a8603a'][Math.floor(r() * 4)];
		x.beginPath(); x.moveTo(-s, 0); x.quadraticCurveTo(0, -s * 0.6, s, 0); x.quadraticCurveTo(0, s * 0.6, -s, 0); x.fill();
		x.strokeStyle = 'rgba(42,31,46,0.8)'; x.lineWidth = 1.6; x.stroke(); x.restore();
	}
	for (let i = 0; i < 60; i++) { const [u, v] = P((r() - 0.5) * wM, (r() - 0.5) * hM); x.fillStyle = r() < 0.2 ? '#c9574a' : 'rgba(28,22,34,0.45)'; x.beginPath(); x.arc(u, v, 2 + r() * 4, 0, 7); x.fill(); }
	// --- storm drain by the near sideline
	{
		const [u, v] = P(SX + 0.35, 4.0); const w = 0.45 * ppm, h = 0.8 * ppm;
		x.fillStyle = '#2b2533'; x.fillRect(u - w / 2, v - h / 2, w, h);
		x.fillStyle = '#5e5668'; for (let k = 0; k < 8; k++) x.fillRect(u - w / 2 + 4, v - h / 2 + 6 + k * (h - 12) / 8, w - 8, 3);
		inkLine(x, [[u - w / 2, v - h / 2], [u + w / 2, v - h / 2], [u + w / 2, v + h / 2], [u - w / 2, v + h / 2], [u - w / 2, v - h / 2]], 4, r);
		stain(x, u, v + h * 0.7, 0.4 * ppm, '#241c2e', 0.18, r);
	}
	return tex(c, {repeat: false});
}

// =====================================================================================
// BACKBOARD: scratched board face, worn target box, stickers, tags, rust drips from bolts, ball smudges
// =====================================================================================
export function backboardDecal(W = 1024, H = 600) {
	const [c, x] = canvas(W, H);
	const r = rng(23);
	x.clearRect(0, 0, W, H);
	// grime toward the edges (brushed, darker bottom)
	const g = x.createLinearGradient(0, 0, 0, H); g.addColorStop(0, 'rgba(60,48,70,0.06)'); g.addColorStop(0.7, 'rgba(60,48,70,0.12)'); g.addColorStop(1, 'rgba(60,48,70,0.32)'); x.fillStyle = g; x.fillRect(0, 0, W, H);
	dryBrush(x, 0, 0, W, H, ['#5a4a5c', '#f4eee0'], 700, r, {ang: Math.PI / 2, len: 90, th: 5, alpha: 0.1});
	// ball smudges around the target
	for (let i = 0; i < 26; i++) { const u = W * (0.5 + (r() - 0.5) * 0.55), v = H * (0.55 + (r() - 0.5) * 0.5); x.fillStyle = `rgba(70,52,46,${0.05 + r() * 0.07})`; x.beginPath(); x.arc(u, v, 26 + r() * 24, 0, 7); x.fill(); }
	// worn target box (paint over the model's own) – re-inked
	const bx = W * 0.35, by = H * 0.46, bw = W * 0.3, bh = H * 0.4;
	x.strokeStyle = 'rgba(190,60,48,0.55)'; x.lineWidth = 16; x.strokeRect(bx, by, bw, bh);
	chips(x, [bx, by], [bx + bw, by], 14, 26, r); chips(x, [bx + bw, by], [bx + bw, by + bh], 14, 18, r);
	// scratches: fine ink and light lines
	for (let i = 0; i < 70; i++) { const u = r() * W, v = r() * H, a = r() * 6.28, L = 10 + r() * 60; inkLine(x, [[u, v], [u + Math.cos(a) * L, v + Math.sin(a) * L]], 1.2 + r(), r, {col: r() < 0.5 ? 'rgba(40,30,46,0.45)' : 'rgba(255,255,250,0.5)', wob: 1}); }
	// stickers: a round club sticker and a torn rectangular one, a marker tag
	const sticker = (u: number, v: number, w: number, h: number, bg: string, fg: string, txt: string, rot: number) => {
		x.save(); x.translate(u, v); x.rotate(rot); x.fillStyle = bg; x.fillRect(-w / 2, -h / 2, w, h); x.fillStyle = fg; x.font = `900 ${Math.round(h * 0.45)}px Montserrat`; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(txt, 0, 2);
		x.strokeStyle = INK; x.lineWidth = 3; x.strokeRect(-w / 2, -h / 2, w, h);
		chips(x, [-w / 2, h / 2], [w / 2, h / 2], 8, 10, r); x.restore();
	};
	sticker(W * 0.14, H * 0.2, 150, 70, '#ffcf3f', '#1b1730', 'STREET 3×3', -0.12);
	sticker(W * 0.86, H * 0.78, 120, 56, '#3d6fb6', '#fff3d6', 'FLY', 0.08);
	x.save(); x.translate(W * 0.8, H * 0.18); x.rotate(-0.1); x.font = `${Math.round(H * 0.11)}px CaveatBrush, Neucha`; x.lineWidth = 6; x.strokeStyle = INK; x.strokeText('WAS HERE', 0, 0); x.fillStyle = '#d8483a'; x.fillText('WAS HERE', 0, 0); x.restore();
	// bolts with rust drips
	for (const [u, v] of [[W * 0.06, H * 0.08], [W * 0.94, H * 0.08], [W * 0.06, H * 0.92], [W * 0.94, H * 0.92], [W * 0.42, H * 0.95], [W * 0.58, H * 0.95]] as [number, number][]) {
		x.fillStyle = '#4a3f44'; x.beginPath(); x.arc(u, v, 9, 0, 7); x.fill(); x.strokeStyle = INK; x.lineWidth = 2.5; x.stroke();
		drips(x, u - 6, u + 6, v + 6, H * 0.18, 'rgba(150,72,40,0.5)', 3, r, 4);
	}
	// edge ink frame (hand drawn, inside the board edge)
	inkLine(x, [[8, 8], [W - 8, 8], [W - 8, H - 8], [8, H - 8], [8, 8]], 6, r, {col: 'rgba(42,31,46,0.75)'});
	return tex(c, {repeat: false});
}

// =====================================================================================
// STREET LEVEL: a painted plinth / ground-floor strip for kit buildings (brick courses inked by hand, plaster patches, stains,
// a drainpipe, posters, shop sign in Russian, graffiti tag) – transparent where the building's own wall shows through
// =====================================================================================
const SIGNS = [['DELI 24/7', '#2f7d5b'], ['PHARMACY', '#2c8a6e'], ['SHOE REPAIR', '#45628f'], ['TACOS', '#c9792a'], ['FLOWERS', '#b8487a'], ['BAKERY', '#a8682e'], ['KEYS · LOCKS', '#5a4f8f'], ['SPORTING GOODS', '#b83b3b']];
export function streetStrip(seed: number, wM: number, hM = 4.2, ppm = 120) {
	const W = Math.min(4096, Math.round(wM * ppm)), H = Math.round(hM * ppm); const k = W / wM;
	const [c, x] = canvas(W, H);
	const r = rng(seed);
	x.clearRect(0, 0, W, H);
	// brick courses, only drawn in patches where the plaster has fallen off (anime BG shorthand), inked
	for (let i = 0; i < 4; i++) {
		const u = r() * W, v = H * (0.25 + r() * 0.5), w = (0.6 + r() * 1.2) * k, h = (0.4 + r() * 0.6) * k;
		x.save(); x.beginPath(); x.ellipse(u, v, w / 2, h / 2, (r() - 0.5) * 0.4, 0, 7); x.clip();
		x.fillStyle = 'rgba(150,72,58,0.85)'; x.fillRect(u - w, v - h, w * 2, h * 2);
		const bh = 0.075 * k, bw = 0.25 * k;
		for (let yy = v - h; yy < v + h; yy += bh) { const off = (Math.round(yy / bh) % 2) * bw / 2; for (let xx = u - w - off; xx < u + w; xx += bw) { x.fillStyle = shade('#9a4c3c', (r() - 0.5) * 0.25); x.fillRect(xx + 1.5, yy + 1.5, bw - 3, bh - 3); } }
		x.strokeStyle = 'rgba(42,31,46,0.6)'; x.lineWidth = 1.6;
		for (let yy = v - h; yy < v + h; yy += bh) { x.beginPath(); x.moveTo(u - w, yy); x.lineTo(u + w, yy + (r() - 0.5) * 2); x.stroke(); }
		x.restore();
		x.strokeStyle = 'rgba(42,31,46,0.8)'; x.lineWidth = 3; x.beginPath(); x.ellipse(u, v, w / 2, h / 2, 0, 0, 7); x.stroke();
	}
	// grime band and splash at the bottom, damp tide line
	const g = x.createLinearGradient(0, H * 0.72, 0, H); g.addColorStop(0, 'rgba(40,30,50,0)'); g.addColorStop(0.55, 'rgba(40,30,50,0.22)'); g.addColorStop(1, 'rgba(40,30,50,0.45)'); x.fillStyle = g; x.fillRect(0, H * 0.72, W, H * 0.28);
	dryBrush(x, 0, H * 0.7, W, H * 0.3, ['#2a2236', '#3a3046'], Math.round(W / 3), r, {ang: -Math.PI / 2, len: 70, th: 5, alpha: 0.18});
	// a shop sign (Russian) with a light box
	{
		const [name, col] = SIGNS[seed % SIGNS.length]; const sw = Math.min(W * 0.45, 3.2 * k), sh = 0.55 * k, su = W * (0.12 + r() * 0.4), sv = H * 0.08;
		x.fillStyle = col; x.fillRect(su, sv, sw, sh); dryBrush(x, su, sv, sw, sh, ['#ffffff', '#000000'], 60, r, {len: 50, th: 4, alpha: 0.12});
		x.fillStyle = '#fff6e0'; x.font = `900 ${Math.round(Math.min(sh * 0.62, (sw / name.length) * 1.5))}px Montserrat`; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(name, su + sw / 2, sv + sh / 2 + 2);
		inkLine(x, [[su, sv], [su + sw, sv], [su + sw, sv + sh], [su, sv + sh], [su, sv]], 4, r);
		drips(x, su + 10, su + sw - 10, sv + sh, 0.6 * k, 'rgba(120,70,50,0.35)', 5, r, 3);
	}
	// drainpipe: painted tube with brackets and a rusty elbow, inked
	{
		const pu = W * (0.04 + r() * 0.08); const pw = 0.1 * k;
		x.fillStyle = '#6d6b7a'; x.fillRect(pu, 0, pw, H * 0.93);
		x.fillStyle = 'rgba(255,255,255,0.25)'; x.fillRect(pu + pw * 0.2, 0, pw * 0.18, H * 0.93);
		x.fillStyle = 'rgba(30,20,40,0.35)'; x.fillRect(pu + pw * 0.7, 0, pw * 0.3, H * 0.93);
		for (let yy = 0.15; yy < 0.95; yy += 0.28) { x.fillStyle = '#3b3a48'; x.fillRect(pu - 6, H * yy, pw + 12, 10); }
		x.fillStyle = '#8a4a34'; x.beginPath(); x.moveTo(pu, H * 0.9); x.lineTo(pu + pw, H * 0.9); x.lineTo(pu + pw * 2.2, H * 0.98); x.lineTo(pu + pw * 1.2, H * 0.98); x.closePath(); x.fill();
		inkLine(x, [[pu, 0], [pu, H * 0.9]], 3, r); inkLine(x, [[pu + pw, 0], [pu + pw, H * 0.9]], 3, r);
		drips(x, pu, pu + pw, H * 0.45, H * 0.4, 'rgba(130,70,40,0.4)', 3, r, 3);
	}
	// posters, half torn, layered; a graffiti tag; electricity box
	for (let i = 0; i < 4; i++) {
		const pw = (0.42 + r() * 0.2) * k, ph = pw * 1.4, pu = W * (0.55 + r() * 0.38), pv = H * (0.3 + r() * 0.12);
		x.save(); x.translate(pu, pv); x.rotate((r() - 0.5) * 0.12);
		x.fillStyle = ['#efe6d0', '#ffcf3f', '#e46a5a', '#7fc8f8'][i % 4]; x.fillRect(-pw / 2, -ph / 2, pw, ph);
		x.fillStyle = '#1b1730'; x.font = `900 ${Math.round(pw * 0.2)}px Montserrat`; x.textAlign = 'center';
		x.fillText(['CONCERT', 'FOR RENT', 'CLUB', 'HOOPS'][i % 4], 0, -ph * 0.22, pw * 0.88);
		x.font = `600 ${Math.round(pw * 0.09)}px Montserrat`; x.fillText(['Sat 7 PM', 'call 555', 'robotics', 'street 3×3'][i % 4], 0, ph * 0.05, pw * 0.88);
		for (let q = 0; q < 6; q++) x.fillRect(-pw * 0.35, ph * (0.15 + q * 0.04), pw * 0.7 * (0.5 + r() * 0.5), 2);
		chips(x, [-pw / 2, ph / 2], [pw / 2, ph / 2 - ph * 0.3 * r()], pw * 0.12, 8, r);
		inkLine(x, [[-pw / 2, -ph / 2], [pw / 2, -ph / 2], [pw / 2, ph / 2], [-pw / 2, ph / 2], [-pw / 2, -ph / 2]], 2.5, r, {alpha: 0.85});
		x.fillStyle = 'rgba(255,255,245,0.6)'; x.fillRect(-pw * 0.1, -ph / 2 - 6, pw * 0.2, 12);
		x.restore();
	}
	{
		x.save(); x.translate(W * (0.3 + r() * 0.3), H * 0.68); x.rotate((r() - 0.5) * 0.1);
		x.font = `${Math.round(0.5 * k)}px CaveatBrush, Neucha`; x.lineJoin = 'round';
		const word = ['RISE', 'HOOPS', 'K1NG', 'FLY', 'JUMP'][seed % 5];
		x.lineWidth = 0.08 * k; x.strokeStyle = INK; x.strokeText(word, 0, 0); x.fillStyle = ['#7cc6e0', '#e86a8a', '#f2c14b', '#9ad07a'][seed % 4]; x.fillText(word, 0, 0);
		x.restore();
	}
	// plaster cracks
	for (let i = 0; i < 5; i++) crack(x, r() * W, H * (0.2 + r() * 0.6), (0.3 + r() * 0.6) * k, r() * 6.28, 2, r);
	return tex(c, {repeat: false});
}

// =====================================================================================
// ROOF: painted gravel with tar seams, soft puddle stains, moss, a patched membrane
// =====================================================================================
export function roofPaint(S = 1024) {
	const [c, x] = canvas(S, S);
	const r = rng(14);
	x.fillStyle = '#8b8592'; x.fillRect(0, 0, S, S);
	dryBrush(x, 0, 0, S, S, ['#9b95a2', '#7a7482', '#a8a1ac'], 2600, r, {ang: 0.2, len: 40, th: 8, alpha: 0.2});
	for (let i = 0; i < 7000; i++) { x.fillStyle = shade('#8b8592', (r() - 0.5) * 0.6); const s = 1 + r() * 3.5; x.beginPath(); x.ellipse(r() * S, r() * S, s, s * 0.7, r() * 3, 0, 7); x.fill(); }
	for (let i = 0; i < 1200; i++) { x.fillStyle = 'rgba(255,250,240,0.35)'; x.fillRect(r() * S, r() * S, 1.5, 1.5); }
	for (let i = 0; i < 6; i++) stain(x, r() * S, r() * S, 40 + r() * 90, '#4a4656', 0.2, r);
	for (let i = 0; i < 5; i++) stain(x, r() * S, r() * S, 12 + r() * 30, '#5f7a4a', 0.35, r);
	// membrane patches + tar seams (drawn)
	for (let i = 0; i < 3; i++) { const u = r() * S, v = r() * S, w = 90 + r() * 140, h = 60 + r() * 90; x.fillStyle = 'rgba(58,52,66,0.55)'; x.fillRect(u, v, w, h); inkLine(x, [[u, v], [u + w, v], [u + w, v + h], [u, v + h], [u, v]], 3, r); }
	for (let i = 0; i < 3; i++) { const v = (i + 0.5) * S / 3 + (r() - 0.5) * 30; const pts: [number, number][] = []; for (let u = -10; u <= S + 10; u += 40) pts.push([u, v + (r() - 0.5) * 8]); inkLine(x, pts, 7, r, {col: 'rgba(36,30,42,0.85)', light: 'rgba(255,245,230,0.2)'}); }
	for (let i = 0; i < 6; i++) crack(x, r() * S, r() * S, 60 + r() * 100, r() * 6.28, 2, r);
	return tex(c);
}

// =====================================================================================
// BEDROOM
// =====================================================================================
/** wallpaper: damask-like stencil motif + stripes, sun-faded, with scuffs, tape marks, a faded rectangle where a poster was, crayon */
export function wallpaperPainted(seed = 11) {
	const S = 1024;
	const [c, x] = canvas(S, S);
	const r = rng(seed);
	x.fillStyle = '#7d9fb8'; x.fillRect(0, 0, S, S);
	for (let i = 0; i < 8; i++) { x.fillStyle = i % 2 ? '#84a6bf' : '#7698b1'; x.fillRect(i * S / 8, 0, S / 8, S); }
	// stencil motif (repeat-safe: 4x4 grid, half-drop)
	const motif = (u: number, v: number, s: number) => {
		x.save(); x.translate(u, v); x.fillStyle = 'rgba(226,232,226,0.2)'; x.strokeStyle = 'rgba(40,52,72,0.22)'; x.lineWidth = 2;
		x.beginPath(); x.moveTo(0, -s); x.bezierCurveTo(s * 0.6, -s * 0.6, s * 0.5, s * 0.1, 0, s * 0.55); x.bezierCurveTo(-s * 0.5, s * 0.1, -s * 0.6, -s * 0.6, 0, -s); x.fill(); x.stroke();
		x.beginPath(); x.arc(0, s * 0.8, s * 0.12, 0, 7); x.fill();
		for (const sx of [-1, 1]) { x.beginPath(); x.moveTo(0, s * 0.3); x.quadraticCurveTo(sx * s * 0.7, s * 0.3, sx * s * 0.6, -s * 0.2); x.stroke(); }
		x.restore();
	};
	for (let j = 0; j < 5; j++) for (let i = 0; i < 5; i++) { const u = i * S / 4 + ((j % 2) * S) / 8, v = j * S / 4; for (const du of [-S, 0, S]) for (const dv of [-S, 0, S]) motif(u + du, v + dv, S / 22); }
	dryBrush(x, 0, 0, S, S, ['#6a8aa4', '#9cbcd2'], 1800, r, {ang: Math.PI / 2, len: 120, th: 7, alpha: 0.08});
	// fading toward the top (sun) and grime toward the bottom (hands, furniture)
	const g = x.createLinearGradient(0, 0, 0, S); g.addColorStop(0, 'rgba(250,240,220,0.08)'); g.addColorStop(0.75, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(40,40,60,0.12)'); x.fillStyle = g; x.fillRect(0, 0, S, S);
	// scuffs, tape marks, crayon
	for (let i = 0; i < 18; i++) { const u = r() * S, v = S * (0.6 + r() * 0.38); x.strokeStyle = 'rgba(40,40,60,0.2)'; x.lineWidth = 2 + r() * 3; x.beginPath(); x.moveTo(u, v); x.lineTo(u + (r() - 0.5) * 40, v + (r() - 0.5) * 8); x.stroke(); }
	for (let i = 0; i < 6; i++) { x.save(); x.translate(r() * S, S * (0.15 + r() * 0.4)); x.rotate((r() - 0.5) * 0.8); x.fillStyle = 'rgba(250,240,210,0.45)'; x.fillRect(-14, -5, 28, 10); x.restore(); }
	for (let i = 0; i < 3; i++) { const u = r() * S, v = S * (0.8 + r() * 0.15); x.strokeStyle = ['rgba(216,72,58,0.45)', 'rgba(61,111,182,0.45)', 'rgba(95,143,78,0.45)'][i]; x.lineWidth = 3; x.beginPath(); x.moveTo(u, v); for (let k = 0; k < 8; k++) x.lineTo(u + k * 6 + (r() - 0.5) * 6, v + Math.sin(k * 1.7) * 10); x.stroke(); }
	// seams between paper strips (inked, slightly lifted)
	for (let i = 0; i < 2; i++) { const u = (i + 0.5) * S / 2; inkLine(x, [[u, 0], [u, S]], 1.6, r, {col: 'rgba(40,50,70,0.35)', light: 'rgba(255,250,240,0.25)', wob: 1}); }
	return tex(c);
}
/** wooden floor: painted planks with grain, knots, inked seams and nail heads, worn lighter paths */
export function floorPlanks(seed = 13) {
	const S = 1024;
	const [c, x] = canvas(S, S);
	const r = rng(seed);
	const n = 8, h = S / n;
	for (let i = 0; i < n; i++) {
		let u = -r() * S * 0.5;
		while (u < S) {
			const L = S * (0.45 + r() * 0.55), base = shade('#b07a4e', (r() - 0.5) * 0.22);
			x.fillStyle = base; x.fillRect(u, i * h, L, h);
			x.save(); x.beginPath(); x.rect(u, i * h, L, h); x.clip();
			// grain: long painted strokes with a few rings around a knot
			for (let k = 0; k < 14; k++) { const yy = i * h + r() * h; x.strokeStyle = r() < 0.5 ? 'rgba(90,50,26,0.28)' : 'rgba(240,200,150,0.18)'; x.lineWidth = 1 + r() * 2.5; x.beginPath(); x.moveTo(u, yy); x.bezierCurveTo(u + L * 0.3, yy + (r() - 0.5) * 10, u + L * 0.7, yy + (r() - 0.5) * 10, u + L, yy + (r() - 0.5) * 6); x.stroke(); }
			if (r() < 0.5) { const ku = u + r() * L, kv = i * h + h * (0.3 + r() * 0.4); for (let q = 1; q < 5; q++) { x.strokeStyle = 'rgba(80,44,22,0.35)'; x.lineWidth = 1.5; x.beginPath(); x.ellipse(ku, kv, q * 8, q * 3, 0, 0, 7); x.stroke(); } x.fillStyle = 'rgba(70,36,18,0.6)'; x.beginPath(); x.ellipse(ku, kv, 5, 2.5, 0, 0, 7); x.fill(); }
			// top-light on the plank edge, shade on the lower edge
			x.fillStyle = 'rgba(255,230,190,0.18)'; x.fillRect(u, i * h + 2, L, 4); x.fillStyle = 'rgba(60,30,15,0.25)'; x.fillRect(u, i * h + h - 6, L, 6);
			x.restore();
			inkLine(x, [[u, i * h], [u, i * h + h]], 2.4, r, {col: 'rgba(48,26,20,0.8)', wob: 1});
			for (const nv of [0.25, 0.75]) { x.fillStyle = 'rgba(40,30,30,0.7)'; x.beginPath(); x.arc(u + 10, i * h + h * nv, 2.5, 0, 7); x.fill(); }
			u += L;
		}
		inkLine(x, [[0, i * h], [S, i * h]], 2.6, r, {col: 'rgba(48,26,20,0.85)', light: 'rgba(255,226,180,0.25)', wob: 1.2});
	}
	// worn path (lighter, scuffed) + a few scratches
	dryBrush(x, 0, 0, S, S, ['#e8c497', '#d8ae80'], 500, r, {len: 120, th: 10, alpha: 0.08});
	for (let i = 0; i < 40; i++) { const u = r() * S, v = r() * S; inkLine(x, [[u, v], [u + 20 + r() * 40, v + (r() - 0.5) * 10]], 1, r, {col: 'rgba(255,236,200,0.35)', wob: 1}); }
	return tex(c);
}
/** evening city through the window: dusk gradient, layered silhouettes with haze steps, bokeh of lit windows / street lamps */
export function windowView(seed = 4) {
	const W = 1024, H = 1024;
	const [c, x] = canvas(W, H);
	const r = rng(seed);
	const g = x.createLinearGradient(0, 0, 0, H); g.addColorStop(0, '#4f5a9e'); g.addColorStop(0.42, '#b98aa8'); g.addColorStop(0.7, '#f0a88a'); g.addColorStop(1, '#ffcf98'); x.fillStyle = g; x.fillRect(0, 0, W, H);
	// painted cloud streaks
	for (let i = 0; i < 14; i++) { x.fillStyle = `rgba(255,${190 + Math.floor(r() * 40)},${170 + Math.floor(r() * 30)},${0.25 + r() * 0.25})`; x.beginPath(); x.ellipse(r() * W, H * (0.12 + r() * 0.3), 80 + r() * 160, 8 + r() * 14, (r() - 0.5) * 0.1, 0, 7); x.fill(); }
	// three silhouette layers: far (light, hazy), mid, near (dark) with lit windows
	const layer = (base: number, hmin: number, hmax: number, col: string, win: number, ws: number) => {
		let u = -20;
		while (u < W) {
			const bw = 40 + r() * 110, bh = hmin + r() * (hmax - hmin);
			x.fillStyle = shade(col, (r() - 0.5) * 0.08); x.fillRect(u, base - bh, bw, bh + H);
			if (r() < 0.3) x.fillRect(u + bw * 0.4, base - bh - 30, 4, 30);
			for (let yy = base - bh + 12; yy < H; yy += ws * 2.4) for (let xx = u + 8; xx < u + bw - 8; xx += ws * 2) if (r() < win) { x.fillStyle = r() < 0.7 ? '#ffd58a' : '#fff0c8'; x.fillRect(xx, yy, ws, ws * 1.3); }
			u += bw + 3;
		}
	};
	layer(H * 0.72, 80, 260, '#9a7fa4', 0.12, 4); layer(H * 0.82, 120, 360, '#6a5a84', 0.22, 7); layer(H * 0.98, 150, 420, '#3c3456', 0.3, 11);
	// bokeh: out-of-focus street lights and windows (soft discs with a brighter rim, as a lens renders them)
	for (let i = 0; i < 46; i++) {
		const u = r() * W, v = H * (0.55 + r() * 0.45), rad = 10 + r() * 26; const col = r() < 0.7 ? [255, 210, 140] : [255, 236, 200];
		const rg = x.createRadialGradient(u, v, rad * 0.1, u, v, rad); rg.addColorStop(0, `rgba(${col},0.32)`); rg.addColorStop(0.85, `rgba(${col},0.42)`); rg.addColorStop(1, `rgba(${col},0)`);
		x.fillStyle = rg; x.beginPath(); x.arc(u, v, rad, 0, 7); x.fill();
	}
	return tex(c, {repeat: false});
}
/** panelled door face with wear around the handle, a sticker and a hand-drawn sign */
export function doorPaint(W = 512, H = 1024) {
	const [c, x] = canvas(W, H);
	const r = rng(7);
	x.fillStyle = '#c99c6c'; x.fillRect(0, 0, W, H);
	dryBrush(x, 0, 0, W, H, ['#b5875a', '#ddb486', '#a77a50'], 900, r, {ang: Math.PI / 2, len: 160, th: 6, alpha: 0.18});
	for (const [u, v, w, h] of [[0.12, 0.06, 0.76, 0.36], [0.12, 0.5, 0.76, 0.44]] as number[][]) {
		const X = u * W, Y = v * H, Ww = w * W, Hh = h * H;
		x.fillStyle = 'rgba(80,46,24,0.18)'; x.fillRect(X, Y, Ww, Hh);
		x.fillStyle = 'rgba(255,230,190,0.25)'; x.fillRect(X, Y + Hh - 8, Ww, 8); x.fillRect(X + Ww - 8, Y, 8, Hh);
		x.fillStyle = 'rgba(60,30,16,0.35)'; x.fillRect(X, Y, Ww, 8); x.fillRect(X, Y, 8, Hh);
		inkLine(x, [[X, Y], [X + Ww, Y], [X + Ww, Y + Hh], [X, Y + Hh], [X, Y]], 3, r, {col: 'rgba(48,26,20,0.75)'});
	}
	// worn finger marks around the handle side, scuffed kick zone
	for (let i = 0; i < 30; i++) { x.fillStyle = 'rgba(70,40,30,0.08)'; x.beginPath(); x.ellipse(W * (0.8 + (r() - 0.5) * 0.15), H * (0.5 + (r() - 0.5) * 0.12), 12, 18, 0, 0, 7); x.fill(); }
	dryBrush(x, 0, H * 0.9, W, H * 0.1, ['#5a3a28', '#3a2a24'], 120, r, {len: 40, th: 4, alpha: 0.25});
	return tex(c, {repeat: false});
}
export {THREE};
