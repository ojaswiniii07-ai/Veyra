# Veyra conventions

- Research decision support only; never make clinical claims. Use `no_fracture_detected` for a negative output.
- Every program is a notebook in `ml/notebooks/`: markdown header, papermill-tagged PARAMETERS cell with `SEED=42`, `%run ./00_common.ipynb`, and final Results summary. Restart & Run All before reporting; provide a papermill command. Print paths/summaries only, ≤40 lines.
- Generated backend exports belong in `ml/scripts/`. Keep the root `notebooks/` and `scripts/` compatibility symlinks, not duplicate source trees. `VEYRA` points to the checkout root; keep data, runs, reports, weights and the local environment there.
- Active split is `v2` (`data/splits_v2.csv`). Read development only through `staged_data`, `cohort`, or `split_projection`. Keep v1 and `geometry.csv` immutable.
- Split/bootstrap unit is `group_id`; retain image multiplicity. Select checkpoints by validation recall at empirical specificity ≥90%; earliest tie. Warn on AUROC > .98.
- Sealed Kaggle test (reported 506 images; unverified here) is only readable in `09_evaluate.ipynb` behind `I_AM_DONE_TUNING=True`. Existing hash/embedding/geometry-only exceptions remain one-time and receipt-bound.
- Mendeley Orginal (reported 2,380 fracture-only images; unverified here) is report-only, never training/tuning/selection. Exclude Augmented everywhere.
- Heatmap boxes are estimates, not verified locations. Do not assert patient independence from image-overlap groups.
- All shared implementation lives in `00_common.ipynb`; generated scripts are only notebook exports. Preserve A0–E behaviour. Preset F: crop outer contiguous low-variance (std <6) strips only when ≥8% deep, stretch, circle-mask every image, deterministic CLAHE eval; label-independent train augmentation only.
- F gallery must use three training images each from k=16 clusters 14, 09, 15, 07 and save before/after provenance. Assert seeded train and eval determinism.
- `shortcut_aware_report` assigns each validation/test image to frozen k=16 centroids without that cohort’s labels. Report overall/reference AUROC, cluster-prior AUROC, within-cluster adjusted AUROC (eligible clusters: ≥10 per label), mixed-wrist adjusted AUROC (07/12/03/04/06), and adjusted gain over the tied cluster prior with group-bootstrap 95% intervals.
- Verdicts: “beyond cluster prior” only if adjusted lower CI > .60; “cluster-level” if the CI includes .5; otherwise “inconclusive”.
- Training/evaluation notebooks must save the cluster report. `05c_debias_experiments.ipynb` is configured but must not be run until explicit approval: M0 A standard, M1 F standard, M2 F cluster-balanced weights capped at 5× median, M3 F mixed clusters only; EfficientNet-B0, 2/3/3, early stop/resume, 25 minutes per invocation.
