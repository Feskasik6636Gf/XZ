// Floating particles (dust motes / pollen / pale specks): a camera-centred, world-anchored wrap-around volume of soft points.
// Drawn in the colour pass on layer 1 (no ink, no depth write). Brighter inside the gobo beam when one is active.
import * as THREE from 'three';
import {CEL, H} from '../core';

const VERT = /* glsl */ `
attribute vec4 aR;
uniform float uT, uS, uSize, uPx, uBeam, uLift;
uniform vec3 uCam;
uniform float celGobo; uniform vec3 celGoboO, celGoboU, celGoboV; uniform vec4 celGoboP;
varying float vA;
void main(){
	vec3 base = position * uS;
	float t = uT;
	vec3 drift = vec3(sin(t * 0.31 + aR.x * 6.28) * 0.35 + t * 0.11, sin(t * 0.47 + aR.y * 6.28) * 0.22 + t * uLift, cos(t * 0.27 + aR.z * 6.28) * 0.35 + t * 0.04);
	vec3 p = mod(base + drift - uCam + uS * 0.5, uS) - uS * 0.5 + uCam;
	vec4 mv = viewMatrix * vec4(p, 1.);
	float dz = -mv.z;
	gl_Position = projectionMatrix * mv;
	float px = uSize * (0.45 + aR.w) * uPx / max(dz, 0.05);
	gl_PointSize = clamp(px, 1.2, 10.);
	float a = smoothstep(0.35, 1.1, dz) * (1. - smoothstep(uS * 0.32, uS * 0.5, dz));
	a *= 0.35 + 0.65 * (0.5 + 0.5 * sin(t * (1.2 + aR.x * 2.) + aR.w * 40.));
	a *= clamp(px / 1.2, 0.25, 1.);
	if (uBeam > 0. && celGobo > 0.) {
		vec3 w = p - celGoboO; vec2 uv = vec2(dot(w, celGoboU), dot(w, celGoboV));
		float win = smoothstep(-0.05, 0.05, min(min(uv.x, 1. - uv.x), min(uv.y, 1. - uv.y)));
		a *= mix(1. - uBeam * 0.85, 1. + uBeam, win);
	}
	vA = a;
}`;
const FRAG = /* glsl */ `
uniform vec3 uC; uniform float uK;
varying float vA;
void main(){ vec2 q = gl_PointCoord * 2. - 1.; float r = dot(q, q); if (r > 1.) discard;
	gl_FragColor = vec4(uC, smoothstep(1., 0.15, r) * vA * uK); }`;

export class Motes {
	points: THREE.Points; mat: THREE.ShaderMaterial;
	constructor(n = 3000) {
		const g = new THREE.BufferGeometry();
		const pos = new Float32Array(n * 3), r = new Float32Array(n * 4);
		let s = 12345;
		const rnd = () => { s = (s * 16807) % 2147483647; return (s & 0xffffff) / 0x1000000; };
		for (let i = 0; i < n; i++) { pos[i * 3] = rnd(); pos[i * 3 + 1] = rnd(); pos[i * 3 + 2] = rnd(); for (let k = 0; k < 4; k++) r[i * 4 + k] = rnd(); }
		g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
		g.setAttribute('aR', new THREE.BufferAttribute(r, 4));
		this.mat = new THREE.ShaderMaterial({
			vertexShader: VERT, fragmentShader: FRAG, transparent: true, depthWrite: false, fog: false,
			uniforms: {uT: {value: 0}, uS: {value: 14}, uSize: {value: 0.01}, uPx: {value: 1000}, uBeam: {value: 0}, uLift: {value: 0.02}, uCam: {value: new THREE.Vector3()},
				uC: {value: new THREE.Color('#ffe0b0')}, uK: {value: 0.8},
				celGobo: CEL.celGobo, celGoboO: CEL.celGoboO, celGoboU: CEL.celGoboU, celGoboV: CEL.celGoboV, celGoboP: CEL.celGoboP},
		});
		this.points = new THREE.Points(g, this.mat);
		this.points.frustumCulled = false;
		this.points.layers.set(1);
		this.points.renderOrder = 5;
	}
	/** per frame: count share 0..1, box size (m), colour, opacity, beam boost (0..1), time (s) */
	update(cam: THREE.PerspectiveCamera, t: number, o: {k: number; size?: number; box?: number; color?: string; beam?: number; lift?: number}) {
		const u = this.mat.uniforms;
		this.points.visible = o.k > 0;
		if (!this.points.visible) return;
		const n = this.points.geometry.attributes.position.count;
		this.points.geometry.setDrawRange(0, Math.round(n * Math.min(1, o.k)));
		u.uT.value = t; u.uS.value = o.box ?? 14; u.uSize.value = o.size ?? 0.012; u.uPx.value = H / (2 * Math.tan((cam.fov * Math.PI) / 360));
		u.uCam.value.copy(cam.position); u.uC.value.set(o.color ?? '#ffe0b0'); u.uBeam.value = o.beam ?? 0; u.uLift.value = o.lift ?? 0.02;
		u.uK.value = 0.85;
	}
}
