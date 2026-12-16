export async function copyText(text: string): Promise<void> {
  try { await navigator.clipboard.writeText(text); return; } catch { /* Older browsers and insecure contexts */ }
  const previous = document.activeElement;
  const area = document.createElement("textarea");
  area.value = text;
  area.style.cssText = "position:fixed;left:-9999px;top:0";
  document.body.appendChild(area);
  try {
    area.select();
    if (!document.execCommand("copy")) throw new Error("Copy failed");
  } finally {
    area.remove();
    if (previous instanceof HTMLElement) previous.focus();
  }
}
