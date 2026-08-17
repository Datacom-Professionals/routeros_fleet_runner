(() => {
  const form = document.getElementById("job-form");
  const checks = [...document.querySelectorAll(".router-check")];
  const visibleChecks = () => checks.filter((box) => !box.closest("tr").hidden);
  const count = () => {
    const selected = checks.filter((box) => box.checked).length;
    document.getElementById("selection-count").textContent = selected;
    return selected;
  };
  document.getElementById("select-all").addEventListener("click", () => { visibleChecks().forEach((box) => box.checked = true); count(); });
  document.getElementById("select-none").addEventListener("click", () => { checks.forEach((box) => box.checked = false); count(); });
  checks.forEach((box) => box.addEventListener("change", count));
  document.querySelectorAll(".filter").forEach((input) => input.addEventListener("input", () => {
    document.querySelectorAll(".router-table tbody tr").forEach((row) => {
      row.hidden = [...document.querySelectorAll(".filter")].some((filter) => !row.dataset[filter.dataset.column].includes(filter.value.trim().toLowerCase()));
    });
  }));
  let confirmed = false;
  form.addEventListener("submit", (event) => {
    if (confirmed) return;
    event.preventDefault();
    const selected = count();
    if (!selected) { alert("Select at least one router."); return; }
    document.getElementById("confirm-count").textContent = selected;
    bootstrap.Modal.getOrCreateInstance(document.getElementById("confirm-modal")).show();
  });
  document.getElementById("confirm-submit").addEventListener("click", () => { confirmed = true; form.requestSubmit(); });
  count();
})();
