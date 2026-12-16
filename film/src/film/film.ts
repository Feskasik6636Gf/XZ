// Сборка фильма: каст, шоты по порядку, длительность. Новый фильм: src/tl/act1.ts ... actN.ts -> SHOTS = [...act1, ...act2, ...].
import './cast';
import './sets/index';
import type {Shot} from '../tl/common';
import {demoShots} from './demo';

export const SHOTS: Shot[] = [...demoShots];
/** длительность фильма, с (= конец речи + хвост; см. kit/words.ts voEnd()) */
export const DUR = 4.0;
