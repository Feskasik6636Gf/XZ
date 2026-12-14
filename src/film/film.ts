// Сборка фильма: каст, шоты по порядку, длительность.
import './cast';
import type {Shot} from '../tl/common';
import {kaiShots} from '../tl/kai';

export const SHOTS: Shot[] = [...kaiShots];
/** длительность фильма, с (= конец речи + хвост; см. kit/words.ts voEnd()) */
export const DUR = 59.6;
