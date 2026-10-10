// Run inside the page with:  agent-browser eval "$(cat apps/web/e2e/confirm-flow.js)"
// Walks the new spec page like a customer: Confirm detected, Use standard options on each card, then click through what is left.
(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const clicks = [];
  const click = async (el, why) => { el.click(); clicks.push(why); await sleep(450); };
  const btn = (re, scope = document) => [...scope.querySelectorAll('button')].find((b) => re.test(b.textContent.trim()) && !b.disabled);
  const bar = () => document.querySelector('[role=progressbar]');
  const progress = () => `${bar().getAttribute('aria-valuenow')}/${bar().getAttribute('aria-valuemax')}`;

  let b = btn(/^Confirm detected/);
  if (b) await click(b, 'confirm-detected');
  for (let i = 0, idle = 0; i < 20 && idle < 6; i++) {
    const std = btn(/^Use standard options/);
    if (!std) { idle++; await sleep(300); continue; } // buttons are disabled while a request is running
    idle = 0;
    await click(std, 'standard');
  }
  // open every card so the remaining rows are reachable
  for (const sec of [...document.querySelectorAll('section')]) {
    const t = sec.querySelector('header button[aria-expanded=false]');
    if (t) { t.click(); await sleep(150); }
  }
  await sleep(300);
  for (let guard = 0; guard < 60; guard++) {
    const row = document.querySelector('[data-field][data-state=check], [data-field][data-state=needed], [data-field][data-state=detected]');
    if (!row) break;
    const selected = row.querySelector('[role=radio][aria-checked=true]');
    const tick = [...row.querySelectorAll('button')].find((x) => x.getAttribute('aria-label') === 'Confirm this value');
    const none = [...row.querySelectorAll('button')].find((x) => /^None needed$/.test(x.textContent.trim()));
    const el = selected || tick || none;
    if (!el) { clicks.push('STUCK:' + row.dataset.field); break; }
    await click(el, row.dataset.field);
  }
  return JSON.stringify({ clicks: clicks.length, detail: clicks.join(','), progress: progress() });
})()
