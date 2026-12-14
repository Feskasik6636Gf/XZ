// Cast line-up bench (cast owner): one cell per frame, camera auto-framed on the character, so sheets can be assembled with ffmpeg.
// props: {cells: Cell[]} ; frame i renders cells[i].
import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {AbsoluteFill, continueRender, delayRender, staticFile, useCurrentFrame} from 'remotion';
import * as THREE from 'three';
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {Pipeline, W, H, toon, Assets} from '../engine/core';
import {Char, LOOKS, Look} from '../engine/char';

type Cell = {id: string; lib?: 'ual1' | 'ual2'; yaw?: number; face?: any; view?: 'full' | 'face' | 'bust' | 'group' | 'chest' | 'hand'; clip?: string; t?: number; s?: number; wide?: number; head?: number; light?: string; turn?: number[]; camYaw?: number; camUp?: number; dist?: number; others?: Cell[]; hand?: string; gobo?: number; arm?: number[]};
type P = {cells: Cell[]};
type World = {pipe: Pipeline; scene: THREE.Scene; cam: THREE.PerspectiveCamera; sun: THREE.DirectionalLight; amb: THREE.HemisphereLight; chars: Record<string, Char>};

const SC: Record<string, [number, number, number]> = {giant: [1.22, 1.18, 1], teen: [1.06, 1.12, 1], kidA: [0.8, 1, 1.1], kidB: [0.8, 1, 1.1], kidC: [0.8, 1, 1.1], granny: [0.92, 1, 1], you: [1, 1, 1], youKid: [0.84, 1, 1.12]};
async function load(): Promise<Assets> {
	const gl = new GLTFLoader(); const glb: any = {};
	for (const n of ['ual1', 'ual2']) glb[n] = await gl.loadAsync(staticFile(n + '.glb'));
	return {glb, tex: {}};
}
const lookOf = (id: string) => id.replace(/#.*$/, '').replace(/^you(Kid|2)$/, 'you');
const libOf = (c: Cell) => c.lib ?? (/^you2(#|$)/.test(c.id) || /^(granny|kidA|kidC|crowd2|crowd4)$/.test(lookOf(c.id)) ? 'ual2' : 'ual1');
function build(canvas: HTMLCanvasElement, a: Assets, p: P): World {
	const pipe = new Pipeline(canvas);
	const scene = new THREE.Scene();
	const cam = new THREE.PerspectiveCamera(30, W / H, 0.05, 500);
	const sun = new THREE.DirectionalLight(0xffffff, 3); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.02;
	const sc = sun.shadow.camera; sc.left = -6; sc.right = 6; sc.top = 6; sc.bottom = -6; sc.near = 1; sc.far = 100;
	const amb = new THREE.HemisphereLight(0xffffff, 0x444466, 1);
	scene.add(sun, sun.target, amb);
	const g = new THREE.Mesh(new THREE.PlaneGeometry(200, 200), toon('#8f8a9c')); g.rotation.x = -Math.PI / 2; g.receiveShadow = true; scene.add(g);
	const blind = new THREE.Group(); for (let i = 0; i < 9; i++) { const b = new THREE.Mesh(new THREE.BoxGeometry(3, 0.05, 0.02), toon('#444')); b.position.set(0, i * 0.12, 0); b.castShadow = true; blind.add(b); } blind.visible = false; blind.name = 'blind'; scene.add(blind);
	const chars: Record<string, Char> = {};
	const all: Cell[] = []; for (const c of p.cells) { all.push(c); for (const o of c.others ?? []) all.push(o); }
	for (const c of all) { const key = c.id + '|' + libOf(c); if (!chars[key]) chars[key] = new Char(a, libOf(c), LOOKS[lookOf(c.id)] as Look, scene); }
	return {pipe, scene, cam, sun, amb, chars};
}
function light(w: World, kind: string) {
	const s = w.sun, pp = w.pipe.post;
	if (kind === 'sunset') { s.color.set('#ffc188'); s.intensity = 3.4; s.position.set(-26, 30, 30); w.amb.color.set('#b7a6ff'); w.amb.groundColor.set('#7a5f8e'); w.amb.intensity = 2.1; w.scene.background = new THREE.Color('#d9a6a0'); }
	else if (kind === 'overcast') { s.color.set('#dfe6ff'); s.intensity = 1.9; s.position.set(22, 40, 18); w.amb.color.set('#c9d2f2'); w.amb.groundColor.set('#565a78'); w.amb.intensity = 1.75; w.scene.background = new THREE.Color('#9aa4c0'); }
	else { s.color.set('#fff3d6'); s.intensity = 3.2; s.position.set(-20, 34, 26); w.amb.color.set('#bcd6ff'); w.amb.groundColor.set('#5c6a8c'); w.amb.intensity = 1.5; w.scene.background = new THREE.Color('#8fa6c4'); }
	s.target.position.set(0, 0, 0); s.target.updateMatrixWorld();
	void pp;
}
function pose(w: World, c: Cell, x: number, z: number) {
	const ch = w.chars[c.id + '|' + libOf(c)];
	const [s0, w0, h0] = SC[c.id.replace(/#.*$/, '')] ?? SC[lookOf(c.id)] ?? [1, 1, 1];
	ch.play(c.clip ?? (ch.lib === 'ual1' ? 'Idle_Loop' : 'Idle_FoldArms_Loop'), c.t ?? 0.4);
	ch.place(x, 0, z, c.yaw ?? 0, c.s ?? s0, c.wide ?? w0);
	if (c.turn) ch.headTurn.set(c.turn[0], c.turn[1], c.turn[2] ?? 0); else ch.headTurn.set(0, 0, 0);
	if (c.arm) { ch.arm('R', new THREE.Vector3(c.arm[0], c.arm[1], c.arm[2]), new THREE.Vector3(c.arm[3] ?? c.arm[0], c.arm[4] ?? c.arm[1], c.arm[5] ?? c.arm[2])); }
	if (c.hand) { ch.hand('R', c.hand as any); ch.hand('L', c.hand as any); }
	ch.setFace(c.face ?? {}); ch.sync(c.head ?? h0);
	return ch;
}
function frame(w: World, p: P, f: number) {
	for (const c of Object.values(w.chars)) c.hide();
	const cell = p.cells[Math.min(f, p.cells.length - 1)];
	light(w, cell.light ?? 'day');
	const ch = pose(w, cell, 0, 0);
	const bl = w.scene.getObjectByName('blind')!; bl.visible = !!cell.gobo;
	if (cell.gobo) { const sd = w.sun.position.clone().normalize(); const hp = ch.headPos(); bl.position.copy(hp).addScaledVector(sd, 1.2).add(new THREE.Vector3(0, -0.5 + (cell.gobo - 1) * 0.06, 0)); bl.lookAt(bl.position.clone().add(sd)); bl.traverse((o: any) => { if (o.isMesh) o.layers.set(2); }); w.sun.shadow.camera.layers.enable(2); }
	(cell.others ?? []).forEach((o, i) => pose(w, o, (i % 2 ? 1 : -1) * (0.75 + Math.floor(i / 2) * 0.7), -0.3 - Math.floor(i / 2) * 0.4));
	const h = ch.headPos();
	const view = cell.view ?? 'full';
	const cy = cell.camYaw ?? 0;
	const d = new THREE.Vector3(Math.sin(cy), 0, Math.cos(cy));
	let pos: THREE.Vector3, look: THREE.Vector3, fov = 30;
	if (view === 'face') { const dist = cell.dist ?? (ch.look.hoodieHero ? 2.03 : 0.95 * (ch.headR / 0.13)); look = h.clone().add(new THREE.Vector3(0, -0.01, 0)); pos = look.clone().addScaledVector(d, dist).add(new THREE.Vector3(0, cell.camUp ?? 0.02, 0)); fov = 25; }
	else if (view === 'bust') { const dist = cell.dist ?? (ch.look.hoodieHero ? 2.52 : 1.9); look = h.clone().add(new THREE.Vector3(0, -0.2, 0)); pos = look.clone().addScaledVector(d, dist).add(new THREE.Vector3(0, cell.camUp ?? 0.05, 0)); fov = 30; }
	else if (view === 'chest') { const dist = cell.dist ?? 1.0; look = h.clone().add(new THREE.Vector3(0, -(ch.headR * ch.root.scale.y * 1.1 + 0.22), 0)); pos = look.clone().addScaledVector(d, dist).add(new THREE.Vector3(0, cell.camUp ?? 0.05, 0)); fov = 30; }
	else if (view === 'hand') { const hp = ch.handPos('R'); const dist = cell.dist ?? 0.42; look = hp.clone(); pos = look.clone().addScaledVector(d, dist).add(new THREE.Vector3(0, cell.camUp ?? 0.08, 0)); fov = 30; }
	else if (view === 'group') { const dist = cell.dist ?? 4.2; look = new THREE.Vector3(0, h.y * 0.62, 0); pos = look.clone().addScaledVector(d, dist).add(new THREE.Vector3(0, cell.camUp ?? 0.25, 0)); fov = 32; }
	else { const ht = h.y + ch.headR * 1.3; const dist = cell.dist ?? (ht / 2 + 0.1) / Math.tan((15 * Math.PI) / 180) * 1.08; look = new THREE.Vector3(0, ht / 2, 0); pos = look.clone().addScaledVector(d, dist).add(new THREE.Vector3(0, cell.camUp ?? 0.1, 0)); fov = 30; }
	w.cam.position.copy(pos); w.cam.fov = fov; w.cam.lookAt(look); w.cam.updateProjectionMatrix(); w.cam.updateMatrixWorld(true);
	const k = H / (2 * Math.tan((w.cam.fov * Math.PI) / 360));
	for (const c of Object.values(w.chars)) { if (!c.root.visible) continue; const ppm = k / Math.max(0.3, w.cam.position.distanceTo(c.head.position)); for (const m of c.hullMats) { m.uniforms.resY.value = H; m.uniforms.thick.value = Math.min(m.userData.base * 1.7, Math.max(0.9, (m.userData.base * ppm) / 330)); } }
	w.pipe.post.lineW = 1.6; w.pipe.post.grain = 0.006;
	w.pipe.render(w.scene, w.cam, f / 30);
}
export const CastSheet: React.FC<P> = (p) => {
	const f = useCurrentFrame();
	const gl = useRef<HTMLCanvasElement>(null);
	const [handle] = useState(() => delayRender('cast', {timeoutInMilliseconds: 240000}));
	const [w, setW] = useState<World | null>(null);
	useEffect(() => { load().then((a) => { setW(build(gl.current!, a, p)); continueRender(handle); }).catch((e) => { console.error('CAST FAIL', e); throw e; }); }, []);
	useLayoutEffect(() => { if (w) frame(w, p, f); }, [w, f, JSON.stringify(p)]);
	return (
		<AbsoluteFill style={{background: '#000'}}>
			<canvas ref={gl} width={1920} height={1080} style={{position: 'absolute', left: 0, top: 0, width: 1920, height: 1080}} />
		</AbsoluteFill>
	);
};
