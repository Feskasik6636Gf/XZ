import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {AbsoluteFill, continueRender, delayRender, useCurrentFrame} from 'remotion';
import {Stage} from './engine/stage';
import {loadAll} from './kit/models';
import {renderFrame} from './shots';

export const Film: React.FC<{debug: string}> = ({debug}) => {
	const frame = useCurrentFrame();
	const gl = useRef<HTMLCanvasElement>(null);
	const ov = useRef<HTMLCanvasElement>(null);
	const [handle] = useState(() => delayRender('assets', {timeoutInMilliseconds: 900000, retries: 2}));
	const [stage, setStage] = useState<Stage | null>(null);
	useEffect(() => {
		loadAll().then((a) => {
			const s = new Stage(gl.current!, ov.current!, a);
			setStage(s);
			continueRender(handle);
		}).catch((e) => { console.error('ASSET FAIL', e); throw e; });
	}, []);
	useLayoutEffect(() => {
		if (stage) renderFrame(stage, frame / 40, debug);
	}, [stage, frame, debug]);
	return (
		<AbsoluteFill style={{background: '#000'}}>
			<canvas ref={gl} width={1920} height={1080} style={{position: 'absolute', left: 0, top: 0, width: 1920, height: 1080}} />
			<canvas ref={ov} width={1920} height={1080} style={{position: 'absolute', left: 0, top: 0, width: 1920, height: 1080}} />
		</AbsoluteFill>
	);
};
