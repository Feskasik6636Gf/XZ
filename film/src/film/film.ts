// Сборка фильма Echo Kai — превью первой минуты (до слова «ribbon», 62.75 с, с затуханием звука).
import './cast';
import './sets/index';
import type {Shot} from '../tl/common';
import {act1} from '../tl/act1';
import {act2} from '../tl/act2';
import {act3} from '../tl/act3';

export const SHOTS: Shot[] = [...act1, ...act2, ...act3];
/** длительность превью, с */
export const DUR = 62.75;
