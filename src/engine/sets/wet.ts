// Wet asphalt for the flashback court: puddles that really reflect the scene (planar reflection from a mirrored virtual camera,
// rendered at half resolution once per frame while puddles are visible), with slow ripples and a dark wet rim.
import * as THREE from 'three';

const VERT = /* glsl */ `
uniform mat4 texM; varying vec4 vR; varying vec3 vW; varying vec2 vUv;
void main(){ vec4 w = modelMatrix * vec4(position, 1.); vW = w.xyz; vR = texM * w; vUv = uv; gl_Position = projectionMatrix * viewMatrix * w; }`;
const FRAG = /* glsl */ `
uniform sampler2D tRefl, tMask; uniform float uT, uK, uOn; uniform vec3 uTint, uWet;
varying vec4 vR; varying vec3 vW; varying vec2 vUv;
float h2(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233))) * 43758.5453); }
float n2(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f); return mix(mix(h2(i), h2(i+vec2(1,0)), f.x), mix(h2(i+vec2(0,1)), h2(i+vec2(1,1)), f.x), f.y); }
void main(){
	float m = texture2D(tMask, vUv).a;
	if (m < 0.02) discard;
	vec2 rip = vec2(n2(vW.xz * 3. + uT * 0.6) - 0.5, n2(vW.zx * 3. - uT * 0.5 + 4.) - 0.5) * 0.012;
	vec2 uv = vR.xy / vR.w + rip;
	vec3 r = texture2D(tRefl, uv).rgb;
	vec3 V = normalize(cameraPosition - vW);
	float fr = 0.35 + 0.65 * pow(1. - clamp(V.y, 0., 1.), 3.);
	vec3 col = mix(uWet, r * uTint, fr * uOn);
	float edge = smoothstep(0.02, 0.5, m);
	gl_FragColor = vec4(col, edge * uK);
}`;

export class Wet {
	rt = new THREE.WebGLRenderTarget(960, 540, {type: THREE.HalfFloatType});
	vcam = new THREE.PerspectiveCamera();
	mats: THREE.ShaderMaterial[] = [];
	texM = new THREE.Matrix4();
	material(mask: THREE.Texture) {
		const m = new THREE.ShaderMaterial({vertexShader: VERT, fragmentShader: FRAG, transparent: true, depthWrite: false,
			uniforms: {tRefl: {value: this.rt.texture}, tMask: {value: mask}, texM: {value: this.texM}, uT: {value: 0}, uK: {value: 0.85}, uOn: {value: 1},
				uTint: {value: new THREE.Color('#9aa6b8')}, uWet: {value: new THREE.Color('#3a414e')}}});
		this.mats.push(m);
		return m;
	}
	/** render the mirrored view (ground plane y = 0) */
	update(r: THREE.WebGLRenderer, scene: THREE.Scene, cam: THREE.PerspectiveCamera, t: number, hide: THREE.Object3D[]) {
		const v = this.vcam;
		cam.updateMatrixWorld(true);
		const look = new THREE.Vector3(0, 0, -1).applyQuaternion(cam.quaternion).add(cam.position);
		const up = new THREE.Vector3(0, 1, 0).applyQuaternion(cam.quaternion);
		v.position.set(cam.position.x, -cam.position.y, cam.position.z);
		v.up.set(up.x, -up.y, up.z);
		v.lookAt(look.x, -look.y, look.z);
		v.fov = cam.fov; v.aspect = cam.aspect; v.near = cam.near; v.far = cam.far; v.updateProjectionMatrix(); v.updateMatrixWorld(true);
		v.layers.mask = cam.layers.mask; v.layers.enable(0); v.layers.enable(1);
		this.texM.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1).multiply(v.projectionMatrix).multiply(v.matrixWorldInverse);
		const vis = hide.map((o) => o.visible); hide.forEach((o) => (o.visible = false));
		const rtOld = r.getRenderTarget();
		r.setRenderTarget(this.rt); r.clear(); r.render(scene, v);
		r.setRenderTarget(rtOld);
		hide.forEach((o, i) => (o.visible = vis[i]));
		for (const m of this.mats) m.uniforms.uT.value = t;
	}
}
