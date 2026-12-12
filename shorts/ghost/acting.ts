// Ghost short · THE ACTING: who is on screen in each section and their pose, as a pure function of the frame. Units: D in the characters' group (metres / D_SCALE).
import { local, type Pose3, type V3, type Face } from "../../kit/character/skeleton";
import { stepWalk, talk, blinkAt, faceChange, ramp, mix, mix3, type StepPlan } from "../../kit/character/motion";
import type { Style3 } from "../../kit/character/build";
import { GHOST, SOLDIERS, PATROL, LAUGH, PROUD, type CastMember } from "./cast";
import { SEC, secOf, shot, m2D, KNOT_X, DRIFT_AT, SOLDIER_LINE, FLARE } from "./layout";

const D2 = (x: number, z: number): [number, number] => [m2D(x), m2D(z)];
const towards = (p: [number, number], q: [number, number]) => Math.atan2(q[0] - p[0], q[1] - p[1]);
const dl = (turn: number, right: number, up: number, front: number): V3 => local([0, 0, 0], turn, right, up, front);
/** where the camera of this section sits (D, x/z), so faces and bodies open to it */
const camOf = (F: number): [number, number] => { const s = shot(F); return D2(s.pos[0], s.pos[2]); };

type Stance = { at: [number, number]; turn: number; weight?: 1 | -1; open?: number; lean?: [number, number]; bend?: [number, number]; head?: Pose3["head"]; handR: V3; handL: V3;
  elbowR?: V3; elbowL?: V3; face: Face; height?: number };
export function stance(o: Stance): Pose3 {
  const g = o.turn, w = o.weight ?? 1, c = local([o.at[0], o.height ?? 1.21, o.at[1]], g, 0.1 * w, 0, 0), floor: V3 = [o.at[0], 0.034, o.at[1]];
  const support = { p: local(floor, g, 0.3 * w, 0, 0), heading: g - 0.6 * w }, free = { p: local(floor, g, -(0.36 + (o.open ?? 0)) * w, 0.12, 0.22), heading: g + 0.55 * w, toe: 0.45 };
  const kneeA = dl(g, 0.9 * w, 0, 0.45), kneeB = dl(g, -0.25 * w, 0, 1);
  return { hips: c, turn: g, lean: o.lean, bend: o.bend, head: o.head, footR: w > 0 ? support : free, footL: w > 0 ? free : support, kneePoleR: w > 0 ? kneeA : kneeB, kneePoleL: w > 0 ? kneeB : kneeA,
    handR: local(c, g, ...o.handR), handL: local(c, g, ...o.handL), elbowPoleR: o.elbowR ?? dl(g, 1, -0.2, -0.3), elbowPoleL: o.elbowL ?? dl(g, -1, -0.2, -0.3), face: o.face };
}
/** angle mix along the shortest way round */
const mixA = (a: number, b: number, t: number) => { let d = b - a; while (d > Math.PI) d -= 2 * Math.PI; while (d < -Math.PI) d += 2 * Math.PI; return a + d * t; };
const breathe = (f: number, ph = 0) => 0.012 * Math.sin((f + ph) * 0.13);
const speaking = (base: Face, f: number, words: { t: string; f0: number; f1: number }[]): Face => { const s = talk(f, words); return s.talking ? { ...base, mouth: "talk", talk: s.mouth } : base; };

/** a walk along a heading for many steps (planted feet); arms swing against the legs */
function walker(pl: StepPlan, f: number, face: Face, hunch = 0): Pose3 {
  const w = stepWalk(pl, f), t = pl.heading, sw = 0.26 * w.forwardR;
  const hips: V3 = [w.hips[0], w.hips[1] - hunch * 0.25, w.hips[2]];
  return { hips, turn: t, lean: [Math.sin(t) * (0.05 + 0.25 * hunch), Math.cos(t) * (0.05 + 0.25 * hunch)], footR: w.footR, footL: w.footL,
    handR: local(hips, t, 0.5, 0.32 - 0.1 * hunch, 0.12 - sw + 0.25 * hunch), handL: local(hips, t, -0.5, 0.32 - 0.1 * hunch, 0.12 + sw + 0.25 * hunch),
    elbowPoleR: dl(t, 1, -0.3, -0.4), elbowPoleL: dl(t, -1, -0.3, -0.4), kneePoleR: dl(t, 0.2, 0, 1), kneePoleL: dl(t, -0.2, 0, 1), head: { tilt: 0.04 * hunch }, face };
}
const STEP = 0.74;
/** the Ghost's walk along the trench (x grows), the same plan for "walk" and "wide" */
const GHOST_WALK: StepPlan = { f0: -20, origin: D2(-7 - 1.05 * (20 / 30), 0.45), heading: Math.PI / 2, L: STEP, width: 0.17, steps: 40, height: 1.21, drop: 0.12 };

export type Actor = { id: string; style: Style3; pose: Pose3; hidden?: boolean };
const ghostFace = (f: number, extra: Partial<Face> = {}): Face => ({ ...GHOST.face, ...extra, blink: blinkAt(f, [30, 118, 260, 390, 560, 700, 905, 1180, 1330, 1470]) });
const soldierFace = (c: CastMember, f: number, i: number, extra: Partial<Face> = {}): Face => ({ ...c.face, ...extra, blink: blinkAt(f, [20 + 37 * i, 140 + 29 * i, 300 + 41 * i, 470 + 23 * i, 650 + 31 * i, 1430 + 19 * i, 1540 + 7 * i]) });

/** the four trench mates stand in a row; who laughs, who talks */
function mates(F: number, xs: number[], z: number, faceOf: (c: CastMember, i: number) => Face, look: [number, number], extra?: (i: number, p: Pose3) => Pose3): Actor[] {
  return xs.map((x, i) => { const c = SOLDIERS[i % 4], at = D2(x, z), turn = mixA(towards(at, look), towards(at, camOf(F)), 0.55);
    let p = stance({ at, turn, weight: i % 2 ? -1 : 1, open: 0.08, lean: [0, breathe(F, i * 11)], handR: [0.5, 0.32, 0.12], handL: [-0.5, 0.32, 0.12], face: faceOf(c, i),
      head: { turn: mix(-0.2, 0.2, (i % 3) / 2), dy: breathe(F, i * 7) } });
    if (extra) p = extra(i, p);
    return { id: c.id, style: c.style, pose: p }; });
}

export function actorsAt(F: number): Actor[] {
  const s = secOf(F), cam = camOf(F);
  switch (s) {
    case "walk": case "wide": {
      const p = walker(GHOST_WALK, F, ghostFace(F));
      p.head = { turn: s === "walk" ? 0.55 : 0.2, tilt: 0.03 }; p.coat = -0.6 + 0.2 * Math.sin(F * 0.11);
      const out: Actor[] = [{ id: "ghost", style: GHOST.style, pose: p }];
      if (s === "wide") {   // a soldier in a grey coat out in the snow: a dark silhouette "seen a kilometre away"
        const at = D2(-6, -7), c = SOLDIERS[1];
        out.push({ id: "s2", style: c.style, pose: stance({ at, turn: towards(at, D2(-6, 0)), handR: [0.5, 0.3, 0.1], handL: [-0.5, 0.3, 0.1], face: soldierFace(c, F, 1), lean: [0, breathe(F)] }) });
      }
      return out;
    }
    case "laugh": {
      const f = F - SEC.laugh[0], gAt = D2(-1.2, 0.55), point = ramp(F, 440, 452) * (1 - ramp(F, 500, 512));
      const out = mates(F, [0.6, 1.55, 2.45], 0.55, (c, i) => {
        const laughing = faceChange(soldierFace(c, F, i), { ...soldierFace(c, F, i), ...LAUGH } as Face, ramp(F, 362 + 6 * i, 374 + 6 * i));
        return i === 0 ? speaking(laughing, F, SOLDIER_LINE) : laughing; }, gAt,
        (i, p) => { const shake = 0.05 * Math.sin(F * 0.9 + i) * ramp(F, 370, 380);
          p.lean = [p.lean![0] + shake * 0.5, (p.lean![1] ?? 0) - 0.06 - shake];
          if (i === 0) p.handR = mix3(p.handR, local(p.hips, p.turn, 0.95, 1.2, 0.5), point);
          if (i === 1) { p.handR = local(p.hips, p.turn, 0.35, 0.55, 0.28); p.handL = local(p.hips, p.turn, -0.35, 0.55, 0.28); }   // holds his belly
          if (i === 2) p.handR = local(p.hips, p.turn, 0.4, 1.55 + 0.05 * Math.sin(F * 0.8), 0.3);   // wipes a tear
          return p; });
      const g = stance({ at: gAt, turn: mixA(towards(gAt, D2(1.5, 0.55)), towards(gAt, cam), 0.5), handR: [0.48, 0.3, 0.15], handL: [-0.48, 0.3, 0.15], face: ghostFace(F),
        head: { turn: -0.3 + 0.25 * ramp(f, 60, 80), tilt: 0.04 }, lean: [0, breathe(F)] });
      return [{ id: "ghost", style: GHOST.style, pose: g }, ...out];
    }
    case "knot": {
      const at = D2(KNOT_X, 0.4), turn = towards(at, cam), tug = Math.max(0, Math.sin((F - SEC.knot[0]) * 0.32)) * (1 - ramp(F, 548, 560));
      const g = stance({ at, turn, handR: [0.13, 1.0 + 0.04 * tug, 0.32 - 0.08 * tug], handL: [-0.13, 1.0 - 0.04 * tug, 0.32 - 0.06 * tug], elbowR: dl(turn, 1, -0.5, 0.2), elbowL: dl(turn, -1, -0.5, 0.2),
        face: ghostFace(F, F > 556 ? { mouth: "smile" } : {}), head: { turn: 0.05, tilt: -0.06 + 0.06 * ramp(F, 548, 560) }, lean: [0, breathe(F)] });
      g.coat = 0.15 * Math.sin(F * 0.05);
      return [{ id: "ghost", style: GHOST.style, pose: g }];
    }
    case "coats": {
      const order = ramp(F, 745, 757);
      return mates(F, [-4.4, -3.5, -2.6, -1.7], 0.5, (c, i) => soldierFace(c, F, i, order > 0.5 ? { mouth: "o", eyes: "O" } : {}), D2(-3, 3),
        (i, p) => { const rub = Math.sin(F * 0.5 + i) * 0.04 * (1 - order);   // hands rubbed together against the cold
          p.handR = local(p.hips, p.turn, 0.1 + rub, 0.75, 0.32); p.handL = local(p.hips, p.turn, -0.1 - rub, 0.75, 0.32);
          p.head = { ...p.head, turn: mix(p.head?.turn ?? 0, -0.6, order), tilt: 0.05 * order };
          return p; });
    }
    case "night": case "flare": {
      const out: Actor[] = [], down = s === "flare" ? ramp(F, 1036, 1050) : 0;
      for (let i = 0; i < 12; i++) {
        const x = -5.5 + i * 1.0 + 0.3 * Math.sin(i * 2.3), z0 = -17 - 1.2 * Math.cos(i * 1.7), isG = i === 4;
        const pl: StepPlan = { f0: SEC.night[0] + 3 * i, origin: D2(isG ? DRIFT_AT[0] : x, z0), heading: Math.PI, L: 0.62, width: 0.17, steps: 30, height: 1.21, drop: 0.08 };
        const fW = Math.min(F, 1036 + 2 * i);   // they stop when the flare goes up
        const c = isG ? GHOST : PATROL[i > 4 ? i - 1 : i];
        const face = isG ? ghostFace(F) : { ...c.face, eyes: down > 0.5 ? ("O" as const) : c.face.eyes, mouth: down > 0.5 ? ("o" as const) : c.face.mouth };
        const p = walker(pl, fW, face, 0.35 + 0.65 * down);
        p.hips = [p.hips[0], p.hips[1] - 0.45 * down, p.hips[2]];
        out.push({ id: c.id, style: c.style, pose: p });
      }
      return out;
    }
    case "drift": {
      const at = D2(DRIFT_AT[0], DRIFT_AT[1]), q = ramp(F, 1140, 1170);
      const g = stance({ at, turn: towards(at, cam), height: mix(0.95, 0.6, q), bend: [0, 0.1 * q], lean: [0, -0.25 * q], handR: [0.45, 0.1, 0.4], handL: [-0.45, 0.1, 0.4], face: ghostFace(F, { eyes: "line" }) });
      return [{ id: "ghost", style: GHOST.style, pose: g, hidden: F > 1200 }];
    }
    case "crawl": return [];
    default: {   // dawn: back in the trench with the map; a week later the whole company wants sheets
      const gAt = D2(-0.45, 0.5), sheets = F >= 1480, salute = ramp(F, 1528, 1540);
      const g = stance({ at: gAt, turn: towards(gAt, cam), handR: [0.45, 0.62, 0.42], handL: [-0.3, 0.62, 0.42], face: ghostFace(F, F > 1528 ? PROUD : {}), head: { turn: 0.1 }, lean: [0, breathe(F)] });
      const mm = mates(F, [-1.55, 0.55, 1.45], 0.75, (c, i) => soldierFace(c, F, i, F > 1528 ? { eyes: "moon", lid: 0.5, mouth: "smile" } : { mouth: "o" }), gAt,
        (i, p) => { if (i !== 1) p.handR = mix3(p.handR, local(p.hips, p.turn, 0.3, 1.78, 0.34), salute); return p; });
      if (sheets) mm.forEach((a) => { a.style = { ...a.style, clothes: [...(GHOST.style.clothes ?? [])], coatTail: GHOST.style.coatTail, furCollar: GHOST.style.furCollar }; });
      return [{ id: "ghost", style: GHOST.style, pose: g }, ...mm];
    }
  }
}
/** where the Ghost's right hand is (D), for the map prop at dawn */
export const ghostHand = (F: number): V3 | null => { if (secOf(F) !== "dawn") return null; const g = actorsAt(F)[0]; return g.pose.handR; };
export const flareActive = (F: number) => F >= FLARE.f0 && F < FLARE.f1;
