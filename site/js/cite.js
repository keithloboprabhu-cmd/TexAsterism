// Cite this: one press copies the sentence with its numbers, how it was counted, its sources, the date of the data
// and a link back to this exact state. The text is also shown in place, already selected, so it can be copied by
// hand where the clipboard is not allowed.
const esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
const longDay = s => new Date(s + 'T12:00:00Z').toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric', timeZone: 'UTC' });

// parts: { sentence, numbers: [..], counted, sources: [..], asOf, link }
export function citation(p) {
  const out = [p.sentence.trim()];
  if (p.numbers?.length) out.push('Numbers: ' + p.numbers.filter(Boolean).join('; ') + '.');
  if (p.counted) out.push('How it was counted: ' + p.counted.trim());
  if (p.sources?.length) out.push('Sources: ' + p.sources.filter(Boolean).join('; ') + '.');
  out.push(`Data as of ${longDay(p.asOf)}. Asterism, tracked Texas startups from public records.`);
  out.push(p.link || location.href);
  return out.join('\n');
}
export const citeBtn = (cls = 'btn') => `<button class="${cls} cite" data-cite aria-expanded="false">Cite this</button>`;
// Call from a click handler. `host` is where the confirmation and the text appear (after the button's row by default).
export async function cite(btn, parts) {
  const text = citation(parts), row = btn.closest('.acts, .tally, .citerow') || btn, old = row.parentNode.querySelector(':scope > .cited'); if (old) { old.remove(); btn.setAttribute('aria-expanded', 'false'); if (old.dataset.for === text) return; }
  const box = document.createElement('div'); box.className = 'cited'; box.dataset.for = text; box.innerHTML = `<div class="chead"><p role="status"></p><button class="plain" data-uncite>Close</button></div><textarea readonly rows="6" aria-label="The citation">${esc(text)}</textarea>`;
  row.after(box); btn.setAttribute('aria-expanded', 'true'); const ta = box.querySelector('textarea'), say = box.querySelector('p');
  box.querySelector('[data-uncite]').onclick = e => { e.stopPropagation(); box.remove(); btn.setAttribute('aria-expanded', 'false'); btn.focus(); };
  let ok = false; try { await navigator.clipboard.writeText(text); ok = true; } catch { /* no permission: the text is selected instead */ }
  if (!box.isConnected) return; ta.focus({ preventScroll: true }); ta.select();
  say.textContent = ok ? 'Copied: the sentence, its numbers, how it was counted, the sources, the date and a link to this page.' : 'Selected below. Copy it with Ctrl C, or Cmd C on a Mac.';
}
