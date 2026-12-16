// r5: per-shot lighting presets. A preset is a designed key / fill / rim / gobo / atmosphere set-up that staging calls in one line:
//   st.lightShot('sunset_side_long')                      (after st.light(...) or instead of it)
//   st.lightShot('sunset_rim_closeup', {az: 150, gobo: 'leaves'})
// The key direction is resolved in Stage.draw() once the camera of the frame is known: `az` is measured from the camera
// (0 = key from behind the camera = flat front light, 90 = from camera right, -90 = camera left, 180 = straight backlight);
// `world: true` makes az a world azimuth instead (atan2(x, z) of the direction TO the sun), for shots whose camera pans or cuts
// to reverse angles inside one beat and must keep one light.
import * as THREE from 'three';

export type GoboKind = 'blinds' | 'leaves' | 'fence' | 'slats' | 'none';
export type LightMood = 'sunset' | 'overcast' | 'day' | 'room';
export type LightPreset = {
	mood: LightMood;
	/** key azimuth (deg): camera-relative by default, world azimuth if world = true */
	az: number; el: number; world?: boolean;
	/** key colour / intensity; ambient sky + ground colours and intensity (= shadow fill) */
	key: string; k: number; amb: string; ambG: string; ambK: number;
	/** rim (edge) light colour and strength (cel rim on every toon surface) */
	rim?: string; rimK?: number;
	/** gobo on the key: kind, strength 0..1, pattern scale (m), light left in the gobo shadow, patch radius (m) */
	gobo?: GoboKind; goboK?: number; goboScale?: number; goboFloor?: number; goboR?: number;
	/** atmosphere and grade (per frame; only applied where the shot did not set its own value) */
	haze?: number; hazeColor?: string; shafts?: number; expo?: number; fogH?: number; split?: number; bloom?: number; vig?: number; setSat?: number; motes?: number; ao?: number;
	/** room only: practical lamp (point) and wall spot intensities */
	lamp?: number; spot?: number;
};
export const SHOT_LIGHTS = {
	// --- sunset (cold open) ---
	/** sun low behind the subject, slightly to the side: silhouettes with a hot warm rim, long shadows toward camera, shafts and haze */
	sunset_low_back: {mood: 'sunset', az: 150, el: 9, key: '#ffb47c', k: 3.7, amb: '#9d98d4', ambG: '#5f5680', ambK: 2.24, rim: '#ffb27a', rimK: 1.15,
		haze: 0.6, shafts: 0.85, expo: 1.04, fogH: 0.4, bloom: 0.3},
	/** low raking sun from the side: half-lit faces, long shadows across the court, a dapple of leaf shadows through it */
	sunset_side_long: {mood: 'sunset', az: 62, el: 19, expo: 1.08, key: '#ffbb82', k: 3.8, amb: '#a6a2d6', ambG: '#6a608c', ambK: 2.18, rim: '#ffb27a', rimK: 0.9,
		gobo: 'leaves', goboK: 0.7, goboScale: 2.2, goboR: 14, haze: 0.5, shafts: 0.6, fogH: 0.34},
	/** close-up: face mostly in the violet fill, a thin hot rim on the sun side, leaf shadow shapes sliding across */
	sunset_rim_closeup: {mood: 'sunset', az: 140, el: 14, key: '#ffb27a', k: 3.5, amb: '#aaa5da', ambG: '#6c6390', ambK: 2.37, rim: '#ffc08a', rimK: 1.35,
		gobo: 'leaves', goboK: 0.75, goboScale: 0.9, goboR: 12, haze: 0.45, shafts: 0.5, expo: 1.03},
	/** warm front-three-quarter key (hero moments that must read): sun behind-left of camera, long shadows away from camera */
	sunset_front_warm: {mood: 'sunset', az: -40, el: 16, key: '#ffc58e', k: 3.4, amb: '#a6a2d2', ambG: '#6e6488', ambK: 1.98, rim: '#ffb27a', rimK: 0.7,
		haze: 0.5, shafts: 0.3},
	/** through the court fence: chain-link shadow pattern over ground and figures */
	sunset_fence: {mood: 'sunset', az: 120, el: 13, key: '#ffbb82', k: 3.8, amb: '#a29ed4', ambG: '#665c88', ambK: 2.05, rim: '#ffb27a', rimK: 0.9,
		gobo: 'fence', goboK: 0.9, goboScale: 0.07, goboR: 18, haze: 0.5, shafts: 0.6},
	// --- overcast flashback (day 1-30) ---
	/** r7: overcast with DIRECTION (benchmark's cold hangar): one hard cold-white key from the side through the court fence (key:fill ~3:1,
	 *  clear lit / shadow side on heads and bodies, fence-shadow shapes on ground and figures), a cool-cyan rim, haze with soft shafts */
	overcast_soft_key: {mood: 'overcast', az: 72, el: 27, expo: 1.5, key: '#eef3ff', k: 3.6, amb: '#a9b6d0', ambG: '#646c86', ambK: 1.6, rim: '#9fe0ff', rimK: 1.0,
		gobo: 'fence', goboK: 0.7, goboScale: 0.08, goboR: 16, goboFloor: 0.45, haze: 0.5, shafts: 0.45, fogH: 0.4},
	/** r7: overcast side key with leaf shadows (the tree corner of the yard): the gobo breaks up ground and bodies */
	overcast_leaves: {mood: 'overcast', az: -70, el: 30, expo: 1.5, key: '#eef3ff', k: 3.6, amb: '#a9b6d0', ambG: '#646c86', ambK: 1.6, rim: '#9fe0ff', rimK: 1.0,
		gobo: 'leaves', goboK: 0.65, goboScale: 2.0, goboR: 14, goboFloor: 0.45, haze: 0.5, shafts: 0.5, fogH: 0.4},
	/** r7: overcast close-up: 3/4 key from the side (no terminator across the mouth: el high enough), strong cyan rim on the far edge */
	overcast_close: {mood: 'overcast', az: 58, el: 32, expo: 1.4, key: '#f2f5ff', k: 3.4, amb: '#a9b6d0', ambG: '#666e88', ambK: 1.65, rim: '#a6e4ff', rimK: 1.25,
		gobo: 'leaves', goboK: 0.45, goboScale: 1.0, goboR: 10, goboFloor: 0.55, haze: 0.4, shafts: 0.3},
	/** r7: overcast backlit: low key behind the subject (silhouette-ish with a bright rim), long shadows toward the camera */
	overcast_back: {mood: 'overcast', az: 145, el: 20, expo: 1.5, key: '#f0f4ff', k: 3.6, amb: '#aab8d4', ambG: '#646c86', ambK: 1.7, rim: '#b8ecff', rimK: 1.35,
		gobo: 'fence', goboK: 0.6, goboScale: 0.08, goboR: 16, goboFloor: 0.5, haze: 0.6, shafts: 0.7, fogH: 0.42},
	/** the thin sun of the late flashback (day 80+): pale warm sun breaking through from the side, branch shadows across the yard */
	overcast_break: {mood: 'day', az: -81, el: 24, world: true, expo: 1.8, key: '#ffe2b0', k: 3.7, amb: '#a9bde0', ambG: '#66728f', ambK: 1.6, rim: '#ffe0b0', rimK: 1.0,
		gobo: 'leaves', goboK: 0.65, goboScale: 2.4, goboR: 14, goboFloor: 0.45, haze: 0.5, shafts: 0.55},
	/** r7: the thin warm sun break on a close-up (camera-relative 3/4 key so the face always models) */
	break_close: {mood: 'day', az: -55, el: 26, expo: 1.48, key: '#ffe2b0', k: 3.4, amb: '#a9bde0', ambG: '#68748f', ambK: 1.65, rim: '#ffd8a0', rimK: 1.2,
		gobo: 'leaves', goboK: 0.45, goboScale: 1.0, goboR: 10, goboFloor: 0.55, haze: 0.42, shafts: 0.35},
	// --- bedroom ---
	/** desk-lamp evening: warm practical key low from the right, teal night fill, no blinds */
	room_lamp_warm: {mood: 'room', az: 0, el: 0, key: '#ffcf9a', k: 2.4, amb: '#7f9ec0', ambG: '#2c3040', ambK: 0.9, rim: '#ffb870', rimK: 0.8, gobo: 'none', lamp: 11, spot: 30, expo: 1.02},
	/** last evening light through the blinds: slatted stripes across the wall and the face */
	room_blinds: {mood: 'room', az: 0, el: 0, key: '#ffd2a4', k: 3.1, amb: '#7f9ec0', ambG: '#2c3040', ambK: 0.92, rim: '#ffb870', rimK: 0.75, gobo: 'blinds', goboK: 1, lamp: 7, spot: 22},
} satisfies Record<string, LightPreset>;
export type ShotLightName = keyof typeof SHOT_LIGHTS;
/** what each mood uses when the shot does not call lightShot (current shots improve without edits) */
export const MOOD_DEFAULT: Record<LightMood, ShotLightName> = {sunset: 'sunset_side_long', overcast: 'overcast_soft_key', day: 'overcast_break', room: 'room_blinds'};

/** direction TO the light for a preset and a camera */
export function keyDir(p: LightPreset, cam: THREE.PerspectiveCamera) {
	const el = (p.el * Math.PI) / 180, az = (p.az * Math.PI) / 180;
	let hx: number, hz: number;
	if (p.world) { hx = Math.sin(az); hz = Math.cos(az); }
	else {
		const f = cam.getWorldDirection(new THREE.Vector3()); f.y = 0; if (f.lengthSq() < 1e-6) f.set(0, 0, -1); f.normalize();
		const r = new THREE.Vector3(-f.z, 0, f.x);      // camera right on the ground plane
		// az 0: the light comes from behind the camera (to-light = -f); +90: from the right
		hx = -f.x * Math.cos(az) + r.x * Math.sin(az); hz = -f.z * Math.cos(az) + r.z * Math.sin(az);
	}
	return new THREE.Vector3(hx * Math.cos(el), Math.sin(el), hz * Math.cos(el)).normalize();
}
