// Каст фильма. Выполняется при импорте (до создания сцены): новые головы, новые облики, перекраска героя.
// Персонажи ролика-примера (giant, teen, kidA..C, granny, crowd1..4) в новом фильме НЕ используются — проектируйте своих.
import {HEAD_DESIGNS} from '../engine/heads';
import {ADULTFACE, TEEN} from '../engine/char';
import {defineHead, defineLook} from '../kit/cast';

// you и you2 используют один облик LOOKS.you. Красное худи и каштановые пряди сохраняются во всех фильмах.

// Демо: сосед по гаражам. Голова — копия базовой взрослой мужской с новыми скулами/подбородком и короткой стрижкой.
const neighbourHead = defineHead({
	...HEAD_DESIGNS.adultM, key: 'demoNeighbour',
	knots: [[-0.014, 0.064, 0.062, -0.084, 2.15], [-0.002, 0.074, 0.084, -0.083, 2.25], [0.010, 0.081, 0.100, -0.082, 2.3], [0.026, 0.084, 0.108, -0.083, 2.2],
		[0.048, 0.086, 0.110, -0.086, 2.1], [0.074, 0.087, 0.109, -0.091, 2.05], [0.100, 0.088, 0.106, -0.097, 2.0], [0.125, 0.088, 0.102, -0.101, 2.0], [0.148, 0.086, 0.097, -0.102, 2.0]],
	nose: {root: 0.102, tip: 0.058, h: 0.016, w: 0.011, wing: 0.003},
	brow: 0.004, cheekbone: 0.0025, chin: 0.003,
	hair: {style: 'crop'},
});
defineLook('neighbour', {
	skin: '#dba27c', skinShade: '#a97050', joint: '', top: '#5a6e48', bottom: '#33323e', shoes: '#2a2a33', hair: '#4a3a30', design: neighbourHead,
	shape: {...TEEN, len: {neck: 0.82}, thick: {...TEEN.thick, chest: [1.02, 1.06], spine: [1.08, 1.14]}, head: 1.16}, soft: 0.7, belly: 0.4,
	hat: {kind: 'cap', A: '#b8483a', B: '#efe6d6'},
	face: {...ADULTFACE, iris: '#3a2a22', brow: '#3a2a22', cheekLines: 0.8},
	outfit: {top: 'hoodie', topA: '#5a6e48', topB: '#e8e0cc', topC: '#c9a23a', stripes: 0, hood: false, bottom: 'pants', botA: '#33323e', shoes: 'sneaker', shoeA: '#2a2a33', shoeB: '#e8e0cc'},
}, 'ual1');
