import * as THREE from 'three';
import {hoodieHead,fitHoodie} from './hoodieHero';
import {Assets, clamp, lerp, preRender, H} from './core';
import {Face, FACE, FACES, FaceStyle, FaceLod, HERO_STYLE, drawFace, faceLodOf} from './face';

const ALL: Char[] = [];
preRender.push((_scene, cam) => { for (const c of ALL) { c.bindGuard(); c.updateLod(cam); } });
/** bind-pose QA log (read by review tools): every time a visible character was caught in its T-pose and given the idle */
export const BIND_LOG: string[] = [];
import {designedHead, HEAD_DESIGNS, DesignedHead, BEARD_JAW} from './heads';
import {ubc, clipsFor, makeRig, buildSkeleton, bodyVerts, trisOf, clipTris, geoOf, bodyGeo, garment, skirtGeo, charMat, faceDecal, hairGeo, flatFace, kidHead, headShell, soupEdge, BEARD_HOLE, KIND_ID, Shape, Rig, LM, GarmentKind, MatOpts, BodyData, softBody, hairShell, shellToHead, capGeo, bunGeo, ponytailGeo, backpackGeo, scarfGeo, headEll, earOf, HairKind, handMarks} from './cast';

export type {Face};
export {FACE, FACES};

// ---------- inverted-hull outline with constant screen thickness (works on skinned meshes) ----------
export function hullMaterial(px = 4, color: THREE.ColorRepresentation = '#17132a') {
	const m = new THREE.ShaderMaterial({
		side: THREE.BackSide,
		uniforms: {thick: {value: px}, col: {value: new THREE.Color(color)}, resY: {value: 1080}},
		vertexShader: `
			#include <common>
			#include <skinning_pars_vertex>
			uniform float thick, resY;
			void main(){
				#include <skinbase_vertex>
				#include <beginnormal_vertex>
				#include <skinnormal_vertex>
				#include <begin_vertex>
				#include <skinning_vertex>
				vec4 mv = modelViewMatrix * vec4(transformed, 1.);
				vec3 n = normalize(normalMatrix * objectNormal);
				gl_Position = projectionMatrix * mv;
				vec2 off = normalize(n.xy + vec2(1e-5));
				off.x *= 9./16.;
				gl_Position.xy += off * thick * 2. / resY * gl_Position.w;
			}`,
		fragmentShader: `uniform vec3 col; void main(){ gl_FragColor = vec4(col, 1.); }`,
	});
	m.userData.base = px;
	return m;
}

// ---------- ball head: perfectly flat two-tone, computed analytically (no shadow map, no ambient gradient) ----------
// lit = ambient + sun, shade = ambient (+ the cel model's residual) hue-shifted toward the look's shade colour; the light used for the
// head is pulled toward the viewer (uFront) so the shadow reads as ONE clean crescent; a thin warm rim on the lit edge.
const HEAD_FLAT = /* glsl */ `
#if NUM_DIR_LIGHTS > 0
{
	vec3 Nh = normalize(normal);
	vec3 Vc = normalize(-vHeadC);
	vec3 Lh = normalize(directionalLights[0].direction + Vc * uFront);
	float lit = celStep(dot(Nh, Lh), celTerm);
	// round 5: cast shadows / blind stripes across the ball (crisp shapes; only where the surface really faces the sun, so the head
	// never shadows its own lit crescent); uShK = 0 opts out per frame
	{
		float hSh = 1.;
		#if defined( USE_SHADOWMAP ) && NUM_DIR_LIGHT_SHADOWS > 0
		{
			float s0 = getShadow( directionalShadowMap[ 0 ], directionalLightShadows[ 0 ].shadowMapSize, directionalLightShadows[ 0 ].shadowIntensity, directionalLightShadows[ 0 ].shadowBias, directionalLightShadows[ 0 ].shadowRadius, vDirectionalShadowCoord[ 0 ] );
			float a0 = fwidth(s0) * 0.6 + 0.03; hSh = smoothstep(0.5 - a0, 0.5 + a0, s0);
		}
		#endif
		float gb = celGoboF(-vViewPosition); float ag = fwidth(gb) * 0.5 + 0.02;
		hSh *= smoothstep(0.62 - ag, 0.62 + ag, gb);
		float facing = smoothstep(0.08, 0.3, dot(Nh, directionalLights[0].direction));
		lit *= mix(1., hSh, uShK * facing);
	}
	vec3 amb = ambientLightColor;
	#if NUM_HEMI_LIGHTS > 0
	amb += (hemisphereLights[0].skyColor + hemisphereLights[0].groundColor) * 0.5;
	#endif
	amb = mix(vec3(dot(amb, vec3(.3, .59, .11))), amb, celAmbSat) * celShadowTint;
	vec3 base = diffuseColor.rgb * RECIPROCAL_PI;
	vec3 dirC = directionalLights[0].color;
	vec3 litC = base * (amb + dirC);
	vec3 shC = base * (amb + dirC * celShadeMin);
	float ls = dot(shC, vec3(.3, .59, .11)), lt = dot(uShadeC, vec3(.3, .59, .11));
	shC = mix(shC, uShadeC * (ls / max(lt, 1e-4)), uShadeMix);
	// backlit / dim scenes / cast shadow: the ball always reads PALE. Round 6: the shade is a light lavender at >= 72 % of the lit
	// luminance (ref: shade ~0.75-0.8 of lit on the ball), so a head fully inside a cast shadow (room, blinds) never turns dark purple
	float lcl = dot(litC, vec3(.3, .59, .11)), lsh = dot(shC, vec3(.3, .59, .11));
	vec3 paleSh = mix(uShadeC, vec3(dot(uShadeC, vec3(.3, .59, .11))), 0.25) * (0.72 * lcl / max(lt, 1e-4));
	shC = mix(shC, paleSh, step(lsh, 0.72 * lcl));
	vec3 c = mix(shC, litC, lit);
	float fr = 1. - clamp(dot(Nh, normalize(vViewPosition)), 0., 1.);
	float rim = celStep(fr, uRimAt) * lit * celStep(dot(Nh, directionalLights[0].direction), -0.15);
	float lc = dot(litC, vec3(.3, .59, .11));
	c = mix(c, vec3(lc) * vec3(1.07, 0.99, 0.80), rim * uRimK);
	// bold outline computed analytically: a band of uInkPx screen px inside the silhouette of a sphere of uRpx screen radius
	if (uRpx > 1.) {
		float tq = clamp(1. - uInkPx / uRpx, 0., 1.);
		float nvT = sqrt(max(0., 1. - tq * tq));
		c = mix(c, uInkC, 1. - celStep(1. - fr, nvT));
	}
	outgoingLight = c + totalEmissiveRadiance;
}
#endif
#include <opaque_fragment>`;
export const HEAD_FLAT_U = {uFront: {value: 0.45}, uRimAt: {value: 0.66}, uRimK: {value: 0.8}, uShadeMix: {value: 0.75}};
type HeadU = {uInkPx: {value: number}; uRpx: {value: number}; uInkC: {value: THREE.Color}};
function headFlat(m: THREE.MeshToonMaterial, shade: string, key: string, hu?: HeadU, shK?: {value: number}) {
	const prev = m.onBeforeCompile; const prevKey = m.customProgramCacheKey();
	const sc = new THREE.Color(shade);
	m.onBeforeCompile = (sh, r) => {
		prev.call(m, sh, r);
		Object.assign(sh.uniforms, HEAD_FLAT_U, hu ?? {uInkPx: {value: 0}, uRpx: {value: 0}, uInkC: {value: new THREE.Color()}}); sh.uniforms.uShadeC = {value: sc}; sh.uniforms.uShK = shK ?? {value: 1};
		sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vHeadC;').replace('#include <project_vertex>', '#include <project_vertex>\nvHeadC = (modelViewMatrix * vec4(0., 0., 0., 1.)).xyz;');
		sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vHeadC;\nuniform float uFront, uRimAt, uRimK, uShadeMix, uInkPx, uRpx; uniform vec3 uShadeC, uInkC;')
			.replace(/#include <opaque_fragment>(?![\s\S]*#include <opaque_fragment>)/, HEAD_FLAT);
		if (!/uniform float uShK;/.test(sh.fragmentShader)) sh.fragmentShader = sh.fragmentShader.replace('varying vec3 vHeadC;', 'varying vec3 vHeadC;\nuniform float uShK;');
	};
	m.customProgramCacheKey = () => prevKey + '-headflat' + key;
	m.needsUpdate = true;
	return m;
}

// ---------- look ----------
export type Outfit = {
	top?: 'tank' | 'tee' | 'hoodie' | 'cardigan' | 'jersey' | 'blouse' | 'none'; topA?: string; topB?: string; topC?: string; sleeve?: number; hem?: number; neck?: number; stripes?: number; print?: number; chest?: number; hood?: boolean; under?: string;
	bottom?: 'jeans' | 'pants' | 'shorts' | 'skirt' | 'longskirt'; botA?: string; botB?: string; botC?: string; botHem?: number; plaid?: boolean;
	shoes?: 'sneaker' | 'flat'; shoeA?: string; shoeB?: string; shoeC?: string; socks?: string; bands?: string; bandB?: string;
};
export type Look = {
	hoodieHero?: boolean;
	skin: string; skinShade: string; top: string; bottom: string; shoes: string; joint: string;
	hair?: string; hairStyle?: 'curl' | 'buzz' | 'cap' | 'bun' | 'mop' | 'flat' | 'long' | 'flattop' | 'none'; beard?: string; headR?: number;
	/** 'full' = procedural clean beard shell with a mouth opening (instead of the stubble hair card) */
	beardStyle?: 'cards' | 'full'; headSquash?: number; sleeves?: boolean; long?: boolean; ink?: string;
	// v2
	base?: 'male' | 'female'; shape?: Shape; kidShape?: Shape; kidBelow?: number; outfit?: Outfit; ball?: boolean;
	hairMesh?: string; hairScale?: number[]; hairOff?: number[]; face?: Partial<FaceStyle>; alts?: Partial<Look>[]; faceRes?: number;
	// round 3: designed cast
	/** procedural designed hair shell (overrides hairStyle's pack mesh) */
	hairShell?: HairKind; hairHi?: string; hairInk?: string;
	hat?: {kind: 'cap' | 'beanie'; A: string; B?: string};
	bun?: 'top' | 'back'; bunR?: number; ponytail?: number;
	backpack?: {A: string; B?: string}; scarf?: {A: string; B?: string; stripes?: number}; shawl?: {A: string; B?: string; stripes?: number}; apron?: {A: string; B?: string; C?: string};
	/** soften the superhero sculpt (0..1) and add a soft belly (heavy kid) */
	soft?: number; belly?: number;
	/** round 5: purpose-designed head (heads.ts HEAD_DESIGNS key): modelled skull / jaw / nose / ears, sculpted hair clumps, painted face */
	design?: string;
};

const HAIR_OF: Record<string, string> = {buzz: 'Hair_Buzzed', cap: 'Hair_Buzzed', bun: 'Hair_Buns', mop: 'Hair_SimpleParted', flat: 'Hair_Buzzed', long: 'Hair_Long'};
const uses = new WeakMap<Look, number>();

type BodySet = {g: THREE.Group; rig: Rig};

export class Char {
	root = new THREE.Group();        // place/rotate/scale this
	model: THREE.Object3D;
	mixer: THREE.AnimationMixer;
	clips: Record<string, THREE.AnimationClip> = {};
	actions: Record<string, THREE.AnimationAction> = {};
	bones: Record<string, THREE.Bone> = {};
	headBone!: THREE.Bone;
	head = new THREE.Group();        // world-space head anchor (ball + face + hair for the hero; anchor only for modelled heads)
	face: Face = {...FACE};
	private fctx: CanvasRenderingContext2D; private ftex: THREE.CanvasTexture; private lastFace = '';
	headCorr = new THREE.Quaternion();
	headTurn = new THREE.Euler();    // extra yaw/pitch for acting
	headR: number;
	look: Look;
	lib: string;
	hullMats: THREE.ShaderMaterial[] = [];
	handR!: THREE.Bone; handL!: THREE.Bone;
	ball: boolean;
	style: FaceStyle;
	sets: BodySet[] = [];
	private hipRatio = 1;
	private bindPose?: [THREE.Vector3, THREE.Quaternion, THREE.Vector3][];
	private pelvis!: THREE.Bone;
	private headRig = new THREE.Group();     // child of the head bone: decal + hair (modelled heads)
	private snapQ = new THREE.Quaternion(); private snapped = false;
	private headK = 1;
	private age = -1;
	/** designed head (round 5), null for the hero's ball head / stock heads */
	dh: DesignedHead | null = null;
	/** shared per-character uniform: 1 = cast-shadow shapes and the window gobo fall across this character (default), 0 = off.
	 *  Set c.shadowK = 0 in a frame to opt out; it resets to 1 at the next play() */
	shK = {value: 1};
	get shadowK() { return this.shK.value; }
	set shadowK(v: number) { this.shK.value = v; }
	private cm(o: MatOpts) { return charMat({...o, shK: this.shK}); }
	constructor(a: Assets, lib: 'ual1' | 'ual2', look0: Look, scene: THREE.Scene) {
		// the same look used again (crowd duplicates) takes the next designed variant
		const n = (uses.get(look0) ?? 0) + 1; uses.set(look0, n);
		const look: Look = n > 1 && look0.alts?.length ? {...look0, ...look0.alts[(n - 2) % look0.alts.length], outfit: {...look0.outfit, ...look0.alts[(n - 2) % look0.alts.length].outfit}} : look0;
		this.look = look; this.lib = lib;
		
		this.ball = look.ball ?? look.hairStyle === 'curl';
		const D = ubc();
		const bd = D[look.base ?? 'male'];
		if (!this.ball && look.design && HEAD_DESIGNS[look.design]) this.dh = designedHead(bd, HEAD_DESIGNS[look.design], look.base ?? 'male', look.shape?.head ?? 1);
		const shape: Shape = {...(look.shape ?? {})};
		if (this.ball) shape.head = 0.3;
		const rig = makeRig(bd, shape);
		const sk = buildSkeleton(rig);
		this.model = new THREE.Group(); this.model.add(sk.root); this.root.add(this.model);
		for (const b of sk.bones) this.bones[b.name] = b;
		// both UAL libraries retarget onto the same UBC skeleton: a clip missing in this character's library falls back to the other one
		const other = lib === 'ual1' ? 'ual2' : 'ual1';
		this.clips = {...(a.glb[other] ? clipsFor(other, a.glb[other].animations) : {}), ...clipsFor(lib, a.glb[lib].animations)};
		this.mixer = new THREE.AnimationMixer(this.model);
		this.headBone = this.bones['Head']; this.handR = this.bones['hand_r']; this.handL = this.bones['hand_l']; this.pelvis = this.bones['pelvis'];
		const ink = look.ink ?? '#17132a';
		// bodies (+ optional thinner kid build sharing the skeleton)
		const mk = (r: Rig) => { const g = this.buildBody(r, bd, sk.skeleton, look, ink); this.model.add(g); this.sets.push({g, rig: r}); return g; };
		mk(rig);
		if (look.kidShape) { const r2 = makeRig(bd, {...shape, ...look.kidShape, len: shape.len, head: shape.head}, rig); mk(r2).visible = false; }
		// feet on the ground; hip height for the retargeted clips
		let minY = 9; for (const s of this.sets[0].g.children) if ((s as any).isSkinnedMesh && s.userData.body) { const p = (s as THREE.Mesh).geometry.getAttribute('position'); for (let i = 0; i < p.count; i++) minY = Math.min(minY, p.getY(i)); }
		const pelvisY = rig.M1[bd.idx['pelvis']].elements[13];
		this.hipRatio = (pelvisY - minY) / 0.9162;
		const lift = look.outfit?.shoes === 'sneaker' ? 0.019 : look.outfit?.shoes === 'flat' ? 0.008 : 0;
		this.model.position.y = lift - minY * 0;
		// rest pose → head correction
		this.play('A_TPose', 0);
		this.root.updateMatrixWorld(true);
		const q = new THREE.Quaternion(); this.headBone.getWorldQuaternion(q);
		this.headCorr.copy(q).invert();
		// face canvas
		const res = look.faceRes ?? 1024;
		const cv = document.createElement('canvas'); cv.width = cv.height = res;
		this.fctx = cv.getContext('2d')!;
		this.ftex = new THREE.CanvasTexture(cv); this.ftex.colorSpace = THREE.SRGBColorSpace; this.ftex.anisotropy = 8;
		this.ftex.generateMipmaps = true; this.ftex.minFilter = THREE.LinearMipmapLinearFilter;
		this.headK = shape.head ?? 1;
		if (look.hoodieHero) {
			this.headR = look.headR ?? 0.235;
			this.style = {...HERO_STYLE, signature:true, young:true, skin:look.skin, skinShade:look.skinShade, ink, brow:ink,
				eyeDX:160, inkEyeDX:160, eyeY:470, eyeW:83, eyeH:100, inkW:.56, inkH:.83,
				browLen:1.05, browGap:1.26, mouthY:688, inkMouthY:688, mouthW:1.87, ...look.face};
			const hull=hullMaterial(4,ink);
			this.hullMats.push(hull);
			hoodieHead(this.head,
				headFlat(this.cm({color:look.skin,rim:0.75}),look.skinShade,'portrait',undefined,this.shK),
				this.cm({color:'#ffffff',map:this.ftex,transparent:true,rim:0}),
				color=>color==='#dc8995'? headFlat(this.cm({color}),look.skinShade,'ear',undefined,this.shK) : this.cm({color,rim:.7}),hull);
		} else if (this.ball) {
			this.style = {...HERO_STYLE, skin: look.skin, skinShade: look.skinShade || HERO_STYLE.skinShade, ink, ...(look.face ?? {})};
			const R = (this.headR = look.headR ?? 0.3);
			const sq = look.headSquash ?? 1;
			const shadeC = this.style.skinShade;
			const skinMat = headFlat(this.cm({color: look.skin, rim: 1.2, rimW: 0.62}), shadeC, 'b', this.headU, this.shK);
			const ballM = new THREE.Mesh(new THREE.SphereGeometry(R, 96, 64), skinMat);
			ballM.castShadow = true; ballM.receiveShadow = true; ballM.scale.set(1, sq, 1); ballM.userData.inkCls = 2;
			const hull = new THREE.Mesh(ballM.geometry, hullMaterial(5.5, ink)); hull.scale.copy(ballM.scale);
			this.hullMats.push(hull.material as THREE.ShaderMaterial);
			const a1 = 1.12, b1 = 1.0;
			const fg = new THREE.SphereGeometry(R * 1.003, 48, 36, Math.PI / 2 - a1, a1 * 2, Math.PI / 2 - b1, b1 * 2);
			const fm = new THREE.Mesh(fg, headFlat(this.cm({color: '#ffffff', map: this.ftex, transparent: true, rim: 1.2, rimW: 0.62}), shadeC, 'f', this.headU, this.shK));
			fm.scale.copy(ballM.scale); fm.layers.set(1); fm.renderOrder = 5;
			this.head.add(ballM, hull, fm);
			this.addCurl(R, sq, ink);
		} else {
			// decal built from this look's own head (kid face, flattened lips); lower-face float only for beards
			const kidK = shape.kid ?? 0; const beardy = look.beard ? 1 : 0.15;
			const dh = this.dh;
			const dec = dh ? dh.decal : faceDecal(bd, (look.base ?? 'male') + '|' + kidK + '|' + beardy, kidK ? kidHead(flatFace(bd), bd, kidK) : flatFace(bd), beardy);
			this.headR = 0.13 * this.headK;
			const px = 1024 / dec.L;
			const eyeYpx = (1 - (dec.eyeY - dec.y0) / dec.L) * 1024;
			this.style = {
				// features a notch bigger than anatomical (anime read at medium-shot size); kids a bit more
				cx: 512, eyeY: eyeYpx, eyeDX: dec.eyeX * px, eyeW: this.headK > 1.1 ? 82 : 76, eyeH: this.headK > 1.1 ? 60 : 54, mouthY: eyeYpx + (0.072 - 0.016 * (shape.kid ?? 0)) * px, mouthW: 1.0, mouthScale: this.headK > 1.1 ? 2.7 : 2.5, nose: 1.4, browGap: 1.35,
				ink, skin: look.skin, skinShade: look.skinShade || '#c98a6a', iris: '#3b2a22', irisLight: '#8a6a4a', white: '#fffaf4', brow: look.hair ?? '#3a2a22',
				browThick: 1.45, browLen: 1.0, browArch: 0.3, lashes: look.base === 'female' ? 3 : 1, lowerLid: 0.5, irisSize: 0.98, teeth: '#ffffff', mouthInk: '#4a2328',
				...(look.face ?? {}),
			};
			if (dh) {
				const D2 = dh.shape.d;
				this.style.mouthY = eyeYpx + (D2.eyeY - D2.mouthY) * px;
				if (look.beard && D2.beard) { this.style.beardFill = look.beard; this.style.beardHole = [512, (1 - (D2.mouthY - 0.002 - dec.y0) / dec.L) * 1024, 0.024 * px * 1.02, 0.0105 * px * 1.02];
					const J = BEARD_JAW(D2); (this.style as any).beardJaw = [512, (1 - (J.cy - dec.y0) / dec.L) * 1024, J.rx * px * 1.04, J.ryT * px * 1.04, J.ryB * px * 1.04]; }
			} else if (look.beard && look.beardStyle === 'full') {
				// paint the beard colour inside the shell's mouth opening (the drawn mouth sits on top of it)
				const H = BEARD_HOLE;
				this.style.beardFill = look.beard;
				this.style.beardHole = [512, (1 - (H.y - dec.y0) / dec.L) * 1024, H.rx * px * 1.1, H.ry * px * 1.15];
			}
			const dm =new THREE.Mesh(dec.geo, this.cm({color: '#ffffff', map: this.ftex, transparent: true}));
			dm.layers.set(1); dm.renderOrder = 5;
			this.headRig.add(dm);
			this.headRig.scale.setScalar(this.headK);
			this.headBone.add(this.headRig);
			this.addHair(D, ink, look);
		}
		scene.add(this.root, this.head);
		if (this.ball) this.root.userData.impactLight = true;   // the hero stays light on the impact card
		ALL.push(this);
		this.setFace({});
	}
	// ---------- body + clothes ----------
	private buildBody(rig: Rig, bd: BodyData, skel: THREE.Skeleton, look: Look, ink: string) {
		const g = new THREE.Group();
		const L: LM = bd.lm;
		const dh = this.dh;
		let prim = look.ball ? bd.body : dh ? dh.bd.body : flatFace(bd);
		if (!look.ball && !dh && rig.shape.kid) prim = kidHead(prim, bd, rig.shape.kid);
		if (look.soft) prim = softBody(prim, dh ? dh.bd : bd, look.soft, look.belly ?? 0);
		const vs = bodyVerts(rig, prim);
		const tris = trisOf(vs, prim.idx);
		const o = look.outfit ?? {};
		type Part = {kind: GarmentKind; A: string; B?: string; C?: string; opt?: any};
		const parts: Part[] = [];
		const top = o.top ?? (look.sleeves ? (look.long ? 'hoodie' : 'tee') : 'tank');
		if (top === 'cardigan') parts.push({kind: 'blouse', A: o.under ?? '#efe6da', B: o.under ?? '#efe6da', C: '#fff', opt: {sleeve: 0.12}});
		if (top !== 'none') parts.push({kind: top as GarmentKind, A: o.topA ?? look.top, B: o.topB ?? shade(o.topA ?? look.top, 0.85), C: o.topC ?? '#ffffff', opt: {sleeve: o.sleeve, hem: o.hem, neck: o.neck}});
		if (top === 'hoodie' && o.hood !== false) parts.push({kind: 'hood', A: o.topA ?? look.top, B: o.topB ?? '#ffffff'});
		if (look.shawl) parts.push({kind: 'shawl', A: look.shawl.A, B: look.shawl.B ?? shade(look.shawl.A, 0.8), opt: {stripes: look.shawl.stripes ?? 0}});
		const bottom = o.bottom ?? 'jeans';
		if (bottom === 'jeans' || bottom === 'pants' || bottom === 'shorts') parts.push({kind: bottom, A: o.botA ?? look.bottom, B: o.botB ?? (bottom === 'jeans' ? '#d9a35a' : '#ffffff'), opt: {hem: o.botHem}});
		if (o.socks) parts.push({kind: 'sock', A: o.socks, B: o.shoeB ?? '#c22f2a'});
		const shoes = o.shoes ?? 'sneaker';
		parts.push({kind: shoes, A: o.shoeA ?? look.shoes, B: o.shoeB ?? '#ffffff', C: o.shoeC ?? '#f4f1ea'});
		if (o.bands) parts.push({kind: 'band', A: o.bands, B: o.bandB ?? '#c22f2a'});
		const defs = parts.map((p) => ({p, d: garment(p.kind, L, p.opt ?? {})}));
		const longSk = bottom === 'longskirt';
		// legs under a long skirt are removed (the rigid cone cannot follow a stride, legs used to poke through it)
		const customTop = look.hoodieHero && top === 'hoodie' && o.hood !== false;
		const covered = (q: number[]) => (customTop && q[1] > L.hipY-.04 && Math.abs(q[0]) < L.wrX-.035) || (longSk && q[1] < L.hipY - 0.07 && q[1] > L.ankleY + 0.1) || defs.some(({d}) => d.cover && d.fields.every((f) => f(q) > (d.margin ?? 0.012)));
		const addMesh = (geo: THREE.BufferGeometry, mo: MatOpts, hullPx: number, body = false) => {
			const m = new THREE.SkinnedMesh(geo, this.cm(mo));
			m.bind(skel, new THREE.Matrix4()); m.frustumCulled = false; m.castShadow = true; m.receiveShadow = true; m.userData.body = body;
			const h = new THREE.SkinnedMesh(geo, hullMaterial(hullPx, ink)); h.bind(skel, new THREE.Matrix4()); h.frustumCulled = false;
			this.hullMats.push(h.material as THREE.ShaderMaterial);
			g.add(m, h);
			return m;
		};
		const headInv = bd.M0[bd.idx['Head']].clone().invert();
		addMesh(bodyGeo(vs, prim.idx, covered), look.ball ? {color: look.skin, rim: 1.1, kind: 20, A: look.skin, C: shade(look.skinShade || look.skin, 0.6), ear: [9, 9, 9, 0], headInv, hands: handMarks(bd)} : {color: look.skin, rim: 1.1, kind: 20, A: look.skin, C: shade(look.skinShade || look.skin, 0.62), ear: dh ? [9, 9, 9, 0] : earOf(bd), headInv, hands: handMarks(bd)}, 4.2, true);
		if (customTop) {
			fitHoodie(rig,o.topA??look.top,o.topC??'#ac212a',o.topB??'#fff4ef',
				(geo,color)=>{
					const garment=addMesh(geo,{color,rim:.75},3.6);
					if(geo.userData.neck) headFlat(garment.material,look.skinShade,'neck',undefined,this.shK);
				});
		}
		for (const {p, d} of defs) {
			if (customTop && (p.kind==='hoodie' || p.kind==='hood')) continue;
			const t = clipTris(tris, d.fields);
			if (!t.length) continue;
			const params = [...d.params];
			if (p.kind === 'tee') { params[5] = o.stripes ?? 0; params[6] = o.print ?? 0; params[7] = o.chest ?? 0; }
			if (p.kind === 'hoodie' || p.kind === 'cardigan') params[4] = o.stripes ?? 0;
			if (p.kind === 'shawl') params[4] = p.opt?.stripes ?? 0;
			const thick = look.hoodieHero && p.kind==='pants' ? (q:number[])=>d.thick(q)+.018*clamp((L.kneeY+.12-q[1])/.46) : d.thick;
			const geo = geoOf(t, thick, p.kind === 'sneaker' || p.kind === 'flat' ? 4 : 0);
			// tops must not follow the thighs (the hem went ragged in a crouch): leg influences go to the pelvis
			if (/^(tank|jersey|tee|blouse|hoodie|cardigan)$/.test(p.kind)) legsToPelvis(geo, bd);
			const layer=addMesh(geo, {color: p.A, A: p.A, B: p.B, C: p.C, kind: KIND_ID[p.kind], lm: L, params, rim: 0.8}, 4.2);
			if (p.kind === 'sneaker') layer.userData.sneaker = true;
		}
		// procedural hair shells (clean silhouette + crisp borders): full beard, flat-top
		const shells: ['beard' | 'flattop' | HairKind, string][] = [];
		if (!dh) {
			if (look.beard && look.beardStyle === 'full') shells.push(['beard', look.beard]);
			if (look.hairShell) shells.push([look.hairShell, look.hair ?? '#3a2a22']);
			else if (look.hairStyle === 'flattop') shells.push(['flattop', look.hair ?? '#3a2a22']);
		}
		const E = headEll(bd);
		for (const [kind, col] of shells) {
			const d = kind === 'beard' || kind === 'flattop' ? headShell(kind, bd) : hairShell(kind, bd);
			const t = clipTris(tris, d.fields);
			if (!t.length) continue;
			const geo = geoOf(t, d.thick);
			shellToHead(geo, bd); soupEdge(geo);
			const beard = kind === 'beard';
			const hi = beard ? lighten(col, 1.3) : look.hairHi ?? lighten(col, 1.45), dk = beard ? shade(col, 0.45) : look.hairInk ?? shade(col, 0.42);
			// [centre xyz, -, band elevation, band half width, strand density, strand top]
			const prm = [E.c.x, E.c.y, E.c.z, 0, kind === 'flattop' ? 0.52 : 0.6, kind === 'flattop' ? 0.06 : 0.05, kind === 'cap' || kind === 'flattop' ? 14 : 20, kind === 'bob' ? 0.35 : 0.15];
			addMesh(geo, {color: col, A: col, B: hi, C: dk, kind: beard ? 14 : 15, params: prm, rim: 0.9, edgeInk: beard ? 2.4 : 3.0, edgeD: 0}, 4.2);
		}
		// body-riding accessories (skinned to the skin under them)
		const acc = (geo: THREE.BufferGeometry, mo: MatOpts) => addMesh(geo, {rim: 0.8, ...mo}, 4.2);
		if (look.backpack) { const bp = backpackGeo(vs, L); acc(bp.bag, {color: look.backpack.A, A: look.backpack.A, B: look.backpack.B ?? shade(look.backpack.A, 0.7), kind: 0}); for (const sg of bp.straps) acc(sg, {color: look.backpack.B ?? shade(look.backpack.A, 0.7)}); }
		if (look.scarf) for (const sg of scarfGeo(vs, L)) acc(sg, {color: look.scarf.A, A: look.scarf.A, B: look.scarf.B ?? shade(look.scarf.A, 0.75), kind: 18, params: [0, 0, 0, 0, look.scarf.stripes ?? 0]});
		if (bottom === 'skirt' || bottom === 'longskirt') {
			const long = bottom === 'longskirt';
			const len = long ? L.hipY - L.ankleY - 0.02 : 0.36;
			addMesh(skirtGeo(rig, vs, L, len, long ? 0.35 : 0.55), {color: o.botA ?? look.bottom, A: o.botA ?? look.bottom, B: o.botB ?? shade(o.botA ?? look.bottom, 0.7), C: o.botC ?? '#d8c890', kind: 11, lm: L, params: [L.hipY + 0.05, o.plaid ? 1 : 0, 0, 0], rim: 0.8}, 4.2);
			if (look.apron) addMesh(skirtGeo(rig, vs, L, len * 0.78, long ? 0.35 : 0.55, {a0: Math.PI * 0.2, a1: Math.PI * 0.8, grow: 0.012}), {color: look.apron.A, A: look.apron.A, B: look.apron.B ?? shade(look.apron.A, 0.8), C: look.apron.C ?? shade(look.apron.A, 0.9), kind: 19, params: [L.hipY + 0.05, L.hipY + 0.05 - len * 0.78, 0, 0], rim: 0.8, side: THREE.DoubleSide}, 4.2);
		}
		return g;
	}
	private addHair(D: ReturnType<typeof ubc>, ink: string, look: Look) {
		// (D is reassigned below for designed heads: props measure the designed skull)
		const style = look.hairStyle ?? 'none';
		const names: string[] = [];
		const dh = this.dh;
		if (dh) {
			// designed hair / beard: shell (hair pattern + inked hairline), sculpted clumps (each its own outline), beard shell
			const hc = look.hair ?? '#3a2a22';
			for (const part of dh.parts) {
				const beard = part.kind === 'beard' || (part.kind === 'locks' && dh.parts.some((q) => q.kind === 'beard') && part === dh.parts[dh.parts.length - 1]);
				// the shell under the clumps is a step darker: dark gaps between clumps read them as separate sculpted masses
				const col0 = beard ? look.beard ?? hc : hc; const col = part.kind === 'shell' && dh.parts.some((q) => q.kind === 'locks' && q !== part) ? shade(col0, 0.8) : col0;
				const hi = beard ? lighten(col0, 1.3) : look.hairHi ?? lighten(col0, 1.45), dk = beard ? shade(col0, 0.45) : look.hairInk ?? shade(col0, 0.42);
				const mo: MatOpts = part.kind === 'locks' ? {color: col, A: col, B: hi, C: dk, kind: 21, rim: 1.0}
					: part.kind === 'beard' ? {color: col, A: col, B: hi, C: dk, kind: 14, params: [0, 0.07, 0.0, 1, 0.6, 0.05, 20, 0], rim: 0.9, edgeInk: 2.4, edgeD: 0}
					: {color: col, A: col, B: hi, C: dk, kind: 15, params: [0, 0.12, 0.0, 1, 0.6, 0.05, 7, 0.1], rim: 1.0, edgeInk: 3.0, edgeD: 0};
				const m = new THREE.Mesh(part.geo, this.cm(mo)); m.castShadow = true; m.receiveShadow = true;
				if (part.kind === 'beard' && part.geo.userData.idxJaw) this.beardGeo = part.geo;
				const hl = new THREE.Mesh(part.geo, hullMaterial(part.ink, ink)); this.hullMats.push(hl.material as THREE.ShaderMaterial);
				this.headRig.add(m, hl);
			}
		}
		if (dh) D = {...D, [look.base ?? 'male']: dh.bd} as any;
		const main = look.hairMesh ?? HAIR_OF[style];
		if (main && style !== 'none' && !look.hairShell && !dh) names.push(main);
		if (look.beard && look.beardStyle !== 'full' && !dh) names.push('Hair_Beard');
		for (const nm of names) {
			const h = D.hair[nm]; if (!h) continue;
			const isBeard = nm === 'Hair_Beard';
			const col = isBeard ? look.beard! : look.hair ?? '#3a2a22';
			const geo = hairGeo(h, D);
			const E = headEll(D[h.body ?? 'male']);
			const m = new THREE.Mesh(geo, this.cm({color: col, A: col, B: isBeard ? lighten(col, 1.3) : look.hairHi ?? lighten(col, 1.45), C: shade(col, 0.42), kind: isBeard ? 14 : 16, params: [E.c.x, E.c.y, E.c.z, 0, 0.6, 0.05, 20, 0.0], rim: 1.1, edgeInk: isBeard ? 3.4 : 4.0, edgeD: 0.006}));
			m.castShadow = true;
			if (!isBeard && look.hairScale) m.scale.set(look.hairScale[0], look.hairScale[1], look.hairScale[2]);
			if (!isBeard && look.hairOff) m.position.set(look.hairOff[0], look.hairOff[1], look.hairOff[2]);
			const hl = new THREE.Mesh(geo, hullMaterial(3.6, ink)); hl.scale.copy(m.scale); hl.position.copy(m.position);
			this.hullMats.push(hl.material as THREE.ShaderMaterial);
			this.headRig.add(m, hl);
		}
		// rigid head props (head-local): hat, bun, ponytail
		const bd = D[look.base ?? 'male']; const E = headEll(bd);
		const prop = (geo: THREE.BufferGeometry, mo: MatOpts, px = 3.6) => {
			const m = new THREE.Mesh(geo, this.cm({rim: 1.0, ...mo})); m.castShadow = true;
			const hl = new THREE.Mesh(geo, hullMaterial(px, ink)); this.hullMats.push(hl.material as THREE.ShaderMaterial);
			this.headRig.add(m, hl); return m;
		};
		const hairCol = look.hair ?? '#3a2a22';
		const hairM = (): MatOpts => ({color: hairCol, A: hairCol, B: look.hairHi ?? lighten(hairCol, 1.45), C: look.hairInk ?? shade(hairCol, 0.42), kind: 16, params: [E.c.x, E.c.y, E.c.z, 0, 0.5, 0.06, 26, 0.6]});
		if (look.bun) prop(bunGeo(bd, look.bun, look.bunR ?? 0.034), hairM());
		if (look.ponytail) prop(ponytailGeo(bd, look.ponytail), {...hairM(), params: [E.c.x, E.c.y + 0.3, E.c.z - 0.05, 0, -0.1, 0.0, 40, 0.9]});
		if (look.hat) {
			const hg = capGeo(bd, look.hat.kind);
			prop(hg.crown, {color: look.hat.A, A: look.hat.A, B: look.hat.B ?? shade(look.hat.A, 0.75), kind: 17, params: [E.c.x, E.c.y, E.c.z, look.hat.kind === 'beanie' ? 1 : 0]}, 4.0);
			if (hg.brim) prop(hg.brim, {color: shade(look.hat.A, 0.92), side: THREE.DoubleSide}, 3.4);
		}
	}
	private addCurl(R: number, sq: number, ink: string) {
		const pts: THREE.Vector3[] = [];
		for (let i = 0; i <= 40; i++) { const t = i / 40; const ang = t * Math.PI * 2.6; const r = R * 0.3 * (1 - t * 0.6); pts.push(new THREE.Vector3(Math.cos(ang) * r + R * 0.05, R * sq - R * 0.03 + t * R * 0.5 + Math.sin(ang) * r * 0.55, 0)); }
		const curve = new THREE.CatmullRomCurve3(pts);
		const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 72, R * 0.05, 10), new THREE.MeshBasicMaterial({color: ink}));
		this.head.add(tube);
	}
	setFace(f: Partial<Face>) {
		this.face = this.look.hoodieHero ? {...FACE, mouth:'smile', brow:-0.65, ...f} : {...FACE, ...f};
		
		this.redrawFace();
	}
	/** face level of detail: screen px per 1024-design canvas px (set every frame from the camera by the pre-render hook) */
	lod: FaceLod = {px: 1};
	/** ball head outline: analytic band (screen px), driven by updateLod; inkK scales it (1 = original's weight) */
	headU: HeadU = {uInkPx: {value: 0}, uRpx: {value: 0}, uInkC: {value: new THREE.Color('#17132a')}};
	inkK = 1;
	/** r10: full-beard shell geometry (swaps to the dropped-jaw opening while the face gapes) */
	beardGeo: THREE.BufferGeometry | null = null;
	private redrawFace() {
		this.lod.ball = this.ball;
		if (this.beardGeo) {
			const gape = (this.face.jaw ?? 0) > 0.3 && /^(o|open|shout)$/.test(String(this.face.mouth));
			const want = gape ? this.beardGeo.userData.idxJaw : this.beardGeo.userData.idxClosed;
			if (this.beardGeo.getIndex() !== want) this.beardGeo.setIndex(want);
		}
		const L = faceLodOf(this.face, this.lod);
		const key = JSON.stringify(this.face) + '|' + L.lw + (L.ink ? 'i' : 'a');
		if (key === this.lastFace) return;
		this.lastFace = key;
		drawFace(this.fctx, this.face, this.style, this.lod);
		this.ftex.needsUpdate = true;
	}
	/** called by the pipeline before each render: measure the head on screen, redraw the face if its line weight / eye style changes */
	updateLod(cam: THREE.PerspectiveCamera) {
		
		if (!this.root.visible || !this.head.visible) return;
		const d = Math.max(0.05, cam.position.distanceTo(this.head.position));
		const ppm = H / (2 * Math.tan((cam.fov * Math.PI) / 360)) / d / Math.max(0.2, cam.zoom ? 1 / cam.zoom : 1);
		const s = this.head.scale.x;
		const px = this.ball ? (2 * this.headR * s * ppm) / 914 : (0.2 * this.headK * s * ppm) / 1024;
		if (this.ball) { const D = 2 * this.headR * s * ppm; this.headU.uRpx.value = D / 2; this.headU.uInkPx.value = clamp((0.018 * D + 1.5) * this.inkK, 1.5, 24); }
		// quantise so tiny camera moves do not redraw the canvas every frame
		const q = Math.exp(Math.round(Math.log(Math.max(px, 1e-3)) * 8) / 8);
		if (Math.abs(q - this.lod.px) < 1e-6) return;
		this.lod.px = q;
		this.redrawFace();
	}
	/** pose from one clip at time t (loops), optionally blended with a second */
	play(name: string, t: number, name2?: string, t2 = 0, w2 = 0) {
		
		this.shK.value = 1;
		this.lastClip = name; this.lastCaller = (new Error().stack ?? '').split('\n').slice(2, 5).map((l) => l.trim()).join(' < ');
		// a missing clip must never leave the bind pose: fall back to the library idle
		if (!this.clips[name]) { console.warn('[cast] no clip', name, '-> idle'); name = this.clips['Idle_Loop'] ? 'Idle_Loop' : 'Idle_FoldArms_Loop'; }
		// Restoring bind transforms below invalidates Three's previous sample. Re-activate the
		// hero's cached actions so constant tracks are also written on repeated frames.
		if (this.look.hoodieHero) this.mixer.stopAllAction();
		else for (const k in this.actions) this.actions[k].weight = 0;
		// bones a clip does not key must not keep last frame's values (head turn / pelvis offset compounded in sequential renders)
		const bs = Object.values(this.bones) as THREE.Bone[];
		if (!this.bindPose) this.bindPose = bs.map((o) => [o.position.clone(), o.quaternion.clone(), o.scale.clone()]);
		else bs.forEach((o, i) => { const r = this.bindPose![i]; o.position.copy(r[0]); o.quaternion.copy(r[1]); o.scale.copy(r[2]); });
		const act = (n: string, tt: number, w: number) => {
			const clip = this.clips[n];
			if (!clip) { console.warn('no clip', n, this.lib); return; }
			const a = (this.actions[n] ??= this.mixer.clipAction(clip));
			a.enabled = true; a.setEffectiveWeight(w); a.paused = false; a.play();
			const loop = /Loop/.test(n);
			a.time = loop ? ((tt % clip.duration) + clip.duration) % clip.duration : clamp(tt, 0, clip.duration - 0.001);
		};
		act(name, t, 1 - w2);
		if (name2 && w2 > 0) act(name2, t2, w2);
		this.mixer.update(0);
		this.pelvis.position.multiplyScalar(this.hipRatio);
		this.snapped = false;
	}
	dur(name: string) { return this.clips[name]?.duration ?? 1; }
	/** id for the bind-pose log (set by whoever owns the character, e.g. Stage) */
	tag = '';
	/** bind-pose safety (round 5): a placed character must never render in the T-pose. Before every render: if the character is
	 *  visible and both upper arms still sit within 10 deg of the bind pose (arms horizontal), it gets a neutral idle (root, head
	 *  turn and face kept) and the catch is logged with the caller of the last play(). */
	bindGuard() {
		
		if (!this.root.visible || !this.bindPose) return;
		const near = (n: string) => { const b = this.bones[n]; if (!b) return false; const i = Object.keys(this.bones).indexOf(n); const r = this.bindPose![i]; return b.quaternion.angleTo(r[1]) < 0.175; };
		if (!(near('upperarm_l') && near('upperarm_r') && near('lowerarm_l') && near('lowerarm_r'))) return;
		const msg = `[cast] bind pose caught: ${this.tag || this.look.design || this.lib} (last play: ${this.lastClip}) ${this.lastCaller}`;
		if (BIND_LOG.length < 200) BIND_LOG.push(msg);
		console.warn(msg);
		const idle = this.clips['Idle_Loop'] ? 'Idle_Loop' : 'Idle_FoldArms_Loop';
		const keepQ = this.headTurn.clone();
		this.play(idle, 0.4); this.headTurn.copy(keepQ); this.sync(this.head.scale.x / Math.max(1e-6, this.root.scale.y));
	}
	private lastClip = ''; private lastCaller = '';
	/** additive rotation on a bone after play() */
	bend(re: RegExp, x: number, y: number, z: number) {
		
		for (const b of Object.values(this.bones)) if (re.test(b.name)) b.quaternion.multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(x, y, z)));
	}
	place(x: number, y: number, z: number, yaw = 0, s = 1, wide = 1) {
		this.root.position.set(x, y, z); this.root.rotation.set(0, yaw, 0); this.root.scale.set(s * wide, s, s * wide);
		
		this.root.visible = true; this.head.visible = true;
		// the hero's 13-year-old build is selected by scale (timeline places him at 0.84)
		if (this.sets.length > 1) this.setAge(s < (this.look.kidBelow ?? 0.95) ? 1 : 0);
	}
	/** 0 = main build, 1 = kid build (if the look has one) */
	setAge(i: number) {
		if (i === this.age) return; this.age = i;
		this.sets.forEach((s, k) => (s.g.visible = k === Math.min(i, this.sets.length - 1)));
	}
	hide() { this.root.visible = false; this.head.visible = false; }
	/** call after play/place: glue head to the head bone */
	sync(headScale = 1) {
		
		if (!this.ball) {
			// modelled head: turn + scale act on the head bone itself
			if (!this.snapped) { this.snapQ.copy(this.headBone.quaternion); this.snapped = true; }
			this.headBone.quaternion.copy(this.snapQ).multiply(new THREE.Quaternion().setFromEuler(this.headTurn));
			this.headBone.scale.setScalar(headScale);
			this.root.updateMatrixWorld(true);
			const p = new THREE.Vector3(0, 0.1 * this.headK, 0.02 * this.headK).applyMatrix4(this.headBone.matrixWorld);
			this.head.position.copy(p); this.headBone.getWorldQuaternion(this.head.quaternion);
			this.head.scale.setScalar(this.root.scale.y * headScale);
			this.head.updateMatrixWorld(true);
			return;
		}
		this.root.updateMatrixWorld(true);
		const p = new THREE.Vector3(), q = new THREE.Quaternion(), s = new THREE.Vector3();
		this.headBone.matrixWorld.decompose(p, q, s);
		q.multiply(this.headCorr);
		const rs = this.root.scale.y * headScale;
		const up = new THREE.Vector3(0, this.headR * 0.84 * rs, 0).applyQuaternion(q);
		// keep the head mostly upright & facing where the body faces: damp animation tilt
		const bodyQ = this.root.quaternion.clone();
		q.slerp(bodyQ, 0.45);
		q.multiply(new THREE.Quaternion().setFromEuler(this.headTurn));
		// Rotate around the neck so pitched poses and kid scaling do not separate the chin from the body.
		if (this.look.hoodieHero) up.set(0,.207*rs,0).applyQuaternion(q);
		this.head.position.copy(p).add(up);
		this.head.quaternion.copy(q);
		this.head.scale.setScalar(rs);
		this.head.updateMatrixWorld(true);
	}
	private bq(re: RegExp) { return Object.values(this.bones).find((b) => re.test(b.name))!; }
	/** rotate bone so that the direction bone→child points along world dir */
	aim(bone: THREE.Bone, child: THREE.Bone, dir: THREE.Vector3, w = 1) {
		
		this.root.updateMatrixWorld(true);
		const a = new THREE.Vector3(), b = new THREE.Vector3(); bone.getWorldPosition(a); child.getWorldPosition(b);
		const cur = b.sub(a).normalize();
		let q = new THREE.Quaternion().setFromUnitVectors(cur, dir.clone().normalize());
		if (w < 1) q = new THREE.Quaternion().slerp(q, w);
		const wq = new THREE.Quaternion(), pq = new THREE.Quaternion(); bone.getWorldQuaternion(wq); bone.parent!.getWorldQuaternion(pq);
		bone.quaternion.copy(pq.invert().multiply(q.multiply(wq)));
		bone.updateMatrixWorld(true);
	}
	/** point an arm: upper-arm direction and (optional) forearm direction, world space */
	arm(side: 'L' | 'R', up: THREE.Vector3, fore?: THREE.Vector3, w = 1) {
		
		const sfx = side === 'L' ? '(\\.?L|_l)$' : '(\\.?R|_r)$';
		const U = this.bq(new RegExp('(upper_arm|upperarm)' + sfx)), F = this.bq(new RegExp('(forearm|lowerarm)' + sfx)), Hd = this.bq(new RegExp('^(DEF-hand|hand)' + sfx));
		this.aim(U, F, up, w); this.aim(F, Hd, fore ?? up, w);
	}
	leg(side: 'L' | 'R', thigh: THREE.Vector3, shin?: THREE.Vector3, w = 1) {
		
		const sfx = side === 'L' ? '(\\.?L|_l)$' : '(\\.?R|_r)$';
		const U = this.bq(new RegExp('thigh' + sfx)), F = this.bq(new RegExp('(shin|calf)' + sfx)), Ft = this.bq(new RegExp('foot' + sfx));
		this.aim(U, F, thigh, w); this.aim(F, Ft, shin ?? thigh, w);
	}
	/** finger poses: open, relax, fist, grip (ball), point (index out), chalk (pinch). w blends from the clip pose */
	hand(side: 'L' | 'R', pose: 'open' | 'relax' | 'fist' | 'grip' | 'bar' | 'point' | 'chalk' | 'pinky', w = 1) {
		
		const s = side === 'L' ? '_l' : '_r';
		// curl per finger [index, middle, ring, pinky, thumb]; seg = per-joint share (knuckle, middle, tip) — a wrapped grip bends at the knuckle,
		// a claw would bend only the tips
		const curl: Record<string, number[]> = {open: [0, 0, 0, 0, 0.05], relax: [0.35, 0.45, 0.55, 0.65, 0.2], fist: [1.45, 1.5, 1.55, 1.6, 0.9], grip: [0.72, 0.75, 0.8, 0.85, 0.5],
			bar: [1.05, 1.1, 1.15, 1.2, 0.85], point: [0.02, 1.5, 1.55, 1.6, 1.0], chalk: [0.55, 1.45, 1.5, 1.55, 1.1], pinky: [1.45, 1.5, 1.55, 0.0, 1.0]};
		const seg: Record<string, number[]> = {grip: [1.1, 0.8, 0.5], bar: [1.05, 0.9, 0.6], chalk: [0.95, 0.85, 0.55]};
		const c = curl[pose] ?? curl.relax;
		const sg = seg[pose] ?? [0.9, 1.05, 1.05];
		const fingers = ['index', 'middle', 'ring', 'pinky'];
		const sign = side === 'L' ? 1 : -1;
		fingers.forEach((f, i) => {
			for (let k = 1; k <= 3; k++) {
				const b = this.bones[`${f}_0${k}${s}`]; if (!b) continue;
				const kk = pose === 'chalk' && i === 0 ? [1.0, 0.7, 0.35][k - 1] : sg[k - 1];
				const spread = pose === 'pinky' && i === 3 ? -0.22 : (i - 1.5) * 0.04;
				const tgt = new THREE.Quaternion().setFromEuler(new THREE.Euler(c[i] * kk, 0, sign * spread * (k === 1 ? 1 : 0)));
				const rest = new THREE.Quaternion(...(this.restQ(b.name)));
				b.quaternion.slerp(rest.multiply(tgt), w);
			}
		});
		for (let k = 1; k <= 3; k++) {
			const b = this.bones[`thumb_0${k}${s}`]; if (!b) continue;
			// thumb folds across the curled fingers (local X); the old Z swing made it stick out of fists / pointing hands
			const tgt = new THREE.Quaternion().setFromEuler(new THREE.Euler(0.8 * c[4] * (k === 1 ? 0.5 : 1), 0, 0));
			const rest = new THREE.Quaternion(...(this.restQ(b.name)));
			b.quaternion.slerp(rest.multiply(tgt), w);
		}
	}
	private restQ(name: string): [number, number, number, number] {
		const D = ubc(); const bd = D[this.look.base ?? 'male']; const j = bd.joints[bd.idx[name]];
		return [j.r[0], j.r[1], j.r[2], j.r[3]];
	}
	handPos(side: 'L' | 'R' = 'R') { const v = new THREE.Vector3(); (side === 'R' ? this.handR : this.handL).getWorldPosition(v); return v; }
	headPos() { return this.head.position.clone(); }
}
function legsToPelvis(geo: THREE.BufferGeometry, bd: BodyData) {
	const legs = new Set(['thigh_l', 'thigh_r', 'calf_l', 'calf_r'].map((n) => bd.idx[n]).filter((x) => x !== undefined));
	const pel = bd.idx['pelvis']; const si = geo.getAttribute('skinIndex') as THREE.BufferAttribute;
	for (let i = 0; i < si.count; i++) for (let k = 0; k < 4; k++) if (legs.has(si.getComponent(i, k))) si.setComponent(i, k, pel);
	si.needsUpdate = true;
}
function shade(hex: string, k: number) { const c = new THREE.Color(hex); c.multiplyScalar(k); return '#' + c.getHexString(); }
function lighten(hex: string, k: number) { const c = new THREE.Color(hex); const h = {h: 0, s: 0, l: 0}; c.getHSL(h); c.setHSL(h.h, h.s * 0.9, Math.min(0.92, h.l * k + 0.06)); return '#' + c.getHexString(); }

// ---------- cast ----------
export const HERO: Shape = {len: {neck: 1.3}, thick: {neck: 0.66, chest: [0.92, 0.9], spine: [0.86, 0.84], hips: [0.92, 0.92], uarm: 0.9, farm: 0.95, thigh: 0.86, calf: 0.84}, hand: 1.1, foot: 1.0};
export const HERO_KID: Shape = {thick: {neck: 0.6, chest: [0.8, 0.78], spine: [0.76, 0.74], hips: [0.84, 0.84], uarm: 0.7, farm: 0.74, thigh: 0.74, calf: 0.72}, hand: 1.1};
// 13-year-olds: head ~1/5.5 of the height, short neck, shorter limbs and back, narrow shoulders, soft lower face (cast.ts kidHead);
// three distinct silhouettes (timeline places all kids at s 0.8, head 1.1): kidA tall + lanky, kidB short + stocky, kidC girl
export const KID: Shape = {len: {neck: 0.64, spine: 0.97, chest: 0.95, clav: 0.8, uarm: 0.92, farm: 0.92, thigh: 0.96, calf: 0.96},
	thick: {neck: 0.7, chest: [0.8, 0.8], spine: [0.78, 0.82], hips: [0.84, 0.86], uarm: 0.64, farm: 0.68, thigh: 0.72, calf: 0.7, clav: 0.8}, head: 1.5, hand: 1.02, foot: 1.08, kid: 1.25};
export const STOCKY: Shape = {len: {neck: 0.56, spine: 0.84, chest: 0.88, clav: 0.84, uarm: 0.8, farm: 0.8, thigh: 0.78, calf: 0.76},
	thick: {neck: 0.86, chest: [1.0, 1.04], spine: [1.06, 1.12], hips: [1.02, 1.04], uarm: 0.86, farm: 0.84, thigh: 0.98, calf: 0.9, clav: 0.9}, head: 1.58, hand: 1.06, foot: 1.06, kid: 1.35};
export const GIRL: Shape = {len: {neck: 0.66, spine: 0.9, chest: 0.92, clav: 0.8, uarm: 0.88, farm: 0.88, thigh: 0.9, calf: 0.9},
	thick: {neck: 0.78, chest: [0.86, 0.76], spine: [0.84, 0.84], hips: [0.92, 0.92], uarm: 0.74, farm: 0.76, thigh: 0.8, calf: 0.78, clav: 0.86}, head: 1.5, hand: 1.02, foot: 1.02, kid: 1.25};
/** young Shkaf: a tall, broad, heavy 13-year-old (soft belly and limbs, no muscle build), child head */
export const BIGKID: Shape = {len: {neck: 0.56, clav: 0.86, spine: 0.96, chest: 0.96, uarm: 0.9, farm: 0.9, thigh: 0.9, calf: 0.9},
	thick: {neck: 1.02, chest: [1.12, 1.2], spine: [1.34, 1.46], hips: [1.24, 1.26], clav: 0.92, uarm: 1.0, farm: 0.92, thigh: 1.16, calf: 1.02}, head: 1.44, hand: 1.06, foot: 1.12, kid: 1.4};
/** present-day bystanders: young adults, drawn-character head (a notch bigger), softened sculpt */
export const TEEN: Shape = {thick: {neck: 0.85, chest: [0.9, 0.88], spine: [0.86, 0.86], hips: [0.92, 0.92], uarm: 0.8, farm: 0.84, thigh: 0.84, calf: 0.82}, head: 1.16};
export const WOMAN: Shape = {len: {neck: 0.95}, thick: {neck: 0.85, chest: [0.86, 0.84], spine: [0.84, 0.84], hips: [0.94, 0.94], uarm: 0.8, farm: 0.82, thigh: 0.86, calf: 0.82}, head: 1.16};
/** drawn-character faces: kids = young (no creases, round cheeks, big irises, small nose); adults get nose / cheek structure */
// round 6: ref-sized eyes (about 12 % of the head width each, iris filling most of the opening), brows a notch lighter
export const KIDFACE: Partial<FaceStyle> = {eyeW: 64, eyeH: 46, browThick: 1.45, browLen: 0.95, browArch: 0.35, lowerLid: 0.4, nose: 0.75, mouthScale: 1.7, mouthW: 0.9, irisSize: 1.0, young: true, cheek: 0.3, inkW: 0.78, inkH: 0.9};
export const ADULTFACE: Partial<FaceStyle> = {browThick: 1.6, eyeW: 62, eyeH: 42, nose: 1.15, cheekLines: 0.6, irisSize: 0.95, inkW: 0.8, inkH: 0.9};
export const LOOKS: Record<string, Look> = {
	you: {hoodieHero:true, ball:true, headR:.235, ink:'#210f19', skin:'#fae6e8', skinShade:'#e5b7ca', joint:'#dfbdc3',
		top:'#db3034', bottom:'#403442', shoes:'#cb2933', hair:'#83352e', shape:HERO, kidShape:HERO_KID,
		outfit:{top:'hoodie', hood:true, topA:'#db3034', topB:'#fff4ef', topC:'#ac212a', bottom:'pants', botHem:0.012, botA:'#403442',
			shoes:'sneaker', shoeA:'#cb2933', shoeB:'#fff4ef', shoeC:'#fff4ef', socks:'#fff4ef'}},
	giant: {skin: '#e9a274', skinShade: '#b56f4a', joint: '#c98556', top: '#c22f2a', bottom: '#1e1f2e', shoes: '#f4f1ea', hair: '#7c2c14', hairStyle: 'flattop', beard: '#8a3216', beardStyle: 'full', headR: 0.21, design: 'shkafAdult',
		shape: {len: {neck: 0.8, clav: 1.2}, thick: {neck: 1.5, chest: [1.38, 1.3], spine: [1.32, 1.36], hips: [1.15, 1.2], clav: 1.3, uarm: 1.5, farm: 1.38, thigh: 1.32, calf: 1.28}, head: 0.94, hand: 1.22, foot: 1.1},
		face: {iris: '#3d6a8a', irisLight: '#8ab8d0', brow: '#6a220e', browThick: 1.75, browLen: 1.1, browArch: 0.1, eyeW: 60, eyeH: 40, mouthW: 1.05, nose: 1.35, cheekLines: 0.9, inkW: 0.8, inkH: 0.9},
		outfit: {top: 'jersey', topA: '#c22f2a', topB: '#f4f1ea', bottom: 'shorts', botA: '#1e1f2e', botB: '#c22f2a', shoes: 'sneaker', shoeA: '#f4f1ea', shoeB: '#c22f2a', shoeC: '#ffffff', socks: '#f4f1ea', bands: '#f4f1ea', bandB: '#c22f2a'}},
	teen: {skin: '#f0b48a', skinShade: '#c98060', joint: '#c98556', top: '#b8342c', bottom: '#23243a', shoes: '#f4f1ea', hair: '#8a3418', hairStyle: 'flattop', headR: 0.24, design: 'shkafKid',
		shape: BIGKID, soft: 1, belly: 0.9,
		face: {...KIDFACE, iris: '#3d6a8a', irisLight: '#8ab8d0', brow: '#7a2a12', browThick: 1.55, browArch: 0.25, freckles: true, eyeW: 66, eyeH: 48, cheek: 0.45, mouthScale: 1.75},
		// red jersey cut as a loose short-sleeve tee: a soft big kid, not a bare-armed bodybuilder (still the future giant's colours)
		outfit: {top: 'tee', topA: '#b8342c', topB: '#efe6d6', topC: '#efe6d6', sleeve: 0.17, hem: -0.06, neck: 0.66, bottom: 'shorts', botA: '#23243a', botB: '#b8342c', shoes: 'sneaker', shoeA: '#efe9dc', shoeB: '#b8342c', socks: '#efe9dc'}},
	// flashback kids (overcast, muted)
	kidA: {skin: '#efc29c', skinShade: '#c48c6c', joint: '', top: '#4f7f7a', bottom: '#3b4660', shoes: '#e8e2d4', hair: '#2a2230', hairShell: 'mop', hairStyle: 'mop', shape: KID, soft: 0.9, design: 'kidA',
		backpack: {A: '#a8563a', B: '#3a2a2e'},
		face: {...KIDFACE, iris: '#3a3446', irisLight: '#7a7090'},
		outfit: {top: 'hoodie', topA: '#4f7f7a', topB: '#e2d8c2', topC: '#d9cfb6', stripes: 1, bottom: 'jeans', botA: '#3b4660', botB: '#c9a46a', shoes: 'sneaker', shoeA: '#e8e2d4', shoeB: '#a8483a', shoeC: '#f4efe4'},
		alts: [{base: 'female', shape: WOMAN, skin: '#e8b48c', hair: '#1c1a22', hairShell: 'bob', design: 'adultF', backpack: undefined, soft: 0.8, face: {...ADULTFACE, iris: '#2a2030', lashes: 3, cheekLines: 0.2}, outfit: {top: 'hoodie', topA: '#8a3c4a', topB: '#ffffff', topC: '#d9b0b0', stripes: 1, bottom: 'pants', botA: '#2b2d42', shoeA: '#2b2d42', shoeB: '#ffffff', hood: true}}]},
	kidB: {skin: '#c98d62', skinShade: '#9a603e', joint: '', top: '#c99a3a', bottom: '#5a6a4a', shoes: '#333', hair: '#1c1a22', hairShell: 'cap', hairStyle: 'buzz', shape: STOCKY, soft: 1, design: 'kidB',
		hat: {kind: 'cap', A: '#9a3e36', B: '#e6dcc4'},
		face: {...KIDFACE, iris: '#2a1c16', irisLight: '#6a4a3a'},
		outfit: {top: 'tee', topA: '#c99a3a', topB: '#ece2c8', topC: '#ffffff', stripes: 22, bottom: 'shorts', botA: '#5a6a4a', botB: '#c99a3a', botHem: 0.03, shoes: 'sneaker', shoeA: '#3a3a48', shoeB: '#ece2c8', socks: '#ece2c8'},
		alts: [{skin: '#f3d0b0', hair: '#b5532a', hairShell: 'mop', hat: undefined, design: 'adultMmop', shape: TEEN, soft: 0.8, face: {...ADULTFACE, freckles: true, iris: '#3a6a3a'}, outfit: {top: 'tee', topA: '#ece6d8', topB: '#3a5a8a', stripes: 18, print: 0, bottom: 'shorts', botA: '#4a6a3a', botB: '#ffffff', shoeA: '#2a5a98'}}]},
	kidC: {skin: '#f3d0b0', skinShade: '#c99a7a', joint: '', top: '#ece8e0', bottom: '#4a4f72', shoes: '#2a2a33', hair: '#8a3f24', hairShell: 'swept', hairStyle: 'bun', ponytail: undefined, base: 'female', shape: GIRL, soft: 0.8, design: 'kidC',
		face: {...KIDFACE, iris: '#4a6a3a', irisLight: '#9ab08a', lashes: 3},
		// school uniform: navy-plum blazer over a white blouse, plaid pleated skirt, white socks
		outfit: {top: 'cardigan', topA: '#3e3f63', topB: '#2e2f4a', topC: '#d8c890', under: '#ece8e0', hem: -0.12, bottom: 'skirt', botA: '#4a4f72', botB: '#7a3a4a', botC: '#c9b98a', plaid: true, shoes: 'sneaker', shoeA: '#2a2a33', shoeB: '#ece8e0', socks: '#efeae0'},
		alts: [{skin: '#a86f4a', hair: '#17131c', hairShell: 'swept', ponytail: undefined, bun: 'back', bunR: 0.04, design: 'adultFbun', shape: WOMAN, soft: 0.8, face: {...ADULTFACE, iris: '#2a1a14', lashes: 3, cheekLines: 0.2}, outfit: {top: 'tee', topA: '#d8a830', topB: '#ffffff', print: 1, topC: '#b8485a', bottom: 'skirt', botA: '#3a6a5a', plaid: false, shoeA: '#b8485a'}}]},
	granny: {skin: '#f0c9a8', skinShade: '#c9997a', joint: '', top: '#9a6a92', bottom: '#5a4a6a', shoes: '#333', hair: '#d6d6e2', hairHi: '#f6f6fb', hairShell: 'swept', hairStyle: 'bun', bun: 'top', bunR: 0.046, base: 'female', soft: 0.9, design: 'granny',
		shawl: {A: '#b88a4a', B: '#8a5a32', stripes: 0}, apron: {A: '#e8dcc4', B: '#a8564a', C: '#d8c8aa'},
		shape: {len: {neck: 0.85, spine: 0.94}, thick: {chest: [1.08, 1.12], spine: [1.14, 1.2], hips: [1.15, 1.12], uarm: 1.05, farm: 0.98, thigh: 1.05}, head: 1.06},
		face: {iris: '#5a4a6a', wrinkles: true, glasses: true, brow: '#a9a9b8', browThick: 0.8, lashes: 1, nose: 1.2, cheekLines: 0.5},
		outfit: {top: 'cardigan', topA: '#9a6a92', topB: '#7e4e78', topC: '#f4e6c8', under: '#f0e8d8', bottom: 'longskirt', botA: '#5a4a6a', shoes: 'flat', shoeA: '#3a3040'}},
	// present-day court crowd (young adults; warm sunset light)
	crowd1: {skin: '#e8b48c', skinShade: '#c48a64', joint: '', top: '#7a3540', bottom: '#2b2d42', shoes: '#eee', hair: '#3a2a22', hairShell: 'cap', hairStyle: 'mop', shape: TEEN, soft: 0.8, design: 'adultM',
		hat: {kind: 'beanie', A: '#c9963a'}, face: {...ADULTFACE, iris: '#3a2a22'},
		outfit: {top: 'hoodie', topA: '#7a3540', topB: '#efe6d8', topC: '#c98a6a', stripes: 0, bottom: 'jeans', botA: '#2b3550', shoes: 'sneaker', shoeA: '#f4f1ea', shoeB: '#7a3540'},
		alts: [{hair: '#d8b34a', hairShell: 'mop', hat: undefined, design: 'adultMmop', skin: '#f2d2b6', outfit: {top: 'hoodie', topA: '#7f8696', topB: '#f4f1ea', topC: '#c9ccd6', stripes: 1, bottom: 'jeans', botA: '#1e2238', shoeA: '#b8382f'}}]},
	crowd2: {skin: '#a86f4a', skinShade: '#7a4a2e', joint: '', top: '#3f7a78', bottom: '#3d405b', shoes: '#eee', hair: '#17131c', hairShell: 'cap', hairStyle: 'buzz', shape: TEEN, soft: 0.8, design: 'adultMspiky',
		face: {...ADULTFACE, iris: '#2a1a14'}, outfit: {top: 'tee', topA: '#3f7a78', topB: '#e8dcc0', stripes: 16, bottom: 'pants', botA: '#3d405b', shoes: 'sneaker', shoeA: '#ffffff', shoeB: '#3f7a78'}},
	crowd3: {skin: '#f2d2b6', skinShade: '#c9a284', joint: '', top: '#e9e4d8', bottom: '#5b6b8a', shoes: '#b8382f', hair: '#d2a84a', hairShell: 'bob', hairStyle: 'long', base: 'female', shape: WOMAN, soft: 0.7, design: 'adultF',
		face: {...ADULTFACE, iris: '#3a6a9a', lashes: 3, cheekLines: 0.2}, outfit: {top: 'tee', topA: '#e9e4d8', topB: '#b8485a', chest: 1, bottom: 'jeans', botA: '#5b6b8a', shoes: 'sneaker', shoeA: '#b8382f', shoeB: '#ffffff'}},
	crowd4: {skin: '#d9a078', skinShade: '#a8704e', joint: '', top: '#c0603a', bottom: '#2b2d42', shoes: '#eee', hair: '#5a2f1c', hairShell: 'mop', hairStyle: 'mop', shape: TEEN, soft: 0.8, design: 'adultMmop',
		scarf: {A: '#d8c49a', B: '#8a4a3a', stripes: 30}, face: {...ADULTFACE},
		outfit: {top: 'hoodie', topA: '#c0603a', topB: '#2a2a33', topC: '#e8d8b8', hood: false, bottom: 'shorts', botA: '#2b2d42', botB: '#c0603a', shoes: 'sneaker', shoeA: '#2b2d42', shoeB: '#c0603a', socks: '#ffffff'}},
};
export {lerp};
