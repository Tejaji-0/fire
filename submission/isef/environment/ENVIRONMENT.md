# Environment Record

Captured for the canonical event-first EMIT onset research release.

| Component | Value |
| --- | --- |
| OS | Windows NT 10.0.26200.0 |
| CPU | Intel Core Ultra 7 265K |
| RAM | 31.4 GB |
| GPU | NVIDIA GeForce RTX 5070 Ti, 16,303 MiB |
| NVIDIA driver | 591.86 |
| Python | 3.10.11 |
| CUDA runtime | 12.8 |
| PyTorch | 2.7.1+cu128 |
| PyTorch Lightning | 2.6.6 |
| NumPy | 1.26.4 |
| pandas | 2.3.3 |
| scikit-learn | 1.3.2 |
| Rasterio | 1.4.4 |
| matplotlib | 3.10.3 |
| Earth Engine API | 1.7.46 |
| SciPy | 1.x |
| Shapely | 1.x/2.x compatible |

Recreate the Python environment with `python -m pip install -r requirements.txt`.
Earth Engine authentication is required only for new extraction; artifact and
notebook reproduction use prepared local files and do not read credentials.
