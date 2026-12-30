import { createServer } from 'http';
import { existsSync, readFileSync, statSync } from 'fs';
import { extname, join } from 'path';

const MIME_TYPES = {
    '.js': 'application/javascript',
    '.css': 'text/css',
    '.html': 'text/html; charset=utf-8',
    '.svg': 'image/svg+xml',
    '.png': 'image/png',
    '.webp': 'image/webp',
    '.json': 'application/json',
    '.mp4': 'video/mp4',
    '.xml': 'application/xml',
    '.txt': 'text/plain',
};

/**
 * Serves a folder on a free port.
 * shell: HTML returned for every page URL, instead of the page's own index.html.
 * Without it, unknown pages get 404.html, as on Vercel.
 */
export function startServer(root, { shell } = {}) {
    const server = createServer((req, res) => {
        const send = (status, type, body) => {
            res.writeHead(status, { 'Content-Type': type });
            res.end(body);
        };
        const path = decodeURIComponent(new URL(req.url, 'http://localhost').pathname);
        const isFile = extname(path) !== '';

        if (!isFile && shell) return send(200, MIME_TYPES['.html'], shell);

        const file = join(root, path, isFile ? '' : 'index.html');
        if (file.startsWith(root) && existsSync(file) && statSync(file).isFile()) {
            return send(200, MIME_TYPES[extname(file)] || 'application/octet-stream', readFileSync(file));
        }
        const notFound = join(root, '404.html');
        if (!isFile && existsSync(notFound)) return send(404, MIME_TYPES['.html'], readFileSync(notFound));
        return send(404, 'text/plain', 'Not found');
    });

    return new Promise((resolve, reject) => {
        server.on('error', reject);
        server.listen(0, '127.0.0.1', () => {
            resolve({ url: `http://127.0.0.1:${server.address().port}`, close: () => server.close() });
        });
    });
}
