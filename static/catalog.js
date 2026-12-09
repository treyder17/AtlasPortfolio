const filters = document.querySelector(".filters");
const search = filters.elements.q;
const skill = filters.elements.skill;
let timer;
let pending;

function scheduleSearch(delay) {
    clearTimeout(timer);
    pending?.abort();
    timer = setTimeout(refreshResults, delay);
}

async function refreshResults() {
    const controller = new AbortController();
    pending = controller;
    const url = new URL(filters.action);
    if (filters.elements.view) url.searchParams.set("view", filters.elements.view.value);
    if (search.value.trim()) url.searchParams.set("q", search.value.trim());
    if (skill.value) url.searchParams.set("skill", skill.value);
    const partial = new URL(url);
    partial.searchParams.set("fragment", "results");
    try {
        const response = await fetch(partial, { signal: controller.signal });
        if (!response.ok) throw new Error("Search failed");
        const page = new DOMParser().parseFromString(await response.text(), "text/html");
        const results = page.getElementById("catalog-results");
        if (!results) throw new Error("Missing results");
        if (controller.signal.aborted) return;
        document.getElementById("catalog-results").replaceWith(results);
        document.getElementById("result-count").textContent = results.dataset.count;
        filters.querySelector(".reset").hidden = !url.searchParams.has("skill") && !url.searchParams.has("q");
        for (const tab of document.querySelectorAll("[data-mode]")) {
            const tabUrl = new URL(url);
            if (tab.dataset.mode === "projects") tabUrl.searchParams.set("view", "projects");
            else tabUrl.searchParams.delete("view");
            tab.href = tabUrl;
        }
        history.replaceState(null, "", url);
    } catch (error) {
        if (!controller.signal.aborted) location.assign(url);
    }
}

skill.addEventListener("change", () => scheduleSearch(0));
search.addEventListener("input", event => {
    if (!event.isComposing) scheduleSearch(220);
});
filters.addEventListener("submit", event => {
    event.preventDefault();
    scheduleSearch(0);
});
