// Ghost short · THE CAST: data only. Winter 1942: soldiers in grey greatcoats and fur hats; the Ghost wears a white sheet over his coat.
import type { Style3 } from "../../kit/character/build";
import type { Face } from "../../kit/character/skeleton";

const SKIN = "#FFF1E4";
const BASE = { stripeA: "#6f7580", stripeB: "#e9e6df", bandana: "#5a4636", dots: "#6a5442", skin: SKIN, skinShade: [0.84, 0.8, 0.94] as [number, number, number] };
const COAT = "#6c727c", COAT2 = "#7a7468", BELT = "#3f2b1c", BUCKLE = "#d9b44a", FUR = "#5b4532", FUR2 = "#3d2e22", SHEET = "#f4f6fa";

export interface CastMember { id: string; style: Style3; face: Face }

const soldier = (id: string, coat: string, fur: string, extra: Partial<Style3> = {}, face?: Partial<Face>): CastMember => ({
  id,
  style: { ...BASE, width: 1.08, hat: null,
    clothes: [{ t: "plain", color: coat }, { t: "band", s0: 0.36, s1: 0.48, color: BELT }, { t: "buttons", ang: 0, s0: 0.55, s1: 1.05, n: 3, r: 0.035, color: "#2e3238" },
      { t: "buttons", ang: 0, s0: 0.41, s1: 0.43, n: 1, r: 0.05, color: BUCKLE }],
    hair: { color: fur, theta: 0.95, vol: 1.35, spikes: 0, tufts: 0 },
    coatTail: { color: coat, length: 0.75 },
    ...extra },
  face: { eyes: "O", mouth: "smile", eyesY: 0.03, ...face },
});

/** the GHOST: a white sheet over the greatcoat, knotted at the neck; calm half-moon eyes */
export const GHOST: CastMember = {
  id: "ghost",
  style: { ...BASE, width: 1.12, hat: null,
    clothes: [{ t: "plain", color: SHEET }, { t: "open", s0: 0.3, s1: 0.95, a0: 0.18, a1: 0.05, inner: COAT }, { t: "band", s0: 1.12, s1: 1.2, color: "#dfe3ea" }],
    hair: { color: FUR, theta: 0.95, vol: 1.35, spikes: 0, tufts: 0 },
    coatTail: { color: SHEET, lining: "#dde3ec", length: 1.0 },
    furCollar: { color: "#e9edf3", s: 0.9, thick: 0.9 } },
  face: { eyes: "moon", lid: 0.45, mouth: "smirk", mouthTilt: 0.08, eyesY: 0.03, brows: { ang: -0.06, height: 0 } },
};
export const SOLDIERS: CastMember[] = [
  soldier("s1", COAT, FUR, { mark: { t: "mustache" } }, { eyes: "moon", lid: 0.4 }),
  soldier("s2", COAT2, FUR2, {}, { eyes: "O" }),
  soldier("s3", "#646b73", FUR, { width: 1.0, size: 0.96 }, { eyes: "chevron" }),
  soldier("s4", "#737a83", FUR2, { width: 1.16 }, { eyes: "line" }),
];
export const LAUGH: Partial<Face> = { eyes: "arc", mouth: "laugh", mouthOpen: 0.9, brows: { ang: 0.18, height: 0.05 } };
export const PROUD: Partial<Face> = { eyes: "moon", lid: 0.5, mouth: "smile", brows: { ang: 0.1, height: 0.03 } };
/** the patrol at night: 12 men (the soldier styles repeated) */
export const PATROL: CastMember[] = Array.from({ length: 11 }, (_, i) => ({ ...SOLDIERS[i % 4], id: `p${i}`, face: { ...SOLDIERS[i % 4].face, eyes: "O" as const, mouth: "line" as const } }));
