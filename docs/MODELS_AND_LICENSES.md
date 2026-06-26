# Models And Licenses

KitSmith does not commit or bundle model weights.

## Installed Provider

- `kitsmith-dsp-lite-2026-06`
- Type: deterministic DSP provider
- License impact: source code only, no external model weights
- Stems: instrumental, drums, bass, guitar, piano, other, vocals
- Notes: useful for local processing and tests, not a replacement for a high-quality trained separator

## Optional ML Provider

The worker includes an `external-ml` provider slot for maintained separation packages such as audio-separator-compatible RoFormer/MDX/SCNet routes. Before enabling a model, record:

- model name and version;
- source URL;
- license;
- expected size;
- checksum where available;
- CUDA/CPU compatibility;
- stems supported.

Large model downloads require explicit user action. Keep weights under `.kitsmith/models` or another ignored cache folder.

PyTorch install guidance is based on the official PyTorch local install selector: [pytorch.org/get-started/locally](https://pytorch.org/get-started/locally/).

## Current CUDA Runtime

This machine's KitSmith venv has `torch==2.11.0+cu128` installed from the official PyTorch CUDA 12.8 wheel index. Worker diagnostics report CUDA active on the NVIDIA GeForce RTX 5080 Laptop GPU. This accelerates provider code paths that use PyTorch CUDA, but it does not imply that external commercial-quality separator weights are bundled.
