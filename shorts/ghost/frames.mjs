import { readFileSync } from "node:fs";
const w = JSON.parse(readFileSync(new URL("./words_ru.json", import.meta.url)));
export const FRAMES = Math.ceil(w[w.length - 1].b * 30) + 12;
