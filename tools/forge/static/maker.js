/* Cinders Forge: what the makers of planned changes share (core/file_plan.py): ask, compare, save, a trial on a copy, the job beside it. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, esc = (s) => B().esc(String(s === undefined || s === null ? '' : s));
  const post = (kind, act, body) => B().api(`/api/plan/${kind}/${act}`, { method: 'POST', body, allowError: true });
  const must = async (kind, act, body) => { const { ok, data } = await post(kind, act, body); if (!ok) throw new Error(data.error); return data; };
  const load = async (kind) => { const { ok, data } = await B().api(`/api/plan/${kind}`, { allowError: true }); if (!ok) throw new Error(data.error); return data; };
  /** follows a job in `out` until it ends; true when everything passed */
  async function follow(job, out, words) {
    B().pollJobs();
    for (;;) {
      await new Promise((r) => setTimeout(r, 1000)); const { data: j } = await B().api(`/api/jobs/${job.id}`); if (!out.isConnected) return false;
      if (j.status === 'running' || j.status === 'queued') { out.innerHTML = `<p>${esc(words)}, ${Math.round(j.elapsed)} s. Prontos: ${(j.steps || []).length}.</p>`; continue; }
      const rows = (j.result && j.result.checks) || [], red = rows.filter((r) => r.status === 'failed'), bad = red.length > 0 || j.status === 'failed';
      out.innerHTML = `<p class="${bad ? 'lf-bad-t' : 'lf-ok-t'}">${red.length ? `${red.length} de ${rows.length} não passaram.` : bad ? 'Não terminou.' : rows.length ? `Tudo passou: ${rows.length}.` : 'Pronto.'}</p>${red.map((r) => `<details open><summary>${esc(r.label)}</summary><pre class="diff-view">${esc(r.output)}</pre></details>`).join('')}${bad && !red.length ? `<pre class="diff-view">${esc(j.output || j.error || '')}</pre>` : ''}`;
      return !bad;
    }
  }
  /** the difference on screen, then the save */
  async function save(kind, body, done) {
    const data = await must(kind, 'diff', body);
    B().openDiffModal(data, async () => { const res = await post(kind, 'save', { ...body, sha: data.sha }); if (!res.ok) { B().toast(res.data.error, true); return; } B().closeModals(); await B().refreshAll(); B().toast('Gravado com backup. Desfazer volta atrás.'); await done(res.data); });
  }
  const go = (fn) => Promise.resolve().then(fn).catch((e) => B().toast(e.message, true));
  window.ForgeMaker = { post, must, load, follow, save, go };
})();
