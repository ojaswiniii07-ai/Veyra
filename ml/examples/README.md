# Fixed inputs for the trained-checkpoint example

`1896-public-hand.jpg` is Wilhelm Röntgen’s 23 January 1896 hand radiograph, taken at a public lecture in Würzburg. The digitized version is credited to Old Moonraker. [Wikimedia Commons file record, attribution and public-domain notice](https://commons.wikimedia.org/wiki/File:X-ray_by_Wilhelm_R%C3%B6ntgen_of_Albert_von_K%C3%B6lliker%27s_hand_-_18960123-02.jpg). The original JPEG is 163,782 bytes; Commons reports SHA-1 `bd66aba9d5d98da132f5cd95fad939e5fdcbd346`. Our byte-level SHA-256 is `b727a3685beed23d401a37ce03d06b4cc0a6990d22c2d08d537daf3cfba6b101`. The inference notebook refuses a different file. No fracture reference label is supplied or inferred. This is a historical teaching illustration, not a modern patient or validation case.

`ml/notebooks/14_checkpoint_example.ipynb` runs the already-trained historical EfficientNet-B0 on that fixed plate and two generated control patterns. It needs the local, digest-pinned `runs/ema_v2_eff_111_A/best.pt` prepared by the original trainer; the checkpoint is not redistributed. The `v2` in the **run name** refers to the EMA implementation, **not** the active v2 data split: these weights come from the earlier leakage-affected v1 development split. No training, real-upload intake, threshold fitting, clinical interpretation, external explanation, or sealed-test access occurs.

From the Veyra root, reproduce in a fresh kernel:

```sh
mkdir -p reports/checkpoint_example
.venv/bin/papermill ml/notebooks/14_checkpoint_example.ipynb reports/checkpoint_example/14-executed.ipynb --cwd "$PWD/ml/notebooks" -k veyra --no-progress-bar
```

The notebook reopens its saved `reports/checkpoint_example/result.json` and publishes a fixed, public-data-only rendering to `/ui/checkpoint-example/` in the **local** workspace. It never writes an upload report into SQL, installs a release, copies weights to the web root, or takes a file path from the browser. Only the historical illustration, non-identifying control measurements, and model provenance appear in that rendering. Production uploads always use Veyra’s separate checksum-verified release gate.

## If a different pretrained model is needed

The [FracAtlas ConvNeXt-Tiny publisher card at revision `79730505`](https://huggingface.co/MHkhan50/fracatlas-convnext-tiny/blob/797305059cbdf5d360970d3a378c21f91481d589/README.md) is a separately sourced research option, **not installed here**. The [pinned ONNX](https://huggingface.co/MHkhan50/fracatlas-convnext-tiny/resolve/797305059cbdf5d360970d3a378c21f91481d589/convnext_tiny_fracatlas.onnx) has SHA-256 `5b11911f36cbde277bbc250db145701e076d1444433c5fcf7fc28710f32c2688`. The publisher labels the weights MIT; preserve upstream notices. It yields an image-level score, not localization, has no external validation, and its source split contains duplicate-image concerns. Its operating point is not calibrated to Veyra. Neither this link nor a successful download satisfies the Veyra release contract. No model download is needed for the local example above.
