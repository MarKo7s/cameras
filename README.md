# Camera — Allied Vision Alvium (VmbPy)

ModeLab camera module for **Allied Vision Alvium** cameras via **Vimba X / VmbPy**.

## Requirements

- Windows 11 x64
- [Vimba X](https://www.alliedvision.com/en/products/software/vimba-x-sdk/) installed (drivers + transport layers)
- Python 3.11 (conda)
- VmbPy wheel shipped with your Vimba X install (this machine: **1.2.1**, `win_amd64`)

## Environment setup

```powershell
cd C:\Users\ModeLabQBI\LAB\hardware\Camera
conda env create -f environment.yml
conda activate camera_env
```

Install VmbPy from the Vimba X installation (`win_amd64` includes VmbC):

```powershell
python -m pip install "C:\Program Files\Allied Vision\Vimba X\api\python\vmbpy-1.2.1-py3-none-win_amd64.whl[numpy,opencv]"
```

Optional notebooks:

```powershell
python -m pip install jupyter ipywidgets
```

Verify:

```powershell
python -c "import vmbpy; print(vmbpy.__version__)"
```

Activate later with:

```powershell
conda activate camera_env
```

## Notes

- Prefer the **`win_amd64`** wheel from your Vimba X install over a bare `py-none-any` wheel — it bundles VmbC. Transport layers and camera drivers still come from Vimba X itself.
- If you upgrade Vimba X, reinstall the matching `.whl` from `...\Vimba X\api\python\` (avoids “Invalid VmbC Version”).
- GitHub may list a newer VmbPy (e.g. 1.2.2); keep the wheel aligned with the installed SDK unless you intentionally upgrade both.
