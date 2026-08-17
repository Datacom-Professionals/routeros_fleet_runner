(() => {
  const poll = async () => {
    try {
      const response = await fetch(window.jobStatusUrl, {headers: {"Accept": "application/json"}});
      if (!response.ok) return;
      const data = await response.json();
      const status = document.getElementById("job-status");
      status.textContent = data.status.replaceAll("_", " ");
      status.className = `badge fs-6 status-${data.status}`;
      data.targets.forEach((target) => {
        const element = document.getElementById(`target-${target.id}`);
        if (element) { element.textContent = target.status.replaceAll("_", " "); element.className = `badge status-${target.status}`; }
      });
      if (data.terminal) { window.location.reload(); return; }
    } catch (_) { /* transient network failures are retried */ }
    window.setTimeout(poll, 2000);
  };
  window.setTimeout(poll, 1000);
})();
