// Каст фильма «1000 лет за один день». Герой — LOOKS.you (красное худи, каштановые пряди) без изменений.
// Новые: prof (учёный, седой, очки, белый халат), doc (врач, пучок, очки), foe (боец симуляции, громила с бородой),
// rival (сильный соперник из прошлого, бирюзовая майка, колючая стрижка).
import {HEAD_DESIGNS} from '../engine/heads';
import {ADULTFACE, TEEN, WOMAN, LOOKS} from '../engine/char';
import {defineHead, defineLook} from '../kit/cast';

// учёный: вытянутое лицо, высокий лоб, зачёс на бок, крупный нос
const profHead = defineHead({
	...HEAD_DESIGNS.adultM, key: 'kaiProf',
	knots: [[-0.014, 0.060, 0.060, -0.084, 2.15], [-0.002, 0.068, 0.080, -0.083, 2.2], [0.010, 0.074, 0.096, -0.082, 2.3], [0.026, 0.078, 0.104, -0.083, 2.2],
		[0.048, 0.081, 0.106, -0.086, 2.1], [0.074, 0.083, 0.106, -0.091, 2.05], [0.100, 0.085, 0.104, -0.097, 2.0], [0.125, 0.086, 0.101, -0.101, 2.0], [0.148, 0.085, 0.097, -0.102, 2.0]],
	nose: {root: 0.104, tip: 0.056, h: 0.017, w: 0.0105, wing: 0.003},
	brow: 0.004, cheekbone: 0.002, chin: 0.002,
	hair: {style: 'swept', part: -0.5, fringeY: 0.15},
});
defineLook('prof', {
	skin: '#e6b892', skinShade: '#b4805e', joint: '', top: '#f2efe8', bottom: '#3c4150', shoes: '#2a2a33', hair: '#c9c9d4', design: profHead,
	shape: {...TEEN, thick: {...TEEN.thick, chest: [0.94, 0.9], spine: [0.92, 0.92]}, head: 1.12}, soft: 0.7, belly: 0.3,
	face: {...ADULTFACE, iris: '#3a4a5a', brow: '#9a9aa8', glasses: true, wrinkles: true, cheekLines: 0.7},
	outfit: {top: 'cardigan', topA: '#f2efe8', topB: '#dcd8cf', topC: '#6a8aa8', under: '#7a9ab8', hem: -0.3, bottom: 'pants', botA: '#3c4150', shoes: 'flat', shoeA: '#2a2a33'},
}, 'ual1');

// врач: женская голова с пучком, тёмные волосы, очки
const docHead = defineHead({...HEAD_DESIGNS.adultFbun, key: 'kaiDoc', nose: {root: 0.098, tip: 0.060, h: 0.011, w: 0.0085, wing: 0.0024}});
defineLook('doc', {
	base: 'female', skin: '#c98e6a', skinShade: '#9a6248', joint: '', top: '#f4f1ea', bottom: '#2f4a5a', shoes: '#efe9dc', hair: '#1e1820', design: docHead,
	shape: WOMAN, soft: 0.8,
	face: {...ADULTFACE, iris: '#2a1a14', lashes: 3, cheekLines: 0.2, glasses: true},
	outfit: {top: 'cardigan', topA: '#f4f1ea', topB: '#dedad0', topC: '#4a8a8a', under: '#4a8a8a', hem: -0.3, bottom: 'pants', botA: '#2f4a5a', shoes: 'flat', shoeA: '#efe9dc'},
}, 'ual2');

// боец симуляции: широкий, борода, короткая стрижка, тёмная майка
const foeHead = defineHead({
	...HEAD_DESIGNS.adultM, key: 'kaiFoe',
	knots: [[-0.014, 0.070, 0.068, -0.084, 2.2], [-0.002, 0.080, 0.090, -0.083, 2.35], [0.010, 0.086, 0.106, -0.082, 2.4], [0.026, 0.088, 0.112, -0.083, 2.3],
		[0.048, 0.089, 0.113, -0.086, 2.2], [0.074, 0.089, 0.111, -0.091, 2.1], [0.100, 0.089, 0.108, -0.097, 2.0], [0.125, 0.088, 0.104, -0.101, 2.0], [0.148, 0.086, 0.098, -0.102, 2.0]],
	nose: {root: 0.102, tip: 0.058, h: 0.017, w: 0.013, wing: 0.0035},
	brow: 0.005, cheekbone: 0.003, chin: 0.0035,
	hair: {style: 'crop'}, beard: {top: 0.045, bulk: 0.7},
});
defineLook('foe', {
	skin: '#b67a58', skinShade: '#86503a', joint: '', top: '#3a3448', bottom: '#5a4a3a', shoes: '#2a2228', hair: '#1c1618', beard: '#241c1e', design: foeHead,
	shape: {thick: {chest: [1.35, 1.25], spine: [1.3, 1.2], hips: [1.15, 1.1], uarm: 1.4, farm: 1.35, thigh: 1.25, calf: 1.2, neck: 1.3}, len: {clav: 1.18}, head: 0.98, hand: 1.18}, soft: 0.5,
	face: {...ADULTFACE, iris: '#2a1a14', brow: '#1c1618', browThick: 2.0, cheekLines: 0.8},
	outfit: {top: 'tank', topA: '#3a3448', topB: '#2c2838', bottom: 'shorts', botA: '#5a4a3a', botB: '#c9a23a', shoes: 'sneaker', shoeA: '#2a2228', shoeB: '#c9a23a', bands: '#c9a23a'},
}, 'ual1');

// соперник из прошлого: жилистый, колючая стрижка, бирюзовая майка
const rivalHead = defineHead({...HEAD_DESIGNS.adultMspiky, key: 'kaiRival', nose: {root: 0.100, tip: 0.060, h: 0.012, w: 0.0095, wing: 0.0026}, cheekbone: 0.003, chin: 0.003});
defineLook('rival', {
	skin: '#e3b08a', skinShade: '#ae7a58', joint: '', top: '#2f8a86', bottom: '#2a2d3a', shoes: '#f0ece0', hair: '#2a1e18', design: rivalHead,
	shape: {...TEEN, thick: {...TEEN.thick, uarm: 0.92, farm: 0.94, chest: [0.98, 0.94]}, head: 1.12}, soft: 0.6,
	face: {...ADULTFACE, iris: '#2a3a2a', brow: '#2a1e18', browThick: 1.8, cheekLines: 0.5},
	outfit: {top: 'tank', topA: '#2f8a86', topB: '#246a68', bottom: 'shorts', botA: '#2a2d3a', botB: '#f0ece0', shoes: 'sneaker', shoeA: '#f0ece0', shoeB: '#2f8a86', bands: '#f0ece0'},
}, 'ual1');

// ---- новые для полного фильма ----
// Элена: соперница в симуляции, тёмные волосы, фиолетовая спортивная майка
const elenaHead = defineHead({...HEAD_DESIGNS.adultF, key: 'kaiElena', nose: {root: 0.096, tip: 0.058, h: 0.010, w: 0.0082, wing: 0.0022}, hair: {style: 'bunback'}});
defineLook('elena', {
	base: 'female', skin: '#e8b996', skinShade: '#b98463', joint: '', top: '#6a3d9a', bottom: '#23202e', shoes: '#f0ece0', hair: '#2a1a22', design: elenaHead,
	shape: WOMAN, soft: 0.7,
	face: {...ADULTFACE, iris: '#4a3020', lashes: 3, cheekLines: 0.1},
	outfit: {top: 'tank', topA: '#6a3d9a', topB: '#4e2c74', bottom: 'shorts', botA: '#23202e', botB: '#e0c060', shoes: 'sneaker', shoeA: '#f0ece0', shoeB: '#6a3d9a', bands: '#e0c060'},
}, 'ual1');
// машина-манекен: серо-стальная кожа, без волос, светлые глаза
const botHead = defineHead({...HEAD_DESIGNS.adultM, key: 'kaiBot', nose: {root: 0.100, tip: 0.062, h: 0.008, w: 0.008, wing: 0.001}, brow: 0.006, cheekbone: 0.004, chin: 0.004, hair: {style: 'crop'}});
defineLook('bot', {
	skin: '#9aa6b4', skinShade: '#5e6a7a', joint: '#7a8698', top: '#3a4250', bottom: '#2a303c', shoes: '#1e232c', hair: '#8a96a4', design: botHead,
	shape: {thick: {chest: [1.15, 1.1], spine: [1.1, 1.05], hips: [1.0, 1.0], uarm: 1.15, farm: 1.1, thigh: 1.1, calf: 1.05, neck: 1.1}, head: 0.98, hand: 1.08}, soft: 0.2,
	face: {...ADULTFACE, iris: '#3fd8e8', brow: '#6a7686', browThick: 1.0, cheekLines: 0},
	outfit: {top: 'tank', topA: '#3a4250', topB: '#2a303c', bottom: 'shorts', botA: '#2a303c', botB: '#3fd8e8', shoes: 'sneaker', shoeA: '#1e232c', shoeB: '#3fd8e8', bands: '#3fd8e8'},
}, 'ual1');
// двойник героя в финальной фазе (тот же облик, библиотека с ударами)
defineLook('clone', {...LOOKS.you}, 'ual1');
