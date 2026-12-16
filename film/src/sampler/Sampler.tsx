// Выборочные кадры фильма в одном рендере (быстрее, чем renderStill на каждый кадр): props {frames: (номер_кадра | 'debug-строка')[]}.
import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {AbsoluteFill, continueRender, delayRender, useCurrentFrame} from 'remotion';
import {Stage} from '../engine/stage';
import {loadAll} from '../kit/models';
import {renderFrame} from '../shots';

export const Sampler: React.FC<{frames: (number | string)[]}> = ({frames}) => {
	const frame = useCurrentFrame();
	const gl = useRef<HTMLCanvasElement>(null);
	const ov = useRef<HTMLCanvasElement>(null);
	const [handle] = useState(() => delayRender('assets', {timeoutInMilliseconds: 900000, retries: 2}));
	const [stage, setStage] = useState<Stage | null>(null);
	useEffect(() => { loadAll().then((a) => { setStage(new Stage(gl.current!, ov.current!, a)); continueRender(handle); }); }, []);
	useLayoutEffect(() => { if (stage) { const f = frames[frame] ?? 0; if (typeof f === 'string') renderFrame(stage, 0, f); else renderFrame(stage, f / 40, ''); } }, [stage, frame]);
	return (
		<AbsoluteFill style={{background: '#000'}}>
			<canvas ref={gl} width={1920} height={1080} style={{position: 'absolute', left: 0, top: 0, width: 1920, height: 1080}} />
			<canvas ref={ov} width={1920} height={1080} style={{position: 'absolute', left: 0, top: 0, width: 1920, height: 1080}} />
		</AbsoluteFill>
	);
};
