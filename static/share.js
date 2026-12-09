const share = document.getElementById("share-project");
if (share && navigator.clipboard?.writeText) {
    share.hidden = false;
    share.addEventListener("click", async () => {
        const status = document.getElementById("share-status");
        try {
            await navigator.clipboard.writeText(location.origin + location.pathname);
            status.textContent = "Ссылка скопирована.";
        } catch {
            status.textContent = "Скопируй адрес из строки браузера.";
        }
    });
}
