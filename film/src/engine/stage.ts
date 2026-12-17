import * as THREE from 'three';
import {Assets, Pipeline, prop, toon, toonify, noOutline, gradientMap, W, H, V, clamp} from './core';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
import {delayRender, continueRender, getInputProps} from 'remotion';
import {Char, LOOKS, hullMaterial} from './char';
import {Overlay} from './overlay';
import {paintSky, azOf, SkyMood, SKY_E0, SKY_VERT, SKY_FRAG, skyAz} from './sets/sky';
import {SHOT_LIGHTS, MOOD_DEFAULT, keyDir, LightPreset, ShotLightName, GoboKind} from './sets/lights';
import {Foreground, FgKind, FgOpts} from './sets/fg';
import {buildCity, cityMats, skylineRing} from './sets/city';
import {dressYard, dressRoof, dressFacade, dressRoom, loadSetAssets} from './sets/dress';
import {Net, cutHoop, HoopRig} from './sets/net';
import {Motes} from './sets/motes';
import {Wet} from './sets/wet';
import {CEL, MOODS} from './core';
export {NET_LEN, NET_ROWS, NET_LOOPS} from './sets/net';
export {SHOT_LIGHTS, MOOD_DEFAULT} from './sets/lights';
export type {ShotLightName, LightPreset, GoboKind} from './sets/lights';
export type {FgKind, FgOpts} from './sets/fg';
export type {NetParams} from './sets/net';

/** sun offsets from the focus per mood (sunset: low from behind-left so shadows rake across the court) */
const SUN = {sunset: V(-30, 17, -44), overcast: V(22, 40, -18), day: V(26, 44, -20)};
/** per-mood distance haze (scene fog) colours, matched to the painted horizons */
export const FOG = {sunset: '#e9b2a4', overcast: '#c4cadb', day: '#d2e5f5'};

export type Light = 'sunset' | 'overcast' | 'day' | 'room';
export const HOOP_Z = 12.45;      // rim centre on the court's long axis (filled from the model at build time)
export const RIM_Y = 3.05;
export const BLD = {x: 0, z: 27.5, floors: 12, floorH: 3.016, h: 36.2, depth: 5.8, width: 10.3};
export const ROOM = {x: 400, z: 0};

// r4: darker shadows (gamma toward 1 in core MOODS) and a lower exposure: the reviewer measured V 0.573 / p10 0.514 (bar 0.48-0.52 / ~0.40)
export const FILM_GRADE = {expo: 0.62, sat: 1.03, lift: 0.02, setSat: 0.8};
export class Stage {
	scene = new THREE.Scene();
	cam = new THREE.PerspectiveCamera(35, W / H, 0.1, 1500);
	pipe: Pipeline; ov: Overlay; a: Assets;
	sun = new THREE.DirectionalLight(0xffffff, 3);
	/** far shadow cascade: zero intensity, only its shadow map is read where the camera-fitted near map of `sun` ends (core.ts DIR_EXTRA) */
	sunFar = new THREE.DirectionalLight(0xffffff, 0);
	/** warm practical pool on the bedroom wall (casts the hero's shadow onto the marks wall) */
	roomSpot = new THREE.SpotLight(0xffb468, 0, 7, 0.42, 0.55, 1.1);
	motes = new Motes(3000);
	/** planar reflections for the flashback puddles */
	wet = new Wet();
	/** r5: foreground framing elements (fence mesh, branches, lamp post, laundry, bench, car hood), placed per frame relative to the camera */
	fg!: Foreground;
	/** put a foreground element in front of the camera for this frame (resolved in draw(), after the shot's camera is set) */
	foreground(kind: FgKind, o: FgOpts = {}) { this.fg.add(kind, o); }
	private lookDist = 15;
	private goboReq: GoboOpts | null = null;
	/** opt-in per frame: window-blind light pattern on the key light. Default: on in the room, off outside. Pass {on: false} to switch off. */
	gobo(o: GoboOpts) { this.goboReq = {...(this.goboReq ?? {}), ...o}; }
	amb = new THREE.HemisphereLight(0xffffff, 0x444466, 1);
	roomLight = new THREE.PointLight(0xffd9a0, 0, 12, 1.6);
	sky!: THREE.Mesh; skyMat!: THREE.ShaderMaterial;
	chars: Record<string, Char> = {};
	ball!: THREE.Group; ballSpin = new THREE.Group();
	yard = new THREE.Group(); room = new THREE.Group();
	/** rope net on the main hoop (see review/net_api.md); hoop = the hoop cut out of the court mesh (null if the court model is missing) */
	net!: Net; hoop: HoopRig | null = null; hoopTop = new THREE.Group(); private netFar: Net[] = [];
	pigeon!: THREE.Group; pigeonMixer?: THREE.AnimationMixer; pigeonClips: Record<string, THREE.AnimationClip> = {};
	wcan!: THREE.Group;
	marks!: THREE.Mesh; marksCtx!: CanvasRenderingContext2D; marksTex!: THREE.CanvasTexture;
	ground!: THREE.Mesh;
	rimPos = V(0, RIM_Y, HOOP_Z);
	sign = new THREE.Group(); signCtx!: CanvasRenderingContext2D; signTex!: THREE.CanvasTexture; private signKey = '';
	setSign(text: string, pos: THREE.Vector3, yaw = 0, sc = 1) {
		this.sign.visible = true; this.sign.position.copy(pos); this.sign.rotation.set(0, yaw, 0); this.sign.scale.setScalar(sc);
		if (text === this.signKey) return; this.signKey = text; const c = this.signCtx; c.fillStyle = '#fff7e6'; c.fillRect(0, 0, 768, 256); c.fillStyle = '#1b1730'; c.font = '900 150px Montserrat'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(text, 384, 136); this.signTex.needsUpdate = true;
	}
	extras: Record<string, THREE.Object3D> = {};
	/** materials whose lit-window emission follows the mood (0 by day, on at sunset) */
	emissive: THREE.MeshToonMaterial[] = [];
	nearBld: THREE.Object3D[] = [];
	private lastDraw = -1; private dressed = false;
	constructor(canvas: HTMLCanvasElement, ovCanvas: HTMLCanvasElement, a: Assets) {
		this.a = a;
		this.pipe = new Pipeline(canvas);
		this.ov = new Overlay(ovCanvas);
		this.buildLights(); this.buildSky(); this.buildYard(); this.buildRoom(); this.buildCast();
		this.fg = new Foreground(this.scene, a);
		// set dressing uses extra models (public/sets/*.glb) loaded here; the frame is held until they are in, then redrawn
		const h = delayRender('set dressing', {timeoutInMilliseconds: 900000, retries: 2});
		loadSetAssets().then((x) => {
			try { dressYard(this, x); dressFacade(this, x); dressRoof(this, x); dressRoom(this, x); } catch (e) { console.error('DRESS FAIL', e); }
			this.dressed = true;
			if (this.lastDraw >= 0) this.draw(this.lastDraw);
			continueRender(h);
		}).catch((e) => { console.error('SET ASSETS FAIL', e); continueRender(h); });
	}
	// ---------- lights / sky ----------
	private buildLights() {
		const s = this.sun;
		s.castShadow = true; s.shadow.mapSize.set(4096, 4096); s.shadow.bias = -0.0006; s.shadow.normalBias = 0.03;
		const c = s.shadow.camera; c.near = 1; c.far = 260; c.left = -34; c.right = 34; c.top = 34; c.bottom = -34;
		this.scene.add(s, s.target, this.amb, this.roomLight);
		const f = this.sunFar; f.castShadow = true; f.shadow.mapSize.set(2048, 2048); f.shadow.bias = -0.0004; f.shadow.normalBias = 0.05;
		this.scene.add(f, f.target);
		const sp = this.roomSpot; sp.castShadow = true; sp.shadow.mapSize.set(2048, 2048); sp.shadow.bias = -0.0004; sp.shadow.normalBias = 0.02; sp.shadow.camera.near = 0.3;
		sp.position.set(ROOM.x - 0.5, 2.35, 1.6); sp.target.position.set(ROOM.x + 0.05, 1.45, -1.6); this.scene.add(sp, sp.target);
		this.scene.add(this.motes.points);
	}
	private buildSky() {
		// painted equirect sky (sets/sky.ts): smooth gradients, shaped cumulus, sun glow and shafts, dithered — no posterising
		this.skyMat = new THREE.ShaderMaterial({
			side: THREE.BackSide, depthWrite: false,
			uniforms: {map: {value: null}, tint: {value: new THREE.Color(1, 1, 1)}, lift: {value: 0}, e0: {value: SKY_E0}, rot: {value: 0}},
			vertexShader: SKY_VERT, fragmentShader: SKY_FRAG,
		});
		this.sky = new THREE.Mesh(new THREE.SphereGeometry(900, 64, 32), this.skyMat);
		this.sky.layers.set(1); this.sky.frustumCulled = false;
		this.scene.add(this.sky);
	}
	mood: Light = 'sunset';
	light(kind: Light, focus = V(0, 0, 8)) {
		this.mood = kind;
		const s = this.sun, p = this.pipe.post;
		this.roomLight.intensity = 0; this.roomSpot.intensity = 0; this.sky.visible = true; this.yard.visible = kind !== 'room'; this.room.visible = kind === 'room';
		this.scene.fog = null;
		const u = this.skyMat.uniforms; u.tint.value.set(1, 1, 1); u.lift.value = 0;
		const sky = (m: SkyMood, off: THREE.Vector3, el: number) => { u.map.value = paintSky(m, azOf(off), el); };
		const emi = (k: number) => { for (const m of this.emissive) m.emissiveIntensity = k; };
		if (kind === 'sunset') {
			const off = SUN.sunset; s.color.set('#ffbf86'); s.intensity = 3.6; s.position.copy(focus).add(off); this.amb.color.set('#a6a2d2'); this.amb.groundColor.set('#6e6488'); this.amb.intensity = 1.6;
			sky('sunset', off, 0.1);
			p.tint.set(1.02, 0.99, 0.98); p.sat = 1.0;
			this.scene.fog = new THREE.Fog(FOG.sunset, 70, 650); emi(0.9);
		} else if (kind === 'overcast') {
			const off = SUN.overcast; s.color.set('#dfe8f8'); s.intensity = 2.5; s.position.copy(focus).add(off); this.amb.color.set('#c2cce0'); this.amb.groundColor.set('#5a6276'); this.amb.intensity = 1.45;
			sky('overcast', off, 0.6);
			p.tint.set(0.96, 0.98, 1.04); p.sat = 0.92;
			this.scene.fog = new THREE.Fog(FOG.overcast, 45, 470); emi(0.0);
		} else if (kind === 'day') {
			const off = SUN.day; s.color.set('#fff3d6'); s.intensity = 3.2; s.position.copy(focus).add(off); this.amb.color.set('#bcd6ff'); this.amb.groundColor.set('#5c6a8c'); this.amb.intensity = 1.5;
			sky('day', off, 0.75);
			p.tint.set(1, 1, 1); p.sat = 1.05;
			this.scene.fog = new THREE.Fog(FOG.day, 90, 800); emi(0.0);
		} else {
			s.color.set('#ffb070'); s.intensity = 1.5; s.position.copy(focus).add(V(6, 9, 7)); this.amb.color.set('#8d86c8'); this.amb.groundColor.set('#3a3050'); this.amb.intensity = 1.5;
			this.roomLight.intensity = 9; this.roomLight.position.set(ROOM.x - 0.4, 2.0, ROOM.z + 0.9); this.roomLight.color.set('#ffb070');
			this.amb.intensity = 0.95; this.amb.color.set('#7f9ec0'); this.amb.groundColor.set('#2c3040');
			this.roomSpot.intensity = 26;
			this.sky.visible = false; p.tint.set(1.05, 0.97, 0.94); p.sat = 1.1;
		}
		if (this.extras.puddles) this.extras.puddles.visible = kind === 'overcast';
		s.target.position.copy(focus); s.target.updateMatrixWorld();
		this.focus.copy(focus); this.shotReq = null; this.snapLight();
	}
	// ---------- r5: per-shot lighting presets (sets/lights.ts) ----------
	private focus = V(0, 0, 8);
	private shotReq: (LightPreset & {name: string}) | null = null;
	private snap: number[] = [];
	private snapLight() { const s = this.sun; this.snap = [...s.position.toArray(), ...s.target.position.toArray(), s.color.r, s.color.g, s.color.b, s.intensity]; }
	private lightTouched() { const s = this.sun; const n = [...s.position.toArray(), ...s.target.position.toArray(), s.color.r, s.color.g, s.color.b, s.intensity]; return n.some((v, i) => Math.abs(v - this.snap[i]) > 1e-5); }
	/** designed light for this shot in one line (see SHOT_LIGHTS in sets/lights.ts); overrides are optional. Switches the mood if needed.
	 *  The key direction is resolved at draw time from the frame's camera (az camera-relative unless world: true). */
	lightShot(name: ShotLightName, o: Partial<LightPreset> & {focus?: THREE.Vector3} = {}) {
		const base = SHOT_LIGHTS[name] as LightPreset;
		const {focus, ...ov} = o;
		const p = {...base, ...ov, name} as LightPreset & {name: string};
		if (this.mood !== p.mood || focus) this.light(p.mood, focus ?? this.focus);
		this.shotReq = p;
	}
	/** the preset used for the last drawn frame (debug / QA) */
	lastPreset = '';
	private applyPreset() {
		let p = this.shotReq; const explicit = !!p;
		if (!p) { const n = MOOD_DEFAULT[this.mood]; p = {...(SHOT_LIGHTS[n] as LightPreset), name: n}; }
		this.lastPreset = p.name + (explicit ? '' : ' (default)');
		const s = this.sun, post = this.pipe.post;
		const room = this.mood === 'room';
		// a shot that placed the key itself keeps it (room keys, inserts); explicit presets still win outdoors
		const manual = this.lightTouched() && !(explicit && !room);
		if (!room && !manual) {
			const d = keyDir(p, this.cam);
			s.position.copy(this.focus).addScaledVector(d, 60); s.target.position.copy(this.focus); s.target.updateMatrixWorld();
			s.color.set(p.key); s.intensity = p.k;
			this.amb.color.set(p.amb); this.amb.groundColor.set(p.ambG); this.amb.intensity = p.ambK;
			// the painted sun glow / cloud rims of the sky dome follow the key
			const pa = skyAz[this.mood as SkyMood];
			if (pa !== undefined) this.skyMat.uniforms.rot.value = (azOf(d) - pa) / (Math.PI * 2);
		} else this.skyMat.uniforms.rot.value = 0;
		if (room && explicit) {
			s.color.set(p.key); s.intensity = p.k * (this.lightTouched() ? 1 : 1);
			if (p.lamp !== undefined) this.roomLight.intensity = p.lamp;
			if (p.spot !== undefined) this.roomSpot.intensity = p.spot;
			this.amb.color.set(p.amb); this.amb.groundColor.set(p.ambG); this.amb.intensity = p.ambK;
		}
		// rim / atmosphere / grade only where the shot left the per-frame default
		if (post.rim < 0 && p.rimK !== undefined) post.rim = p.rimK;
		if (!post.rimColor && p.rim) post.rimColor = new THREE.Color(p.rim);
		if (post.haze < 0 && p.haze !== undefined) post.haze = p.haze;
		if (!post.hazeColor && p.hazeColor) post.hazeColor = new THREE.Color(p.hazeColor);
		if (post.shafts < 0 && p.shafts !== undefined) post.shafts = p.shafts;
		if (post.bloom < 0 && p.bloom !== undefined) post.bloom = p.bloom;
		if ((post.fogH ?? -1) < 0 && p.fogH !== undefined) post.fogH = p.fogH;
		if ((post.setSat ?? -1) < 0 && p.setSat !== undefined) post.setSat = p.setSat;
		if ((post.motes ?? -1) < 0 && p.motes !== undefined) post.motes = p.motes;
		if ((post.ao ?? -1) < 0 && p.ao !== undefined) post.ao = p.ao;
		if (p.expo !== undefined) post.expo = (post.expo ?? 1) * p.expo;
		if (p.split !== undefined) post.split = (post.split ?? 1) * p.split;
		if (p.vig !== undefined) post.vig = p.vig;
		// r2 film grade (Echo Kai): the overcast/day moods measured V 0.64 / S 0.22 against the 0.50 / 0.28 bar -> darker, richer
		post.expo = (post.expo ?? 1) * FILM_GRADE.expo; post.gradeSat = (post.gradeSat ?? 1) * FILM_GRADE.sat;
		if ((post.setLift ?? -1) < 0) post.setLift = FILM_GRADE.lift;
		post.setSat = Math.max((post.setSat ?? -1) < 0 ? 0.6 : post.setSat!, FILM_GRADE.setSat);
		// gobo: the shot's own st.gobo() wins; otherwise the preset's
		if (p.gobo && p.gobo !== 'none' && !this.goboReq) this.goboReq = {on: true, kind: p.gobo, k: p.goboK, scale: p.goboScale, floor: p.goboFloor, radius: p.goboR};
		else if (p.gobo === 'none' && !this.goboReq) this.goboReq = {on: false};
		else if (this.goboReq && !this.goboReq.kind && p.gobo && p.gobo !== 'none' && !room) this.goboReq.kind = p.gobo;
	}
	// ---------- yard ----------
	private buildYard() {
		const a = this.a, y = this.yard; this.scene.add(y);
		const asph = a.tex.asphalt.clone(); asph.needsUpdate = true; asph.repeat.set(60, 60);
		asph.repeat.set(170, 170);
		const g = (this.ground = new THREE.Mesh(new THREE.PlaneGeometry(1700, 1700), toon('#8f8aa0', {map: asph})));
		g.rotation.x = -Math.PI / 2; g.position.y = -0.02; g.receiveShadow = true; y.add(g);
		const court = prop(a, 'court'); y.add(court); this.extras.court = court; court.updateMatrixWorld(true);
		const hit = new THREE.Raycaster(V(2.5, 10, 3), V(0, -1, 0)).intersectObject(court, true)[0]; const top = hit ? hit.point.y : 0; court.position.y = -top; this.rimPos.set(0, 3.06 - top, HOOP_Z);
		this.buildHoop(court);
		// ledges on the tower facade (floor 5: granny's flowers, floor 9: pigeon)
		const fz = BLD.z - BLD.depth / 2;
		const led = (x: number, yy: number, w: number, d: number) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, 0.14, d), toon('#c9b8a6')); m.position.set(x, yy - 0.07, fz - d / 2 + 0.05); m.castShadow = m.receiveShadow = true; y.add(m); return m; };
		this.extras.ledge5 = led(3.3, 4 * BLD.floorH, 2.6, 1.2); this.extras.ledge9 = led(-3.2, 8 * BLD.floorH, 1.6, 0.6);
		for (const dx of [-0.95, 0.95]) { const pl = prop(a, 'plant', {h: 0.55}); pl.position.set(3.3 + dx, 4 * BLD.floorH, fz - 0.95); y.add(pl); }
		// balcony railing, laundry, window dressing: sets/dress.ts (dressFacade)
		// sign board (text set per shot)
		const sc = document.createElement('canvas'); sc.width = 768; sc.height = 256; this.signCtx = sc.getContext('2d')!; this.signTex = new THREE.CanvasTexture(sc); this.signTex.colorSpace = THREE.SRGBColorSpace; this.signTex.anisotropy = 8;
		const sb = new THREE.Mesh(new THREE.BoxGeometry(2.3, 0.82, 0.08), toon('#2a2540')); const sf = new THREE.Mesh(new THREE.PlaneGeometry(2.1, 0.7), new THREE.MeshBasicMaterial({map: this.signTex})); sf.position.z = 0.045; sf.layers.set(1);
		this.sign.add(sb, sf); this.scene.add(this.sign);
		// main tower: two brick apartment blocks stacked → 12 floors
		for (let i = 0; i < 2; i++) { const b = prop(a, 'apt_brick'); b.position.set(BLD.x, i * 18.1, BLD.z); b.rotation.y = Math.PI; y.add(b); }
		const roof = new THREE.Mesh(new THREE.BoxGeometry(BLD.width + 0.5, 0.5, BLD.depth + 0.5), toon('#6d6478')); roof.position.set(BLD.x, BLD.h + 0.25, BLD.z); roof.castShadow = roof.receiveShadow = true; y.add(roof); this.extras.roof = roof;
		const par = new THREE.Mesh(new THREE.BoxGeometry(BLD.width + 0.5, 0.7, 0.4), toon('#8a7f96')); par.position.set(BLD.x, BLD.h + 0.85, BLD.z - BLD.depth / 2 - 0.05); par.castShadow = true; y.add(par); this.extras.parapet = par;
		// roof furniture (tank, bulkhead, vents…) is added by sets/dress.ts
		// neighbourhood: hand-placed models right around the court…
		const K = (n: string, x: number, z: number, h: number, yaw: number, col?: string) => { const b = prop(a, n, {h, toon: {sat: 0.95, recolor: col ? {_defaultMat: col} : undefined}}); b.position.set(x, 0, z); b.rotation.y = yaw; y.add(b); this.nearBld.push(b); return b; };
		K('bld_q', -24, 20, 19, Math.PI / 2); K('bld_q', 25, 14, 16, -Math.PI / 2);
		K('bld_a', -27, -4, 15, Math.PI / 2, '#d8b9a0'); K('bld_b', 26, -6, 21, -Math.PI / 2, '#b9c4dc'); K('bld_e', -26, -24, 17, Math.PI / 2, '#c9b3d6');
		K('bld_d', 0, -34, 14, 0, '#e2c79a'); K('bld_c', 24, -27, 18, -Math.PI / 2, '#a8c4b8'); K('bld_a', -16, -36, 12, 0, '#c4cfe0'); K('bld_e', 17, -37, 20, 0, '#d9a8a0');
		K('bld_k', 19, 31, 16, Math.PI); K('bld_k', -19, 33, 13, Math.PI);
		// r3: the low sunset sun comes from -x/-z; blocks on that side would drown the whole court in shade. They keep their own
		// light/shadow sides (N.L) but do not cast onto the court; the court gets its long shadows from trees, fence, hoop, poles and people.
		// r5: the key now turns per shot (sets/lights.ts), so no surrounding block may drown the court; they keep their own lit / shade sides
		for (const b of this.nearBld) b.traverse((o) => { o.castShadow = false; });
		// …then procedural street blocks (sets/city.ts) out to ~300 m and painted skyline rings that close the horizon
		{
			y.updateMatrixWorld(true);
			const keep: number[][] = [[-31, -44, 31, 40]];
			for (const b of this.nearBld) { const bb = new THREE.Box3().setFromObject(b); keep.push([bb.min.x - 1, bb.min.z - 1, bb.max.x + 1, bb.max.z + 1]); }
			y.add(buildCity(keep));
			this.emissive.push(...cityMats().emissive);
			y.add(skylineRing(330, 95, 3, '#6f6a8a', 0.18), skylineRing(470, 150, 4, '#7d7a98', 0.1));
		}
		// fence around the court
		const fw = 3.55;
		for (let i = 0; i < 9; i++) for (const sx of [-1, 1]) { const f = prop(a, 'fence', {toon: {sat: 1}}); f.position.set(sx * 9.4, 0, -14.2 + i * fw); f.rotation.y = Math.PI / 2; y.add(f); }
		for (let i = 0; i < 5; i++) { const f = prop(a, 'fence'); f.position.set(-7.1 + i * fw, 0, -16.4); y.add(f); }
		// trees, lamps, benches
		const trees = ['NormalTree_1', 'NormalTree_2', 'NormalTree_3', 'NormalTree_4', 'NormalTree_5'];
		[[-13, 6, 7.5], [-14, -8, 9], [13.5, 0, 8.5], [14, -13, 7], [-12.5, 15, 8], [12.5, 17, 9.5], [-17, -18, 10], [17, 9, 8], [-8, -21, 8.5], [9, -22, 9]].forEach(([x, z, h], i) => {
			const t = noOutline(prop(a, 'trees', {node: trees[i % 5], h, toon: {sat: 1.15}})); t.position.set(x, 0, z); t.rotation.y = i * 1.3; t.userData.tree = true; y.add(t);
		});
		[[-10.6, -6], [10.6, 5], [-10.6, 12], [10.6, -12]].forEach(([x, z], i) => { const l = prop(a, 'lamp', {h: 6}); l.position.set(x, 0, z); l.rotation.y = x < 0 ? Math.PI / 2 : -Math.PI / 2; y.add(l); });
		[[-8.6, 3], [-8.6, -4], [8.6, 8], [8.6, -9]].forEach(([x, z]) => { const b = prop(a, 'bench', {h: 0.85, toon: {recolor: {Wood: '#b5713c'}}}); b.position.set(x, 0, z); b.rotation.y = x < 0 ? Math.PI / 2 : -Math.PI / 2; y.add(b); });
		for (const n of ['car', 'trash', 'hydrant']) if (a.glb[n]) { const o = prop(a, n, {h: n === 'car' ? 1.5 : 1.0}); o.position.set(n === 'car' ? -13.5 : n === 'trash' ? 9.9 : -10.2, 0, n === 'car' ? -1 : n === 'trash' ? 13 : 9); if (n === 'car') o.rotation.y = 0.1; y.add(o); }
		// ball
		this.ball = new THREE.Group(); const b = prop(a, 'ball', {h: 0.25, toon: {}}); b.position.y = -0.125;
		const bh = new THREE.Mesh(new THREE.SphereGeometry(0.125, 20, 14), hullMaterial(4)); this.ballSpin.add(b, bh); this.ball.add(this.ballSpin); this.scene.add(this.ball);
		// pigeon + watering can
		if (a.glb.pigeon) { const pg = SkeletonUtils.clone(a.glb.pigeon.scene); toonify(pg); pg.traverse((o: any) => { o.frustumCulled = false; }); pg.updateMatrixWorld(true); const bb = new THREE.Box3().setFromObject(pg); const sz = bb.getSize(new THREE.Vector3()); const k = 0.36 / Math.max(0.001, sz.y); pg.scale.multiplyScalar(k); pg.position.y = -bb.min.y * k; this.pigeon = new THREE.Group(); this.pigeon.add(pg); this.scene.add(this.pigeon); this.pigeonMixer = new THREE.AnimationMixer(pg); for (const c of a.glb.pigeon.animations) this.pigeonClips[c.name.split('|').pop()!] = c; }
		if (a.glb.wcan) { this.wcan = prop(a, 'wcan', {h: 0.3}); this.scene.add(this.wcan); }
	}
	// ---------- hoop + net ----------
	private buildHoop(court: THREE.Object3D) {
		court.updateMatrixWorld(true);
		const R = this.rimPos, far = V(R.x, R.y, -R.z);
		this.hoop = cutHoop(court, R, this.yard, [far]);
		const mk = (parent: THREE.Object3D, origin: THREE.Vector3) => {
			const n: Net = new Net(() => { n.group.updateWorldMatrix(true, false); return n.group.getWorldPosition(new THREE.Vector3()).y; },
				(v) => { n.group.updateWorldMatrix(true, false); return n.group.worldToLocal(v); },
				(v) => { n.group.updateWorldMatrix(true, false); return n.group.localToWorld(v); });
			n.group.position.copy(origin); parent.add(n.group); return n;
		};
		if (this.hoop) this.net = mk(this.hoop.rim, R.clone().sub(this.hoop.rimPivot));
		else this.net = mk(this.yard, R.clone());
		const nf = mk(this.yard, far); nf.group.rotation.y = Math.PI; this.netFar.push(nf);
	}
	private dip = 0; private shake = V(0, 0, 0);
	/** front of the rim drops by m metres (hinged at the bracket); the net follows. Resets every frame. */
	rimDip(m: number) { this.dip = m; this.applyHoop(); }
	/** board offset (m) at the board centre; a number = sideways (x) only. The pole bends from its base. Resets every frame. */
	boardShake(a: number | [number, number, number]) { if (typeof a === 'number') this.shake.set(a, 0, 0); else this.shake.set(a[0], a[1], a[2]); this.applyHoop(); }
	private applyHoop() {
		const h = this.hoop; if (!h) return;
		h.rim.rotation.x = -Math.atan2(this.dip, 0.47);
		const L = Math.max(1, h.armH);
		h.group.rotation.set(Math.atan2(this.shake.z, L), 0, -Math.atan2(this.shake.x, L));
		h.group.position.copy(h.pivot); h.group.position.y += this.shake.y;
		h.group.updateMatrixWorld(true);
	}
	pigeonPose(name: string, t: number) {
		const m = this.pigeonMixer; if (!m) return; const c = this.pigeonClips[name]; if (!c) return;
		m.stopAllAction(); const ac = m.clipAction(c); ac.play(); ac.time = t % c.duration; m.update(0);
	}
	// ---------- room ----------
	private buildRoom() {
		const a = this.a, r = this.room; r.position.set(ROOM.x, 0, ROOM.z); this.scene.add(r);
		const wood = a.tex.woodfloor.clone(); wood.needsUpdate = true; wood.repeat.set(3, 3);
		const fl = new THREE.Mesh(new THREE.PlaneGeometry(6, 6), toon('#c9a27e', {map: wood})); fl.rotation.x = -Math.PI / 2; fl.receiveShadow = true; r.add(fl);
		const pl = a.tex.plaster.clone(); pl.needsUpdate = true; pl.repeat.set(2, 1);
		const wallM = toon('#9db3c9', {map: pl});
		const back = new THREE.Mesh(new THREE.PlaneGeometry(6, 2.6), wallM); back.position.set(0, 1.3, -1.6); back.receiveShadow = true; r.add(back);
		const left = new THREE.Mesh(new THREE.PlaneGeometry(6, 2.6), wallM); left.position.set(-3, 1.3, 0); left.rotation.y = Math.PI / 2; left.receiveShadow = true; r.add(left);
		const right = new THREE.Mesh(new THREE.PlaneGeometry(6, 2.6), wallM); right.position.set(3, 1.3, 0); right.rotation.y = -Math.PI / 2; r.add(right);
		const ceil = new THREE.Mesh(new THREE.PlaneGeometry(6, 6), toon('#e8e2f0')); ceil.rotation.x = Math.PI / 2; ceil.position.y = 2.6; r.add(ceil);
		const skirt = new THREE.Mesh(new THREE.BoxGeometry(6, 0.12, 0.04), toon('#efe6da')); skirt.position.set(0, 0.06, -1.58); r.add(skirt);
		// window with dusk light
		const win = new THREE.Mesh(new THREE.PlaneGeometry(1.3, 1.2), new THREE.MeshBasicMaterial({color: '#ffb46a'})); win.position.set(1.9, 1.55, -1.59); r.add(win);
		const frame = new THREE.Mesh(new THREE.BoxGeometry(1.45, 1.35, 0.05), toon('#f2ece2')); frame.position.set(1.9, 1.55, -1.61); r.add(frame);
		for (const [w, h, x, yy] of [[0.05, 1.2, 1.9, 1.55], [1.3, 0.05, 1.9, 1.55]]) { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, 0.06), toon('#f2ece2')); m.position.set(x, yy, -1.57); r.add(m); }
		const put = (n: string, x: number, z: number, h: number, yaw = 0) => { if (!a.glb[n]) return; const o = prop(a, n, {h}); o.position.set(x, 0, z); o.rotation.y = yaw; r.add(o); return o; };
		put('bed', -2.0, 0.2, 0.75, Math.PI / 2); put('desk', 2.1, -1.1, 0.8, 0); put('chair', 2.0, -0.4, 0.95, Math.PI); put('bookcase', -2.55, -1.3, 1.9, 0); put('plant', 2.7, 0.6, 1.0, 0); put('rug', 0.2, 0.6, 0.03, 0);
		// poster
		const pc = document.createElement('canvas'); pc.width = 256; pc.height = 360; const px = pc.getContext('2d')!;
		px.fillStyle = '#f26b3a'; px.fillRect(0, 0, 256, 360); px.fillStyle = '#1b1730'; px.beginPath(); px.arc(128, 150, 78, 0, 7); px.fill(); px.strokeStyle = '#f26b3a'; px.lineWidth = 6; px.beginPath(); px.moveTo(50, 150); px.lineTo(206, 150); px.moveTo(128, 72); px.lineTo(128, 228); px.stroke();
		px.fillStyle = '#fff'; px.font = '900 44px Montserrat'; px.textAlign = 'center'; px.fillText('HIGHER', 128, 300);
		const pt = new THREE.CanvasTexture(pc); pt.colorSpace = THREE.SRGBColorSpace;
		const poster = new THREE.Mesh(new THREE.PlaneGeometry(0.6, 0.84), new THREE.MeshBasicMaterial({map: pt})); poster.position.set(-1.6, 1.6, -1.585); r.add(poster);
		// chalk marks canvas on the back wall (centre x=0, from floor to 2.5m, 1px = 2.5mm)
		const mc = document.createElement('canvas'); mc.width = 512; mc.height = 1024; this.marksCtx = mc.getContext('2d')!;
		this.marksTex = new THREE.CanvasTexture(mc); this.marksTex.colorSpace = THREE.SRGBColorSpace; this.marksTex.anisotropy = 8;
		this.marks = new THREE.Mesh(new THREE.PlaneGeometry(1.28, 2.56), new THREE.MeshBasicMaterial({map: this.marksTex, transparent: true})); this.marks.position.set(0, 1.28, -1.59); this.marks.layers.set(1); r.add(this.marks);
	}
	/** draw n tally marks starting at base height (m); the last one grows with `last` 0..1 */
	private marksKey = '';
	drawMarks(n: number, last = 1, o: {base?: number; step?: number; label?: string; labelAt?: number} = {}) {
		const key = [n, last.toFixed(2), o.base, o.step, o.label].join('|'); if (key === this.marksKey) return; this.marksKey = key;
		const c = this.marksCtx; c.clearRect(0, 0, 512, 1024);
		const base = o.base ?? 1.95 + 0.40, step = o.step ?? 0.01;       // reach 1.95 m + jump
		c.lineCap = 'round'; c.strokeStyle = '#fffdf5';
		for (let i = 0; i < n; i++) {
			const yM = base + i * step; const py = 1024 - yM * 400; const g = i === n - 1 ? last : 1;
			const jx = Math.sin(i * 12.9) * 6; const len = 110 + Math.sin(i * 7.7) * 16;
			c.lineWidth = i === n - 1 ? 5 : 3.5; c.globalAlpha = i === n - 1 ? 1 : 0.86;
			c.beginPath(); c.moveTo(256 - len / 2 + jx, py + Math.sin(i * 3.1) * 1.2); c.lineTo(256 - len / 2 + jx + len * g, py + Math.sin(i * 5.3) * 1.5); c.stroke();
		}
		if (o.label) { const yM = o.labelAt ?? base + (n - 1) * step; c.globalAlpha = 1; c.fillStyle = '#fffdf5'; c.font = '54px Neucha'; c.textAlign = 'left'; c.fillText(o.label, 350, 1024 - yM * 400 + 16); }
		this.marksTex.needsUpdate = true;
	}
	// ---------- cast ----------
	private buildCast() {
		const mk = (id: string, lib: 'ual1' | 'ual2', look: keyof typeof LOOKS) => (this.chars[id] = new Char(this.a, lib, LOOKS[look], this.scene));
		mk('you', 'ual1', 'you'); mk('you2', 'ual2', 'you');
		mk('giant', 'ual1', 'giant'); mk('giant2', 'ual2', 'giant'); mk('teen', 'ual1', 'teen'); mk('teen2', 'ual2', 'teen');
		mk('kidA', 'ual2', 'kidA'); mk('kidB', 'ual1', 'kidB'); mk('kidC', 'ual2', 'kidC');
		mk('granny', 'ual2', 'granny');
		mk('c1', 'ual1', 'crowd1'); mk('c2', 'ual2', 'crowd2'); mk('c3', 'ual1', 'crowd3'); mk('c4', 'ual2', 'crowd4'); mk('c5', 'ual1', 'kidA'); mk('c6', 'ual2', 'kidB'); mk('c7', 'ual1', 'kidC'); mk('c8', 'ual2', 'crowd1');
	}
	// ---------- per-frame ----------
	reset() {
		for (const c of Object.values(this.chars)) { c.hide(); c.headTurn.set(0, 0, 0); }
		const p = this.pipe.post; p.impact = 0; p.flash = 0; p.blur.set(0, 0); p.radial = 0; p.centre.set(0.5, 0.5); p.vig = 0.35; p.lineW = 1.7; p.grain = 0.008;
		this.sign.visible = false; this.ball.visible = false; this.ball.scale.setScalar(1); if (this.pigeon) this.pigeon.visible = false; if (this.wcan) this.wcan.visible = false;
		this.cam.up.set(0, 1, 0);
		if (this.net) { this.net.reset(); for (const n of this.netFar) n.reset(); }
		if (this.dip || this.shake.lengthSq()) { this.dip = 0; this.shake.set(0, 0, 0); this.applyHoop(); }
	}
	camera(pos: THREE.Vector3, look: THREE.Vector3, fov = 35, roll = 0) {
		const c = this.cam; c.position.copy(pos); c.fov = fov; c.up.set(0, 1, 0); c.lookAt(look); this.lookDist = pos.distanceTo(look); if (roll) c.rotateZ(roll); c.updateProjectionMatrix(); c.updateMatrixWorld(true);
	}
	draw(time: number) {
		this.lastDraw = time;
		this.sky.position.copy(this.cam.position);
		const k = H / (2 * Math.tan((this.cam.fov * Math.PI) / 360));
		for (const c of Object.values(this.chars)) { if (!c.root.visible) continue; const ppm = k / Math.max(0.3, this.cam.position.distanceTo(c.head.position)); for (const m of c.hullMats) { m.uniforms.resY.value = H; m.uniforms.thick.value = clamp((m.userData.base * ppm) / 330, 0.9, m.userData.base * 1.7); } }
		for (const n of this.net ? [this.net, ...this.netFar] : []) {   // cords keep >= ~1.6 px on screen so the net reads from far away
			const d = this.cam.position.distanceTo(n.group.getWorldPosition(new THREE.Vector3())); const ppm = k / Math.max(0.3, d); const cr = Math.max(0.0036, 0.9 / ppm);   // r7 (M8): thin rope up close (was 6.8 mm radius = square bars in close-ups)
			const ink = Math.min(2, Math.max(0, (2 * cr * ppm - 2.5) * 0.3)) / ppm;
			if (Math.abs(cr - n.cordR) > 1e-4 || Math.abs(ink - n.inkR) > 1e-4) { n.cordR = cr; n.inkR = ink; n.set({}); }
			n.hull.visible = ink > 0;
			n.update();
		}
		// QA hook (props {"fgtest":"fence;branch:x=-0.9,y=0.9", "lighttest":"sunset_rim_closeup"}): foreground / preset on any film frame
		{ const ip = getInputProps() as any;
			if (ip?.lighttest) this.shotReq = {...(SHOT_LIGHTS[ip.lighttest as ShotLightName] as LightPreset), name: ip.lighttest};
			if (ip?.fgtest) for (const it of String(ip.fgtest).split(';')) { const [k, a2] = it.split(':'); const o: any = {}; (a2 ?? '').split(',').filter(Boolean).forEach((kv) => { const [kk, vv] = kv.split('='); o[kk] = Number(vv); }); this.fg.add(k as FgKind, o); } }
		this.applyPreset();
		this.fg.resolve(this.cam);
		this.fitShadows();
		this.applyGobo(time);
		const M = MOODS[this.mood];
		const pk = this.pipe.post.motes;
		const inRoom = this.mood === 'room';
		this.motes.update(this.cam, time, {k: (pk !== undefined && pk >= 0 ? pk : M.motes), box: inRoom ? 5 : 16, size: inRoom ? 0.006 : this.mood === 'sunset' ? 0.014 : 0.011,
			color: M.moteC, beam: inRoom && CEL.celGobo.value > 0 ? 1 : 0, lift: this.mood === 'overcast' ? -0.05 : 0.02});
		const pud = this.extras.puddles;
		if (pud && pud.visible && this.cam.position.y > 0.05) this.wet.update(this.pipe.renderer, this.scene, this.cam, time, [pud, this.motes.points]);
		this.pipe.render(this.scene, this.cam, time);
		this.goboReq = null; this.fg.clear();
	}
	// ---------- r3: camera-fitted shadow cascades ----------
	private fitOne(l: THREE.DirectionalLight, dir: THREE.Vector3, d0: number, d1: number, R = 260) {
		const cam = this.cam; cam.updateMatrixWorld(true);
		const th = Math.tan((cam.fov * Math.PI) / 360), ta = th * cam.aspect;
		const z = dir.clone().normalize(); let up = V(0, 1, 0); if (Math.abs(z.y) > 0.98) up = V(1, 0, 0);
		const x = up.clone().cross(z).normalize(), y = z.clone().cross(x);
		let mnx = 1e9, mxx = -1e9, mny = 1e9, mxy = -1e9, mnz = 1e9, mxz = -1e9;
		for (const dd of [d0, d1]) for (const sx of [-1, 1]) for (const sy of [-1, 1]) {
			const p = V(sx * ta * dd, sy * th * dd, -dd).applyMatrix4(cam.matrixWorld);
			p.y = Math.max(p.y, -2);
			const a = p.dot(x), b = p.dot(y), c = p.dot(z);
			mnx = Math.min(mnx, a); mxx = Math.max(mxx, a); mny = Math.min(mny, b); mxy = Math.max(mxy, b); mnz = Math.min(mnz, c); mxz = Math.max(mxz, c);
		}
		const ext = Math.max(mxx - mnx, mxy - mny) * 1.04 + 0.5;
		const texel = ext / l.shadow.mapSize.x;
		const cx = Math.round((mnx + mxx) / 2 / texel) * texel, cy = Math.round((mny + mxy) / 2 / texel) * texel;
		const ctr = x.clone().multiplyScalar(cx).addScaledVector(y, cy).addScaledVector(z, mxz);
		l.target.position.copy(ctr); l.position.copy(ctr).addScaledVector(z, R);
		const sc = l.shadow.camera; sc.left = -ext / 2; sc.right = ext / 2; sc.bottom = -ext / 2; sc.top = ext / 2; sc.near = 1; sc.far = R + (mxz - mnz) + 8;
		sc.updateProjectionMatrix(); l.updateMatrixWorld(); l.target.updateMatrixWorld();
		return texel;
	}
	private fitShadows() {
		const s = this.sun; const dir = s.position.clone().sub(s.target.position);
		if (dir.lengthSq() < 1e-6) return;
		const room = this.mood === 'room';
		const dn = room ? clamp(this.lookDist * 1.8 + 2.5, 4, 9) : clamp(this.lookDist * 2.3 + 5, 7, 75);
		const tx = this.fitOne(s, dir, 0.1, dn, room ? 12 : 260);
		s.shadow.normalBias = Math.max(tx * 2.5, room ? 0.012 : 0.02); s.shadow.bias = -0.0003;
		this.sunFar.visible = !room;
		if (!room) { this.sunFar.position.copy(s.position); this.fitOne(this.sunFar, dir, 0.1, clamp(dn * 5, 80, 340)); this.sunFar.shadow.normalBias = 0.06; }
	}
	private applyGobo(time = 0) {
		const g = this.goboReq; const room = this.mood === 'room';
		const on = g?.on ?? room;
		CEL.celGobo.value = on ? g?.k ?? 1 : 0;
		CEL.celGoboK.value.set(0, 1, time, 25);
		if (!on) return;
		const dir = this.sun.position.clone().sub(this.sun.target.position).normalize();
		const kind = g?.kind ?? 'blinds';
		if (kind !== 'blinds') {
			// open-air gobo (leaves / fence / slats): world-anchored on the light plane around the centre (default: the light focus)
			let vh = V(0, 1, 0).addScaledVector(dir, -dir.y); if (vh.lengthSq() < 1e-4) vh = V(0, 0, 1); vh.normalize();
			const uh = vh.clone().cross(dir).normalize();
			const C = g?.centre ? V(...g.centre) : this.focus.clone();
			const ang = g?.angle ?? 0;
			CEL.celGoboO.value.copy(C);
			CEL.celGoboU.value.copy(uh).multiplyScalar(Math.cos(ang)).addScaledVector(vh, Math.sin(ang));
			CEL.celGoboV.value.copy(vh).multiplyScalar(Math.cos(ang)).addScaledVector(uh, -Math.sin(ang));
			const ki = kind === 'leaves' ? 1 : kind === 'fence' ? 2 : 3;
			const sc = g?.scale ?? (kind === 'leaves' ? 1.6 : kind === 'fence' ? 0.07 : 0.5);
			CEL.celGoboK.value.set(ki, sc, time, g?.radius ?? 22);
			CEL.celGoboP.value.set(g?.slats ?? 7, g?.duty ?? 0.45, g?.floor ?? 0, 0.035);
			return;
		}
		const C = g?.centre ? V(...g.centre) : V(ROOM.x + 0.1, 1.75, -1.6);
		const [w, h] = g?.size ?? [1.9, 1.5];   // footprint of the window patch ON THE WALL (m)
		const wr = g?.wallRight ? V(...g.wallRight).normalize() : V(1, 0, 0);
		let vh = V(0, 1, 0).addScaledVector(dir, -dir.y); if (vh.lengthSq() < 1e-4) vh = V(0, 0, 1); vh.normalize();
		let uh = vh.clone().cross(dir).normalize();
		const ang = g?.angle ?? -0.1; const cu = uh.clone().multiplyScalar(Math.cos(ang)).addScaledVector(vh, Math.sin(ang)), cv = vh.clone().multiplyScalar(Math.cos(ang)).addScaledVector(uh, -Math.sin(ang));
		uh = cu; vh = cv;
		// project the wall rectangle into the light-perpendicular plane: its bounding box becomes the cookie's 0..1 square
		let mnu = 1e9, mxu = -1e9, mnv = 1e9, mxv = -1e9;
		for (const sx of [-1, 1]) for (const sy of [-1, 1]) { const q = C.clone().addScaledVector(wr, sx * w / 2).add(V(0, sy * h / 2, 0)); const a = q.dot(uh), b = q.dot(vh); mnu = Math.min(mnu, a); mxu = Math.max(mxu, a); mnv = Math.min(mnv, b); mxv = Math.max(mxv, b); }
		CEL.celGoboO.value.copy(uh).multiplyScalar(mnu).addScaledVector(vh, mnv);
		CEL.celGoboU.value.copy(uh).multiplyScalar(1 / Math.max(1e-3, mxu - mnu)); CEL.celGoboV.value.copy(vh).multiplyScalar(1 / Math.max(1e-3, mxv - mnv));
		CEL.celGoboP.value.set(g?.slats ?? 7, g?.duty ?? 0.4, g?.floor ?? 0.32, 0.035);
		CEL.celGoboM.value.set(0.5, g?.mullion ?? 0.02, g?.bar ?? 0, 0);
	}
}
export {clamp};
export type GoboOpts = {/** r5: 'blinds' (window, default), 'leaves' (dappled canopy), 'fence' (chain link), 'slats' (bars) */ kind?: Exclude<GoboKind, 'none'>; /** r5 open-air kinds: pattern size (m) and patch radius (m) */ scale?: number; radius?: number; on?: boolean; wallRight?: [number, number, number]; k?: number; centre?: [number, number, number]; size?: [number, number]; slats?: number; duty?: number; floor?: number; angle?: number; mullion?: number; bar?: number};
