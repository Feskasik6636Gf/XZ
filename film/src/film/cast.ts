// Каст фильма «Echo Kai». Выполняется при импорте (до создания сцены).
// Герой — шаровая голова (you); его копии-«эхо» — тоже шаровые головы в одежде разных дней; люди мира — свои головы.
import {HEAD_DESIGNS} from '../engine/heads';
import {ADULTFACE, KIDFACE, LOOKS, HERO, HERO_KID, TEEN, WOMAN, KID} from '../engine/char';
import type {Look} from '../engine/char';
import {defineHead, defineLook, restyleHero} from '../kit/cast';

// ---------- герой сейчас (20 лет): беговая майка, шорты, яркие кроссовки ----------
restyleHero({top: '#ff7a2e', bottom: '#2a3a6a', shoes: '#b8f04a',
	outfit: {top: 'tank', topA: '#ff7a2e', topB: '#ffffff', topC: '#2a3a6a', hood: undefined, bottom: 'shorts', botA: '#2a3a6a', botB: '#ff7a2e', shoes: 'sneaker', shoeA: '#b8f04a', shoeB: '#2a3a6a', shoeC: '#ffffff', socks: '#ffffff', bands: '#2fc6d8', bandB: '#ffffff'} as any});

// копия шаровой головы героя с другой одеждой (эхо-копии и он сам в 15)
const ball = (o: Partial<Look>, shape = HERO): Look => ({...LOOKS.you, shape, kidShape: HERO_KID, ...o, outfit: {...(o.outfit as any)}} as Look);

// ---------- он же в 15: худой, жёлтая школьная футболка, мешковатые шорты ----------
defineLook('kid', ball({top: '#ffd23a', bottom: '#5a6a8a', shoes: '#efe9dc',
	outfit: {top: 'tee', topA: '#ffd23a', topB: '#3a4a7a', topC: '#ffffff', sleeve: 0.2, hem: 0.02, neck: 0.7, print: 1, bottom: 'shorts', botA: '#5a6a8a', botB: '#ffd23a', botHem: -0.06, shoes: 'sneaker', shoeA: '#efe9dc', shoeB: '#8a8a9a', shoeC: '#ffffff', socks: '#ffffff'} as any}, HERO_KID));

// ---------- эхо-копии (дни прошлых забегов) ----------
defineLook('eTooth', ball({top: '#e23a4a', outfit: {top: 'tank', topA: '#e23a4a', topB: '#ffe08a', bottom: 'shorts', botA: '#1e2238', botB: '#e23a4a', shoes: 'sneaker', shoeA: '#ffffff', shoeB: '#e23a4a', socks: '#ffffff', bands: '#ffe08a', bandB: '#e23a4a'} as any}));
defineLook('eDog', ball({top: '#e8b86a', outfit: {top: 'tee', topA: '#e8b86a', topB: '#c0502a', bottom: 'pants', botA: '#e8b86a', shoes: 'sneaker', shoeA: '#c0402a', shoeB: '#ffd23a'} as any}));
defineLook('eGown', ball({top: '#a9d8ea', outfit: {top: 'blouse', topA: '#a9d8ea', topB: '#5a9ab8', topC: '#ffffff', stripes: 12, sleeve: 0.18, bottom: 'skirt', botA: '#a9d8ea', botB: '#5a9ab8', plaid: false, shoes: 'flat', shoeA: '#f4f1ea', shoeB: '#a9d8ea'} as any}));
defineLook('eRain', ball({top: '#36c46e', outfit: {top: 'hoodie', topA: '#36c46e', topB: '#ffe24a', topC: '#1f7a4a', hood: true, bottom: 'pants', botA: '#2a4a6a', shoes: 'sneaker', shoeA: '#ffe24a', shoeB: '#2a4a6a'} as any}));
defineLook('ePom', ball({top: '#7a4ad8', hat: {kind: 'beanie', A: '#ff5a5a'}, scarf: {A: '#ffd23a', B: '#ff5a5a', stripes: 8},
	outfit: {top: 'hoodie', topA: '#7a4ad8', topB: '#ffffff', topC: '#ffd23a', hood: false, bottom: 'pants', botA: '#232a44', shoes: 'sneaker', shoeA: '#ffffff', shoeB: '#7a4ad8'} as any}));
defineLook('ePjs', ball({top: '#ff9ec0', outfit: {top: 'tee', topA: '#ff9ec0', topB: '#ffffff', stripes: 10, sleeve: 0.5, bottom: 'pants', botA: '#ff9ec0', shoes: 'flat', shoeA: '#6a4ad8', shoeB: '#ffffff'} as any}));
defineLook('eTux', ball({top: '#1e1e2a', outfit: {top: 'cardigan', topA: '#1e1e2a', topB: '#14141c', topC: '#e8c23a', under: '#ffffff', bottom: 'pants', botA: '#1e1e2a', shoes: 'flat', shoeA: '#14141c', shoeB: '#3a3a4a'} as any}));
defineLook('eCap', ball({top: '#2fb8d8', hat: {kind: 'cap', A: '#ff7a2e', B: '#ffffff'}, outfit: {top: 'jersey', topA: '#2fb8d8', topB: '#ffffff', bottom: 'shorts', botA: '#ffffff', botB: '#2fb8d8', shoes: 'sneaker', shoeA: '#ff7a2e', shoeB: '#ffffff', socks: '#2fb8d8'} as any}));

// ---------- продавец обувного: пожилой, седые усы, очки, жилет ----------
const clerkHead = defineHead({
	...HEAD_DESIGNS.adultM, key: 'ekClerk',
	nose: {root: 0.108, tip: 0.066, h: 0.019, w: 0.013, wing: 0.004}, brow: 0.006, cheekbone: 0.002, chin: 0.004,
	hair: {style: 'crop'}, beard: {top: 0.03, bulk: 0.55},
} as any);
defineLook('clerk', {
	skin: '#e9b896', skinShade: '#b8806a', joint: '', top: '#8a5a3a', bottom: '#4a4a5a', shoes: '#3a2a22', hair: '#d8d6e0', beard: '#e8e6ee', design: clerkHead,
	shape: {...TEEN, thick: {...TEEN.thick, spine: [1.15, 1.25], hips: [1.1, 1.1]}, head: 1.12}, soft: 0.9, belly: 1.0,
	face: {...ADULTFACE, iris: '#4a5a6a', brow: '#c8c6d0', glasses: true, wrinkles: true, browThick: 1.9, cheekLines: 0.9},
	outfit: {top: 'cardigan', topA: '#8a5a3a', topB: '#6a4028', topC: '#e8c23a', under: '#f0ead8', bottom: 'pants', botA: '#4a4a5a', shoes: 'flat', shoeA: '#3a2a22'},
} as any, 'ual2');

// ---------- физрук: кепка, футболка, шорты, гольфы ----------
const coachHead = defineHead({...HEAD_DESIGNS.adultM, key: 'ekCoach', nose: {root: 0.1, tip: 0.06, h: 0.015, w: 0.012, wing: 0.003}, chin: 0.006, brow: 0.006, hair: {style: 'crop'}} as any);
defineLook('coach', {
	skin: '#c98d62', skinShade: '#9a603e', joint: '', top: '#d8343a', bottom: '#2a2a3a', shoes: '#ffffff', hair: '#2a2230', design: coachHead,
	shape: {...TEEN, thick: {...TEEN.thick, chest: [1.12, 1.15], spine: [1.12, 1.18], uarm: 1.0, farm: 1.0}, head: 1.1}, soft: 0.7, belly: 0.7,
	hat: {kind: 'cap', A: '#1e3a8a', B: '#ffd23a'},
	face: {...ADULTFACE, iris: '#2a1a14', browThick: 2.0, cheekLines: 0.7},
	outfit: {top: 'tee', topA: '#d8343a', topB: '#ffffff', topC: '#ffffff', sleeve: 0.2, bottom: 'shorts', botA: '#2a2a3a', botB: '#d8343a', shoes: 'sneaker', shoeA: '#ffffff', shoeB: '#d8343a', socks: '#ffffff'},
} as any);

// ---------- одноклассники ----------
defineLook('buddy', {
	skin: '#f3d0b0', skinShade: '#c99a7a', joint: '', top: '#3a8ad8', bottom: '#3a3a4a', shoes: '#ffffff', hair: '#b5532a', hairShell: 'mop', design: 'kidAcrop', shape: KID, soft: 0.9,
	face: {...KIDFACE, iris: '#3a6a3a', freckles: true, glasses: true},
	outfit: {top: 'tee', topA: '#3a8ad8', topB: '#ffffff', topC: '#ffd23a', stripes: 0, bottom: 'shorts', botA: '#3a3a4a', botB: '#3a8ad8', shoes: 'sneaker', shoeA: '#ffffff', shoeB: '#3a8ad8', socks: '#ffffff'},
} as any);
defineLook('mate1', {
	skin: '#a86f4a', skinShade: '#7a4a2e', joint: '', top: '#ff5a8a', bottom: '#2a2a3a', shoes: '#ffffff', hair: '#17131c', hairShell: 'swept', bun: 'back', bunR: 0.04, base: 'female', design: 'kidC', shape: KID, soft: 0.8,
	face: {...KIDFACE, iris: '#2a1a14', lashes: 3},
	outfit: {top: 'tee', topA: '#ff5a8a', topB: '#ffffff', bottom: 'shorts', botA: '#2a2a3a', botB: '#ff5a8a', shoes: 'sneaker', shoeA: '#ffffff', shoeB: '#ff5a8a', socks: '#ffffff'},
} as any);
defineLook('mate2', {
	skin: '#efc29c', skinShade: '#c48c6c', joint: '', top: '#36c46e', bottom: '#3b4660', shoes: '#e8e2d4', hair: '#2a2230', hairShell: 'mop', design: 'kidA', shape: KID, soft: 0.9,
	face: {...KIDFACE, iris: '#3a3446'},
	outfit: {top: 'tee', topA: '#36c46e', topB: '#ffffff', bottom: 'shorts', botA: '#3b4660', botB: '#36c46e', shoes: 'sneaker', shoeA: '#e8e2d4', shoeB: '#36c46e', socks: '#ffffff'},
} as any);

// ---------- женщина из Echo: серебряная куртка, рыжий пучок ----------
const silverHead = defineHead({...HEAD_DESIGNS.adultFbun, key: 'ekSilver', nose: {root: 0.1, tip: 0.062, h: 0.011, w: 0.0075, wing: 0.002}} as any);
defineLook('silver', {
	skin: '#f2d2b6', skinShade: '#c9a284', joint: '', top: '#c9cfdc', bottom: '#2a2a3a', shoes: '#ffffff', hair: '#e86a3a', bun: 'back', bunR: 0.045, base: 'female', design: silverHead, shape: WOMAN, soft: 0.7,
	face: {...ADULTFACE, iris: '#3a6a9a', lashes: 3, cheekLines: 0.2, lip: '#d8505a'},
	outfit: {top: 'hoodie', topA: '#c9cfdc', topB: '#eef2fa', topC: '#8a92a8', hood: false, stripes: 0, bottom: 'pants', botA: '#2a2a3a', shoes: 'sneaker', shoeA: '#ffffff', shoeB: '#c9cfdc'},
} as any);

// ---------- репортёры ----------
defineLook('rep1', {
	skin: '#d9a078', skinShade: '#a8704e', joint: '', top: '#d8a830', bottom: '#2b2d42', shoes: '#3a2a22', hair: '#5a2f1c', hairShell: 'mop', design: 'adultMmop', shape: TEEN, soft: 0.8,
	face: {...ADULTFACE, glasses: true},
	outfit: {top: 'cardigan', topA: '#d8a830', topB: '#b8882a', topC: '#3a3a4a', under: '#ffffff', bottom: 'pants', botA: '#2b2d42', shoes: 'flat', shoeA: '#3a2a22'},
} as any);
defineLook('rep2', {
	skin: '#a86f4a', skinShade: '#7a4a2e', joint: '', top: '#2fb8a8', bottom: '#3a3a5a', shoes: '#2a2a33', hair: '#17131c', hairShell: 'bob', base: 'female', design: 'adultF', shape: WOMAN, soft: 0.8,
	face: {...ADULTFACE, iris: '#2a1a14', lashes: 3, cheekLines: 0.2, lip: '#b8485a'},
	outfit: {top: 'blouse', topA: '#2fb8a8', topB: '#ffffff', bottom: 'skirt', botA: '#3a3a5a', plaid: false, shoes: 'flat', shoeA: '#2a2a33'},
} as any);
defineLook('rep3', {
	skin: '#f0b48a', skinShade: '#c98060', joint: '', top: '#6a4ad8', bottom: '#2a3a2a', shoes: '#ffffff', hair: '#2a2230', hairShell: 'cap', design: 'adultMspiky', shape: TEEN, soft: 0.8, belly: 0.5,
	hat: {kind: 'cap', A: '#ff7a2e', B: '#ffffff'}, face: {...ADULTFACE, stubble: '#3a3040'},
	outfit: {top: 'hoodie', topA: '#6a4ad8', topB: '#ffffff', topC: '#ffd23a', hood: false, bottom: 'pants', botA: '#2a3a2a', shoes: 'sneaker', shoeA: '#ffffff', shoeB: '#6a4ad8'},
} as any);

// ---------- бегунья и её эхо (бирюзовая «запись») ----------
const jog = {
	skin: '#e8b48c', skinShade: '#c48a64', joint: '', top: '#ff3a8a', bottom: '#1e2238', shoes: '#ffffff', hair: '#3a2a22', hairShell: 'swept', ponytail: 0.12, base: 'female', design: 'adultFswept', shape: WOMAN, soft: 0.7,
	face: {...ADULTFACE, iris: '#3a2a22', lashes: 3, cheekLines: 0.2},
	outfit: {top: 'tank', topA: '#ff3a8a', topB: '#ffffff', bottom: 'shorts', botA: '#1e2238', botB: '#ff3a8a', shoes: 'sneaker', shoeA: '#ffffff', shoeB: '#ff3a8a', socks: '#ffffff', bands: '#ffffff', bandB: '#ff3a8a'},
} as any;
defineLook('jogger', jog);
const C1 = '#7ff0ff', C2 = '#38c8e8';
defineLook('joggerE', {...jog, skin: '#bdf6ff', skinShade: '#5ac8e8', hair: C2, top: C1, bottom: C2, shoes: C1,
	face: {...jog.face, iris: '#1a6a8a', brow: '#1a6a8a'},
	outfit: {top: 'tank', topA: C1, topB: '#e8ffff', bottom: 'shorts', botA: C2, botB: C1, shoes: 'sneaker', shoeA: C1, shoeB: '#e8ffff', socks: '#e8ffff', bands: '#e8ffff', bandB: C1}} as any);
