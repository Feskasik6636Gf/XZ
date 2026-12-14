import './film/cast';   // ПЕРВЫМ: облики и головы фильма регистрируются до создания сцены
import React from 'react';
import {Composition} from 'remotion';
import {Film} from './Film';
import {DURATION} from './shots';
import {Sampler} from './sampler/Sampler';
import {CastSheet} from './castsheet/CastSheet';

export const Root: React.FC = () => (
	<>
		{/* весь фильм; debug: '' | 'anim:ual1:0.5' | 'view:px,py,pz:lx,ly,lz:fov:mood[:локация]' */}
		<Composition id="Film" component={Film as any} durationInFrames={Math.max(1, Math.round(DURATION * 30))} fps={30} width={1920} height={1080} defaultProps={{debug: ''}} />
		{/* выборочные кадры фильма одним рендером: props {"frames": [12, 40, "view:..."]} -> кадр i = frames[i] */}
		<Composition id="Sampler" component={Sampler as any} durationInFrames={600} fps={30} width={1920} height={1080} defaultProps={{frames: [0]}}
			calculateMetadata={({props}) => ({durationInFrames: Math.max(1, (props as any).frames.length)})} />
		{/* стенд персонажей: props {"cells": [{"id": "neighbour", "view": "face"}, ...]} -> кадр на ячейку */}
		<Composition id="CastSheet" component={CastSheet as any} durationInFrames={600} fps={30} width={1920} height={1080} defaultProps={{cells: [{id: 'you'}]}}
			calculateMetadata={({props}) => ({durationInFrames: Math.max(1, (props as any).cells.length)})} />
	</>
);
