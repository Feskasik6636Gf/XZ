import * as THREE from 'three';
import {W, H} from '../core';

/* Scene depth for the 2D effects layer.
 * After the 3D frame is rendered, one small pass turns the colour pass depth (+ the normal pass) into a half-resolution
 * buffer of view distances (metres) that the overlay can read on the CPU:
 *  - z: nearest view depth in a ~5 px neighbourhood (so a character's ink line also occludes effects behind it);
 *  - floor: the pixel is an upward-facing surface that is not a character (court, roof, street). Floors never hide an
 *    effect (a dust cloud sitting on the ground must not be cut by the ground in front of it), everything else does.
 * Effects then composite with a per-pixel depth test instead of screen-space boxes. */

export const DW = W / 2, DH = H / 2;
const VERT = `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`;
const FRAG = `
precision highp float;
varying vec2 vUv;
uniform sampler2D tDepth; uniform sampler2D tNormal; uniform sampler2D tCls; uniform float useCls;
uniform float near; uniform float far; uniform mat3 camRot; uniform vec2 px;
float lin(float d){ return near * far / (far - (far - near) * d); }
void main(){
	float zmin = 1e9; float floorC = 0.0;
	for (int j = -2; j <= 2; j++) for (int i = -2; i <= 2; i++) {
		vec2 uv = vUv + vec2(float(i), float(j)) * px;
		float d = texture2D(tDepth, uv).x;
		float z = d >= 0.99999 ? 1e6 : lin(d);
		vec3 n = texture2D(tNormal, uv).xyz * 2.0 - 1.0;
		float up = (camRot * n).y;
		float chr = useCls > 0.5 ? texture2D(tCls, uv).r : 0.0;
		bool fl = up > 0.72 && chr < 0.25;
		if (i == 0 && j == 0 && fl) floorC = 1.0;
		if (!fl) zmin = min(zmin, z);
	}
	if (zmin < 1e8) floorC = 0.0;   // a non-floor neighbour (character edge / ink line) wins
	float e = clamp(zmin / 1024.0, 0.0, 1.0) * 16777215.0;
	float r = floor(e / 65536.0); e -= r * 65536.0; float g = floor(e / 256.0); float b = e - g * 256.0;
	gl_FragColor = vec4(r / 255.0, g / 255.0, b / 255.0, floorC);
}`;

export class DepthBuf {
	z = new Float32Array(DW * DH);
	floor = new Uint8Array(DW * DH);
	valid = false;
	private rt = new THREE.WebGLRenderTarget(DW, DH, {minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, depthBuffer: false});
	private mat = new THREE.ShaderMaterial({vertexShader: VERT, fragmentShader: FRAG, depthTest: false, depthWrite: false,
		uniforms: {tDepth: {value: null}, tNormal: {value: null}, tCls: {value: null}, useCls: {value: 0}, near: {value: 0.1}, far: {value: 1000}, camRot: {value: new THREE.Matrix3()}, px: {value: new THREE.Vector2(1 / W, 1 / H)}}});
	private scene = new THREE.Scene(); private cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
	private px = new Uint8Array(DW * DH * 4);
	/** the finished 3D frame (rows bottom-up), for effects that take the colour of what they come from (debris, ground dust) */
	private col = new Uint8Array(W * H * 4); colValid = false;
	constructor() { const q = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.mat); q.frustumCulled = false; this.scene.add(q); }
	/** read the depth of the frame the pipeline just rendered */
	read(pipe: any, cam: THREE.PerspectiveCamera) {
		this.valid = false;
		try {
			const r: THREE.WebGLRenderer = pipe.renderer;
			const u = this.mat.uniforms;
			u.tDepth.value = pipe.rtColor.depthTexture; u.tNormal.value = pipe.rtNormal.texture;
			u.tCls.value = pipe.rtCls?.texture ?? null; u.useCls.value = pipe.inkM?.uniforms?.useCls?.value ? 1 : 0;
			u.near.value = cam.near; u.far.value = cam.far; u.camRot.value.setFromMatrix4(cam.matrixWorld);
			const prev = r.getRenderTarget();
			r.setRenderTarget(this.rt); r.render(this.scene, this.cam);
			r.readRenderTargetPixels(this.rt, 0, 0, DW, DH, this.px);
			r.setRenderTarget(null);
			try { const gl = r.getContext(); gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, this.col); this.colValid = true; } catch (e) { this.colValid = false; }
			r.setRenderTarget(prev);
			const p = this.px, z = this.z, f = this.floor;
			for (let y = 0; y < DH; y++) {
				const sy = DH - 1 - y;   // GL rows are bottom-up
				for (let x = 0; x < DW; x++) {
					const i = (sy * DW + x) * 4, o = y * DW + x;
					z[o] = ((p[i] * 65536 + p[i + 1] * 256 + p[i + 2]) / 16777215) * 1024;
					f[o] = p[i + 3] > 127 ? 1 : 0;
				}
			}
			this.valid = true;
		} catch (e) { this.valid = false; }
	}
	/** nearest scene depth (m) in a small window around screen px (x,y), or null when there is no depth */
	zAt(x: number, y: number, rad = 6): number | null {
		if (!this.valid) return null;
		let z = 1e9; const r = Math.max(1, Math.round(rad / 2)), cx = Math.round(x / 2), cy = Math.round(y / 2);
		for (let j = -r; j <= r; j++) for (let i = -r; i <= r; i++) { const px = cx + i, py = cy + j; if (px < 0 || py < 0 || px >= DW || py >= DH) continue; z = Math.min(z, this.z[py * DW + px]); }
		return z < 1000 ? z : null;
	}
	/** average colour of the rendered frame around screen px (x,y) (radius px), as '#rrggbb', or null */
	colorAt(x: number, y: number, rad = 6): string | null {
		if (!this.colValid) return null;
		let r = 0, g = 0, b = 0, n = 0;
		for (let j = -2; j <= 2; j++) for (let i = -2; i <= 2; i++) {
			const px = Math.round(x + (i * rad) / 2), py = Math.round(y + (j * rad) / 2); if (px < 0 || py < 0 || px >= W || py >= H) continue;
			const k = ((H - 1 - py) * W + px) * 4; r += this.col[k]; g += this.col[k + 1]; b += this.col[k + 2]; n++;
		}
		if (!n) return null;
		const h = (v: number) => Math.round(v / n).toString(16).padStart(2, '0');
		return '#' + h(r) + h(g) + h(b);
	}
	/** alpha mask (half-res canvas pixels) of what hides an effect in box [x0,y0,x1,y1] (full-res px).
	 *  mode 'vol': pixels nearer than d (non-floor); mode 'ground': any non-floor pixel nearer than d. Returns null if nothing hides it. */
	mask(x0: number, y0: number, x1: number, y1: number, d: number, out: ImageData): {hx: number; hy: number; hw: number; hh: number} | null {
		const hx = Math.max(0, Math.floor(x0 / 2)), hy = Math.max(0, Math.floor(y0 / 2));
		const hx1 = Math.min(DW, Math.ceil(x1 / 2)), hy1 = Math.min(DH, Math.ceil(y1 / 2));
		const hw = hx1 - hx, hh = hy1 - hy; if (hw <= 0 || hh <= 0) return null;
		const a = out.data; let any = false;
		for (let y = 0; y < hh; y++) {
			let o = (hy + y) * DW + hx, k = (y * out.width) * 4;
			for (let x = 0; x < hw; x++, o++, k += 4) {
				const hide = this.floor[o] === 0 && this.z[o] < d;
				a[k + 3] = hide ? 255 : 0; if (hide) any = true;
			}
		}
		return any ? {hx, hy, hw, hh} : null;
	}
}
