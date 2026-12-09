const size = 16;
const colors = [
    ["#222b40", "Ночное небо"], ["#494178", "Индиго"], ["#a399e2", "Сиреневый"],
    ["#ffe7a8", "Кремовый"], ["#f6a26d", "Персиковый"], ["#cf5a65", "Коралловый"],
    ["#286150", "Хвойный"], ["#abe5ac", "Мятный"], ["#f8f6ee", "Белый"],
];

function sketch(kind) {
    return Array.from({ length: size * size }, (_, index) => {
        const x = index % size, y = Math.floor(index / size);
        if (kind === "blank") return 8;
        if (kind === "space") {
            const distance = (x - 8) ** 2 + (y - 7) ** 2;
            if (x >= 1 && x <= 14 && y === 11 - Math.floor(x / 2)) return 3;
            if (distance <= 17) return y > 7 ? 1 : 2;
            return (x * 17 + y * 11) % 29 === 0 ? 8 : 0;
        }
        if (y >= 11 + Math.round(2 * Math.sin(x / 3))) return 0;
        if (y >= 9 + Math.round(2 * Math.cos(x / 4))) return 1;
        if ((x - 10) ** 2 + (y - 6) ** 2 <= 8) return 3;
        return y < 4 ? 2 : y < 8 ? 4 : 5;
    });
}

function drawPixels(context, pixels) {
    pixels.forEach((color, i) => {
        context.fillStyle = colors[color][0];
        context.fillRect(i % size, Math.floor(i / size), 1, 1);
    });
}

for (const thumbnail of document.querySelectorAll("[data-pixel-sketch]")) {
    drawPixels(thumbnail.getContext("2d"), sketch(thumbnail.dataset.pixelSketch));
}
