// Ghost short · THE WORLD: a snowy front line in winter 1942. Snow field, our trench parapet of snow-capped sandbags and logs,
// barbed wire, anti-tank hedgehogs, birch and fir woods, the enemy line far away, a machine-gun nest, a moon, a flare. Metres.
import * as THREE from "three";
import { staticFile } from "remotion";
import { Builder } from "../../kit/builder";
import { inkOutline, INK } from "../../kit/ink";
import { texBase, texturesReady } from "../../kit/materials";
import { paintedWood, flatPaint, paintedMetal } from "../../kit/painted_wood";
import { applySiteLight, type Lamp } from "../../kit/character/paint";
import { mountLights, skyUrls, haloTex, type Hour, type Lights } from "./lights";
import { D_SCALE, PARAPET_Z, WIRE_Z, ENEMY_Z, MG_AT, DRIFT_AT, FLARE, MG_FIRE, SEC } from "./layout";

export type HourMix = { a: Hour; b?: Hour; k?: number };
const rnd = (s: number) => () => { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; };

/** height of the snow at (x, z): flat on the trench strip, soft drifts elsewhere */
export const snowY = (x: number, z: number) => {
  const flat = Math.min(1, Math.max(0, (Math.abs(z - 0.2) - 1.6) / 4));
  const n = 0.22 * Math.sin(x * 0.21 + 1.3) * Math.sin(z * 0.17 - 0.4) + 0.12 * Math.sin(x * 0.53 - z * 0.31) + 0.07 * Math.sin(x * 1.1 + z * 0.9);
  const far = Math.min(1, Math.max(0, (-z - 120) / 80)) * 6 * (0.5 + 0.5 * Math.sin(x * 0.02));
  return (n + 0.15) * flat + far;
};

const snowMat = () => {
  const c = document.createElement("canvas"); c.width = c.height = 512; const g = c.getContext("2d")!, R = rnd(11);
  g.fillStyle = "#f3f6fb"; g.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 260; i++) { g.fillStyle = `rgba(${R() < 0.5 ? "190,206,232" : "255,255,255"},${0.08 + 0.12 * R()})`; g.beginPath(); g.ellipse(R() * 512, R() * 512, 8 + 40 * R(), 3 + 10 * R(), R() * 3, 0, 7); g.fill(); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(90, 90);
  return new THREE.MeshStandardMaterial({ map: t, color: "#ffffff", roughness: 0.92, metalness: 0 });
};
const birchMat = () => {
  const c = document.createElement("canvas"); c.width = 128; c.height = 512; const g = c.getContext("2d")!, R = rnd(5);
  g.fillStyle = "#f1eee6"; g.fillRect(0, 0, 128, 512);
  for (let i = 0; i < 40; i++) { g.fillStyle = "#2a2622"; const y = R() * 512, w = 20 + 60 * R(); g.fillRect(R() * 128 - w / 2, y, w, 3 + 7 * R()); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(1, 3);
  return new THREE.MeshStandardMaterial({ map: t, roughness: 0.85 });
};
const mapTex = () => {
  const c = document.createElement("canvas"); c.width = 256; c.height = 192; const g = c.getContext("2d")!;
  g.fillStyle = "#efe3c4"; g.fillRect(0, 0, 256, 192); g.strokeStyle = "#8a6b3c"; g.lineWidth = 3; g.strokeRect(6, 6, 244, 180);
  g.strokeStyle = "#5a6b8a"; g.lineWidth = 2; g.beginPath(); g.moveTo(10, 140); g.bezierCurveTo(80, 100, 150, 160, 246, 110); g.stroke();
  g.strokeStyle = "#3b3b3b"; g.setLineDash([6, 5]); g.beginPath(); g.moveTo(20, 60); g.lineTo(236, 52); g.stroke(); g.setLineDash([]);
  g.strokeStyle = "#d02a20"; g.lineWidth = 4; for (const [x, y] of [[60, 70], [128, 62], [190, 74], [100, 120]]) { g.beginPath(); g.moveTo(x - 8, y - 8); g.lineTo(x + 8, y + 8); g.moveTo(x + 8, y - 8); g.lineTo(x - 8, y + 8); g.stroke(); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
};

export const mountWorld = (scene: THREE.Scene, gl: THREE.WebGLRenderer) => {
  texBase(staticFile("tex/"));
  gl.toneMapping = THREE.NeutralToneMapping; gl.toneMappingExposure = 1.0;
  const root = new THREE.Group(), L: Lights = mountLights(scene, gl), R = rnd(42);

  // ---------- snow ground ----------
  const gg = new THREE.PlaneGeometry(700, 700, 280, 280); gg.rotateX(-Math.PI / 2);
  const P = gg.attributes.position as THREE.BufferAttribute;
  for (let i = 0; i < P.count; i++) { const x = P.getX(i), z = P.getZ(i); P.setY(i, snowY(x, z)); }
  gg.computeVertexNormals();
  const ground = new THREE.Mesh(gg, snowMat()); ground.receiveShadow = true; root.add(ground);

  // ---------- our trench: parapet of sandbags with a snow cap, log revetment, posts ----------
  const bag = flatPaint("#a8956f", 0.9), snow = flatPaint("#f6f8fc", 0.95), logs = paintedWood({ base: "#7b5a3a", width: 0.18, metres: 2, grain: 1 }), dark = flatPaint("#2c2724", 0.8);
  const A = new Builder();
  for (let row = 0; row < 3; row++) for (let x = -14; x <= 14; x += 0.62) {
    const xx = x + (row % 2) * 0.31 + 0.04 * (R() - 0.5);
    A.ball(0.34, bag, xx, 0.17 + row * 0.27, PARAPET_Z - 0.05 * row, [1, 0.42, 0.62]);
  }
  for (let x = -14; x <= 14; x += 0.9) A.ball(0.62, snow, x + 0.2 * R(), 0.86, PARAPET_Z - 0.05, [0.9, 0.22, 0.6]);
  for (let x = -14; x <= 14; x += 2.2) A.cyl(0.07, 1.25, logs, x, 0.6, PARAPET_Z + 0.32, [0.05 * (R() - 0.5), 0, 0.05], 10);
  A.cyl(0.08, 28, logs, 0, 0.12, PARAPET_Z + 0.33, [0, 0, Math.PI / 2], 10); A.cyl(0.08, 28, logs, 0, 0.32, PARAPET_Z + 0.33, [0, 0, Math.PI / 2], 10);
  // a rear bank of snow behind the trench, a stack of ammo boxes and a shovel
  for (let x = -14; x <= 14; x += 1.1) A.ball(0.9, snow, x + 0.3 * R(), 0.05, 2.6 + 0.3 * R(), [1, 0.38, 0.7]);
  A.box(0.6, 0.3, 0.35, paintedWood({ base: "#5f6b3f", width: 0.15, metres: 1 }), -8.6, 0.15, 1.7, 0.02); A.box(0.6, 0.3, 0.35, paintedWood({ base: "#5f6b3f", width: 0.15, metres: 1 }), -8.55, 0.45, 1.7, 0.02, [0, 0.3, 0]);
  A.cyl(0.02, 1.2, logs, 4.6, 0.6, -0.55, [0.3, 0, 0.2], 6); A.box(0.22, 0.28, 0.03, paintedMetal("#4c5560"), 4.78, 0.05, -0.52, 0.01, [0.3, 0, 0.2]);
  const trench = A.done(); root.add(trench);

  // ---------- the field: barbed wire, hedgehogs, scattered drifts ----------
  const B = new Builder(), wood = paintedWood({ base: "#5e4630", width: 0.12, metres: 1 }), iron = paintedMetal("#3a3e44", { rough: 0.6 });
  for (let x = -40; x <= 40; x += 3) {
    const y0 = snowY(x, WIRE_Z); B.cyl(0.05, 1.3, wood, x, y0 + 0.5, WIRE_Z, [0.08 * (R() - 0.5), 0, 0.08 * (R() - 0.5)], 6);
    for (const h of [0.35, 0.7, 1.05]) B.cyl(0.008, 3.05, iron, x + 1.5, y0 + h + 0.05 * Math.sin(x), WIRE_Z, [0, 0, Math.PI / 2], 4);
    B.cyl(0.008, 3.6, iron, x + 1.5, y0 + 0.65, WIRE_Z, [0, 0, Math.PI / 2 - 0.38], 4); B.cyl(0.008, 3.6, iron, x + 1.5, y0 + 0.65, WIRE_Z, [0, 0, Math.PI / 2 + 0.38], 4);
  }
  for (const [x, z] of [[-9, -34], [7, -40], [-13, -50], [12, -30], [-14, -58], [16, -70]]) {
    const y0 = snowY(x, z); B.at([x, y0 + 0.55, z], [0, R() * 3, 0], 1, () => { B.box(1.7, 0.14, 0.14, iron, 0, 0, 0, 0, [0, 0, 0.7]); B.box(1.7, 0.14, 0.14, iron, 0, 0, 0, 0, [0, 0, -0.7]); B.box(0.14, 0.14, 1.7, iron, 0, 0, 0, 0, [0.7, 0, 0]); });
  }
  const drifts: [number, number, number][] = [];
  for (let i = 0; i < 70; i++) { const x = -30 + 60 * R(), z = -6 - 80 * R(); if (Math.abs(z - WIRE_Z) < 2) continue; drifts.push([x, z, 0.6 + 0.8 * R()]); }
  for (const [x, z] of [[DRIFT_AT[0] + 2.5, DRIFT_AT[1] - 1], [DRIFT_AT[0] - 2, DRIFT_AT[1] + 1.5], [MG_AT[0] - 13, MG_AT[1] + 4], [MG_AT[0] - 9, MG_AT[1] + 1], [MG_AT[0] - 15, MG_AT[1] - 1]]) drifts.push([x, z, 0.9]);
  drifts.forEach(([x, z, s]) => B.ball(0.6 * s, snow, x, snowY(x, z) - 0.05, z, [1.5, 0.45, 1]));
  root.add(B.done());

  // ---------- the enemy line and the machine-gun nest ----------
  const E = new Builder();
  for (let x = -60; x <= 60; x += 0.9) E.ball(0.5, x % 3 < 1 ? bag : snow, x, snowY(x, ENEMY_Z) + 0.25, ENEMY_Z + 0.2 * Math.sin(x), [1.1, 0.5, 0.7]);
  const mgY = snowY(MG_AT[0], MG_AT[1]);
  for (let a = 0; a < 16; a++) { const t = (a / 16) * Math.PI * 1.6 - 0.3 + Math.PI / 2; for (let r = 0; r < 2; r++) E.ball(0.34, a % 2 ? bag : snow, MG_AT[0] + 1.3 * Math.cos(t), mgY + 0.15 + 0.27 * r, MG_AT[1] + 1.3 * Math.sin(t), [1, 0.42, 0.62]); }
  E.at([MG_AT[0], mgY + 0.62, MG_AT[1] + 0.5], [0, 0, 0], 1, () => { E.box(0.14, 0.16, 0.7, iron, 0, 0, 0, 0.02); E.cyl(0.03, 0.8, iron, 0, 0.02, 0.7, [Math.PI / 2, 0, 0], 8); E.cyl(0.055, 0.3, iron, 0, 0.02, 0.45, [Math.PI / 2, 0, 0], 8);
    E.cyl(0.015, 0.7, iron, 0.18, -0.3, 0.1, [0, 0, 0.5], 5); E.cyl(0.015, 0.7, iron, -0.18, -0.3, 0.1, [0, 0, -0.5], 5); E.cyl(0.015, 0.7, iron, 0, -0.3, -0.2, [-0.5, 0, 0], 5); });
  root.add(E.done());
  const flash = new THREE.Sprite(new THREE.SpriteMaterial({ map: haloTex(), color: "#ffd27a", blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false, transparent: true, fog: false }));
  flash.position.set(MG_AT[0], mgY + 0.64, MG_AT[1] + 1.3); flash.scale.setScalar(1.6); root.add(flash);
  const mgLight = new THREE.PointLight("#ffc070", 0, 18, 1.5); mgLight.position.copy(flash.position); root.add(mgLight);

  // ---------- woods: firs and birches on both sides, a dark wall of firs behind the enemy line ----------
  const T = new Builder(), fir = flatPaint("#2d4a3c", 0.85), firD = flatPaint("#223a30", 0.85), birch = birchMat(), twig = flatPaint("#3e3029", 0.9), bark = flatPaint("#4a3626", 0.9);
  const firAt = (x: number, z: number, h: number) => { const y0 = snowY(x, z); T.cyl(0.12 * h / 6, h * 0.3, bark, x, y0 + h * 0.15, z, [0, 0, 0], 6);
    for (let k = 0; k < 4; k++) { const r = (1 - k * 0.22) * h * 0.24, y = y0 + h * (0.25 + k * 0.17); T.cyl(0.01, h * 0.3, k % 2 ? fir : firD, x, y, z, [0, R(), 0], 9, r).cyl(0.01, h * 0.12, snow, x, y + h * 0.05, z, [0, 0, 0], 9, r * 0.75); } };
  const birchAt = (x: number, z: number, h: number) => { const y0 = snowY(x, z); T.cyl(0.09 + 0.06 * R(), h, birch, x, y0 + h / 2, z, [0.04 * (R() - 0.5), 0, 0.04 * (R() - 0.5)], 10, 0.05);
    for (let k = 0; k < 5; k++) { const a = R() * 6.28, y = y0 + h * (0.6 + 0.08 * k); T.cyl(0.025, h * 0.28, twig, x + 0.35 * Math.cos(a) * h * 0.06, y + h * 0.1, z + 0.35 * Math.sin(a) * h * 0.06, [0.6 * Math.sin(a), 0, 0.6 * Math.cos(a)], 5, 0.008); } };
  for (let i = 0; i < 170; i++) { const x = -160 + 320 * R(), z = ENEMY_Z - 30 - 60 * R(); firAt(x, z, 9 + 8 * R()); }
  for (let i = 0; i < 70; i++) { const side = R() < 0.5 ? -1 : 1, x = side * (22 + 40 * R()), z = 10 - 90 * R(); R() < 0.5 ? firAt(x, z, 7 + 6 * R()) : birchAt(x, z, 8 + 6 * R()); }
  for (let i = 0; i < 40; i++) { const x = -60 + 120 * R(), z = 14 + 50 * R(); R() < 0.6 ? firAt(x, z, 8 + 7 * R()) : birchAt(x, z, 9 + 5 * R()); }
  birchAt(-16, 1.5, 11); birchAt(-17.5, -2, 9); birchAt(16.5, 3, 10); firAt(18, -1, 9);
  const woods = T.done(); root.add(woods);

  // ---------- the Ghost's snowdrift (the sheet over him), the map, the moon, the flare ----------
  const sheetMat = flatPaint("#f7f9fc", 0.95);
  const dg = new THREE.SphereGeometry(1, 24, 14); const dp = dg.attributes.position as THREE.BufferAttribute;
  for (let i = 0; i < dp.count; i++) { const x = dp.getX(i), y = dp.getY(i), z = dp.getZ(i), k = 1 + 0.08 * Math.sin(x * 5 + z * 3) + 0.05 * Math.sin(z * 7); dp.setXYZ(i, x * k, Math.max(y, -0.1) * k, z * k); }
  dg.computeVertexNormals();
  const mound = new THREE.Mesh(dg, sheetMat); mound.castShadow = mound.receiveShadow = true; root.add(mound);
  const map = new THREE.Mesh(new THREE.PlaneGeometry(0.62, 0.46), new THREE.MeshStandardMaterial({ map: mapTex(), roughness: 0.9, side: THREE.DoubleSide })); map.userData.noInk = true;
  const moon = new THREE.Sprite(new THREE.SpriteMaterial({ map: (() => { const c = document.createElement("canvas"); c.width = c.height = 256; const g = c.getContext("2d")!;
    const gr = g.createRadialGradient(128, 128, 30, 128, 128, 128); gr.addColorStop(0, "rgba(220,232,255,0.55)"); gr.addColorStop(1, "rgba(220,232,255,0)"); g.fillStyle = gr; g.fillRect(0, 0, 256, 256);
    g.fillStyle = "#f6f8ff"; g.beginPath(); g.arc(128, 128, 34, 0, 7); g.fill(); g.fillStyle = "rgba(180,192,220,0.5)"; g.beginPath(); g.arc(116, 120, 8, 0, 7); g.arc(140, 140, 6, 0, 7); g.arc(136, 112, 4, 0, 7); g.fill();
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t; })(), toneMapped: false, fog: false, transparent: true, depthWrite: false }));
  moon.renderOrder = -7; scene.add(moon);
  const flare = new THREE.Sprite(new THREE.SpriteMaterial({ map: haloTex(), color: "#f4ffe8", blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false, transparent: true, fog: false }));
  const flareLight = new THREE.PointLight("#eaffdc", 0, 160, 1.2); root.add(flare, flareLight);

  inkOutline(trench, { width: 0.018, min: 1.6, max: 6 }); inkOutline(woods, { width: 0.03, min: 2, max: 7 });
  scene.add(root);
  const chars = new THREE.Group(); chars.scale.setScalar(D_SCALE); root.add(chars);
  chars.add(map);

  const flarePos = (F: number) => { const a = FLARE.from, p = FLARE.peak, up = Math.min(1, (F - FLARE.f0) / (FLARE.top - FLARE.f0)), fall = Math.max(0, (F - FLARE.top) / (FLARE.f1 - FLARE.top));
    return up < 1 ? new THREE.Vector3(a[0] + (p[0] - a[0]) * up, a[1] + (p[1] - a[1]) * Math.sin(up * Math.PI / 2), a[2] + (p[2] - a[2]) * up) : new THREE.Vector3(p[0] + 4 * fall, p[1] - 22 * fall * fall, p[2] + 6 * fall); };
  let flareOn = 0;

  return { root, L, chars, map,
    load: async () => { await L.load(skyUrls(staticFile)); await texturesReady(); },
    update: (F: number, cam: THREE.PerspectiveCamera, h: HourMix, ghostHand: [number, number, number] | null) => {
      const e = L.blend(h.a, h.b ?? h.a, h.k ?? 0), night = h.a === "night" ? 1 : 0;
      L.light.fit(cam, 30, 16); scene.userData.camera = cam;
      // moon: in the night sky where the moonlight comes from
      moon.visible = night > 0; moon.position.copy(cam.position).addScaledVector(e.sun, 600); moon.scale.setScalar(600 * 0.16);
      // flare: rises, hangs, falls; it lights the field cold white
      const fOn = F >= FLARE.f0 && F < FLARE.f1; flareOn = fOn ? Math.min(1, (F - FLARE.f0) / 6) * (1 - Math.max(0, (F - FLARE.f1 + 20) / 20)) : 0;
      flare.visible = flareOn > 0; if (fOn) { const p = flarePos(F); flare.position.copy(p); flareLight.position.copy(p); flare.scale.setScalar(9 + 2 * Math.sin(F * 1.7)); }
      flareLight.intensity = 2600 * flareOn * (0.9 + 0.1 * Math.sin(F * 2.3));
      // machine gun: muzzle flashes every 3 frames while it fires
      const firing = F >= MG_FIRE[0] && F < MG_FIRE[1] && F % 3 !== 2; flash.visible = firing; mgLight.intensity = firing ? 40 : 0;
      // the Ghost's sheet: lies over him at "Простыня легла…", then crawls past the machine gun
      const sd = F >= SEC.drift[0] && F < SEC.drift[1], sc = F >= SEC.crawl[0] && F < SEC.crawl[1];
      mound.visible = sd ? F >= 1192 : sc;
      if (mound.visible) {
        const grow = sd ? Math.min(1, (F - 1192) / 22) : 1;
        let x = DRIFT_AT[0], z = DRIFT_AT[1];
        if (sc) { const q = (F - SEC.crawl[0]) / (SEC.crawl[1] - SEC.crawl[0]); x = MG_AT[0] - 14 + 6 * q; z = MG_AT[1] + 2.5 - 2 * q; }
        const wob = sc ? 0.04 * Math.sin(F * 0.4) : 0;
        mound.position.set(x, snowY(x, z) - 0.05, z); mound.scale.set(0.95 * grow, (0.42 + wob) * grow, 1.15 * grow); mound.rotation.y = sc ? 0.3 : 0.2;
      }
      map.visible = !!ghostHand; if (ghostHand) { map.position.set(ghostHand[0], ghostHand[1] + 0.25, ghostHand[2] + 0.05); const c = chars.worldToLocal(cam.position.clone()); map.lookAt(c); map.rotateZ(-0.12); }
      INK.color.set(night ? "#0a0f22" : "#24160e");
      return { ...e, night, flareOn };
    },
    siteLight: (group: THREE.Object3D, e: { character: { color: string; ambient: string }; flareOn: number }) => {
      const lamps: Lamp[] = [];
      if (e.flareOn > 0) { const p = group.worldToLocal(flareLight.getWorldPosition(new THREE.Vector3())); lamps.push({ pos: [p.x, p.y, p.z], color: "#eaffdc", strength: 1.4 * e.flareOn, reach: 90 / D_SCALE }); }
      applySiteLight(group, { color: e.character.color, ambient: e.character.ambient, lamps });
    },
  };
};
