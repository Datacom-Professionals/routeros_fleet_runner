(() => {
  document.getElementById("copy-responses").addEventListener("click", async (event) => {
    const text = JSON.parse(document.getElementById("consolidated-response-text").textContent);
    await navigator.clipboard.writeText(text);
    event.currentTarget.textContent = "Copied";
  });
})();
