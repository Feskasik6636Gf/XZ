// Пословные тайминги озвучки В ВРЕМЕНИ ФИЛЬМА (секунды). Файл src/film/words.json пишет tools/voice.py (draft — черновой, build — по озвучке)
// (после раскладки фраз голоса по фильму). Формат: [[начало, конец, "слово"], ...].
import W from '../film/words.json';

export type Word = [number, number, string];
export const WORDS = W as unknown as Word[];
const norm = (s: string) => s.toLowerCase().replace(/ё/g, 'е').replace(/[^\p{L}\p{N}]/gu, '');

function find(word: string, n: number): Word {
	const k = norm(word); let c = 0;
	for (const w of WORDS) if (norm(w[2]) === k && ++c === n) return w;
	throw new Error(`[words] нет слова "${word}" #${n} в src/film/words.json`);
}
/** начало n-го вхождения слова (n с 1), секунды фильма */
export const at = (word: string, n = 1) => find(word, n)[0];
/** конец n-го вхождения слова */
export const end = (word: string, n = 1) => find(word, n)[1];
/** точка склейки: за lead секунд до слова, по сетке кадров 30 к/с */
export const cut = (word: string, n = 1, lead = 2 / 40) => Math.max(0, Math.round((at(word, n) - lead) * 40) / 40);
/** конец речи + хвост, по сетке кадров */
export const voEnd = (tail = 0.6) => (WORDS.length ? Math.ceil((WORDS[WORDS.length - 1][1] + tail) * 40) / 40 : 0);
