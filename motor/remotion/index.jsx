import React from 'react';
import {Composition, registerRoot} from 'remotion';
import {LoteVideo} from './LoteVideo.jsx';

export const RemotionRoot = () => (
  <Composition
    id="LoteVideo"
    component={LoteVideo}
    durationInFrames={150}
    fps={30}
    width={1080}
    height={1920}
    calculateMetadata={({props}) => ({
      durationInFrames: Math.max(1, Math.round((props.duracao || 5) * 30)),
      fps: 30,
      width: props.largura || 1080,
      height: props.altura || 1920,
    })}
  />
);

registerRoot(RemotionRoot);
