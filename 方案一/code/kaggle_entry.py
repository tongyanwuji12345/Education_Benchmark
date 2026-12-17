"""Fetch the pinned public mT5 model before running both GPU ablations offline.

Private input contains only authorized train/dev/dev-key data and code.
"""
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

MODEL_REVISION = "73fb5dbe4756edadc8fbe8c769b0a109493acf7a"


def main(mode=None):
    if mode is not None and mode not in ("multi_only", "fill_only"):
        raise ValueError(mode)
    if sys.version_info < (3, 11):
        raise RuntimeError("transformers 5.27.1 requires Python 3.11+")
    os.environ["USE_HUB_KERNELS"] = "0"
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("Kaggle session has no usable CUDA GPU; enable accelerator in notebook UI before rerunning")
    subprocess.run([sys.executable, "-m", "pip", "install", "transformers==5.27.1",
                    "accelerate", "sentencepiece", "numpy", "protobuf>=7.36.1"], check=True)
    import transformers
    print("PYTHON", sys.version, "TORCH", torch.__version__,
          "TRANSFORMERS", transformers.__version__, "CUDA", torch.cuda.is_available(), flush=True)
    if torch.__version__.split("+")[0] != "2.11.0":
        raise RuntimeError("Kaggle torch differs from agreed 2.11.0; align environment before the formal run")
    if not torch.cuda.is_available():
        raise RuntimeError("Kaggle GPU is not enabled or CUDA is unavailable")
    datasets = list(Path("/kaggle/input").rglob("code.zip"))
    if len(datasets) == 1:
        dataset = datasets[0].parent
        bundle = Path("/kaggle/working/B_input")
        bundle.mkdir(parents=True, exist_ok=True)
        for name in ("code", "data"):
            archive = dataset / f"{name}.zip"
            if not archive.is_file():
                raise FileNotFoundError(archive)
            with zipfile.ZipFile(archive) as source:
                source.extractall(bundle / name)
        # Kaggle CLI zips the contents of each folder.
        code = bundle / "code"
    else:
        inputs = list(Path("/kaggle/input").rglob("code/run_b.py"))
        if len(inputs) != 1:
            raise RuntimeError("Attach exactly one private B-ablation dataset containing code.zip or code/run_b.py")
        dataset = inputs[0].parent.parent
        bundle = Path("/kaggle/working/B_input")
        for name in ("code", "data"):
            shutil.copytree(dataset / name, bundle / name, dirs_exist_ok=True)
        code = bundle / "code"
    key_path = bundle / "data" / "评分键" / "dev.json"
    if not key_path.is_file():
        ascii_key = bundle / "data" / "dev_key.json"
        if not ascii_key.is_file():
            raise FileNotFoundError(ascii_key)
        key_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ascii_key, key_path)
    for required in (bundle / "data" / "train.json", bundle / "data" / "dev.json",
                     bundle / "data" / "评分键" / "dev.json"):
        if not required.is_file():
            raise FileNotFoundError(required)
    from huggingface_hub import snapshot_download
    model_dir = Path("/kaggle/working/google-mt5-small")
    snapshot_download(repo_id="google/mt5-small", revision=MODEL_REVISION,
                      local_dir=model_dir,
                      allow_patterns=["config.json", "generation_config.json", "model.safetensors",
                                      "pytorch_model.bin", "spiece.model", "tokenizer_config.json",
                                      "special_tokens_map.json", "added_tokens.json"])
    if not (model_dir / "config.json").is_file():
        raise FileNotFoundError(model_dir / "config.json")
    output = Path("/kaggle/working/B_runs")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["PIP_NO_INDEX"] = "1"
    for selected_mode in ((mode,) if mode else ("multi_only", "fill_only")):
        command = [sys.executable, "-u", str(code / "run_b.py"),
                   "--mode", selected_mode, "--data-dir", str(bundle / "data"),
                   "--model-dir", str(model_dir), "--model-revision", MODEL_REVISION,
                   "--output-dir", str(output),
                   "--device", "cuda"]
        print("START", selected_mode, flush=True)
        subprocess.run(command, check=True, env=os.environ.copy())
    if mode is None:
        subprocess.run([sys.executable, str(code / "compare_b.py"),
                        "--runs", str(output), "--data-dir", str(bundle / "data"),
                        "--output", "/kaggle/working/B_开发集对比结果.md"], check=True)
    print("DONE: /kaggle/working/B_runs", flush=True)


if __name__ == "__main__":
    main()
