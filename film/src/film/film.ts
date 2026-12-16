// Сборка фильма Echo Kai — превью первой минуты (до слова «ribbon», ≈ 62.7 с).
import './cast';
import './sets/index';
import type {Shot} from '../tl/common';
import {act1} from '../tl/act1';

export const SHOTS: Shot[] = [...act1];
/** длительность превью, с */
export const DUR = 17.6;
