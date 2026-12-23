import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import {bundle} from '@remotion/bundler';
import {renderMedia, selectComposition} from '@remotion/renderer';

const args = Object.fromEntries(
  process.argv.slice(2).map((a) => {
    const [k, ...v] = a.replace(/^--/, '').split('=');
    return [k, v.join('=')];
  })
);

const props = JSON.parse(fs.readFileSync(args.props, 'utf8'));
const out = args.out;

// Servidor HTTP local temporário para servir o vídeo/foto sem CORS
const server = http.createServer((req, res) => {
  const file = req.url.startsWith('/foto') ? props.fotoPath : props.videoPath;
  if (!file || !fs.existsSync(file)) {
    res.writeHead(404);
    return res.end();
  }
  const stat = fs.statSync(file);
  const range = req.headers.range;
  if (range) {
    const [s, e] = range.replace(/bytes=/, '').split('-');
    const start = parseInt(s, 10);
    const end = e ? parseInt(e, 10) : stat.size - 1;
    res.writeHead(206, {
      'Content-Range': `bytes ${start}-${end}/${stat.size}`,
      'Accept-Ranges': 'bytes',
      'Content-Length': end - start + 1,
    });
    fs.createReadStream(file, {start, end}).pipe(res);
  } else {
    res.writeHead(200, {'Content-Length': stat.size});
    fs.createReadStream(file).pipe(res);
  }
});

await new Promise((r) => server.listen(0, '127.0.0.1', r));
const port = server.address().port;
const inputProps = {
  ...props,
  videoUrl: `http://127.0.0.1:${port}/video.mp4`,
  fotoUrl: props.fotoPath ? `http://127.0.0.1:${port}/foto.jpg` : '',
};

try {
  const bundleLocation = await bundle({
    entryPoint: path.resolve(path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Z]:)/, '$1')), 'remotion/index.jsx'),
  });
  const composition = await selectComposition({serveUrl: bundleLocation, id: 'LoteVideo', inputProps});
  await renderMedia({
    composition,
    serveUrl: bundleLocation,
    codec: 'h264',
    outputLocation: out,
    inputProps,
  });
} finally {
  server.close();
}
