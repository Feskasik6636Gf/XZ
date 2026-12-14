/* eslint-disable */
// r5 staging: ONE in-world design for every "ДЕНЬ N" card (days 1, 2, 30, 80): a small framed school chalkboard hung on a fence,
// a pole or the bedroom wall, written in chalk. Lit by the scene (toon), so gobos and shadows fall on it. Auto-shrinks so it never
// covers more than ~11% of the frame. Owner: act staging (actA/B/C). Hidden automatically on every frame (Stage.reset wrapper).
import * as THREE from 'three';
import type {Stage} from '../engine/stage';
import {toon} from '../engine/core';

type DS = {g: THREE.Group; slate: THREE.Mesh; ctx: CanvasRenderingContext2D; tex: THREE.CanvasTexture; key: string; straps: THREE.Mesh[]};
const W = 1.0, H = 0.62;   // board size at scale 1 (m)
const rnd = (x: number) => { const s = Math.sin(x * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };

function rigDS(st: Stage): DS {
	const s = st as any; if (s.__daySign) return s.__daySign as DS;
	const g = new THREE.Group();
	const cv = document.createElement('canvas'); cv.width = 1024; cv.height = Math.round(1024 * H / W);
	const tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
	const slate = new THREE.Mesh(new THREE.PlaneGeometry(W, H), toon('#ffffff', {map: tex, rim: 0.15} as any)); slate.position.z = 0.021;
	const wood = toon('#8a5a34', {rim: 0.3} as any);
	const bars: THREE.Mesh[] = [];
	const fw = 0.055;
	for (const [w, h, x, y] of [[W + 2 * fw, fw, 0, H / 2 + fw / 2], [W + 2 * fw, fw, 0, -H / 2 - fw / 2], [fw, H, -W / 2 - fw / 2, 0], [fw, H, W / 2 + fw / 2, 0]]) {
		const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, 0.05), wood); m.position.set(x, y, 0.012); bars.push(m); g.add(m);
	}
	const back = new THREE.Mesh(new THREE.BoxGeometry(W, H, 0.02), toon('#2b3d33')); g.add(back);
	const tray = new THREE.Mesh(new THREE.BoxGeometry(W * 0.7, 0.025, 0.07), wood); tray.position.set(0, -H / 2 - fw - 0.005, 0.04); g.add(tray);
	const stub = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.011, 0.07, 10), toon('#f6f2e6')); stub.rotation.z = Math.PI / 2; stub.position.set(W * 0.22, -H / 2 - fw + 0.02, 0.06); g.add(stub);
	// two wire straps (hanging on a fence / pole / nail)
	const straps: THREE.Mesh[] = [];
	for (const x of [-W * 0.38, W * 0.38]) { const m = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.16, 6), toon('#3a3a44')); m.position.set(x, H / 2 + fw + 0.07, -0.005); g.add(m); straps.push(m); }
	g.add(slate);
	g.traverse((o: any) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
	g.visible = false; st.scene.add(g);
	const r: DS = {g, slate, ctx: cv.getContext('2d')!, tex, key: '', straps};
	const reset0 = st.reset.bind(st); st.reset = () => { reset0(); r.g.visible = false; };
	s.__daySign = r; return r;
}

function paint(r: DS, text: string, prog: number) {
	const key = text + '|' + prog.toFixed(2); if (r.key === key) return; r.key = key;
	const c = r.ctx; const cw = c.canvas.width, ch = c.canvas.height;
	// slate: deep green-grey with erased chalk clouds and a lighter wiped band
	const gr = c.createLinearGradient(0, 0, cw, ch); gr.addColorStop(0, '#36503f'); gr.addColorStop(1, '#2a4034'); c.fillStyle = gr; c.fillRect(0, 0, cw, ch);
	c.save();
	for (let i = 0; i < 18; i++) { c.globalAlpha = 0.05 + 0.05 * rnd(i); c.fillStyle = '#e8efe6'; c.beginPath(); c.ellipse(rnd(i * 3) * cw, rnd(i * 5) * ch, 60 + rnd(i * 7) * 160, 18 + rnd(i * 11) * 40, rnd(i) * 0.6 - 0.3, 0, 7); c.fill(); }
	c.globalAlpha = 0.08; c.strokeStyle = '#f0f4ee'; c.lineWidth = 3; for (let i = 0; i < 6; i++) { c.beginPath(); const y = 60 + rnd(i + 40) * (ch - 120); c.moveTo(40 + rnd(i) * 200, y); c.lineTo(cw - 40 - rnd(i + 9) * 200, y + (rnd(i + 3) - 0.5) * 20); c.stroke(); }
	c.restore();
	// chalk text, written on left to right
	let fs = Math.round(ch * 0.52);
	c.save(); c.font = `${fs}px Neucha`; const tw0 = c.measureText(text).width; if (tw0 > cw * 0.84) fs = Math.floor(fs * cw * 0.84 / tw0);
	c.font = `${fs}px Neucha`; c.textAlign = 'center'; c.textBaseline = 'middle';
	const tw = c.measureText(text).width; const x0 = cw / 2 - tw / 2;
	c.beginPath(); c.rect(x0 - 20, 0, (tw + 40) * Math.max(0, Math.min(1, prog)), ch); c.clip();
	c.translate(cw / 2, ch * 0.47); c.rotate(-0.035);
	c.lineJoin = 'round'; c.strokeStyle = 'rgba(250,250,240,0.55)'; c.lineWidth = fs * 0.05; c.strokeText(text, 0, 0);
	c.fillStyle = '#f7f6ee'; c.fillText(text, 0, 0);
	// underline
	c.globalAlpha = 0.9; c.strokeStyle = '#f7f6ee'; c.lineWidth = fs * 0.06; c.lineCap = 'round'; c.beginPath(); c.moveTo(-tw * 0.46, fs * 0.55); c.quadraticCurveTo(0, fs * 0.62, tw * 0.48, fs * 0.5); c.stroke();
	c.restore();
	// chalk grain: punch tiny holes into the strokes
	c.save(); c.globalCompositeOperation = 'source-atop'; c.fillStyle = '#3a5444';
	for (let i = 0; i < 2600; i++) { const q = 1 + rnd(i * 1.9) * 3; c.globalAlpha = 0.5 + 0.5 * rnd(i * 2.3); c.fillRect(rnd(i * 3.3) * cw, rnd(i * 5.1) * ch, q, q); }
	c.restore();
	r.tex.needsUpdate = true;
}

/** board corners on screen → fraction of the frame area */
function screenArea(st: Stage, g: THREE.Group) {
	g.updateMatrixWorld(true); const cam = st.cam; cam.updateMatrixWorld(true);
	const pts = [[-W / 2, -H / 2], [W / 2, -H / 2], [W / 2, H / 2], [-W / 2, H / 2]].map(([x, y]) => new THREE.Vector3(x, y, 0).applyMatrix4(g.matrixWorld).project(cam));
	if (pts.some((p) => p.z > 1 || p.z < -1)) return {a: 0, h: 0};
	let a = 0; for (let i = 0; i < 4; i++) { const p = pts[i], q = pts[(i + 1) % 4]; a += p.x * q.y - q.x * p.y; }
	const ys = pts.map((p) => p.y);
	return {a: Math.abs(a) / 2 / 4, h: (Math.max(...ys) - Math.min(...ys)) / 2};
}

/** hang the "ДЕНЬ N" chalkboard. pos = centre (world), yaw = facing (rad, board normal = +z rotated by yaw), w = width (m).
 *  Call AFTER the camera is set for the frame. prog = chalk write-on (0..1). maxA = max share of frame area. Returns the screen height share. */
export function daySign(st: Stage, text: string, pos: THREE.Vector3 | number[], yaw: number, w = 0.9, o: {prog?: number; maxA?: number; tilt?: number; swing?: number; straps?: boolean} = {}) {
	const r = rigDS(st); const g = r.g;
	g.visible = true; const p = Array.isArray(pos) ? new THREE.Vector3(pos[0], pos[1], pos[2]) : pos;
	g.position.copy(p); g.rotation.set(0, yaw, (o.tilt ?? -0.03) + (o.swing ?? 0)); g.scale.setScalar(w / W);
	for (const s of r.straps) s.visible = o.straps ?? true;
	paint(r, text, o.prog ?? 1);
	let ar = screenArea(st, g); const maxA = o.maxA ?? 0.11;
	if (ar.a > maxA) { g.scale.multiplyScalar(Math.sqrt(maxA / ar.a)); ar = screenArea(st, g); }
	return ar;
}
/** yaw that turns the board toward a camera position */
export const yawToward = (p: number[], cam: number[]) => Math.atan2(cam[0] - p[0], cam[2] - p[2]);
