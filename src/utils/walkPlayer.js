/** Plays a 360 degree walk: an equirectangular video drawn on a canvas, with one file per walking direction. */

const RAD = Math.PI / 180;
const VERTEX = 'attribute vec2 a;varying vec2 p;void main(){p=a;gl_Position=vec4(a,0.,1.);}';
const FRAGMENT = `precision highp float;
varying vec2 p;
uniform sampler2D image;
uniform vec2 lens, turn;
void main() {
    float x = p.x * lens.x, y = p.y * lens.y, c = cos(turn.y), s = sin(turn.y);
    vec3 d = normalize(vec3(x, c - y * s, s + y * c));
    float C = cos(turn.x), S = sin(turn.x);
    d = vec3(d.x * C + d.y * S, d.y * C - d.x * S, d.z);
    gl_FragColor = vec4(texture2D(image, vec2(fract(atan(d.x, d.y) / 6.2831853 + .25), .5 - asin(clamp(d.z, -1., 1.)) / 3.1415927)).rgb, 1.);
}`;

const clamp = (value, min, max) => Math.max(min, Math.min(max, value));

function setUpCanvas(canvas) {
    const gl = canvas.getContext('webgl2', { antialias: false, alpha: false });
    if (!gl) return null;
    const program = gl.createProgram();
    for (const [type, source] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) {
        const shader = gl.createShader(type);
        gl.shaderSource(shader, source);
        gl.compileShader(shader);
        gl.attachShader(program, shader);
    }
    gl.linkProgram(program);
    gl.useProgram(program);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const position = gl.getAttribLocation(program, 'a');
    gl.enableVertexAttribArray(position);
    gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);
    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return { gl, lens: gl.getUniformLocation(program, 'lens'), turn: gl.getUniformLocation(program, 'turn') };
}

/**
 * `videos` is { there, back }: two <video> elements. `walk` is an entry of WALKS.
 * onChange receives { place: 0..1, moving: 'there' | 'back' | null, status: null | 'loading' | 'failed' | 'unsupported', percent }.
 */
export function createWalkPlayer({ view, canvas, videos, walk, onChange }) {
    let [heading, pitch] = walk.look;
    let fov = 80;
    let direction = 'there'; // the video now on screen
    let wish = null; // direction to walk as soon as its video is loaded
    let hasImage = false, isFresh = false, frameRequest = 0;
    let loading = null;
    let destroyed = false;
    const state = { place: 0, moving: null, status: null, percent: 0 };
    const events = new AbortController(); // removes every listener and stops the downloads
    const { signal } = events;
    const urls = [];
    const screen = setUpCanvas(canvas);

    const change = (values) => {
        if (destroyed) return;
        Object.assign(state, values);
        onChange({ ...state });
    };
    if (!screen) {
        change({ status: 'unsupported' });
        return { walk() {}, seek() {}, look() {}, destroy() { destroyed = true; } };
    }

    const { gl } = screen;
    const duration = () => videos.there.duration || videos.back.duration || 10;
    /** Seconds from the start of the walk, whichever way the visitor walks. */
    const elapsed = () => (direction === 'there' ? videos.there.currentTime : duration() - videos.back.currentTime);
    const timeIn = (name, seconds) => clamp(name === 'there' ? seconds : duration() - seconds, 0, duration() - 0.05);

    const upload = (source) => {
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, source);
        hasImage = true;
    };
    const paint = () => {
        frameRequest = 0;
        const video = videos[direction];
        if (isFresh && video.readyState > 1) {
            upload(video);
            isFresh = false;
        }
        const { clientWidth: width, clientHeight: height } = view;
        if (!hasImage || !width || !height) return;
        const ratio = Math.min(window.devicePixelRatio || 1, 2);
        const [w, h] = [Math.round(width * ratio), Math.round(height * ratio)];
        if (canvas.width !== w || canvas.height !== h) Object.assign(canvas, { width: w, height: h });
        const long = Math.tan((fov * RAD) / 2); // the field of view spans the longest side
        const x = width >= height ? long : (long * width) / height;
        gl.viewport(0, 0, w, h);
        gl.uniform2f(screen.lens, x, (x * height) / width);
        gl.uniform2f(screen.turn, heading * RAD, pitch * RAD);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
    };
    const draw = () => {
        if (!frameRequest && !destroyed) frameRequest = requestAnimationFrame(paint);
    };
    const report = () => {
        const video = videos[direction];
        change({ place: clamp(elapsed() / duration(), 0, 1), moving: video.paused || video.ended ? null : direction });
    };

    const look = (right, up) => {
        heading = (heading + right + 360) % 360;
        pitch = clamp(pitch + up, -85, 85);
        draw();
    };
    const zoom = (factor) => {
        fov = clamp(fov * factor, 35, 100);
        draw();
    };

    const play = (name) => {
        const seconds = elapsed();
        const video = videos[name];
        let shown = false;
        const show = () => {
            if (shown || destroyed) return;
            shown = true;
            direction = name;
            isFresh = true;
            report();
            draw();
        };
        if (direction === name) show();
        else {
            // Keeps the old image until the other video has reached the same spot
            const jump = () => {
                video.addEventListener('seeked', show, { once: true, signal });
                video.currentTime = timeIn(name, seconds) + 0.001;
            };
            if (video.readyState) jump();
            else video.addEventListener('loadedmetadata', jump, { once: true, signal });
            setTimeout(show, 2500);
        }
        video.play().catch(() => report());
    };

    /** Downloads the whole video first: progress is exact and walking never stalls halfway. */
    const load = async (name) => {
        if (loading) return;
        loading = name;
        change({ status: 'loading', percent: 0 });
        try {
            const response = await fetch(walk.video[name], { signal });
            if (!response.ok) throw new Error(response.status);
            const total = Number(response.headers.get('content-length'));
            const reader = response.body.getReader();
            const parts = [];
            let received = 0;
            for (;;) {
                const { done, value } = await reader.read();
                if (done) break;
                parts.push(value);
                received += value.length;
                const percent = total ? Math.min(99, Math.round((received / total) * 100)) : 0;
                if (percent !== state.percent) change({ percent });
            }
            if (destroyed) return;
            const url = URL.createObjectURL(new Blob(parts, { type: 'video/mp4' }));
            urls.push(url);
            videos[name].src = url;
            videos[name].load();
            change({ status: null });
        } catch {
            wish = null;
            change({ status: 'failed' });
        }
        loading = null;
        if (wish) {
            const next = wish;
            wish = null;
            start(next);
        }
    };
    const start = (name) => {
        if (videos[name].src) play(name);
        else {
            wish = name;
            load(name);
        }
    };

    for (const [name, video] of Object.entries(videos)) {
        const onFrame = () => {
            if (name !== direction) return;
            isFresh = true;
            report();
            draw();
        };
        if (video.requestVideoFrameCallback) {
            const each = () => {
                if (destroyed) return;
                onFrame();
                video.requestVideoFrameCallback(each);
            };
            video.requestVideoFrameCallback(each);
        } else video.addEventListener('timeupdate', onFrame, { signal });
        for (const event of ['loadeddata', 'seeked', 'play', 'pause', 'ended']) video.addEventListener(event, onFrame, { signal });
        video.addEventListener('error', () => {
            if (!video.getAttribute('src')) return;
            video.removeAttribute('src'); // the next tap downloads it again
            change({ status: 'failed', moving: null });
        }, { signal });
    }

    const pointers = new Map();
    view.addEventListener('pointerdown', (e) => {
        pointers.set(e.pointerId, [e.clientX, e.clientY]);
        view.setPointerCapture(e.pointerId);
    }, { signal });
    view.addEventListener('pointermove', (e) => {
        const last = pointers.get(e.pointerId);
        if (!last) return;
        if (pointers.size === 1) {
            const degrees = fov / Math.max(view.clientWidth, view.clientHeight);
            look((last[0] - e.clientX) * degrees, (e.clientY - last[1]) * degrees);
        } else {
            const other = [...pointers].find(([id]) => id !== e.pointerId)[1];
            const before = Math.hypot(last[0] - other[0], last[1] - other[1]);
            const now = Math.hypot(e.clientX - other[0], e.clientY - other[1]);
            if (now > 10) zoom(before / now);
        }
        pointers.set(e.pointerId, [e.clientX, e.clientY]);
    }, { signal });
    for (const event of ['pointerup', 'pointercancel']) view.addEventListener(event, (e) => pointers.delete(e.pointerId), { signal });
    view.addEventListener('wheel', (e) => {
        e.preventDefault();
        zoom(1 + Math.sign(e.deltaY) * 0.06);
    }, { passive: false, signal });

    const observer = new ResizeObserver(draw);
    observer.observe(view);
    const still = new Image();
    still.onload = () => {
        if (hasImage || destroyed) return;
        upload(still);
        draw();
    };
    still.src = walk.still;
    load('there');

    return {
        look,
        /** Starts walking 'there' or 'back', or stops if the visitor already walks that way. */
        walk(name) {
            const current = videos[direction];
            const wasWalking = !current.paused && !current.ended;
            current.pause();
            if (wasWalking && direction === name) return;
            if (wish === name) wish = null;
            else start(name);
        },
        seek(place) {
            const video = videos[direction];
            if (!video.src) return;
            wish = null;
            video.pause();
            video.currentTime = timeIn(direction, place * duration());
        },
        destroy() {
            destroyed = true;
            events.abort();
            observer.disconnect();
            cancelAnimationFrame(frameRequest);
            for (const video of Object.values(videos)) {
                video.pause();
                video.removeAttribute('src');
                video.load();
            }
            urls.forEach((url) => URL.revokeObjectURL(url));
        },
    };
}
