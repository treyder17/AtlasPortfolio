const form = document.getElementById("editor");
const preview = document.getElementById("preview");
const avatar = document.getElementById("preview-avatar");
const fallback = avatar.src;
let avatarUrl;

function refreshCard() {
    const fields = form.elements;
    document.getElementById("preview-art").className = "art art-" + fields.cover.value;
    document.getElementById("preview-name").textContent = fields.namedItem("name").value.trim() || "Твоё имя";
    document.getElementById("preview-bio").textContent = fields.bio.value.trim();
    const skills = fields.skills.value.split(",").map(value => value.trim()).filter(Boolean);
    const tags = skills.map(skill => {
        const tag = document.createElement("li");
        tag.textContent = skill;
        return tag;
    });
    document.getElementById("preview-skills").replaceChildren(...tags);
}

form.elements.avatar.addEventListener("change", () => {
    if (avatarUrl) URL.revokeObjectURL(avatarUrl);
    const file = form.elements.avatar.files[0];
    avatarUrl = file ? URL.createObjectURL(file) : null;
    avatar.src = avatarUrl || fallback;
});
avatar.addEventListener("error", () => {
    if (avatar.src !== fallback) avatar.src = fallback;
});
form.addEventListener("input", refreshCard);
window.addEventListener("pageshow", refreshCard);
refreshCard();
preview.hidden = false;
