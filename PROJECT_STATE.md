# Veyra project state

- Scope: decision-support research prototype for fracture detection and suspected-region localisation; not a diagnostic tool. Negative output is `no_fracture_detected`.
- Active release: `v2`, `data/splits_v2.csv`, seed 42. `splits_v1.csv`, `splits.csv` historical alias, and `geometry.csv` are archived/immutable.
- v2 rule: transform-invariant 16×16 pHash distance ≤28 or frozen ConvNeXt-Tiny cosine >0.980; whole linked components are quarantined from development when linked to sealed data.
- Verified from this checkout: v2 has 4,641 train images (2,225 fractured; 2,416 not_fractured) and 820 validation images (396; 424), in 193 validation groups. `03d` k=16 artifacts and validation assignments exist.
- Reported, unverified in this pass: v2 removed 3,452 development images; it has 1,588 groups; only 45 clean fractured validation groups; sealed cohort is 506 images.
- Reported, unverified in this pass: v1 public-test leakage was 488/500 readable images; v1 preset-A scores near 0.99 are not meaningful.
- Reported, unverified in this pass: v2 frozen 1-NN AUROC is 0.9964; shortcut probes are border .879, interior .909, size/brightness/contrast .934, geometry .759.
- Reported, unverified in this pass: cluster 14/09/05/02/15 are strongly label-skewed; mixed wrist clusters are 07/12/03/04/06; cluster 15 has a shared marker.
- EfficientNet EMA fix is present in the staged trainer: warm decay, all buffers copied, validation in eval mode.
- `00_common` presets A0–F exist. F is geometry/artefact mitigation: low-variance padding crop, stretch, circle mask and deterministic CLAHE evaluation; training adds label-independent augmentation.
- Cluster-aware reporting is now the active shortcut report: frozen k=16 train assignments, train prior, within-cluster AUROC and mixed-wrist AUROC with whole-group bootstrap. “beyond cluster prior” requires adjusted lower CI > .60.
- `05c_debias_experiments.ipynb` is configured (not run) for M0–M3: A reference; F reference; F cluster-balanced; F mixed-cluster-only. It is resumable, 2/3/3, 25 minutes per invocation, seed 42.
- Freeze: do not train without explicit approval. No sealed-test access except the gated final evaluation; no Mendeley fitting/tuning/selection. Mendeley Orginal is report-only; Augmented is excluded.

Key evidence: `reports/class_structure/results.json`, `reports/class_structure/validation_scores.csv`, `runs/03d-class-structure/v2-full-seed42/`, `reports/regroup_v2/results.json`.
