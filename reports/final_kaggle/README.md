# Final training on a Kaggle GPU — private, development-only handoff

Prerequisite: a validation-locked Step 05 CSV with two selected trained backbones and positive measured seconds/epoch, plus the exact Step 4 preset/sampler used in that bakeoff. A GPU does not replace these decisions. Do not upload data through this notebook. Only stage data you are permitted to put on Kaggle; use a private input. Do not include the sealed test, joint manifests, Mendeley, or the entire project/runs folder.

Local source files now live in `ml/notebooks/` and `ml/scripts/`. When preparing the private input, stage only the listed source files as regular files under `notebooks/` and `scripts/` in the layout below. Do not upload the local `.env` or copy directory symlinks.

Attach a curated input with slug **`veyra-final-dev`**. The program reads it in place, and writes only under `/kaggle/working/veyra`. The relative development image paths must be preserved, not flattened. Nothing needs a symlink or writable input mount.

```text
/kaggle/input/veyra-final-dev/veyra/
  PROJECT_STATE.md
  notebooks/{00_common,06_train_final}.ipynb
  scripts/{config,prep}.py                       # shared-library exports, if imported
  data/development_v2.csv                       # approved train/val projection ONLY
  data/kaggle_multi/<exact rel_paths in development_v2.csv; train/val only>
  reports/backbone_bakeoff.csv
  reports/backbone_bakeoff_detail/model_audit.json
  reports/backbone_bakeoff_detail/<experiment_id first 16 chars>/provenance.json
  reports/backbone_bakeoff_detail/<same>/full/selection_lock.json
  reports/class_structure/{results.json,validation_scores.csv,clusters.csv}
  reports/regroup_v2/results.json                # v2 release metadata, no images
  runs/chosen_preset.json
  runs/chosen_sampler.json                      # only if referenced separately by Step 4
  runs/02b-regroup/release.json                 # development projection integrity receipt
  runs/03d-class-structure/v2-full-seed42/{train_clusters.csv,fitted.npz}   # train-only frozen k=16 artifacts
  <approved Step 4 per-image weight CSV at its exact relative path, if used>
  weights/final_pretrained/<HF repo with / replaced by -->/<pinned SHA>/README.md
  weights/final_pretrained/<same>/<pinned SHA>/<model.safetensors, ResNet50.pt or DenseNet121.pt>
/kaggle/working/veyra/
  runs/final_<backbone>/seed42/{last.pt,best.pt,progress.json,epochs.csv,best_validation.csv,complete.json}
  runs/final_<best-backbone>/seed43/{...same files...}
  reports/final_training/{preflight.json,status.json,budget.csv,seed42_selection.json,validation_metrics.csv,seed_spread.csv,validation_logits.csv}
```

The final two public weight files and their pinned READMEs can alternatively come from the Hugging Face cache/Hub; the notebook verifies hashes against the bakeoff audit. Preserve licence notices. Select a GPU in Kaggle's notebook settings, check your actual available GPU quota, and use the existing CUDA-matched `torch` / `torchvision` pair. If missing, install `papermill ipykernel nbformat timm huggingface_hub safetensors scikit-learn pandas pyyaml pillow opencv-python-headless` into that Python; use an offline wheel input if Internet is off. The `python3` kernelspec must point to the same environment. There is no paid infrastructure or automatic upload.

**Exact launch command** (shell cell or terminal, after staging the input above):

```bash
mkdir -p /kaggle/working/veyra/reports/final_training && python -m papermill /kaggle/input/veyra-final-dev/veyra/notebooks/06_train_final.ipynb /kaggle/working/veyra/reports/final_training/06-all.executed.ipynb --cwd /kaggle/input/veyra-final-dev/veyra/notebooks -k python3 --no-progress-bar -p MODE train -p JOB all -p SEED 42 -p ACCELERATOR cuda -p OUTPUT_ROOT /kaggle/working/veyra
```

`JOB=all`, `SEED=42` performs both primary fits, locks the best validation-only single, then runs its independent seed 43 and reports paired spreads. Per-job commands are written to `reports/final_training/budget.csv` when the winners/timings exist. To run only the repeat, both completed seed-42 folders must already be under the working root. To enforce a known remaining time on either machine, pass `-p REMAINING_MINUTES <actual minutes>` or set `VEYRA_REMAINING_MINUTES`. Without a supplied local budget, the laptop only plans; explicitly launching on Kaggle uses the measured per-job caps, not a claim about Kaggle quota or GPU speed. Save the two `final_*` trees and the reports as **private** session output before a Kaggle session expires. To resume, restore those output trees to the same writable layout and rerun; keep the signed input unchanged. Resume restores train/EMA/optimizer/early-stop state; different accelerator kernels need not be numerically identical.
