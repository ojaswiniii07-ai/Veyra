# Signal Atlas · front-end audit & visual review

**Brief:** redesign Veyra as a medical-imaging research instrument for operators, learners, and people reading a report. Connect actual actions; do not simulate patient data, permissions, a trained release, or a live sensor. Existing non-diagnostic rules and same-origin API boundaries are protected. This is an implementation candidate, not a claim of design approval.

**Direction:** *Signal Atlas*. The original desktop puts a dark overlay on a full-bleed radiograph and repeats that image in a floating card; the mobile version loses the film while the clinical form switches to generic white cards. Use the existing public wrist/elbow/ankle teaching artwork as the focal point, not a background. Use darkroom ink, phosphor lime, a pale paper reading surface, fine registration marks, and editorial serif contrast. The registration grid is decorative, not a measuring tool. Reject simulated vitals, percentage counters, fictitious model findings and infinite sweeps. Keep credits and original research controls.

**Sources and review artifacts:** local pre-change compositions and a sheet of the seven public images: `reports/interface-audit/{before-board,reference-board}.jpg`. No study images, saved reports or private records are review assets. Optimized plates: `frontend/src/assets/plates/`; the source JPEGs are unchanged.

| Surface | Audit finding → acceptance check |
|---|---|
| Home | Duplicate image, care-oriented marketing and feature inventory → one interactive labeled film viewer, two clear destinations, explanation of upload/retention, no fabricated live data. |
| Shared shell | Unnamed mobile toggle, no route focus/skip link, empty footer links, template favicon → keyboard navigation and Escape, truthful primary actions, working privacy/research anchors and first-party API schema. |
| Research | Real API but cramped status table in prose and unrelated styling → show each backend dependency and its reason, explicit authorization/file limits, reopen even if model is missing, export what was actually saved. |
| Academy | Six large eager JPEGs, cards suggesting inactive links, no search miss/retry, quiz loops silently → lightweight local teaching plates with controls, real catalog/reference reads, useful empty/error states, accessible quiz feedback and a finish state. |
| Patient | Basic but safe static page → readable guide with terms and clinician questions. No patient upload or record access. |
| Access | Isolated card and limited recovery → same shell, server-verified role, errors and retry without a password form. |
| Motion | Global selectors, long decorative delays, no reduced-motion gate → scoped GSAP + Lenis, opt-out, touch/native scroll and teardown; no animation dependency in the workspace. |
| Lightweight UI | Retain no-build access and sealed inference gate; give it the same visual and accessibility cues without loading the animation stack. |

See `docs/workspace.md` for database setup, the approved-release gate and the backend smoke harness. Verification results are recorded below after testing.
