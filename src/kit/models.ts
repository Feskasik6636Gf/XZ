// Дополнительные модели для НОВЫХ локаций. Движок сам грузит только модели стокового мира (core.ts GLBS);
// здесь догружается весь набор декораций из public/sets/** и ваши скачанные модели (src/film/models.ts).
// После загрузки любая модель доступна как st.a.glb[ключ] и ставится через prop(st.a, ключ, {h: высота_в_метрах}).
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {staticFile} from 'remotion';
import {loadAssets, Assets} from '../engine/core';
import {FILM_MODELS} from '../film/models';

/** ключ -> путь в public/ без .glb. Все модели CC0 (Kenney), кроме помеченных CC-BY (нужна строка в титрах). */
export const KIT_MODELS: Record<string, string> = {
	// улица (Kenney City Kit Roads, CC0)
	pole: 'sets/roads/electricity-pole', streetLight: 'sets/roads/light-curved', streetLightSq: 'sets/roads/light-square', dumpster: 'sets/roads/dumpster',
	trafficLight: 'sets/roads/traffic-light', cone: 'sets/roads/construction-cone', streetSign: 'sets/roads/road-sign-street', barrier: 'sets/roads/construction-barrier',
	// витрины (Kenney City Kit Commercial, CC0)
	awning: 'sets/comm/detail-awning', awningWide: 'sets/comm/detail-awning-wide', parasol: 'sets/comm/detail-parasol-a', overhang: 'sets/comm/detail-overhang',
	// крыша
	ac: 'sets/ac_unit' /* CC-BY J-Toastie */, roofExit: 'sets/roof_exit' /* CC-BY J-Toastie */, dish: 'sets/dish', dish2: 'sets/dish2' /* CC-BY H. Kyseliov */, tank: 'sets/tank2',
	// мебель (Kenney Furniture Kit, CC0) — ключи с префиксом furn_
	furn_bed: 'sets/furn/bedSingle', furn_desk: 'sets/furn/desk', furn_chairDesk: 'sets/furn/chairDesk', furn_lampTable: 'sets/furn/lampSquareTable',
	furn_lampFloor: 'sets/furn/lampRoundFloor', furn_laptop: 'sets/furn/laptop', furn_books: 'sets/furn/books', furn_bookcase: 'sets/furn/bookcaseOpen',
	furn_bookcaseLow: 'sets/furn/bookcaseOpenLow', furn_rug: 'sets/furn/rugRounded', furn_pillow: 'sets/furn/pillow', furn_pillowLong: 'sets/furn/pillowLong',
	furn_plant1: 'sets/furn/plantSmall1', furn_plant2: 'sets/furn/plantSmall2', furn_pottedPlant: 'sets/furn/pottedPlant', furn_boxOpen: 'sets/furn/cardboardBoxOpen',
	furn_boxClosed: 'sets/furn/cardboardBoxClosed', furn_speaker: 'sets/furn/speakerSmall', furn_sideTable: 'sets/furn/sideTableDrawers', furn_coatRack: 'sets/furn/coatRackStanding',
	furn_bear: 'sets/furn/bear', furn_trashcan: 'sets/furn/trashcan', furn_radio: 'sets/furn/radio', furn_lampWall: 'sets/furn/lampWall', furn_cabinet: 'sets/furn/cabinetBedDrawer',
	// лежит в public, но движок его не грузит
	bus: 'bus' /* CC-BY Poly by Google */,
};

/** loadAssets() движка + все модели набора и фильма. Отсутствующий файл — предупреждение в логе, не падение. */
export async function loadAll(): Promise<Assets> {
	const a = await loadAssets();
	const gl = new GLTFLoader();
	const all: Record<string, string> = {...KIT_MODELS, ...FILM_MODELS};
	await Promise.all(Object.entries(all).map(async ([k, f]) => {
		if (a.glb[k]) return;
		try { a.glb[k] = await gl.loadAsync(staticFile(f.replace(/\.glb$/, '') + '.glb')); } catch (e) { console.warn('[kit] missing model', f); }
	}));
	return a;
}
