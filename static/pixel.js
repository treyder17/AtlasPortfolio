const canvas = document.getElementById("pixel-canvas");
const context = canvas.getContext("2d");
const cursor = document.getElementById("pixel-cursor");
const statusLine = document.getElementById("pixel-status");
const undoButton = document.getElementById("undo");
const redoButton = document.getElementById("redo");
const palette = document.getElementById("palette");
document.getElementById("pixel-grid").addEventListener("change", event => {
    canvas.parentElement.classList.toggle("show-grid", event.target.checked);
});
const undoStack = [];
const redoStack = [];
let ink = 3;
let position = { x: 7, y: 7 };
let pointer = null;
let lastPoint = null;
let beforeStroke;

let pixels = sketch("sun");
try {
    const stored = JSON.parse(sessionStorage.getItem("bio.pixel.grid"));
    if (Array.isArray(stored) && stored.length === size * size &&
        stored.every(i => Number.isInteger(i) && i >= 0 && i < colors.length)) pixels = stored;
} catch { /* The studio also works without tab storage. */ }

function paint() {
    drawPixels(context, pixels);
    cursor.style.left = (position.x / size * 100) + "%";
    cursor.style.top = (position.y / size * 100) + "%";
    undoButton.disabled = undoStack.length === 0;
    redoButton.disabled = redoStack.length === 0;
}
function persist() {
    try { sessionStorage.setItem("bio.pixel.grid", JSON.stringify(pixels)); } catch { /* Optional persistence. */ }
}
function remember(previous) {
    if (previous.some((value, i) => value !== pixels[i])) {
        undoStack.push(previous);
        if (undoStack.length > 60) undoStack.shift();
        redoStack.length = 0;
        persist();
    }
    paint();
}
function applyPixel({x, y}) {
    pixels[y * size + x] = ink;
    if (document.getElementById("mirror").checked) pixels[y * size + size - x - 1] = ink;
}
colors.forEach(([color, label], index) => {
    const swatch = document.createElement("button");
    swatch.type = "button";
    swatch.style.backgroundColor = color;
    swatch.title = label;
    swatch.setAttribute("aria-label", label);
    swatch.setAttribute("aria-pressed", String(index === ink));
    swatch.addEventListener("click", () => {
        ink = index;
        for (const [i, button] of Array.from(palette.children).entries()) {
            button.setAttribute("aria-pressed", String(i === ink));
        }
    });
    palette.append(swatch);
});
function point(event) {
    const box = canvas.getBoundingClientRect();
    const clamp = n => Math.max(0, Math.min(size - 1, Math.floor(n)));
    return {x: clamp((event.clientX - box.left) * size / box.width), y: clamp((event.clientY - box.top) * size / box.height)};
}
function drawTo(end) {
    const start = lastPoint || end;
    const dx = end.x - start.x, dy = end.y - start.y;
    const steps = Math.max(1, Math.abs(dx), Math.abs(dy));
    for (let step = 0; step <= steps; step++) {
        applyPixel({x: Math.round(start.x + dx * step / steps), y: Math.round(start.y + dy * step / steps)});
    }
    lastPoint = position = end;
    paint();
}
canvas.addEventListener("pointerdown", event => {
    if (pointer !== null || event.button !== 0) return;
    pointer = event.pointerId;
    beforeStroke = pixels.slice();
    canvas.setPointerCapture(pointer);
    drawTo(point(event));
});
canvas.addEventListener("pointermove", event => {
    if (pointer === event.pointerId) drawTo(point(event));
});
function finishStroke(event) {
    if (event.pointerId !== pointer) return;
    pointer = lastPoint = null;
    remember(beforeStroke);
}
canvas.addEventListener("pointerup", finishStroke);
canvas.addEventListener("lostpointercapture", finishStroke);
canvas.addEventListener("pointercancel", finishStroke);
canvas.addEventListener("keydown", event => {
    const directions = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
    if (event.key === " " || event.key === "Enter") {
        event.preventDefault();
        const previous = pixels.slice();
        applyPixel(position);
        remember(previous);
    } else if (directions[event.key]) {
        event.preventDefault();
        const [dx, dy] = directions[event.key];
        position = {x: Math.max(0, Math.min(size - 1, position.x + dx)), y: Math.max(0, Math.min(size - 1, position.y + dy))};
        paint();
        statusLine.textContent = "Столбец " + (position.x + 1) + ", строка " + (position.y + 1) + ".";
    }
});
function restore(from, to) {
    if (!from.length) return;
    to.push(pixels);
    pixels = from.pop();
    paint();
    persist();
}
undoButton.addEventListener("click", () => restore(undoStack, redoStack));
redoButton.addEventListener("click", () => restore(redoStack, undoStack));
for (const button of document.querySelectorAll("[data-sketch]")) {
    button.addEventListener("click", () => {
        const previous = pixels;
        pixels = sketch(button.dataset.sketch);
        remember(previous);
    });
}
function exportPng() {
    const output = document.createElement("canvas");
    output.width = output.height = 512;
    const ctx = output.getContext("2d");
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(canvas, 0, 0, 512, 512);
    return output.toDataURL("image/png");
}
document.getElementById("download-pixel").addEventListener("click", () => {
    const link = document.createElement("a");
    link.download = "bio-pixel.png";
    link.href = exportPng();
    link.click();
});
const useCover = document.getElementById("use-cover");
useCover.addEventListener("click", () => {
    try {
        sessionStorage.setItem("bio.pixel.cover", exportPng());
        location.assign(useCover.dataset.url);
    } catch {
        statusLine.textContent = "Скачай PNG и выбери его в редакторе проекта.";
    }
});
paint();
document.getElementById("pixel-studio").hidden = false;
