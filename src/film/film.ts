// Сборка фильма: каст, шоты по порядку, длительность.
import './cast';
import type {Shot} from '../tl/common';
import {kaiShots} from '../tl/kai';
import {actShots} from '../tl/acts';

export const SHOTS: Shot[] = [...kaiShots, ...actShots];
/** длительность фильма, с (= конец речи + хвост; см. kit/words.ts voEnd()) */
export const DUR = 1054.6;
