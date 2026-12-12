// Ghost short · LAYOUT: where and when, as plain numbers (no three.js). Metres: x along the trench, y up, z towards our rear (the enemy is at -z).
import WORDS from "./words_ru.json";

export const FPS = 30, WIDTH = 720, HEIGHT = 1280;
/** caption fixes: whisper heard "просто не" for "простыни" */
const FIX: Record<number, string> = { 130: "простыни", 131: "" };
export const WORDS_F = (WORDS as { w: string; a: number; b: number }[])
  .map((w, i) => ({ t: FIX[i] ?? w.w, f0: Math.round(w.a * FPS), f1: Math.round(w.b * FPS) }))
  .filter((w) => w.t !== "");
export const FRAMES = Math.ceil((WORDS as { b: number }[])[WORDS.length - 1].b * FPS) + 12;

export const D_SCALE = 0.5;
export const m2D = (m: number) => m / D_SCALE;

// ---------- the set (m) ----------
export const PARAPET_Z = -0.95;          // front wall of the trench (snow-capped sandbags), from x -14 to 14
export const WIRE_Z = -18;               // barbed wire line
export const ENEMY_Z = -100;             // German trench line
export const MG_AT: [number, number] = [4, -62];   // machine-gun nest in the field (for the night scenes)
export const KNOT_X = 3.0;
export const DRIFT_AT: [number, number] = [-1.2, -26];   // where the Ghost lies down and becomes a snowdrift

// ---------- sections (frames): the cut points sit on the word clock ----------
export const SEC = {
  walk: [0, 165],         // "Он ходил по передовой с белой простынёй…"
  wide: [165, 352],       // "Зима 1942… каждый тёмный силуэт видно за километр"
  laugh: [352, 503],      // "Над ним смеялась вся рота… Ты чё, Призрак, сдаваться собрался?"
  knot: [503, 630],       // "Он только затягивал узел… видно пятно"
  coats: [630, 779],      // "Остальные ходили в серых шинелях…" + "А потом пришёл приказ"
  night: [779, 1014],     // "Ночью в разведку… как кляксы"
  flare: [1014, 1128],    // "Вспыхнула ракета, заработал пулемёт…"
  drift: [1128, 1275],    // "А Призрак лёг в снег и исчез… ещё один сугроб"
  crawl: [1275, 1401],    // "Он прополз в двадцати шагах от пулемёта…"
  dawn: [1401, 99999],    // "К утру он вернулся с картой…"
} as const;
export type SecName = keyof typeof SEC;
export const secOf = (F: number): SecName => (Object.keys(SEC) as SecName[]).find((k) => F >= SEC[k][0] && F < SEC[k][1]) ?? "dawn";
export const local = (F: number, s: SecName) => F - SEC[s][0];
export const hourOf = (F: number): { a: "afternoon" | "night" | "dawn"; b?: "afternoon" | "night" | "dawn"; k?: number } => {
  const s = secOf(F);
  if (s === "night" || s === "flare" || s === "drift" || s === "crawl") return { a: "night" };
  if (s === "dawn") return { a: "dawn" };
  return { a: "afternoon" };
};
/** the soldier's line inside the narration (frames of "Ты чё, Призрак, сдаваться собрался?") */
export const SOLDIER_LINE = WORDS_F.filter((w) => w.f0 >= 448 && w.f1 <= 502).map((w, i) => ({ ...w, t: ["ty", "cho", "prizrak", "sdavatsa", "sobralsa"][i] ?? "a" }));
/** the flare: rises at f0, hangs, falls */
export const FLARE = { f0: 1016, top: 1040, f1: 1128, from: [-8, 1, -70] as [number, number, number], peak: [-6, 15, -44] as [number, number, number] };
export const MG_FIRE: [number, number] = [1052, 1124];

// ---------- the camera, one function per section ----------
export type Shot = { pos: [number, number, number]; target: [number, number, number]; fov: number; roll: number };
const L3 = (a: number[], b: number[], t: number) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t] as [number, number, number];
const ez = (t: number) => { const k = Math.min(1, Math.max(0, t)); return k * (1.15 - 0.15 * k); };
export const ghostWalkX = (F: number) => -7 + 1.05 * (F / 30);   // he walks along the trench at ~1.05 m/s
export const shot = (F: number): Shot => {
  const s = secOf(F), [a, b] = SEC[s], t = ez((F - a) / (b - a));
  switch (s) {
    case "walk": { const x = ghostWalkX(F); return { pos: [x + 2.6 - 0.8 * t, 1.25, 4.4 - 0.6 * t], target: [x - 0.3, 0.95, 0.4], fov: 46, roll: 0 }; }
    case "wide": return { pos: L3([3, 7.5, 12], [1.5, 5.8, 9], t), target: L3([-1, 0.5, -12], [-2, 0.6, -14], t), fov: 52, roll: 0 };
    case "laugh": return { pos: L3([3.0, 1.62, -3.9], [2.6, 1.6, -3.3], t), target: L3([1.0, 1.25, 0.5], [1.0, 1.28, 0.5], t), fov: 44, roll: -1.5 * t };
    case "knot": { const x = KNOT_X; return { pos: L3([x + 0.2, 1.45, 2.6], [x + 0.05, 1.4, 2.1], t), target: [x, 1.25, 0.2], fov: 40, roll: 0 }; }
    case "coats": return { pos: L3([-6.5, 1.5, 3.2], [-5.4, 1.4, 2.6], t), target: L3([-3, 0.95, 0.5], [-3.2, 0.95, 0.4], t), fov: 46, roll: 0 };
    case "night": return { pos: L3([-6, 2.2, -14], [-4.5, 1.9, -19], t), target: L3([0, 0.6, -24], [0.5, 0.5, -28], t), fov: 50, roll: 0 };
    case "flare": return { pos: L3([7, 1.6, -19], [6.4, 1.5, -19.6], t), target: L3([-1, 2.6, -27], [-1, 2.2, -27.5], t), fov: 56, roll: 2 * Math.sin(t * Math.PI) };
    case "drift": return { pos: L3([DRIFT_AT[0] + 2.6, 1.3, DRIFT_AT[1] + 3.4], [DRIFT_AT[0] + 1.6, 1.0, DRIFT_AT[1] + 2.4], t), target: [DRIFT_AT[0], 0.35, DRIFT_AT[1]], fov: 44, roll: 0 };
    case "crawl": return { pos: L3([MG_AT[0] - 9, 0.5, MG_AT[1] + 14], [MG_AT[0] - 8, 0.55, MG_AT[1] + 11], t), target: L3([MG_AT[0] - 4, 0.5, MG_AT[1]], [MG_AT[0] - 3, 0.6, MG_AT[1]], t), fov: 48, roll: 0 };
    default: return { pos: L3([0.2, 1.55, 6.4], [-0.1, 1.45, 5.5], t), target: L3([-0.2, 1.0, 0.5], [-0.3, 1.05, 0.5], t), fov: 44, roll: 0 };
  }
};
