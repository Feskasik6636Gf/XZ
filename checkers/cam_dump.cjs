#!/usr/bin/env node
// Dump the camera of every video frame (basis + the world frame it shows) so hit_scan.py can keep only the
// collisions the lens actually sees.
const path = require("path");
const fs = require("fs");
const { pathToFileURL } = require("url");

const HELP = `usage: node cam_dump.cjs <camera source> [--out cam.json] [--fps 30] [--width 1080] [--height 1920]

<camera source> is ONE of:

  1) a JavaScript module (.cjs / .js CommonJS, or .mjs ES module), e.g. your story/camera code bundled with
     esbuild:  npx esbuild src/camera.ts --bundle --platform=node --format=cjs --outfile=out/camera.cjs
     It must export either
       cameraAt(f) -> { pos: [x,y,z], look: [x,y,z], fov: vertical degrees, sf?: world frame }
     or the shot-based pair
       shotAt(f)          -> { id }                       the shot shown on video frame f
       camAt(shotId, f)   -> { pos: [x,y,z], look: [x,y,z], fov: vertical degrees }
     plus
       TOTAL (or TOTAL_REAL)   number of video frames
     and optionally
       canon(f)           -> the canonical frame for video frame f (when a second-language cut is retimed;
                             default: f itself)
       worldT(shotId, f)  -> the world time in seconds that shot is staged at (default: f / fps)

  2) a JSON file with the camera already sampled per video frame:
       [ { "f": 0, "pos": [x,y,z], "look": [x,y,z], "fov": 40, "sf": 0 }, ... ]
     or { "frames": [ ... ] }.  "sf" (world frame) defaults to "f".

Output (stdout or --out): a JSON array, one object per video frame
  { f, g, id, sf, pos, fw, rt, up, tv, th }
  f = video frame, g = canonical frame, id = shot id, sf = world frame (matches the f of the HIT log lines),
  fw/rt/up = unit forward/right/up vectors (world up = +Y), tv = tan(vertical fov / 2), th = tv * width / height.

examples:
  node cam_dump.cjs out/camera.cjs --out out/cam.json
  node cam_dump.cjs out/camera_track.json --out out/cam.json --width 1080 --height 1920
then:
  python hit_scan.py out/check_en.log --cam out/cam.json

requires: Node.js 18+ (no npm packages)`;

function parseArgs(argv) {
  const o = { src: null, out: null, fps: 30, width: 1080, height: 1920 };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "-h" || a === "--help") { console.log(HELP); process.exit(0); }
    else if (a === "--out") o.out = argv[++i];
    else if (a === "--fps") o.fps = Number(argv[++i]);
    else if (a === "--width") o.width = Number(argv[++i]);
    else if (a === "--height") o.height = Number(argv[++i]);
    else if (a.startsWith("--")) { console.error(`unknown option ${a}\n\n${HELP}`); process.exit(2); }
    else if (!o.src) o.src = a;
    else { console.error(`unexpected argument ${a}`); process.exit(2); }
  }
  if (!o.src) { console.error(HELP); process.exit(2); }
  for (const k of ["fps", "width", "height"]) if (!(o[k] > 0)) { console.error(`--${k} must be a positive number`); process.exit(2); }
  return o;
}

const sub = (a, b) => a.map((v, i) => v - b[i]);
const nrm = (a) => { const n = Math.hypot(...a) || 1; return a.map((v) => v / n); };
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];

function basis(c, aspect) {
  const fw = nrm(sub(c.look, c.pos)), rt = nrm(cross(fw, [0, 1, 0])), up = cross(rt, fw);
  const tv = Math.tan((c.fov * Math.PI) / 360);
  return { pos: c.pos, fw, rt, up, tv, th: tv * aspect };
}

async function loadModule(p) {
  if (p.endsWith(".mjs")) return await import(pathToFileURL(p).href);
  return require(p);
}

async function main() {
  const o = parseArgs(process.argv.slice(2));
  const src = path.resolve(o.src);
  if (!fs.existsSync(src)) { console.error(`not found: ${src}`); process.exit(2); }
  const aspect = o.width / o.height, out = [];

  if (src.toLowerCase().endsWith(".json")) {
    const j = JSON.parse(fs.readFileSync(src, "utf8"));
    const frames = Array.isArray(j) ? j : j.frames;
    if (!Array.isArray(frames)) { console.error("JSON must be an array of frames or { frames: [...] }"); process.exit(2); }
    frames.forEach((c, i) => {
      const f = c.f ?? i;
      out.push({ f, g: f, id: c.id ?? null, sf: c.sf ?? f, ...basis(c, aspect) });
    });
  } else {
    const m = await loadModule(src);
    const S = m.default && !m.camAt && !m.cameraAt ? m.default : m;
    const N = S.TOTAL_REAL ?? S.TOTAL;
    if (!(N > 0)) { console.error("the module must export TOTAL (or TOTAL_REAL): the number of video frames"); process.exit(2); }
    const CN = S.canon ?? ((f) => f);
    if (S.cameraAt) {
      for (let f = 0; f < N; f++) {
        const g = CN(f), c = S.cameraAt(g);
        out.push({ f, g, id: null, sf: c.sf ?? g, ...basis(c, aspect) });
      }
    } else if (S.shotAt && S.camAt) {
      const WT = S.worldT ?? ((_id, g) => g / o.fps);
      for (let f = 0; f < N; f++) {
        const g = CN(f), sh = S.shotAt(g), c = S.camAt(sh.id, g);
        out.push({ f, g, id: sh.id, sf: Math.round(WT(sh.id, g) * o.fps), ...basis(c, aspect) });
      }
    } else {
      console.error("the module must export cameraAt(f), or shotAt(f) + camAt(shotId, f) (see --help)");
      process.exit(2);
    }
  }

  const txt = JSON.stringify(out);
  if (o.out) { fs.mkdirSync(path.dirname(path.resolve(o.out)), { recursive: true }); fs.writeFileSync(o.out, txt); console.error(`wrote ${out.length} frames -> ${o.out}`); }
  else process.stdout.write(txt);
}

main().catch((e) => { console.error(e && e.stack ? e.stack : String(e)); process.exit(1); });
