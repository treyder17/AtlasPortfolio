const editor = document.getElementById("work-form");
const fields = editor.elements;
const art = document.getElementById("sample-art");
const photo = document.getElementById("sample-image");
let uploadUrl;
function updatePhoto() {
    const existing = fields.remove_image?.checked ? "" : photo.dataset.existing;
    const src = uploadUrl || existing;
    if (src) photo.src = src;
    else photo.removeAttribute("src");
    photo.hidden = !src;
    art.hidden = Boolean(src);
}
function updatePreview() {
    const title = fields.title.value.trim() || "Название проекта";
    document.getElementById("sample-title").textContent = title;
    document.getElementById("sample-initial").textContent = Array.from(title)[0].toUpperCase();
    document.getElementById("sample-description").textContent = fields.description.value.trim();
    const stage = document.getElementById("sample-stage");
    stage.textContent = fields.stage.selectedOptions[0].textContent;
    stage.className = "stage stage-" + fields.stage.value;
    if (fields.portfolio_id) {
        const selected = fields.portfolio_id.selectedOptions[0];
        document.getElementById("sample-author").textContent = selected.textContent;
        art.className = "project-art art art-" + selected.dataset.cover;
    }
    const tags = fields.skills.value.split(",").map(tag => tag.trim()).filter(Boolean);
    document.getElementById("sample-tags").replaceChildren(...tags.map(tag => {
        const li = document.createElement("li");
        li.textContent = tag;
        return li;
    }));
}
fields.image.addEventListener("change", () => {
    if (uploadUrl) URL.revokeObjectURL(uploadUrl);
    const file = fields.image.files[0];
    uploadUrl = file ? URL.createObjectURL(file) : null;
    updatePhoto();
});
fields.remove_image?.addEventListener("change", updatePhoto);
editor.addEventListener("input", updatePreview);
photo.addEventListener("error", () => { photo.hidden = true; art.hidden = false; });
updatePreview();
updatePhoto();
document.getElementById("work-preview").hidden = false;

if (editor.hasAttribute("data-pixel-import")) {
    const statusLine = document.getElementById("pixel-import-status");
    try {
        const saved = sessionStorage.getItem("bio.pixel.cover");
        if (saved?.startsWith("data:image/png;base64,")) {
            const bytes = Uint8Array.from(atob(saved.split(",")[1]), char => char.charCodeAt(0));
            const file = new File([bytes], "bio-pixel.png", {type: "image/png"});
            const transfer = new DataTransfer();
            transfer.items.add(file);
            fields.image.files = transfer.files;
            fields.image.dispatchEvent(new Event("change"));
            statusLine.textContent = "Обложка из пиксельной студии добавлена.";
        }
    } catch {
        statusLine.textContent = "Выбери PNG, скачанный из пиксельной студии.";
    }
}
