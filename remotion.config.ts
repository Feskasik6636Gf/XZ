// Безопасные настройки рендера: ANGLE (GPU), 1 вкладка (больше = белые кадры при нехватке видеопамяти), длинный таймаут загрузки сцены.
import {Config} from '@remotion/cli/config';
Config.setChromiumOpenGlRenderer('angle');
Config.setConcurrency(1);
Config.setDelayRenderTimeoutInMilliseconds(240000);
Config.setVideoImageFormat('jpeg');
Config.setOverwriteOutput(true);
