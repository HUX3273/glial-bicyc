# Environment contract

The historical execution environment recorded for this project was:

- Conda environment: `jittor_env`
- Python 3.10.20
- PyTorch 1.12.1 + CUDA 10.2
- Official DPCR torchvision/torchmetrics compatibility shim was previously required.

This is a recorded environment description, **not a complete lockfile**. Before training, Executor must inspect the actual server environment, capture `python --version`, `pip freeze`, CUDA/runtime versions, GPU model, torchvision/torchmetrics versions, and the exact shim source/hash. Do not silently upgrade packages or assume the current server still matches this record.

The CIFAR-100 data root used by the historical runner defaults to `/data/hxz/official_repro/BiCyc_official30_v1/data/cifar100`. Confirm the actual mounted data and split identity on the server; no dataset files are stored in this repository.
