"""Descarga model.tar.gz desde S3 y extrae el artefacto base model.pth."""

from __future__ import annotations

import argparse
import json
import sys
import tarfile
import tempfile
from pathlib import Path

import boto3

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from recsys_core.model import load_model, model_fingerprint  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bucket", required=True)
    parser.add_argument("--key", default="recsys/output/model.tar.gz")
    parser.add_argument("--dest", default=str(REPO_ROOT / "model"))
    args = parser.parse_args()

    dest = Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "model.tar.gz"
        boto3.client("s3").download_file(args.bucket, args.key, str(archive))
        with tarfile.open(archive, "r:gz") as tar:
            tar.extractall(tmp)
        for name in ("model.pth", "metrics.json"):
            source = Path(tmp) / name
            if source.is_file():
                target = dest / name if name == "model.pth" else REPO_ROOT / "aws" / "data" / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source.read_bytes())
                print("extraido:", target)

    fingerprint = model_fingerprint(load_model(str(dest / "model.pth")))
    print("fingerprint:", fingerprint)
    metrics_path = REPO_ROOT / "aws" / "data" / "metrics.json"
    if metrics_path.is_file():
        print("metricas:", json.loads(metrics_path.read_text(encoding="utf-8")))


if __name__ == "__main__":
    main()
