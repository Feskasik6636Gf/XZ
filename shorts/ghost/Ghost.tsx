// Ghost short · THE COMPOSITION: one world, ten sections cut to the voice. Word-by-word captions, the voice on the track.
import React, { useEffect, useLayoutEffect, useMemo, useState } from "react";
import { AbsoluteFill, Audio, continueRender, delayRender, staticFile, useCurrentFrame } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import { buildCharacter, disposeCharacter, type Env } from "../../kit/character/build";
import { mountWorld, snowY } from "./world";
import { actorsAt, ghostHand } from "./acting";
import { shot, hourOf, WIDTH, HEIGHT, WORDS_F, D_SCALE } from "./layout";

const Inner: React.FC = () => {
  const F = useCurrentFrame();
  const { camera, scene, gl, advance, invalidate } = useThree(), cam = camera as THREE.PerspectiveCamera;
  const W = useMemo(() => mountWorld(scene, gl), [scene, gl]);
  const [handle] = useState(() => delayRender("skies and textures"));
  useEffect(() => { (async () => { try { await W.load(); } catch (e) { console.error(e); }
    advance(performance.now()); requestAnimationFrame(() => { advance(performance.now()); continueRender(handle); }); })(); }, [W, handle, advance]);

  const s = shot(F), cp = new THREE.Vector3(...s.pos), tp = new THREE.Vector3(...s.target);
  const fwd = tp.clone().sub(cp).normalize(), up = new THREE.Vector3(0, 1, 0).applyAxisAngle(fwd, THREE.MathUtils.degToRad(s.roll));
  cam.position.copy(cp); cam.up.copy(up); cam.lookAt(tp); cam.fov = s.fov; cam.near = 0.05; cam.far = 2500; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
  const hand = ghostHand(F);
  const e = W.update(F, cam, hourOf(F), hand);

  const camD = W.chars.worldToLocal(cam.position.clone()), qInv = W.chars.getWorldQuaternion(new THREE.Quaternion()).invert();
  const keyD = new THREE.Vector3(...e.character.key.dir).applyQuaternion(qInv);
  const env: Env = { cam: [camD.x, camD.y, camD.z], light: [keyD.x, keyD.y, keyD.z], shadow: e.character.shadow, shadowStrength: e.character.shadowStrength, shadowLength: e.character.shadowLength };
  useLayoutEffect(() => {
    const gs = actorsAt(F).filter((a) => !a.hidden).map((a) => { const g = buildCharacter(a.pose, a.style, env);
      g.position.y = snowY(a.pose.hips[0] * D_SCALE, a.pose.hips[2] * D_SCALE) / D_SCALE; return g; });
    gs.forEach((g) => W.chars.add(g));
    W.siteLight(W.chars, e);
    invalidate();
    return () => gs.forEach((g) => { W.chars.remove(g); disposeCharacter(g); });
  });
  return null;
};

/** captions: lines of up to 4 words (a line also ends on . , ? !), the current word highlighted */
const LINES = (() => { const out: typeof WORDS_F[] = []; let cur: typeof WORDS_F = [];
  for (const w of WORDS_F) { cur.push(w); if (cur.length >= 4 || /[.,?!]$/.test(w.t) && cur.length >= 2) { out.push(cur); cur = []; } }
  if (cur.length) out.push(cur); return out; })();
const Captions: React.FC = () => {
  const F = useCurrentFrame(), line = LINES.find((l, i) => F >= l[0].f0 - 2 && F < (LINES[i + 1]?.[0].f0 ?? l[l.length - 1].f1 + 12) - 2);
  if (!line) return null;
  return (
    <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: 330, pointerEvents: "none" }}>
      <div style={{ maxWidth: 660, display: "flex", flexWrap: "wrap", justifyContent: "center", columnGap: 16, rowGap: 4, textAlign: "center", fontFamily: "Arial Black, Arial, sans-serif", fontSize: 50, lineHeight: 1.18, fontWeight: 900, textTransform: "uppercase" }}>
        {line.map((w, i) => { const on = F >= w.f0 && F < w.f1 + 2, shown = F >= w.f0;
          return <span key={i} style={{ color: on ? "#ffd23a" : "#ffffff", opacity: shown ? 1 : 0, WebkitTextStroke: "7px #10121a", paintOrder: "stroke",
            display: "inline-block", transform: `scale(${on ? 1.08 : 1})` }}>{w.t.replace(/[.,]$/, "")}</span>; })}
      </div>
    </AbsoluteFill>
  );
};

export const Ghost: React.FC<{ captions?: boolean; audio?: boolean }> = ({ captions = true, audio = false }) => (
  <AbsoluteFill style={{ backgroundColor: "#dfe7f2" }}>
    <ThreeCanvas width={WIDTH} height={HEIGHT} shadows gl={{ antialias: true, stencil: false, powerPreference: "high-performance" }} camera={{ fov: 50, near: 0.05, far: 2500 }}>
      <Inner />
    </ThreeCanvas>
    <AbsoluteFill style={{ background: "radial-gradient(ellipse 80% 70% at 50% 48%, rgba(0,0,0,0) 62%, rgba(10,14,30,0.3) 100%)", pointerEvents: "none" }} />
    {captions && <Captions />}
    {audio && <Audio src={staticFile("ghost/voice_ru.wav")} />}
  </AbsoluteFill>
);
