'use strict';
const $ = id => document.getElementById(id);
const labels = {fracture_suspected:'Possible fracture flagged', no_fracture_detected:'No fracture flagged by the model', uncertain_review:'Uncertain — review needed', rejected_ood:'Outside the supported range', rejected_invalid:'Input rejected'};
const validations = {development_only:'Development only; sealed test not evaluated', sealed_test_evaluated:'Sealed test evaluated'};
const validationLabel = status => typeof status === 'string' && Object.hasOwn(validations, status) ? validations[status] : '';
const gemmaModel = 'google/gemma-4-31b-it:free';
const fileError = 'Choose a non-empty PNG or JPEG no larger than 12 MiB.';
const disclaimer = 'This tool can miss fractures. A qualified clinician must review this result.';
const stamp = value => new Date(/Z|[+-]\d\d:\d\d$/.test(value) ? value : value + 'Z').toLocaleString();
const validFile = f => !!f && ['image/png','image/jpeg'].includes(f.type) && f.size > 0 && f.size <= 12 * 1024 * 1024;
let apiDiscovery, busy = false, checking = false, liveAvailable = false, optedInFile = null;
let statusRequest = 0, historyRequest = 0, servingTestModel = false, viewedTestModel = false;
let viewRequest = 0, readingReport = null;

function buttons() {
  const selected = validFile($('image').files[0]);
  $('image').disabled = busy;
  $('consent').disabled = busy || !selected;
  $('live').disabled = busy || !selected || !liveAvailable;
  $('recheck').disabled = busy || checking;
  $('submit').disabled = busy;
  for (const button of $('history').querySelectorAll('button')) button.disabled = busy;
  $('intake').setAttribute('aria-busy', String(busy));
}
async function json(url, options = {}) {
  const res = await fetch(url, {cache:'no-store', credentials:'same-origin', mode:'same-origin', redirect:'error', ...options});
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const message = res.status === 401 ? 'Sign in with an authorized research account.' : res.status === 403 ? 'This account is not authorized for the research workspace.' : data?.detail;
    const error = new Error(typeof message === 'string' && message ? message : `The workspace returned HTTP ${res.status}.`);
    error.status = res.status;
    throw error;
  }
  if (data == null) throw new Error('The workspace returned an unreadable response.');
  return data;
}
function apiEndpoint() {
  // Only the same-origin API address is reused; a status response is never cached.
  if (!apiDiscovery) apiDiscovery = json('/', {headers:{Accept:'application/json'}}).then(root => {
    if (typeof root.api_v1 !== 'string' || !root.api_v1.startsWith('/')) throw new Error('The workspace API address is unavailable.');
    const url = new URL(root.api_v1.replace(/\/$/, '') + '/analyze', location.origin);
    if (url.origin !== location.origin || url.search || url.hash) throw new Error('The workspace API address is unavailable.');
    return url.pathname;
  }).catch(error => { apiDiscovery = null; throw error; });
  return apiDiscovery;
}
function isTestModel(model) {
  return [model, model?.prediction].some(m => m?.test_model === true || (typeof m?.model_version === 'string' && m.model_version.startsWith('veyra-test')));
}
function updateTestBanner() {
  $('test-model-banner').hidden = !(servingTestModel || (viewedTestModel && !$('report').hidden));
}
function showModelNotices(target, model) {
  const notices = [];
  if (isTestModel(model)) notices.push('TEST MODEL - NOT A REAL RESULT');
  if (model?.validation_status === 'development_only' || model?.prediction?.validation_status === 'development_only') notices.push('Development model, sealed test not evaluated');
  target.replaceChildren();
  for (const text of notices) {
    if (target.childNodes.length) target.append(document.createElement('br'));
    const label = document.createElement('strong'); label.textContent = text; target.append(label);
  }
  target.hidden = !notices.length;
}
function setLiveAvailability(available, note, blockers) {
  liveAvailable = available;
  $('live-row').hidden = !available;
  $('live-configured').hidden = !available;
  $('live-unavailable').hidden = available;
  const list = $('live-blockers');
  list.replaceChildren(...(!available && Array.isArray(blockers) ? blockers : []).map(reason => {
    const li = document.createElement('li'); li.textContent = reason; return li;
  }));
  list.hidden = !list.childNodes.length;
  if (!available) {
    $('live-note').textContent = `${note} A successful analysis uses a local template instead.`;
    $('live').checked = false; optedInFile = null;
  }
  buttons();
}
function readiness(status) {
  if (!status || typeof status !== 'object' || Array.isArray(status)) throw new Error('No usable readiness data was returned.');
  const database = status.database_ready === true, storage = status.storage_ready === true, model = status.model_ready === true;
  const version = typeof status.model_version === 'string' ? status.model_version.trim() : '';
  const note = typeof status.model_note === 'string' && status.model_note.trim() ? status.model_note.trim() : model ? 'Frozen model ready.' : 'The frozen model is unavailable.';
  const provenance = Boolean(version && validationLabel(status.validation_status));
  const ready = status.ready === true && database && storage && model && provenance;
  const missing = [];
  if (!database) missing.push('The research database is unavailable.');
  if (!storage) missing.push('Private image storage is unavailable.');
  if (!model) missing.push(note);
  let extra = '';
  if ((model || status.ready === true) && !provenance) {
    extra = 'Model provenance is unavailable: a model version and a supported validation status are required.';
  } else if (!missing.length && status.ready !== true) {
    extra = 'The server has not marked the workspace ready.';
  }
  if (extra) missing.push(extra);
  return {ready, reason:missing.join(' '), summary:[`Database: ${database ? 'connected' : 'unavailable'}. Storage: ${storage ? 'configured' : 'unavailable'}.`, note, version && `Current model version: ${version}.`, extra].filter(Boolean).join(' ')};
}
async function freshStatus() {
  const request = ++statusRequest;
  try {
    const endpoint = await apiEndpoint(), status = await json(`${endpoint}/status`);
    const info = readiness(status);
    // An older initial/manual check must not replace the status from a later click.
    if (request !== statusRequest) return {reason:'A newer readiness check replaced this one.'};
    $('readiness-summary').textContent = info.summary;
    servingTestModel = isTestModel(status); updateTestBanner();
    showModelNotices($('readiness-provenance'), status);
    setLiveAvailability(info.ready && status.live_opt_in_available === true, 'The optional Gemma 4 explanation is unavailable on this server.', status.live_explanation?.blockers);
    return {endpoint, status, ready:info.ready, reason:info.reason};
  } catch (e) {
    const reason = `Workspace readiness could not be verified: ${e.message}`;
    if (request === statusRequest) {
      $('readiness-summary').textContent = reason;
      // Keep last-known provenance warnings visible; this error is not new provenance.
      setLiveAvailability(false, 'Gemma 4 availability could not be verified.');
    }
    return {reason};
  }
}
function clearView() {
  readingReport?.abort(); readingReport = null;
  const canvas = $('region-preview');
  canvas.hidden = true; canvas.width = canvas.height = 0; canvas.removeAttribute('aria-label');
  $('region-status').textContent = '';
  $('report').hidden = true; viewedTestModel = false; updateTestBanner();
  return ++viewRequest;
}
function nativeHeatmapBoxes(p) {
  // Only the frozen predictor's relative_native_xyxy weak-saliency output maps to
  // this source/box pair. Never assume another saved source or coordinate space fits.
  if (p.decision !== 'fracture_suspected' || !Array.isArray(p.findings)) return [];
  const boxes = [];
  for (const f of p.findings) {
    if (f?.source !== 'heatmap' || !Array.isArray(f.box) || f.box.length !== 4) continue;
    const [x0, y0, x1, y1] = f.box;
    if ([x0, y0, x1, y1].every(v => Number.isFinite(v) && v >= 0 && v <= 1) && x0 < x1 && y0 < y1) boxes.push([x0, y0, x1, y1]);
  }
  return boxes;
}
async function showRegions(boxes, original, revision) {
  const canvas = $('region-preview'), caption = $('region-status');
  if (!boxes.length || !original) {
    caption.textContent = !boxes.length ? 'No usable region estimate was returned for this result. No location is marked.' : 'The original image is not available in a reopened report. Saved estimates are not drawn on a different image.';
    return;
  }
  caption.textContent = 'Preparing the submitted image on this device…';
  let bitmap;
  try {
    // No URL fetch or image cache. Match the server's EXIF-oriented native pixel grid.
    bitmap = await createImageBitmap(original, {imageOrientation:'from-image'});
    if (revision !== viewRequest) return;
    const {width, height} = bitmap;
    canvas.width = width; canvas.height = height;
    const ctx = canvas.getContext('2d');
    if (!ctx) throw new Error('Canvas unavailable');
    ctx.drawImage(bitmap, 0, 0); ctx.beginPath();
    for (const [x0, y0, x1, y1] of boxes) ctx.rect(x0 * width, y0 * height, (x1 - x0) * width, (y1 - y0) * height);
    const line = Math.max(2, Math.round(Math.max(width, height) / 180));
    ctx.strokeStyle = '#172321'; ctx.lineWidth = line * 1.6; ctx.stroke();
    ctx.strokeStyle = '#f59e0b'; ctx.lineWidth = line; ctx.stroke();
    const count = `${boxes.length} ${boxes.length === 1 ? 'region' : 'regions'}`;
    canvas.setAttribute('aria-label', `Submitted image with ${count} outlined by the model`);
    caption.textContent = `Amber outlines show ${count} where the model responded (weak saliency). These are rough estimates, not verified fracture locations.`;
    canvas.hidden = false;
  } catch {
    if (revision === viewRequest) {
      canvas.hidden = true; canvas.width = canvas.height = 0;
      caption.textContent = 'The submitted image could not be displayed on this device. No regions are shown.';
    }
  } finally { bitmap?.close(); }
}
function render(r, original, revision) {
  const p = r.prediction ?? {}, explanation = r.explanation ?? {};
  $('decision').textContent = Object.hasOwn(labels, p.decision) ? labels[p.decision] : 'No usable decision';
  $('model-version').textContent = r.model_version ?? p.model_version ?? 'Not supplied';
  const validation = r.validation_status ?? p.validation_status;
  $('model-validation').textContent = validationLabel(validation) || 'Not recorded';
  const showScore = ['fracture_suspected','no_fracture_detected','uncertain_review'].includes(p.decision) && Number.isFinite(p.probability) && p.probability >= 0 && p.probability <= 1;
  $('score').hidden = !showScore;
  $('score').textContent = showScore ? `Model score: ${(p.probability * 100).toFixed(1)}% (not a clinical probability).` : '';
  const flags = [['Uncertain', p.uncertain], ['Out-of-distribution flag', p.ood_flag], ['Within supported range', p.supported_range], ['Quality check passed', p.quality_ok]];
  $('model-flags').replaceChildren(...flags.map(([label, value]) => {
    const li = document.createElement('li'); li.textContent = `${label}: ${value === true ? 'Yes' : value === false ? 'No' : 'Not recorded'}`; return li;
  }));
  const boxes = nativeHeatmapBoxes(p);
  $('model-findings').textContent = `Usable estimated regions (not verified locations): ${boxes.length}`;
  void showRegions(boxes, original, revision);
  $('model-data-json').textContent = JSON.stringify(r.prediction ?? null, null, 2);

  const gemma = explanation.source === 'llm' && explanation.model === gemmaModel, template = explanation.source === 'template';
  $('explanation-title').textContent = gemma ? 'Gemma 4 explanation' : template ? 'Local template explanation' : 'Saved AI explanation';
  $('explanation-attribution').textContent = gemma ? `Recorded model: ${explanation.model}. This text explains the model data above, not the image.` : template ? 'No Gemma 4 output was used for this report.' : 'Verified Gemma 4 attribution was not recorded for this report.';
  $('source').textContent = explanation.source ?? ''; $('source').hidden = !$('source').textContent;
  $('explanation').textContent = explanation.text ?? 'No explanation text was recorded.';
  $('disclaimer').textContent = explanation.disclaimer ?? disclaimer;
  $('reference').textContent = `Saved ${stamp(r.created_at)} · Report ${r.id}`;
  viewedTestModel = isTestModel(r); showModelNotices($('report-provenance'), r);
  $('report').hidden = false; updateTestBanner(); $('report-title').focus();
}
async function loadHistory() {
  const request = ++historyRequest, list = $('history');
  try {
    const endpoint = await apiEndpoint(), rows = await json(`${endpoint}/history`);
    if (request !== historyRequest) return;
    if (!Array.isArray(rows)) throw new Error('The saved report list could not be read.');
    $('history-error').hidden = true; list.replaceChildren();
    if (!rows.length) { const li = document.createElement('li'); li.textContent = 'No reports saved yet.'; list.append(li); }
    for (const r of rows) {
      const b = document.createElement('button'), li = document.createElement('li');
      b.type = 'button'; b.disabled = busy; b.textContent = `${stamp(r.created_at)} · ${Object.hasOwn(labels, r.decision) ? labels[r.decision] : 'Research report'}`;
      const notices = document.createElement('span'); showModelNotices(notices, r);
      if (!notices.hidden) b.append(document.createElement('br'), notices);
      b.addEventListener('click', async () => {
        if (busy) return;
        const revision = clearView(), c = new AbortController(); readingReport = c;
        $('message').textContent = 'Opening saved report…';
        try {
          const saved = await json(`${endpoint}/${encodeURIComponent(r.id)}`, {signal:c.signal});
          if (revision !== viewRequest) return;
          render(saved, null, revision); $('message').textContent = 'Opened saved report.';
        } catch (e) { if (revision === viewRequest) $('message').textContent = e.message; }
      });
      li.append(b); list.append(li);
    }
  } catch (e) {
    if (request !== historyRequest) return;
    if (e.status === 401 || e.status === 403) list.replaceChildren();
    $('history-error').textContent = `Could not refresh saved reports. ${e.message}`; $('history-error').hidden = false;
  }
}
async function check() {
  if (busy || checking) return;
  clearView(); $('message').textContent = '';
  checking = true; buttons();
  loadHistory(); // A missing model does not prevent authorized history read-back.
  try { await freshStatus(); } finally { checking = false; buttons(); }
}
$('recheck').addEventListener('click', check);
function markFileError(message) {
  $('image').setCustomValidity(message);
  $('image-error').textContent = message; $('image-error').hidden = !message;
  if (message) $('image').setAttribute('aria-invalid', 'true'); else $('image').removeAttribute('aria-invalid');
}
$('image').addEventListener('change', () => {
  clearView();
  const picker = $('image'), f = picker.files[0], invalid = !!f && !validFile(f);
  if (invalid) picker.value = '';
  markFileError(invalid ? fileError : '');
  $('consent').checked = false; $('live').checked = false; optedInFile = null;
  $('message').textContent = ''; buttons();
});
$('live').addEventListener('change', () => {
  optedInFile = liveAvailable && !$('live-row').hidden && !$('live').disabled && $('live').checked ? $('image').files[0] : null;
});
$('intake').addEventListener('invalid', e => {
  clearView();
  if (e.target === $('image')) $('message').textContent = `${fileError} Nothing was uploaded or saved.`;
  if (e.target === $('consent')) $('message').textContent = 'Confirm authorization for this de-identified research image. Nothing was uploaded or saved.';
}, true);
$('intake').addEventListener('submit', async e => {
  e.preventDefault();
  if (busy) return;
  const picker = $('image'), consent = $('consent'), f = picker.files[0];
  // Native form validation also handles normal clicks; never rely on it alone.
  if (!validFile(f)) { if (f) markFileError(fileError); picker.focus(); picker.reportValidity(); return; }
  if (!consent.checked) { consent.focus(); consent.reportValidity(); return; }
  if (!$('intake').reportValidity()) return;
  const requestedLive = liveAvailable && !$('live-row').hidden && $('live').checked && optedInFile === f;
  const revision = clearView();
  busy = true; buttons(); $('message').textContent = 'Checking readiness before upload. The image is still on this device.';
  try {
    const fresh = await freshStatus();
    if (revision !== viewRequest) return;
    if (fresh.ready !== true) {
      $('message').textContent = `Nothing was uploaded or saved. ${fresh.reason} Your image and authorization are still selected. Select Analyze and save to try again.`;
      return;
    }
    if (picker.files[0] !== f || !consent.checked) {
      $('message').textContent = 'The image or authorization changed. Nothing was uploaded or saved. Confirm your selection and try again.'; return;
    }
    const headers = {'Content-Type':f.type, 'X-Veyra-Research':'deidentified'};
    if (requestedLive && fresh.status.live_opt_in_available === true && $('live').checked && optedInFile === f) headers['X-Veyra-Explain'] = 'allow';
    $('message').textContent = 'Running the image model…';
    const report = await json(fresh.endpoint, {method:'POST', headers, body:f});
    if (isTestModel(report)) { servingTestModel = true; updateTestBanner(); }
    // A superseded POST may still have saved, but must never take over the new view/selection.
    if (revision !== viewRequest || picker.files[0] !== f) { loadHistory(); return; }
    render(report, f, revision); $('message').textContent = 'Report saved.';
    $('intake').reset(); optedInFile = null; markFileError(''); loadHistory();
  } catch (error) {
    // After POST, a connection failure cannot establish whether the server saved a report.
    if (revision === viewRequest) $('message').textContent = `Could not confirm a saved report. ${error.message} Use Check readiness again to refresh Recent reports before resubmitting.`;
  } finally { busy = false; buttons(); }
});
window.addEventListener('pagehide', () => { clearView(); $('message').textContent = ''; });
check();
