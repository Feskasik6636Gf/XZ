import * as THREE from 'three';
import {GLTFLoader, GLTF} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {staticFile} from 'remotion';

export const W = 1920, H = 1080;

// ---------- assets ----------
export type Assets = {glb: Record<string, GLTF>; tex: Record<string, THREE.Texture>};
const GLBS = ['ual1', 'ual2', 'court', 'ball', 'hoop', 'apt_brick', 'bld_a', 'bld_b', 'bld_c', 'bld_d', 'bld_e', 'tower_a', 'bld_q', 'bld_k',
	'pigeon', 'bench', 'trees', 'lamp', 'fence', 'wcan', 'bed', 'stands', 'car', 'desk', 'bookcase', 'chair', 'rug', 'plant', 'trash', 'hydrant'];
const TEXS = ['sky_day.jpg', 'sky_sunset.jpg', 'sky_overcast.jpg', 'asphalt.jpg', 'plaster.jpg', 'woodfloor.jpg', 'concrete.jpg'];

export async function loadAssets(): Promise<Assets> {
	const gl = new GLTFLoader();
	const tl = new THREE.TextureLoader();
	const glb: Record<string, GLTF> = {};
	const tex: Record<string, THREE.Texture> = {};
	await Promise.all([
		...GLBS.map(async (n) => {
			try {
				glb[n] = await gl.loadAsync(staticFile(n + '.glb'));
			} catch (e) {
				console.warn('missing glb', n);
			}
		}),
		...TEXS.map(async (n) => {
			const t = await tl.loadAsync(staticFile(n));
			t.colorSpace = THREE.SRGBColorSpace;
			t.wrapS = t.wrapT = THREE.RepeatWrapping;
			tex[n.replace(/\.\w+$/, '')] = t;
		}),
		(async () => {
			for (const [fam, file, desc] of [['Montserrat', 'Montserrat.ttf', {weight: '100 900'}], ['Neucha', 'Neucha.ttf', {}], ['CaveatBrush', 'CaveatBrush.ttf', {}]] as any) {
				const f = new FontFace(fam, `url(${staticFile(file)})`, desc);
				await f.load();
				(document as any).fonts.add(f);
			}
		})(),
	]);
	return {glb, tex};
}

// ---------- cel shading ----------
// Every MeshToonMaterial in the scene (ours and the ones char.ts makes) is patched once to a flat two-tone model:
// crisp anti-aliased terminator, optional darker core shadow, flat (non-gradient) ambient = the shadow tone, warm view-dependent
// rim on the light side, optional hard specular shape. All knobs are shared uniforms driven per frame from Pipeline.post / mood.
export const CEL = {
	celTerm: {value: 0.04}, // terminator position in N·L
	celShade: {value: 0.0}, // direct light left in the shadow side (0 = shadow tone is the ambient = same as cast shadows)
	celCore: {value: 0.0}, // strength of the second, darker core shadow
	celCoreAt: {value: -0.55},
	celFlat: {value: 0.85}, // 1 = ambient completely flat (no sky/ground gradient)
	celRimW: {value: 0.7}, // rim starts where 1-N·V exceeds this
	celRimC: {value: new THREE.Color('#ffd7a0')},
	celSpec: {value: 0.0},
	celShadowTint: {value: new THREE.Color(1, 1, 1)},
	celAmbSat: {value: 0.55}, // saturation of the ambient (= shadow) light: the hemisphere colours are strong, shadows should be a soft tinted tone
	celShadeMin: {value: 0.22},
	celShTexel: {value: 0.0166}, // world size of one sun shadow-map texel (set per frame); characters fade the low-res shadow map out where a texel gets big on screen
	// ---- r3 look ----
	celViewInv: {value: new THREE.Matrix4()}, // camera matrixWorld (view -> world), set per frame
	celPaint: {value: 1.0}, // painterly surface treatment on sets (value blotches, brush streaks, grime from the floor); 0 = off
	celGrime: {value: 1.0},
	// r9: set albedo lift (non-skinned, paintable set materials only): dark albedos are raised in perceptual space, light ones barely move
	//     (lightens the dark purple facades / asphalt of the overcast flashback without touching characters or clipping the white ball head)
	celSetLift: {value: 0.0},
	celGobo: {value: 0.0}, // window / blind cookie on the key light (0 = off); see Stage.gobo()
	celGoboO: {value: new THREE.Vector3()}, celGoboU: {value: new THREE.Vector3(1, 0, 0)}, celGoboV: {value: new THREE.Vector3(0, 1, 0)},
	celGoboP: {value: new THREE.Vector4(7, 0.42, 0.3, 0.04)}, // slats, slat duty (shadow share), light left outside the window, edge softness
	celGoboM: {value: new THREE.Vector4(0.5, 0.018, 0.0, 0.0)}, // mullion x (uv), mullion half-width, cross bar v (0 = none), unused
	// ---- r5: gobo kinds (Stage.gobo kind): 0 blinds (window), 1 leaves (dappled canopy), 2 chain-link fence, 3 slats (truck / pergola bars)
	celGoboK: {value: new THREE.Vector4(0, 1, 0, 25)}, // kind, pattern scale (m), time (s, leaf sway), radius (m) of the patch for kinds 1-3
};
/** callbacks run at the start of every Pipeline.render (after the shot set poses/faces; char.ts registers its face-LOD update here) */
export const preRender: ((scene: THREE.Scene, cam: THREE.PerspectiveCamera) => void)[] = [];
const CEL_PARS = /* glsl */ `
uniform float celShTexel;
uniform float celAmbSat, celShadeMin, celTerm, celShade, celCore, celCoreAt, celFlat, celRimW, celSpec, celRimK, celSpecK;
uniform vec3 celRimC, celShadowTint;
uniform mat4 celViewInv; uniform float celPaint, celGrime, celPaintK, celGobo, celSetLift; uniform vec3 celGoboO, celGoboU, celGoboV; uniform vec4 celGoboP, celGoboM, celGoboK;
varying vec3 vViewPosition;
float celH2(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233))) * 43758.5453); }
float celN2(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f); return mix(mix(celH2(i), celH2(i+vec2(1,0)), f.x), mix(celH2(i+vec2(0,1)), celH2(i+vec2(1,1)), f.x), f.y); }
float celFbm(vec2 p){ return celN2(p) * .55 + celN2(p * 2.13 + 5.2) * .3 + celN2(p * 4.37 + 1.7) * .15; }
// r5 open-air gobos, uv in pattern units on the light-perpendicular plane; 1 = lit, 0 = blocked (crisp, AA by fwidth)
float celLeafCell(vec2 p){
	// one leaf-shaped ellipse per cell, random angle / offset: the toothy edge of the canopy shadow
	vec2 i = floor(p), f = fract(p) - 0.5; float m = 0.;
	for (int k = 0; k < 4; k++) {
		vec2 o = vec2(mod(float(k), 2.), floor(float(k) / 2.)) - 0.5;
		vec2 c = i + o; float a = celH2(c) * 6.28; vec2 q = f - o - (vec2(celH2(c + 3.1), celH2(c + 7.7)) - 0.5) * 0.6;
		q = mat2(cos(a), -sin(a), sin(a), cos(a)) * q;
		float e = length(q * vec2(1., 2.3)) - (0.26 + 0.14 * celH2(c + 1.3));
		m = max(m, 1. - smoothstep(-0.03, 0.03, e));
	}
	return m;
}
float celGoboOpen(vec3 wp, float t){
	vec3 w = wp - celGoboO;
	vec2 uvm = vec2(dot(w, celGoboU), dot(w, celGoboV));          // metres on the light plane
	float kind = celGoboK.x; float sc = max(celGoboK.y, 1e-3);
	vec2 uv = uvm / sc;
	float fw = length(fwidth(uv)) + 1e-5;
	float sh = 0.;
	if (kind < 1.5) {
		// canopy: big clumps (domain warped) with leafy toothed edges and a few holes of light (sun pennies)
		vec2 sw = vec2(sin(t * 0.9 + uv.y * 0.7), cos(t * 0.7 + uv.x * 0.6)) * 0.06;
		vec2 p = uv + sw;
		vec2 wq = p + (vec2(celN2(p * 0.7 + 3.), celN2(p * 0.7 + 9.)) - 0.5) * 1.2;
		float cl = celFbm(wq * 0.55);
		float leaf = celLeafCell(p * 3.2);
		float v = cl + (leaf - 0.5) * 0.16 * (1. - smoothstep(0.04, 0.16, fw));
		float aa = clamp(fw * 1.5, 0.008, 0.2);
		sh = smoothstep(0.52 - aa, 0.52 + aa, v);
		float pen = smoothstep(0.62, 0.62 + aa, celN2(p * 2.6 + 17.)) * smoothstep(0.55, 0.6, v);   // light holes inside the clumps
		sh *= 1. - pen;
		sh = mix(sh, 0.35, smoothstep(0.2, 0.6, fw));                 // too small to resolve: average
	} else if (kind < 2.5) {
		// chain link: diamond wire grid (cell = sc metres)
		vec2 d = vec2(uv.x + uv.y, uv.x - uv.y) * 0.7071;
		vec2 g = abs(fract(d) - 0.5);
		float wd = 0.07; float aa = fw * 1.2;
		sh = 1. - smoothstep(wd - aa, wd + aa, min(g.x, g.y) * 2.);
		// posts + top rail every 3 m
		float px = abs(fract(uvm.x / 3.) - 0.5) * 3.; sh = max(sh, 1. - smoothstep(0.035, 0.035 + fwidth(uvm.x) * 1.5, px));
		sh = mix(sh, 0.22, smoothstep(0.15, 0.5, fw));
	} else {
		// slats: parallel bars (pergola / truck boards), duty = celGoboP.y
		float s = fract(uv.y); float aa = fw * 1.2;
		sh = smoothstep(celGoboP.y - aa, celGoboP.y + aa, s) * (1. - smoothstep(1. - aa, 1., s));
		sh = 1. - sh;
		sh = mix(sh, celGoboP.y, smoothstep(0.15, 0.5, fw));
	}
	float r = length(uvm) / max(celGoboK.w, 1e-3);
	sh *= 1. - smoothstep(0.75, 1., r);
	return 1. - sh;
}
// window-blind cookie on the key light (world-anchored, projected along the light): 1 = lit, celGoboP.z = blocked
float celGoboF(vec3 vp){
	if (celGobo <= 0.) return 1.;
	if (celGoboK.x > 0.5) return mix(1., mix(celGoboP.z, 1., celGoboOpen((celViewInv * vec4(vp, 1.)).xyz, celGoboK.z)), celGobo);
	vec3 w = (celViewInv * vec4(vp, 1.)).xyz - celGoboO;
	vec2 uv = vec2(dot(w, celGoboU), dot(w, celGoboV));
	float sf = celGoboP.w;
	float win = smoothstep(-sf, sf, min(min(uv.x, 1. - uv.x), min(uv.y, 1. - uv.y)));
	float sv = uv.y * celGoboP.x; float aa = fwidth(sv) * 0.9 + 0.025;
	float slat = smoothstep(celGoboP.y - aa, celGoboP.y + aa, fract(sv)) * smoothstep(-aa, aa, 1. - fract(sv) - 0.02);
	float am = fwidth(uv.x) * 0.9 + 0.004;
	float mul = smoothstep(celGoboM.y - am, celGoboM.y + am, abs(uv.x - celGoboM.x));
	if (celGoboM.z > 0.) mul *= smoothstep(celGoboM.y - am, celGoboM.y + am, abs(uv.y - celGoboM.z));
	return mix(1., mix(celGoboP.z, 1., win * slat * mul), celGobo);
}
// painterly set surfaces: crisp-edged value blotches, brush streaks, fine tooth, flame-shaped grime rising from the floor on walls;
// octaves fade out where they would alias (far buildings stay clean, close-ups get the full texture)
vec3 celPaintF(vec3 wp, vec3 wn){
	float fp = length(fwidth(wp)) + 1e-5;
	bool floorish = abs(wn.y) > 0.6;
	vec2 p = floorish ? wp.xz : (abs(wn.x) > abs(wn.z) ? vec2(wp.z, wp.y) : vec2(wp.x, wp.y));
	float k = 1.;
	// big soft value variation (2-6 m)
	k += (celFbm(p * 0.22 + 11.) - 0.5) * 0.16 * smoothstep(3., 0.6, fp * 0.22 * 8.);
	// crisp blotch shapes (stains / paint patches), 0.6-2 m
	float bl = celFbm(p * 0.62 + vec2(3.1, 7.7));
	float fb = smoothstep(1.2, 0.25, fp * 0.62 * 6.);
	k -= smoothstep(0.585, 0.6, bl) * 0.075 * fb;
	k += smoothstep(0.36, 0.345, bl) * 0.045 * fb;
	// brush streaks: anisotropic (vertical on walls, along x on floors)
	vec2 sp = floorish ? vec2(p.x * 0.35, p.y * 2.4) : vec2(p.x * 2.6, p.y * 0.3);
	k += (celN2(sp * 1.7) - 0.5) * 0.08 * smoothstep(1., 0.2, fp * 4.);
	// fine tooth
	k += (celN2(p * 9.) - 0.5) * 0.05 * smoothstep(1., 0.25, fp * 9.);
	if (!floorish && celGrime > 0.) {
		// grime flames climbing from the ground (anime background trick): crisp, darker, broken by noise
		float hgt = wp.y;
		float fl = celN2(vec2(p.x * 1.9, 0.)) * 0.9 + celN2(vec2(p.x * 6.3, 3.)) * 0.35;
		float top = 0.25 + fl * 1.05;
		float gm = smoothstep(top + 0.03, top - 0.03, hgt) * step(-0.05, hgt);
		gm *= 0.55 + 0.45 * celN2(p * vec2(3.5, 0.9));
		k -= gm * 0.12 * celGrime * smoothstep(1., 0.15, fp * 3.);
	}
	// ---- r5: hand-painted wear (all sets, world space, fades where it would alias) ----
	if (!floorish) {
		// brushed vertical value gradient: long vertical strokes darker toward the ground, as in painted anime walls
		float fv = smoothstep(1.5, 0.3, fp * 1.2);
		k += (celFbm(vec2(p.x * 1.1, p.y * 0.07) + 31.) - 0.5) * 0.14 * fv;
		// rain / rust streaks running down from ledges: crisp-edged, stepped, in irregular columns
		float colm = celN2(vec2(p.x * 0.9, 1.7));
		float sn = celN2(vec2(p.x * 9., p.y * 0.42 + 5.)) * 0.75 + celN2(vec2(p.x * 23., p.y * 0.9)) * 0.25;
		float band = p.y / 3.1 + 0.37; float fy = fract(band);
		float L = 0.25 + 0.6 * celN2(vec2(p.x * 2.3, floor(band) * 7.));   // each streak hangs from a ledge line, random length
		float sMask = smoothstep(0.55, 0.62, colm) * smoothstep(1. - L - 0.04, 1. - L + 0.04, fy);
		float aa = fp * 9. + 0.01;   // no derivatives here: this runs inside a dynamic branch (D3D/ANGLE fails to validate)
		k -= smoothstep(0.6 - aa, 0.6 + aa, sn) * sMask * 0.09 * smoothstep(1.2, 0.2, fp * 6.);
	}
	{
		// drawn cracks: thin ink lines along cell edges, only in a few patches (looks hand-drawn, not like uniform noise)
		vec2 q = p * (floorish ? 0.9 : 1.3);
		vec2 qi = floor(q), qf = fract(q); float f1 = 9., f2 = 9.;
		for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
			vec2 o = vec2(float(i), float(j)); vec2 cp = o + vec2(celH2(qi + o), celH2(qi + o + 5.3)) - qf; float d = dot(cp, cp);
			if (d < f1) { f2 = f1; f1 = d; } else if (d < f2) f2 = d;
		}
		float e = sqrt(f2) - sqrt(f1);
		float patchM = smoothstep(0.64, 0.7, celFbm(p * 0.35 + 47.));
		float lw = fp * (floorish ? 0.9 : 1.3) * 1.2 + 1e-4;
		float crack = 1. - smoothstep(lw * 0.6, lw * 1.6, e + (celN2(q * 7.) - 0.5) * 0.04);
		float vis = smoothstep(0.25, 0.05, fp * 1.3);        // only where a crack is several px long
		k -= crack * patchM * vis * 0.4;
		// crack edges catch light on one side (painted highlight)
		k += (1. - smoothstep(lw * 1.6, lw * 3.2, e)) * (1. - crack) * patchM * vis * 0.06;
	}
	return vec3(clamp(k, 0.55, 1.22));
}
struct ToonMaterial { vec3 diffuseColor; };
float celStep(float d, float e){ float aa = max(fwidth(d), 1e-4) * 0.85; return smoothstep(e - aa, e + aa, d); }
vec3 celIrr(vec3 n, vec3 l){ float d = dot(n, l); float lit = celStep(d, celTerm); float core = 1. - celStep(d, celCoreAt); return vec3(mix(max(celShade, celShadeMin), 1., lit) * (1. - celCore * core)); }
void RE_Direct_Toon( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in ToonMaterial material, inout ReflectedLight reflectedLight ) {
	reflectedLight.directDiffuse += celIrr(geometryNormal, directLight.direction) * directLight.color * BRDF_Lambert( material.diffuseColor );
}
void RE_IndirectDiffuse_Toon( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in ToonMaterial material, inout ReflectedLight reflectedLight ) {
	vec3 irr = mix(vec3(dot(irradiance, vec3(.3,.59,.11))), irradiance, celAmbSat);
	reflectedLight.indirectDiffuse += irr * celShadowTint * BRDF_Lambert( material.diffuseColor );
}
#if NUM_HEMI_LIGHTS > 0
vec3 celHemi(HemisphereLight h, vec3 n){ return mix(getHemisphereLightIrradiance(h, n), (h.skyColor + h.groundColor) * 0.5, celFlat); }
#endif
#define RE_Direct RE_Direct_Toon
#define RE_IndirectDiffuse RE_IndirectDiffuse_Toon
`;
const CEL_RIM = /* glsl */ `
#if NUM_DIR_LIGHTS > 0
{
	vec3 Ld = directionalLights[0].direction; vec3 Vd = normalize(vViewPosition);
	float fr = 1. - clamp(dot(normal, Vd), 0., 1.);
	float rm = celStep(fr, celRimW) * smoothstep(-0.2, 0.3, dot(normal, Ld));
	outgoingLight += celRimC * (celRimK * rm) * (diffuseColor.rgb * 0.6 + 0.4);
	float sp = celStep(dot(normal, normalize(Ld + Vd)), 0.985);
	outgoingLight += sp * celSpec * celSpecK * directionalLights[0].color * 0.3;
}
#endif
#include <opaque_fragment>`;
// directional light 0 = the key (sun): near shadow cascade fitted to the camera (Stage.fitShadows) + far cascade (light 1, zero intensity,
// only its shadow map is used where the near map ends) + window-blind cookie. The original getShadow line is kept verbatim
// (cast.ts patches that exact text).
const DIR_SHADOW_LINE = 'directLight.color *= ( directLight.visible && receiveShadow ) ? getShadow( directionalShadowMap[ i ], directionalLightShadow.shadowMapSize, directionalLightShadow.shadowIntensity, directionalLightShadow.shadowBias, directionalLightShadow.shadowRadius, vDirectionalShadowCoord[ i ] ) : 1.0;';
const DIR_EXTRA = /* glsl */ `
		#if defined( USE_SHADOWMAP ) && ( UNROLLED_LOOP_INDEX == 0 ) && ( NUM_DIR_LIGHT_SHADOWS > 1 )
		{
			vec3 q0 = vDirectionalShadowCoord[ 0 ].xyz / vDirectionalShadowCoord[ 0 ].w;
			vec2 e0 = min(q0.xy, 1. - q0.xy);
			float inNear = smoothstep(0.0, 0.035, min(e0.x, e0.y)) * step(q0.z, 1.);
			if (receiveShadow && inNear < 0.999) {
				float fs = getShadow( directionalShadowMap[ 1 ], directionalLightShadows[ 1 ].shadowMapSize, directionalLightShadows[ 1 ].shadowIntensity, directionalLightShadows[ 1 ].shadowBias, directionalLightShadows[ 1 ].shadowRadius, vDirectionalShadowCoord[ 1 ] );
				directLight.color *= mix(fs, 1., inNear);
			}
		}
		#endif`;
const DIR_GOBO = /* glsl */ `
		#if ( UNROLLED_LOOP_INDEX == 0 )
		directLight.color *= celGoboF(geometryPosition);
		#endif
		RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );`;
const LIGHTS_BEGIN = (() => {
	let s = THREE.ShaderChunk.lights_fragment_begin.replace('getHemisphereLightIrradiance( hemisphereLights[ i ], geometryNormal )', 'celHemi( hemisphereLights[ i ], geometryNormal )');
	const i0 = s.indexOf(DIR_SHADOW_LINE);
	if (i0 < 0) { console.warn('cel: directional shadow line not found'); return s; }
	s = s.slice(0, i0 + DIR_SHADOW_LINE.length) + '\n\t\t#endif' + DIR_EXTRA + '\n\t\t#if 1' + s.slice(i0 + DIR_SHADOW_LINE.length);
	// gobo on the directional key: the RE_Direct call that follows the directional block
	const j = s.indexOf('RE_Direct( directLight', s.indexOf(DIR_SHADOW_LINE));
	const jEnd = s.indexOf(';', j) + 1;
	s = s.slice(0, j) + DIR_GOBO.trim() + s.slice(jEnd);
	return s;
})();
const CEL_PAINT = /* glsl */ `
#ifndef USE_SKINNING
if (celPaint * celPaintK > 0.) {
	vec3 cpW = (celViewInv * vec4(-vViewPosition, 1.)).xyz;
	vec3 cpN = normalize((vec4(normal, 0.) * viewMatrix).xyz);
	diffuseColor.rgb *= mix(vec3(1.), celPaintF(cpW, cpN), celPaint * celPaintK);
}
if (celSetLift > 0. && celPaintK > 0.) {
	float cl = max(dot(diffuseColor.rgb, vec3(0.2126, 0.7152, 0.0722)), 1e-4);
	float cs = sqrt(cl); float cs2 = cs + celSetLift * (1. - cs) * (1. - cs);
	diffuseColor.rgb *= min(cs2 * cs2 / cl, 2.2);
}
#endif
#include <lights_toon_fragment>`;
const _patched = new WeakSet<THREE.Material>();
/** patch a MeshToonMaterial to the cel model. rim/spec are per-material multipliers. Idempotent. */
export function celPatch(m: THREE.Material, rim = 1, spec = 0) {
	if (_patched.has(m) || !(m as any).isMeshToonMaterial || m.userData.noCel) return m;
	_patched.add(m);
	m.userData.celRim = rim; m.userData.celSpec = spec;
	m.onBeforeCompile = (sh) => {
		Object.assign(sh.uniforms, CEL);
		sh.uniforms.celRimK = {get value() { return m.userData.celRim; }} as any;
		sh.uniforms.celSpecK = {get value() { return m.userData.celSpec; }} as any;
		sh.uniforms.celPaintK = {get value() { return m.userData.celPaint ?? 1; }} as any;
		sh.fragmentShader = sh.fragmentShader
			.replace('#include <lights_toon_pars_fragment>', CEL_PARS)
			.replace('#include <lights_fragment_begin>', LIGHTS_BEGIN)
			.replace('#include <lights_toon_fragment>', CEL_PAINT)
			.replace('#include <opaque_fragment>', CEL_RIM);
	};
	m.customProgramCacheKey = () => 'cel2';
	m.needsUpdate = true;
	return m;
}

// ---------- toon ----------
let _grad: THREE.DataTexture | null = null;
/** kept for compatibility (char.ts passes it); the cel patch replaces the gradient lookup with an AA two-tone step */
export function gradientMap() {
	if (_grad) return _grad;
	const data = new Uint8Array([60, 255]);
	_grad = new THREE.DataTexture(data, 2, 1, THREE.RedFormat);
	_grad.minFilter = _grad.magFilter = THREE.NearestFilter;
	_grad.needsUpdate = true;
	return _grad;
}
export function toon(color: THREE.ColorRepresentation, opts: Partial<THREE.MeshToonMaterialParameters> & {rim?: number; spec?: number} = {}) {
	const {rim, spec, ...o} = opts;
	return celPatch(new THREE.MeshToonMaterial({color, gradientMap: gradientMap(), ...o}), rim ?? 0.35, spec ?? 0) as THREE.MeshToonMaterial;
}
const _c = new THREE.Color();
/** convert every material of a loaded model to toon (cel-patched). sat default 1.05 (was 1.25: the grade now carries the look) */
export function toonify(root: THREE.Object3D, o: {sat?: number; light?: number; tint?: THREE.ColorRepresentation; recolor?: Record<string, THREE.ColorRepresentation>; rim?: number} = {}) {
	const cache = new Map<THREE.Material, THREE.Material>();
	root.traverse((ob: any) => {
		if (!ob.isMesh) return;
		ob.castShadow = true;
		ob.receiveShadow = true;
		const conv = (m: any) => {
			if (cache.has(m)) return cache.get(m)!;
			_c.copy(m.color ?? new THREE.Color(1, 1, 1));
			if (o.recolor && o.recolor[m.name] !== undefined) _c.set(o.recolor[m.name]);
			else if (!m.map) {
				const hsl = {h: 0, s: 0, l: 0};
				_c.getHSL(hsl);
				_c.setHSL(hsl.h, Math.min(1, hsl.s * (o.sat ?? 1.05)), Math.min(0.92, hsl.l * (o.light ?? 1.0)));
			}
			if (o.tint) _c.multiply(new THREE.Color(o.tint));
			const t = new THREE.MeshToonMaterial({color: _c.clone(), map: m.map ?? null, gradientMap: gradientMap(), vertexColors: !!m.vertexColors, side: m.side, transparent: m.transparent && !!m.map, alphaTest: m.map && m.transparent ? 0.4 : 0});
			if (t.alphaTest > 0) t.transparent = false;
			t.name = m.name;
			celPatch(t, o.rim ?? 0.3);
			cache.set(m, t);
			return t;
		};
		ob.material = Array.isArray(ob.material) ? ob.material.map(conv) : conv(ob.material);
	});
	return root;
}
/** clone a model, normalize so its bbox bottom-centre sits at origin; optional target height */
export function prop(a: Assets, name: string, o: {h?: number; scale?: number; toon?: Parameters<typeof toonify>[1]; node?: string} = {}) {
	const g = a.glb[name];
	if (!g) return new THREE.Group();
	let src: THREE.Object3D = g.scene;
	if (o.node) src = g.scene.getObjectByName(o.node) ?? src;
	const inner = src.clone(true);
	if (o.node) {
		inner.position.set(0, 0, 0);
	}
	toonify(inner, o.toon);
	const wrap = new THREE.Group();
	wrap.add(inner);
	inner.updateMatrixWorld(true);
	const bb = new THREE.Box3().setFromObject(inner);
	const size = bb.getSize(new THREE.Vector3());
	const s = o.h ? o.h / size.y : o.scale ?? 1;
	inner.scale.multiplyScalar(s);
	inner.position.x -= ((bb.min.x + bb.max.x) / 2) * s;
	inner.position.z -= ((bb.min.z + bb.max.z) / 2) * s;
	inner.position.y -= bb.min.y * s;
	(wrap as any).size = size.multiplyScalar(s);
	return wrap;
}
export function noOutline(o: THREE.Object3D) {
	o.traverse((x) => x.layers.set(1));
	return o;
}

// ---------- moods ----------
export type Mood = 'sunset' | 'overcast' | 'day' | 'room';
type MoodLook = {rim: string; rimK: number; haze: string; hazeK: number; shafts: number; shaftC: string; bloom: number; lift: string; liftK: number; gamma: number; satK: number; white: string; wp: number; shadowTint: string; dofK: number;
	/** r3: exposure, split-tone colours (shadows / highlights) and amounts, saturation of the set (characters keep theirs), saturation knee,
	 *  ambient-occlusion strength, ground haze (strength, colour, height m), floating particles (count factor, colour) */
	expo: number; shC: string; hiC: string; splitS: number; splitH: number; setSat: number; knee: number; ao: number; fogH: number; fogHC: string; fogHh: number; motes: number; moteC: string};
/** one consistent look per time of day (grade, haze, rim, shafts, bloom) — r3: muted ref-style colour script per sequence */
export const MOODS: Record<Mood, MoodLook> = {
	// warm peach light vs violet-blue shadow
	sunset: {rim: '#ffb27a', rimK: 0.75, haze: '#e8b6a8', hazeK: 0.5, shafts: 0.55, shaftC: '#ffd8a8', bloom: 0.24, lift: '#3e3460', liftK: 0.06, gamma: 0.95, satK: 0.92, white: '#f2eefb', wp: 0.8, shadowTint: '#e4dcff', dofK: 1,
		expo: 0.95, shC: '#7d78b0', hiC: '#ffc89a', splitS: 0.3, splitH: 0.2, setSat: 0.7, knee: 0.5, ao: 0.6, fogH: 0.32, fogHC: '#f0bfae', fogHh: 6, motes: 1, moteC: '#ffe0b0'},
	// flashback: desaturated blue-grey-green, cool directional key; the hero's yellow and red stay the only accents
	overcast: {rim: '#dfe8ff', rimK: 0.4, haze: '#aeb9c4', hazeK: 0.55, shafts: 0.0, shaftC: '#ffffff', bloom: 0.1, lift: '#2e3a48', liftK: 0.07, gamma: 0.97, satK: 0.9, white: '#eef0f6', wp: 0.7, shadowTint: '#e8f0ff', dofK: 1,
		expo: 0.9, shC: '#4d6a78', hiC: '#e2e8e4', splitS: 0.4, splitH: 0.12, setSat: 0.55, knee: 0.48, ao: 0.6, fogH: 0.38, fogHC: '#bcc6cc', fogHh: 5, motes: 0.55, moteC: '#e8eef4'},
	// late flashback (day 80+): a thin sun break in the same cool world
	day: {rim: '#fff0d0', rimK: 0.55, haze: '#bccad6', hazeK: 0.46, shafts: 0.3, shaftC: '#fff0d4', bloom: 0.16, lift: '#33405a', liftK: 0.06, gamma: 0.96, satK: 0.92, white: '#f3f1fb', wp: 0.7, shadowTint: '#e8eeff', dofK: 1,
		expo: 0.92, shC: '#566a8a', hiC: '#fff0d2', splitS: 0.38, splitH: 0.14, setSat: 0.66, knee: 0.5, ao: 0.6, fogH: 0.3, fogHC: '#cbd6de', fogHh: 5, motes: 0.7, moteC: '#fff4dc'},
	// bedroom evening: amber lamp vs teal night
	room: {rim: '#ffb870', rimK: 0.7, haze: '#6f6a80', hazeK: 0.0, shafts: 0.0, shaftC: '#ffd9a8', bloom: 0.24, lift: '#24303c', liftK: 0.07, gamma: 0.98, satK: 0.92, white: '#f2ecf8', wp: 0.7, shadowTint: '#dfe8ff', dofK: 1,
		expo: 0.88, shC: '#2f6a78', hiC: '#ffbe78', splitS: 0.45, splitH: 0.22, setSat: 0.72, knee: 0.5, ao: 0.7, fogH: 0.0, fogHC: '#6f6a80', fogHh: 2, motes: 1, moteC: '#ffe2b4'},
};
const FOGMOOD: [string, Mood][] = [['#e9a6a0', 'sunset'], ['#e9b2a4', 'sunset'], ['#aab4d4', 'overcast'], ['#c4cadb', 'overcast'], ['#bfdcff', 'day'], ['#d2e5f5', 'day']];
function inferMood(scene: THREE.Scene): Mood {
	const f = scene.fog as THREE.Fog | null;
	if (!f) return 'room';
	let best: Mood = 'day', bd = 1e9;
	for (const [hex, m] of FOGMOOD) { const c = new THREE.Color(hex); const d = Math.abs(c.r - f.color.r) + Math.abs(c.g - f.color.g) + Math.abs(c.b - f.color.b); if (d < bd) { bd = d; best = m; } }
	return best;
}

// ---------- pipeline shaders ----------
const FS_VERT = `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }`;
const COMMON = /* glsl */ `
float h1(float x){ return fract(sin(x * 127.1) * 43758.5453); }
float n1(float x){ float i = floor(x), f = fract(x); f = f*f*(3.-2.*f); return mix(h1(i), h1(i+1.), f); }
float h2(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233))) * 43758.5453); }
float n2(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f); return mix(mix(h2(i), h2(i+vec2(1,0)), f.x), mix(h2(i+vec2(0,1)), h2(i+vec2(1,1)), f.x), f.y); }
`;
// ink: runs at 2x resolution. One clean stroke, drawn on the NEAR side of every depth discontinuity (so it never doubles),
// width from the depth gap (silhouette vs interior overlap) and from the object's pixel size (far things get thin lines),
// thin crease lines from normal breaks. Output R = coverage; the comp samples it bilinearly = 2x2 supersampled AA.
const INK_FRAG = /* glsl */ `
precision highp float;
varying vec2 vUv;
uniform sampler2D tNormal, tDepth, tDepthC, tCls;
uniform vec2 res; uniform float near, far, kpx, wScale, crease, wob, time, useCls, chrW;
${COMMON}
float lin(float d){ float z = d*2.-1.; return 2.*near*far/(far+near - z*(far-near)); }
float dAt(vec2 uv){ return lin(texture2D(tDepth, uv).x); }
vec3 nAt(vec2 uv){ return texture2D(tNormal, uv).xyz*2.-1.; }
void main(){
	vec2 px = 1. / res;
	float raw = texture2D(tDepth, vUv).x;
	if (raw > 0.99999) { gl_FragColor = vec4(0.); return; }
	float d0 = lin(raw);
	float dc = lin(texture2D(tDepthC, vUv).x);
	if (dc < d0 * 0.97) { gl_FragColor = vec4(0.); return; }
	float gx = min(abs(dAt(vUv + vec2(px.x,0.)) - d0), abs(dAt(vUv - vec2(px.x,0.)) - d0));
	float gy = min(abs(dAt(vUv + vec2(0.,px.y)) - d0), abs(dAt(vUv - vec2(0.,px.y)) - d0));
	float slope = max(gx, gy);
	// pixel size of a metre at this depth (in 2x pixels)
	float pxm = kpx / d0;
	float wob1 = 1. + wob * (n2(gl_FragCoord.xy * 0.035 + 7.) - 0.5) * 2.;
	float wSil = clamp(pxm * 0.0075, 2.0, 11.0) * wScale * wob1;    // 2x px  (1..4.3 px at 1080p)
	float wIn = clamp(pxm * 0.0045, 1.6, 6.0) * wScale * wob1;
	// characters pop from the background: bolder silhouettes on bodies, a very bold line around the hero's ball head
	// (cls mask: 0 = set, ~0.5 = character, 1 = ball head). Head: ~0.34*sqrt(head px) at 1080p (10 px at a 900 px head, 5 px at 200 px).
	if (useCls > 0.5) {
		float cls = texture2D(tCls, vUv).r;
		float sq = sqrt(pxm);
		if (cls > 0.75) { wSil = clamp(0.33 * sq, 2.5, 20.) * wScale * chrW; wIn = wSil; }
		else if (cls > 0.25) { wSil = clamp(0.30 * sq, 3., 17.) * wScale * chrW * wob1; wIn = max(wIn, wSil * 0.6); }
	}
	float best = 0.;
	for (int r = 1; r <= 30; r++) {
		float fr = float(r);
		if (fr > wSil + 1.) break;
		for (int k = 0; k < 10; k++) {
			float a = (float(k) + 0.5 * mod(fr, 2.)) * 0.6283185;
			vec2 q = vUv + vec2(cos(a), sin(a)) * fr * px;
			float rq = texture2D(tDepth, q).x;
			float dq = rq > 0.99999 ? far * 4. : lin(rq);
			float gap = dq - d0;
			float thr = d0 * 0.022 + slope * fr * 1.6 + 0.015;
			if (gap > thr) {
				float rel = gap / d0;
				float w = mix(wIn, wSil, smoothstep(0.06, 0.45, rel));
				best = max(best, clamp(w - fr + 0.5, 0., 1.));
			}
		}
	}
	// creases (thin, fade out for far / small objects)
	vec3 n = nAt(vUv);
	float ne = 0.;
	for (int k = 0; k < 4; k++) {
		float a = float(k) * 1.5708;
		vec2 o = vec2(cos(a), sin(a)) * px;
		vec3 nq = nAt(vUv + o); float dq = dAt(vUv + o);
		if (abs(dq - d0) < d0 * 0.05 + slope * 2.) ne = max(ne, 1. - dot(n, nq));
		nq = nAt(vUv + o * 2.); dq = dAt(vUv + o * 2.);
		if (abs(dq - d0) < d0 * 0.05 + slope * 3.) ne = max(ne, (1. - dot(n, nq)) * 0.6);
	}
	float cfade = smoothstep(25., 140., pxm);
	best = max(best, smoothstep(0.32, 0.62, ne) * crease * cfade * 0.85);
	gl_FragColor = vec4(best, 0., 0., 1.);
}`;
const COMP_FRAG = /* glsl */ `
precision highp float;
varying vec2 vUv;
uniform sampler2D tColor, tInk, tDepthC, tMask, tClsC; uniform float useMask, useClsC, vivid;
uniform vec2 res; uniform float near, far, impact, sat, flash, vig, time;
uniform vec3 ink, tintC;
uniform vec3 wbRef, whiteT; uniform float wp;
uniform vec3 liftC; uniform float liftK, gam;
uniform vec3 hazeC; uniform float hazeK, hazeN, hazeF;
uniform vec2 sunUV; uniform float shafts; uniform vec3 shaftC;
uniform float impInv, impRays, impDepth, impSeed; uniform vec2 impC;
uniform float inkA;
uniform sampler2D tN, tD, tRays; uniform float tanH, aspect, kpx1, aoK, aoR, expo, splitS, splitH, setSat, knee, fogH, fogHh, raysK;
uniform vec3 shT, hiT, fogHC; uniform mat4 camW;
${COMMON}
float lin(float d){ float z = d*2.-1.; return 2.*near*far/(far+near - z*(far-near)); }
float luma(vec3 c){ return dot(c, vec3(.299,.587,.114)); }
float satv(vec3 c){ float mx = max(c.r, max(c.g, c.b)), mn = min(c.r, min(c.g, c.b)); return mx > 1e-4 ? (mx - mn) / mx : 0.; }
vec3 vpos(vec2 uv, float d){ return vec3((uv.x * 2. - 1.) * tanH * aspect * d, (uv.y * 2. - 1.) * tanH * d, -d); }
// screen-space ambient occlusion from the 2x normal/depth pass: contact darkening under feet, in corners, where props meet the ground
float ssao(vec2 uv, float d0){
	float rpx = aoR * kpx1 / d0;
	if (rpx < 2.) return 1.;
	rpx = min(rpx, 110.);
	vec3 P = vpos(uv, d0);
	vec3 N = normalize(texture2D(tN, uv).xyz * 2. - 1.);
	float ign = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
	float occ = 0.;
	for (int i = 0; i < 14; i++) {
		float fi = float(i);
		float r = sqrt((fi + 0.5) / 14.);
		float a = ign * 6.2831853 + fi * 2.39996;
		vec2 q = uv + vec2(cos(a), sin(a)) * r * rpx / res;
		float rq = texture2D(tD, q).x;
		if (rq > 0.99999) continue;
		vec3 S = vpos(q, lin(rq));
		vec3 v = S - P; float L = length(v);
		occ += max(0., dot(N, v) / (L + 1e-4) - 0.12) * (1. - smoothstep(aoR * 0.6, aoR * 1.6, L));
	}
	return clamp(1. - occ / 14. * 1.6, 0., 1.);
}
void main(){
	vec3 c = max(texture2D(tColor, vUv).rgb, 0.);
	float raw = texture2D(tDepthC, vUv).x;
	bool sky = raw > 0.99999;
	float d = sky ? far * 4. : lin(raw);
	float cov = texture2D(tInk, vUv).r * inkA;
	float chrM = useClsC > 0.5 ? step(0.25, texture2D(tClsC, vUv).r) : 0.;
	float rawN = texture2D(tD, vUv).x; float dN = lin(rawN);
	if (!sky && aoK > 0. && impact < 0.5 && rawN < 0.99999 && abs(dN - d) < d * 0.03) {
		float ao = ssao(vUv, dN);
		c *= mix(1., ao, aoK * (1. - 0.35 * chrM));
	}
	c *= expo;
	// --- protect whites (hero head, skin highlights) from the light colour: partial white balance on near-white pixels
	vec3 cw = c / wbRef;
	float lw = luma(cw), l0 = luma(c);
	float m = smoothstep(0.22, 0.08, satv(cw)) * smoothstep(0.12, 0.45, l0) * wp * (sky ? 0. : 1.);
	c = mix(c, cw * (l0 / max(lw, 1e-4)) * whiteT, m);
	// --- perceptual grade
	vec3 p = pow(c, vec3(1. / 2.2));
	float lp = luma(p), s = satv(p);
	// the set is muted harder than the characters (ref: limited palette, one or two accents)
	float satSet = sky ? mix(setSat, 1., 0.35) : mix(setSat, 1., chrM);
	p = mix(vec3(lp), p, sat * satSet * (1. - 0.2 * smoothstep(0.55, 1.0, s)) * mix(0.55, 1., smoothstep(0.08, 0.42, lp)));
	// vivid accents survive the grade (ball orange, red sneakers, jerseys): strong-chroma pixels get pushed further, characters most
	{
		float vk = smoothstep(0.56, 0.8, s) * smoothstep(0.14, 0.32, lp) * smoothstep(0.9, 0.7, lp) * (0.2 + 0.25 * chrM) * vivid;
		p = max(mix(vec3(lp), p, 1. + vk), 0.);
	}
	p *= tintC;
	p = pow(max(p, 0.), vec3(gam));
	p = p * (1. - liftK) + liftC * liftK;
	// split tone: shadows toward the mood's cool colour, lights toward its warm colour (value kept)
	{
		float L = luma(p);
		float headM = useClsC > 0.5 ? step(0.75, texture2D(tClsC, vUv).r) : 0.;   // the hero's lavender-white head keeps its colour
		float ws = (1. - smoothstep(0.08, 0.62, L)) * splitS * (1. - 0.6 * headM), wh = smoothstep(0.45, 0.95, L) * splitH * (1. - headM);
		vec3 q = p * mix(vec3(1.), shT, ws) * mix(vec3(1.), hiT, wh);
		p = q * (L / max(luma(q), 1e-4));
	}
	// saturation knee: nothing on the set gets past ~0.7 HSV saturation; character accents keep a little more
	{
		float mx = max(p.r, max(p.g, p.b)); float s1 = satv(p);
		float kn = knee + 0.12 * chrM;
		if (s1 > kn) { float s2 = kn + (s1 - kn) * mix(0.3, 0.55, chrM); p = mx - (mx - p) * (s2 / s1); }
	}
	// highlight shoulder
	p = mix(p, 0.78 + 0.22 * (1. - exp(-(p - 0.78) / 0.22)), step(0.78, p));
	// r9: the hero's white head never clips: its own softer shoulder tops out at 0.94 (keeps the lit/shade cel step readable)
	if (useClsC > 0.5 && texture2D(tClsC, vUv).r > 0.75) p = mix(p, 0.8 + 0.14 * (1. - exp(-(p - 0.8) / 0.14)), step(0.8, p));
	// --- ink (dark warm, single stroke)
	p = mix(p, ink, cov);
	// --- atmosphere: depth haze toward the mood colour
	float hz = sky ? 0. : hazeK * pow(smoothstep(hazeN, hazeF, d), 0.85);
	// layered haze: drifting world-anchored density so distant planes separate and no frame is dead
	if (!sky && hazeK > 0.) {
		vec3 wp = (camW * vec4(vpos(vUv, d), 1.)).xyz;
		float dn = n2(wp.xz * 0.025 + vec2(time * 0.03, time * 0.011)) * 0.6 + n2(wp.xz * 0.07 - vec2(time * 0.05, 0.)) * 0.4;
		hz *= 0.75 + 0.5 * dn;
		// ground-hugging haze layer
		if (fogH > 0.) {
			float hf = exp(-max(wp.y, 0.) / fogHh) * smoothstep(3., 70., d) * (0.7 + 0.6 * dn);
			p = mix(p, fogHC, clamp(hf * fogH, 0., 0.7));
		}
	}
	p = mix(p, hazeC, hz);
	// --- light shafts: occlusion-based god rays (sky behind trees / fences / buildings smeared toward the sun) + a faint air glow
	if (shafts > 0.) {
		vec2 q = (vUv - sunUV) * vec2(res.x / res.y, 1.);
		float fall = exp(-length(q) * 0.9);
		float air = sky ? 0.6 : mix(0.5, 1., smoothstep(3., 50., d));
		float ry = texture2D(tRays, vUv).r * raysK;
		vec3 a = shaftC * (ry * air + fall * 0.08 * air) * shafts;
		p = 1. - (1. - p) * (1. - clamp(a, 0., 0.9));
	}
	// --- impact card: two tones only. background dark, near figures by their light/dark value, lines in the opposite tone
	if (impact > 0.) {
		vec3 A = vec3(0.075, 0.085, 0.16), B = vec3(0.98, 0.93, 0.80);
		float idp = impDepth;
		if (idp <= 0.) {   // auto: median depth around the impact centre, x1.6
			float a = 1e9;
			float t0 = texture2D(tDepthC, impC).x, t1 = texture2D(tDepthC, impC + vec2(0.05, 0.)).x, t2 = texture2D(tDepthC, impC - vec2(0.05, 0.)).x, t3 = texture2D(tDepthC, impC + vec2(0., 0.08)).x, t4 = texture2D(tDepthC, impC - vec2(0., 0.08)).x;
			float mn = min(min(t0, t1), min(min(t2, t3), t4));
			float mid = (t0 + t1 + t2 + t3 + t4 - mn - max(max(t0, t1), max(max(t2, t3), t4))) / 3.;
			idp = lin(min(mid, 0.99999)) * 1.6;
		}
		float bg = (sky || d > idp) ? 1. : 0.;
		float mk = texture2D(tMask, vUv).r;
		if (useMask > 0.5) bg = 1. - step(0.08, mk);
		// each figure is ONE flat tone on the card (as in the original: hero light, others dark with a light rim);
		// without a figure mask fall back to the value split
		float tone = bg > 0.5 ? 0. : (useMask > 0.5 ? step(0.6, mk) : step(0.5, lp));
		if (bg > 0.5 && impRays > 0.) {
			vec2 q = (vUv - impC) * vec2(res.x / res.y, 1.);
			float ang = atan(q.y, q.x);
			float rr = length(q);
			float N = 56.; float fa = (ang / 6.2831853 + 0.5) * N; float cell = floor(fa); float fc = fract(fa) - 0.5;
			float on = step(0.5, h1(cell * 1.7 + impSeed * 13.));
			float hw = (0.05 + 0.2 * h1(cell * 3.1 + impSeed)) * (1. - 0.75 * smoothstep(0.12, 0.9, rr));
			float r0 = 0.07 + 0.22 * h1(cell * 5.3 + impSeed * 2.);
			float aa = fwidth(fa) * 1.2;
			float ray = on * (1. - smoothstep(hw - aa, hw + aa, abs(fc))) * smoothstep(r0, r0 + 0.05, rr);
			tone = max(tone, ray * impRays);
			float wedge = step(0.7, h1(floor(fa / 3.) * 7.7 + impSeed)) * 0.6 * smoothstep(0.1, 0.3, rr);
			A = mix(A, vec3(0.2, 0.22, 0.34), wedge * (1. - ray));
		}
		if (impInv > 0.5) tone = 1. - tone;
		vec3 ic = mix(A, B, tone);
		if (bg < 0.5 && tone < 0.5) ic = A * 0.6;   // dark figures a notch darker than the backdrop
		ic = mix(ic, mix(B, A, tone), clamp(cov / max(inkA, 1e-3), 0., 1.) * (bg > 0.5 ? 0.12 : 1.));
		p = mix(p, ic, impact);
	}
	vec2 q = vUv - .5;
	p *= 1. - vig * 0.55 * smoothstep(0.12, 0.62, dot(q * vec2(1., 0.8), q * vec2(1., 0.8)) * 2.);
	p = mix(p, vec3(1.,.98,.92), flash);
	gl_FragColor = vec4(pow(max(p, 0.), vec3(2.2)), 1.);
}`;
// god rays: source = sky pixels (occluders black), weighted toward the sun; then a radial smear toward the sun position
const RAYSRC_FRAG = /* glsl */ `
precision highp float; varying vec2 vUv; uniform sampler2D tDepthC, tColor; uniform vec2 sunUV, res;
void main(){ float r = texture2D(tDepthC, vUv).x; float sky = step(0.99999, r);
	vec2 q = (vUv - sunUV) * vec2(res.x / res.y, 1.); float w = exp(-length(q) * 1.6);
	vec3 c = texture2D(tColor, vUv).rgb; float l = dot(pow(max(c, 0.), vec3(1. / 2.2)), vec3(.299,.587,.114));
	gl_FragColor = vec4(vec3(sky * w * (0.4 + 0.6 * smoothstep(0.5, 0.95, l))), 1.); }`;
const RAYBLUR_FRAG = /* glsl */ `
precision highp float; varying vec2 vUv; uniform sampler2D tIn; uniform vec2 sunUV; uniform float stepK;
void main(){ vec2 dlt = (sunUV - vUv) * stepK / 40.; vec2 uv = vUv; float a = 0., w = 1., ws = 0.;
	for (int i = 0; i < 40; i++) { a += texture2D(tIn, clamp(uv, 0., 1.)).r * w; ws += w; w *= 0.975; uv += dlt; }
	gl_FragColor = vec4(vec3(a / ws), 1.); }`;
const BRIGHT_FRAG = /* glsl */ `
precision highp float; varying vec2 vUv; uniform sampler2D tIn; uniform vec2 res;
void main(){ vec3 a = vec3(0.);
	for (int i = 0; i < 4; i++) { vec2 o = (vec2(mod(float(i), 2.), floor(float(i) / 2.)) - 0.5) * 2. / res; a += texture2D(tIn, vUv + o).rgb; }
	a *= 0.25; vec3 p = pow(a, vec3(1. / 2.2)); float l = dot(p, vec3(.299,.587,.114));
	gl_FragColor = vec4(a * smoothstep(0.72, 0.95, l), 1.); }`;
const GBLUR_FRAG = /* glsl */ `
precision highp float; varying vec2 vUv; uniform sampler2D tIn; uniform vec2 dir;
void main(){ vec3 a = texture2D(tIn, vUv).rgb * 0.2;
	float w[4]; w[0] = 0.18; w[1] = 0.13; w[2] = 0.08; w[3] = 0.04;
	for (int i = 0; i < 4; i++) { float f = float(i + 1); a += (texture2D(tIn, vUv + dir * f).rgb + texture2D(tIn, vUv - dir * f).rgb) * w[i]; }
	gl_FragColor = vec4(a / 1.06, 1.); }`;
// background-only depth of field: gather with taps that are not nearer than the focus plane (subject never bleeds into the blur)
const DOF_FRAG = /* glsl */ `
precision highp float; varying vec2 vUv; uniform sampler2D tIn, tDepthC; uniform vec2 res, focusUV; uniform float near, far, dofPx, focus, autoDof;
float lin(float d){ float z = d*2.-1.; return 2.*near*far/(far+near - z*(far-near)); }
float dAt(vec2 uv){ float r = texture2D(tDepthC, uv).x; return r > 0.99999 ? far * 4. : lin(r); }
void main(){
	float fd = focus;
	if (fd <= 0.) {
		float a = dAt(focusUV), b = dAt(focusUV + vec2(0.06, 0.)), c = dAt(focusUV - vec2(0.06, 0.)), e = dAt(focusUV + vec2(0., 0.08)), f = dAt(focusUV - vec2(0., 0.08));
		// median of 5
		float t;
		if (a > b) { t = a; a = b; b = t; } if (c > e) { t = c; c = e; e = t; } if (a > c) { t = a; a = c; c = t; t = b; b = e; e = t; }
		if (b > f) { t = b; b = f; f = t; } if (b > c) { t = b; b = c; c = t; t = e; e = f; f = t; } if (c > f) { c = f; }
		fd = c;
	}
	float amt = dofPx;
	if (autoDof > 0.5) amt *= smoothstep(6.5, 2.2, fd);
	float d0 = dAt(vUv);
	float coc = clamp((d0 - fd * 1.3) / (fd * 2.2), 0., 1.) * amt;
	vec3 col = texture2D(tIn, vUv).rgb;
	if (coc < 0.6) { gl_FragColor = vec4(col, 1.); return; }
	vec3 acc = col; float ws = 1.;
	for (int i = 0; i < 28; i++) {
		float fi = float(i);
		float r = sqrt((fi + 0.5) / 28.) * coc;
		float an = fi * 2.39996;
		vec2 uv = vUv + vec2(cos(an), sin(an)) * r / res;
		float dq = dAt(uv);
		float w = step(fd * 1.15, dq);
		acc += texture2D(tIn, uv).rgb * w; ws += w;
	}
	gl_FragColor = vec4(acc / ws, 1.);
}`;
const FINAL_FRAG = /* glsl */ `
precision highp float;
varying vec2 vUv; uniform sampler2D tIn, tBloom; uniform vec2 res, dir, centre, ghostDir; uniform float radial, grain, time, bloom, ghost, wash;
float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233))) * 43758.5453); }
void main(){
	vec3 acc = vec3(0.); float wsum = 0.;
	vec2 rd = (vUv - centre) * radial;
	float jit = h(vUv*res + time) - .5;
	for (int i = 0; i < 16; i++) {
		float f = (float(i) + jit) / 15. - .5;
		vec2 uv = vUv + dir / res * f + rd * f;
		acc += texture2D(tIn, clamp(uv, 0., 1.)).rgb; wsum += 1.;
	}
	vec3 col = acc / wsum;
	if (ghost > 0.) {   // smear / ghost frame: echoes of the picture trailing along ghostDir
		vec3 e = vec3(0.); float ew = 0.;
		for (int k = 1; k <= 4; k++) { float fk = float(k); float w = pow(0.62, fk); e += texture2D(tIn, clamp(vUv - ghostDir / res * fk, 0., 1.)).rgb * w; ew += w; }
		e /= ew;
		col = mix(col, max(col, e) * 0.6 + mix(col, e, 0.5) * 0.4, ghost);
	}
	// bloom glows on bright pixels only: no grey haze over dark details (eyes, ink) that sit on a bright head
	col += texture2D(tBloom, vUv).rgb * bloom * (0.15 + 0.85 * smoothstep(0.12, 0.55, dot(pow(max(col, 0.), vec3(1. / 2.2)), vec3(.299, .587, .114))));
	if (wash > 0.) {    // washed, over-exposed dissolve that follows an impact card
		vec3 p = pow(max(col, 0.), vec3(1. / 2.2));
		vec3 lifted = (1. - (1. - p) * 0.4) * vec3(1.0, 0.965, 0.87);
		p = mix(p, lifted, wash);
		col = pow(p, vec3(2.2));
	}
	vec3 pc = pow(max(col, 0.), vec3(1. / 2.2));
	pc += (h(vUv*res*.5 + time*3.) - .5) * grain;
	gl_FragColor = vec4(pow(max(pc, 0.), vec3(2.2)), 1.);
	#include <colorspace_fragment>
}`;

export type Post = {
	lineW: number; impact: number; sat: number; flash: number; vig: number; tint: THREE.Color;
	blur: THREE.Vector2; radial: number; centre: THREE.Vector2; grain: number; ink: THREE.Color;
	// ---- new (all optional in spirit; the per-frame ones below are reset to defaults after every render) ----
	/** look preset; 'auto' infers it from scene.fog (set by Stage.light) */
	mood: Mood | 'auto';
	/** global saturation factor on top of `sat` (the mood multiplies again); 1 = mood default */
	gradeSat: number;
	/** depth haze: -1 = mood default; hazeColor null = mood colour; distances in metres */
	haze: number; hazeColor: THREE.Color | null; hazeNear: number; hazeFar: number;
	/** depth of field (background blur behind the focus plane): -1 = auto (only kicks in when the subject is closer than ~5 m), 0 = off, >0 = max blur px.
	 *  focus = metres (0 = auto: depth at focusUV) */
	dof: number; focus: number; focusUV: THREE.Vector2;
	bloom: number; shafts: number; sunUV: THREE.Vector2 | null;
	/** rim light strength and colour (-1 / null = mood) */
	rim: number; rimColor: THREE.Color | null;
	/** second darker core shadow 0..1; hard specular 0..1 */
	core: number; spec: number;
	/** ink width multiplier, crease-line strength, wobble 0..0.4; hulls = also draw char.ts inverted-hull outlines (off: they doubled the line) */
	inkW: number; inkCrease: number; inkWobble: number; hulls: boolean;
	/** extra multiplier for character outlines (bodies + ball head), 1 = default bold character lines, 0 = same as the set */
	charInk: number;
	/** impact card controls: swap dark/light, radial rays amount, centre in uv (0..1, y up), background depth threshold (0 = auto) */
	impactInvert: boolean; impactRays: number; impactCentre: THREE.Vector2; impactDepth: number; impactSeed: number;
	/** extra objects that count as 'figures' on the impact card (characters are found automatically) */
	impactKeep: THREE.Object3D[];
	/** smear/ghost echoes (0..1) along ghostDir (px), washed over-exposed dissolve (0..1) */
	ghost: number; ghostDir: THREE.Vector2; wash: number;
	/** white protection strength (keeps the hero's head the same lavender-white in every shot of a mood) */
	whiteProtect: number;
	/** vivid-accent push for strong colours (1 = default, 0 = off) */
	vivid?: number;
	/** impact card: false = every figure light (old look); default = hero light, other characters dark silhouettes with a light rim */
	impactSplit?: boolean;
	// ---- r3 look (all per-frame, -1 = mood default) ----
	/** ambient occlusion strength 0..1 */
	ao?: number;
	/** split-tone amount multiplier (1 = mood) and exposure multiplier (1 = mood) */
	split?: number; expo?: number;
	/** ground haze layer strength (-1 = mood) */
	fogH?: number;
	/** set (non-character) saturation (-1 = mood) */
	setSat?: number;
	/** painterly surface strength on sets (-1 = 1) and floor grime (-1 = 1) */
	paint?: number; grime?: number;
	/** floating dust / pollen / specks density (-1 = mood; 0 = off) */
	motes?: number;
	/** r9: set albedo lift (-1 = mood default: overcast / day 0.13, others 0) */
	setLift?: number;
};
const TRANSIENT = (): Partial<Post> => ({ao: -1, split: 1, expo: 1, fogH: -1, setSat: -1, paint: -1, grime: -1, motes: -1, setLift: -1,mood: 'auto', gradeSat: 1, haze: -1, hazeColor: null, hazeNear: 14, hazeFar: 260, dof: -1, focus: 0, focusUV: new THREE.Vector2(0.5, 0.5), bloom: -1, shafts: -1, sunUV: null, rim: -1, rimColor: null, core: 0, spec: 0,
	inkW: 1, inkCrease: 1, inkWobble: 0.12, charInk: 1, impactInvert: false, impactRays: 1, impactCentre: new THREE.Vector2(0.5, 0.5), impactDepth: 0, impactSeed: 1, impactKeep: [], ghost: 0, ghostDir: new THREE.Vector2(36, 0), wash: 0, whiteProtect: 1, vivid: 1, impactSplit: true});

/** r9: default set albedo lift per mood (exterior flashback was 0.38-0.48 mean luma against the ~0.50 target) */
const SET_LIFT: Partial<Record<Mood, number>> = {overcast: 0.3, day: 0.38};
/** optional debug hooks (fx.ts registers the fxdemo renderer here) */
export const hooks: {pre?: (p: Pipeline, time: number) => void; post?: (p: Pipeline, time: number) => void} = {};
const SS = 2; // supersampling of the normal/depth + ink passes

export class Pipeline {
	renderer: THREE.WebGLRenderer;
	rtColor: THREE.WebGLRenderTarget; rtNormal: THREE.WebGLRenderTarget; rtInk: THREE.WebGLRenderTarget; rtComp: THREE.WebGLRenderTarget; rtDof: THREE.WebGLRenderTarget;
	rtB1: THREE.WebGLRenderTarget; rtB2: THREE.WebGLRenderTarget; rtMask: THREE.WebGLRenderTarget; maskMat = new THREE.MeshBasicMaterial({color: 0xffffff}); maskDark = new THREE.MeshBasicMaterial({color: 0x808080});
	rtCls: THREE.WebGLRenderTarget; clsBody = new THREE.MeshBasicMaterial({color: 0x808080}); clsHead = new THREE.MeshBasicMaterial({color: 0xffffff});
	quad: THREE.Mesh; fsScene = new THREE.Scene(); fsCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
	raySrcM!: THREE.ShaderMaterial; rayBlurM!: THREE.ShaderMaterial; rtR1!: THREE.WebGLRenderTarget; rtR2!: THREE.WebGLRenderTarget;
	comp: THREE.ShaderMaterial; blurM: THREE.ShaderMaterial; inkM: THREE.ShaderMaterial; brightM: THREE.ShaderMaterial; gblurM: THREE.ShaderMaterial; dofM: THREE.ShaderMaterial;
	normalMat = new THREE.MeshNormalMaterial();
	post: Post = {lineW: 1.6, impact: 0, sat: 1.12, flash: 0, vig: 0.35, tint: new THREE.Color(1, 1, 1), blur: new THREE.Vector2(), radial: 0, centre: new THREE.Vector2(0.5, 0.5), grain: 0.018, ink: new THREE.Color('#241a26'), ...(TRANSIENT() as any)};
	/** mood used for the last frame */
	mood: Mood = 'sunset';
	constructor(canvas: HTMLCanvasElement) {
		const r = (this.renderer = new THREE.WebGLRenderer({canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance'}));
		r.setPixelRatio(1);
		r.setSize(W, H, false);
		r.shadowMap.enabled = true;
		r.shadowMap.type = THREE.PCFShadowMap;
		r.outputColorSpace = THREE.SRGBColorSpace;
		this.rtColor = new THREE.WebGLRenderTarget(W, H, {samples: 4, type: THREE.HalfFloatType});
		this.rtColor.depthTexture = new THREE.DepthTexture(W, H); this.rtColor.depthTexture.type = THREE.UnsignedIntType;
		this.rtNormal = new THREE.WebGLRenderTarget(W * SS, H * SS, {minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter});
		this.rtNormal.depthTexture = new THREE.DepthTexture(W * SS, H * SS);
		this.rtNormal.depthTexture.type = THREE.UnsignedIntType;
		this.rtInk = new THREE.WebGLRenderTarget(W * SS, H * SS, {minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false});
		this.rtComp = new THREE.WebGLRenderTarget(W, H, {type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter});
		this.rtDof = new THREE.WebGLRenderTarget(W, H, {type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false});
		this.rtB1 = new THREE.WebGLRenderTarget(W / 4, H / 4, {type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false});
		this.rtB2 = this.rtB1.clone();
		this.rtMask = new THREE.WebGLRenderTarget(W, H, {minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter});
		this.rtCls = new THREE.WebGLRenderTarget(W, H, {minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter});
		this.clsBody.fog = false; this.clsHead.fog = false;
		this.clsBody.color.setRGB(0.5, 0.5, 0.5, THREE.LinearSRGBColorSpace); this.clsHead.color.setRGB(1, 1, 1, THREE.LinearSRGBColorSpace);
		const fs =(frag: string, uniforms: Record<string, THREE.IUniform>) => new THREE.ShaderMaterial({vertexShader: FS_VERT, fragmentShader: frag, depthTest: false, depthWrite: false, uniforms});
		this.inkM = fs(INK_FRAG, {tNormal: {value: this.rtNormal.texture}, tDepth: {value: this.rtNormal.depthTexture}, tDepthC: {value: this.rtColor.depthTexture}, res: {value: new THREE.Vector2(W * SS, H * SS)},
			near: {value: 0.1}, far: {value: 1000}, kpx: {value: 1000}, wScale: {value: 1}, crease: {value: 1}, wob: {value: 0.12}, time: {value: 0}, tCls: {value: this.rtCls.texture}, useCls: {value: 0}, chrW: {value: 1}});
		this.comp = fs(COMP_FRAG, {tColor: {value: this.rtColor.texture}, tInk: {value: this.rtInk.texture}, tDepthC: {value: this.rtColor.depthTexture}, res: {value: new THREE.Vector2(W, H)},
			near: {value: 0.1}, far: {value: 1000}, impact: {value: 0}, sat: {value: 1}, flash: {value: 0}, vig: {value: 0.3}, time: {value: 0},
			ink: {value: new THREE.Color()}, tintC: {value: new THREE.Color(1, 1, 1)}, wbRef: {value: new THREE.Color(1, 1, 1)}, whiteT: {value: new THREE.Color(1, 1, 1)}, wp: {value: 0.7},
			liftC: {value: new THREE.Color()}, liftK: {value: 0.05}, gam: {value: 0.86}, hazeC: {value: new THREE.Color()}, hazeK: {value: 0}, hazeN: {value: 14}, hazeF: {value: 260},
			sunUV: {value: new THREE.Vector2(-0.2, 1.2)}, shafts: {value: 0}, shaftC: {value: new THREE.Color()}, impInv: {value: 0}, impRays: {value: 1}, impDepth: {value: 1e9}, impSeed: {value: 1}, impC: {value: new THREE.Vector2(0.5, 0.5)}, inkA: {value: 1}, tMask: {value: null}, useMask: {value: 0}, tClsC: {value: null}, useClsC: {value: 0}, vivid: {value: 1},
			tN: {value: this.rtNormal.texture}, tD: {value: this.rtNormal.depthTexture}, tRays: {value: null}, tanH: {value: 0.3}, aspect: {value: W / H}, kpx1: {value: 1000}, aoK: {value: 0}, aoR: {value: 0.45},
			expo: {value: 1}, splitS: {value: 0}, splitH: {value: 0}, setSat: {value: 1}, knee: {value: 1}, fogH: {value: 0}, fogHh: {value: 5}, raysK: {value: 1}, shT: {value: new THREE.Color(1, 1, 1)}, hiT: {value: new THREE.Color(1, 1, 1)}, fogHC: {value: new THREE.Color()}, camW: {value: new THREE.Matrix4()}});
		this.raySrcM = fs(RAYSRC_FRAG, {tDepthC: {value: this.rtColor.depthTexture}, tColor: {value: this.rtColor.texture}, sunUV: {value: new THREE.Vector2()}, res: {value: new THREE.Vector2(W, H)}});
		this.rayBlurM = fs(RAYBLUR_FRAG, {tIn: {value: null}, sunUV: {value: new THREE.Vector2()}, stepK: {value: 1}});
		this.rtR1 = new THREE.WebGLRenderTarget(W / 2, H / 2, {type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false});
		this.rtR2 = this.rtR1.clone();
		this.brightM = fs(BRIGHT_FRAG, {tIn: {value: this.rtComp.texture}, res: {value: new THREE.Vector2(W, H)}});
		this.gblurM = fs(GBLUR_FRAG, {tIn: {value: null}, dir: {value: new THREE.Vector2()}});
		this.dofM = fs(DOF_FRAG, {tIn: {value: this.rtComp.texture}, tDepthC: {value: this.rtColor.depthTexture}, res: {value: new THREE.Vector2(W, H)}, focusUV: {value: new THREE.Vector2(0.5, 0.5)}, near: {value: 0.1}, far: {value: 1000}, dofPx: {value: 0}, focus: {value: 0}, autoDof: {value: 1}});
		this.blurM = fs(FINAL_FRAG, {tIn: {value: this.rtComp.texture}, tBloom: {value: this.rtB1.texture}, res: {value: new THREE.Vector2(W, H)}, dir: {value: new THREE.Vector2()}, centre: {value: new THREE.Vector2(0.5, 0.5)}, radial: {value: 0}, grain: {value: 0.02}, time: {value: 0},
			bloom: {value: 0}, ghost: {value: 0}, ghostDir: {value: new THREE.Vector2()}, wash: {value: 0}});
		this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.comp);
		this.quad.frustumCulled = false;
		this.fsScene.add(this.quad);
	}
	private pass(m: THREE.ShaderMaterial, target: THREE.WebGLRenderTarget | null) {
		this.quad.material = m;
		this.renderer.setRenderTarget(target);
		this.renderer.render(this.fsScene, this.fsCam);
	}
	private hulls: THREE.Object3D[] = [];
	/** patch materials, collect hull meshes, find the key lights */
	private prepare(scene: THREE.Scene) {
		this.hulls.length = 0;
		let sun: THREE.DirectionalLight | null = null, hemi: THREE.HemisphereLight | null = null;
		scene.traverse((o: any) => {
			if (o.isDirectionalLight && !sun) sun = o;
			if (o.isHemisphereLight && !hemi) hemi = o;
			if (!o.isMesh) return;
			const ms = Array.isArray(o.material) ? o.material : [o.material];
			for (const m of ms) {
				if (!m) continue;
				if (m.isMeshToonMaterial && !_patched.has(m)) celPatch(m, 1, 1);
				if (m.isShaderMaterial && m.uniforms?.thick && m.uniforms?.resY) this.hulls.push(o);
			}
		});
		return {sun: sun as THREE.DirectionalLight | null, hemi: hemi as THREE.HemisphereLight | null};
	}
	render(scene: THREE.Scene, cam: THREE.PerspectiveCamera, time: number) {
		hooks.pre?.(this, time);
		const r = this.renderer, p = this.post;
		for (const f of preRender) f(scene, cam);
		const {sun, hemi} = this.prepare(scene);
		if (sun) { const sc = sun.shadow.camera; CEL.celShTexel.value = Math.max(1e-4, (sc.right - sc.left) / Math.max(1, sun.shadow.mapSize.x)); }
		const mood: Mood = p.mood === 'auto' ? inferMood(scene) : p.mood;
		this.mood = mood;
		const M = MOODS[mood];
		// --- cel uniforms for this mood
		CEL.celRimC.value.set(p.rimColor ?? M.rim).multiplyScalar(p.rim >= 0 ? p.rim : M.rimK);
		CEL.celCore.value = p.core; CEL.celSpec.value = p.spec;
		CEL.celShadowTint.value.set(M.shadowTint);
		CEL.celViewInv.value.copy(cam.matrixWorld);
		CEL.celSetLift.value = p.setLift !== undefined && p.setLift >= 0 ? p.setLift : (SET_LIFT[mood] ?? 0); CEL.celPaint.value = p.paint !== undefined && p.paint >= 0 ? p.paint : 1; CEL.celGrime.value = p.grime !== undefined && p.grime >= 0 ? p.grime : 1;
		// characters keep clean cel surfaces (painterly texture is for the set only)
		for (const h of this.hulls) { let o: THREE.Object3D = h; while (o.parent && o.parent !== scene) o = o.parent; if (!o.userData.celNoPaint) { o.userData.celNoPaint = true; o.traverse((x: any) => { if (x.isMesh) for (const m of Array.isArray(x.material) ? x.material : [x.material]) if (m) m.userData.celPaint = 0; }); } }
		// --- colour pass (hull outlines hidden unless asked: our ink pass draws the single clean line)
		const hullVis = this.hulls.map((h) => h.visible);
		if (!p.hulls) for (const h of this.hulls) h.visible = false;
		cam.layers.set(0); cam.layers.enable(1);
		r.setRenderTarget(this.rtColor);
		r.render(scene, cam);
		cam.layers.set(0);
		// --- normal + depth pass at 2x
		const bg = scene.background; scene.background = null;
		const fog = scene.fog; scene.fog = null;
		scene.overrideMaterial = this.normalMat;
		r.setRenderTarget(this.rtNormal);
		r.setClearColor(0x8080ff, 1);
		r.clear();
		r.render(scene, cam);
		scene.overrideMaterial = null; scene.background = bg; scene.fog = fog;
		// --- character class mask (bold character outlines in the ink pass)
		const iu0 = this.inkM.uniforms; iu0.useCls.value = 0; iu0.chrW.value = p.charInk;
		if (p.charInk > 0 && this.hulls.length) {
			const roots = new Set<THREE.Object3D>();
			for (const h of this.hulls) { let o: THREE.Object3D = h; while (o.parent && o.parent !== scene) o = o.parent; roots.add(o); }
			const hs = new Set<THREE.Object3D>(this.hulls);
			const vis = scene.children.map((c) => c.visible);
			scene.children.forEach((c) => { if (!(c as any).isLight) c.visible = roots.has(c) && c.visible; });
			const sw: [any, any][] = [];
			for (const rt of roots) rt.traverse((o: any) => { if (!o.isMesh || hs.has(o)) return; sw.push([o, o.material]); o.material = o.userData.inkCls === 2 ? this.clsHead : this.clsBody; });
			for (const h of this.hulls) h.visible = false;
			scene.background = null; scene.fog = null;
			r.setRenderTarget(this.rtCls); r.setClearColor(0x000000, 1); r.clear(); r.render(scene, cam);
			scene.background = bg; scene.fog = fog;
			for (const [o, m] of sw) o.material = m;
			scene.children.forEach((c, i) => (c.visible = vis[i]));
			iu0.useCls.value = 1;
		}
		cam.layers.enable(1);
		this.hulls.forEach((h, i) => (h.visible = hullVis[i]));
		// --- ink
		const kpx = (H * SS) / (2 * Math.tan((cam.fov * Math.PI) / 360));
		const iu = this.inkM.uniforms;
		iu.near.value = cam.near; iu.far.value = cam.far; iu.kpx.value = kpx; iu.wScale.value = (p.lineW / 1.7) * p.inkW; iu.crease.value = p.inkCrease; iu.wob.value = p.inkWobble; iu.time.value = time;
		this.pass(this.inkM, this.rtInk);
		// --- comp: white protection, grade, ink, haze, shafts, impact
		const u = this.comp.uniforms;
		u.near.value = cam.near; u.far.value = cam.far; u.impact.value = p.impact; u.sat.value = p.sat * M.satK * p.gradeSat; u.flash.value = p.flash; u.vig.value = p.vig; u.time.value = time;
		u.ink.value.copy(p.ink).convertLinearToSRGB(); u.tintC.value.copy(p.tint);
		// white-balance reference = colour of the light falling on a lit white surface
		const wb = new THREE.Color(0, 0, 0);
		if (sun && sun.visible) wb.add(sun.color.clone().multiplyScalar(sun.intensity));
		if (hemi && hemi.visible) wb.add(hemi.color.clone().multiplyScalar(hemi.intensity * 0.6));
		const mx = Math.max(wb.r, wb.g, wb.b, 1e-4); wb.multiplyScalar(1 / mx);
		if (wb.r + wb.g + wb.b < 0.3) wb.setRGB(1, 1, 1);
		u.wbRef.value.copy(wb); u.whiteT.value.set(M.white); u.wp.value = M.wp * p.whiteProtect;
		u.liftC.value.set(M.lift).convertLinearToSRGB(); u.liftK.value = M.liftK; u.gam.value = M.gamma;
		const hc = p.hazeColor ? p.hazeColor.clone() : new THREE.Color(M.haze);
		u.hazeC.value.copy(hc).convertLinearToSRGB(); u.hazeK.value = p.haze >= 0 ? p.haze : M.hazeK; u.hazeN.value = p.hazeNear; u.hazeF.value = p.hazeFar;
		// sun position on screen for shafts
		let shafts = p.shafts >= 0 ? p.shafts : M.shafts;
		if (p.sunUV) u.sunUV.value.copy(p.sunUV);
		else if (sun && shafts > 0) {
			const dir = sun.position.clone().sub(sun.target.position).normalize();
			const sp = cam.position.clone().add(dir.multiplyScalar(500)).project(cam);
			const inFront = cam.getWorldDirection(new THREE.Vector3()).dot(sun.position.clone().sub(sun.target.position)) > -0.2 * sun.position.distanceTo(sun.target.position);
			if (!inFront) shafts *= 0.0;
			u.sunUV.value.set(sp.x * 0.5 + 0.5, sp.y * 0.5 + 0.5);
			// keep the source near the frame so beams cross it
			u.sunUV.value.x = clamp(u.sunUV.value.x, -0.6, 1.6); u.sunUV.value.y = clamp(u.sunUV.value.y, -0.2, 1.8);
		}
		u.shafts.value = shafts; u.shaftC.value.set(M.shaftC).convertLinearToSRGB();
		// --- r3: AO, exposure, split tone, set saturation, knee, ground haze, god rays
		u.tanH.value = Math.tan((cam.fov * Math.PI) / 360); u.aspect.value = cam.aspect; u.kpx1.value = H / (2 * u.tanH.value);
		u.aoK.value = p.ao !== undefined && p.ao >= 0 ? p.ao : M.ao; u.expo.value = M.expo * (p.expo ?? 1);
		const nrm = (hex: string) => { const c = new THREE.Color(hex); const l = c.r * 0.299 + c.g * 0.587 + c.b * 0.114; return c.multiplyScalar(1 / Math.max(l, 1e-3)); };
		u.shT.value.copy(nrm(M.shC)); u.hiT.value.copy(nrm(M.hiC)); u.splitS.value = M.splitS * (p.split ?? 1); u.splitH.value = M.splitH * (p.split ?? 1);
		u.setSat.value = p.setSat !== undefined && p.setSat >= 0 ? p.setSat : M.setSat; u.knee.value = M.knee;
		u.fogH.value = p.fogH !== undefined && p.fogH >= 0 ? p.fogH : M.fogH; u.fogHh.value = M.fogHh; u.fogHC.value.set(M.fogHC).convertLinearToSRGB();
		u.camW.value.copy(cam.matrixWorld);
		u.raysK.value = 0; u.tRays.value = this.rtR2.texture;
		if (shafts > 0 && p.impact < 0.5) {
			this.raySrcM.uniforms.sunUV.value.copy(u.sunUV.value); this.pass(this.raySrcM, this.rtR1);
			const rb = this.rayBlurM.uniforms; rb.sunUV.value.copy(u.sunUV.value);
			rb.tIn.value = this.rtR1.texture; rb.stepK.value = 0.9; this.pass(this.rayBlurM, this.rtR2);
			rb.tIn.value = this.rtR2.texture; rb.stepK.value = 0.25; this.pass(this.rayBlurM, this.rtR1);
			u.tRays.value = this.rtR1.texture; u.raysK.value = 1.6;
		}
		u.impInv.value = p.impactInvert ? 1 : 0; u.impRays.value = p.impactRays; u.impC.value.copy(p.impactCentre); u.impSeed.value = p.impactSeed;
		u.impDepth.value = p.impactDepth;
		u.inkA.value = 1;
		u.useMask.value = 0;
		u.tClsC.value = this.rtCls.texture; u.useClsC.value = iu0.useCls.value; u.vivid.value = p.vivid ?? 1;
		if (p.impact > 0) {   // figure mask for the impact card: characters (meshes that carry an outline hull) + impactKeep
			const roots = new Set<THREE.Object3D>(p.impactKeep);
			for (const h of this.hulls) { let o: THREE.Object3D = h; while (o.parent && o.parent !== scene) o = o.parent; roots.add(o); }
			if (roots.size) {
				const vis = scene.children.map((c) => c.visible);
				scene.children.forEach((c) => { if (!(c as any).isLight) c.visible = roots.has(c) && c.visible; });
				const hv = this.hulls.map((h) => h.visible); for (const h of this.hulls) h.visible = false;
				// as in the original card: the hero (ball head) and impactKeep objects light, other characters dark silhouettes with a light rim
				const keep = new Set<THREE.Object3D>(p.impactKeep);
				const sw: [any, any][] = [];
				for (const rt of roots) {
					let hero = keep.has(rt);
					if (!hero) rt.traverse((o: any) => { if (o.userData?.inkCls === 2 || o.userData?.impactLight) hero = true; });
					const mm = hero || p.impactSplit === false ? this.maskMat : this.maskDark;
					rt.traverse((o: any) => { if (o.isMesh) { sw.push([o, o.material]); o.material = mm; } });
				}
				const bg2 = scene.background; scene.background = null;
				r.setRenderTarget(this.rtMask); r.setClearColor(0x000000, 1); r.clear(); r.render(scene, cam);
				for (const [o, m] of sw) o.material = m;
				scene.background = bg2;
				scene.children.forEach((c, i) => (c.visible = vis[i])); this.hulls.forEach((h, i) => (h.visible = hv[i]));
				u.tMask.value = this.rtMask.texture; u.useMask.value = 1;
			}
		}
		this.pass(this.comp, this.rtComp);
		// --- bloom
		const bloom = p.bloom >= 0 ? p.bloom : M.bloom;
		if (bloom > 0) {
			this.pass(this.brightM, this.rtB1);
			const g = this.gblurM.uniforms;
			for (let i = 0; i < 2; i++) {
				g.tIn.value = this.rtB1.texture; g.dir.value.set((1.6 + i * 1.5) / (W / 4), 0); this.pass(this.gblurM, this.rtB2);
				g.tIn.value = this.rtB2.texture; g.dir.value.set(0, (1.6 + i * 1.5) / (H / 4)); this.pass(this.gblurM, this.rtB1);
			}
		}
		// --- depth of field
		let src = this.rtComp;
		const dofAuto = p.dof < 0;
		const dofPx = dofAuto ? 7 * M.dofK : p.dof;
		if (dofPx > 0 && p.impact < 0.5) {
			const d = this.dofM.uniforms;
			d.near.value = cam.near; d.far.value = cam.far; d.dofPx.value = dofPx; d.focus.value = p.focus; d.focusUV.value.copy(p.focusUV); d.autoDof.value = dofAuto && p.focus <= 0 ? 1 : 0;
			this.pass(this.dofM, this.rtDof);
			src = this.rtDof;
		}
		// --- final: motion/radial blur, ghost echoes, bloom, wash, grain, sRGB out
		const b = this.blurM.uniforms;
		b.tIn.value = src.texture; b.bloom.value = bloom; b.ghost.value = p.ghost; b.ghostDir.value.copy(p.ghostDir); b.wash.value = p.wash;
		b.dir.value.copy(p.blur); b.radial.value = p.radial; b.centre.value.copy(p.centre); b.grain.value = p.grain; b.time.value = Math.floor(time * 12) * 0.37;
		this.pass(this.blurM, null);
		hooks.post?.(this, time);
		Object.assign(p, TRANSIENT());
	}
}

// ---------- small math ----------
export const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const sstep = (a: number, b: number, x: number) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
export const eOut = (t: number, p = 3) => 1 - Math.pow(1 - clamp(t), p);
export const eIn = (t: number, p = 3) => Math.pow(clamp(t), p);
export const eIO = (t: number) => { t = clamp(t); return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };
export const back = (t: number, s = 1.7) => { t = clamp(t) - 1; return t * t * ((s + 1) * t + s) + 1; };
export const rnd = (i: number) => { const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
export const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
/** decaying shake */
export const shake = (t: number, amp: number, f = 38) => (t < 0 ? 0 : amp * Math.exp(-t * 7) * Math.sin(t * f));
