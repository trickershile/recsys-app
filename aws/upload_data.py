"""Sube train.csv, test.csv y catalogo_shopify.csv a un bucket S3."""

from __future__ import annotations

import argparse
from pathlib import Path

import boto3

DATA_DIR = Path(__file__).resolve().parent / "data"
FILES = ("train.csv", "test.csv", "catalogo_shopify.csv")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bucket", required=True)
    parser.add_argument("--prefix", default="recsys/data")
    args = parser.parse_args()

    s3 = boto3.client("s3")
    for name in FILES:
        source = DATA_DIR / name
        if not source.is_file():
            raise FileNotFoundError(f"Falta {source}; ejecuta primero aws/prepare_data.py")
        key = f"{args.prefix.rstrip('/')}/{name}"
        s3.upload_file(str(source), args.bucket, key)
        print(f"s3://{args.bucket}/{key}")


if __name__ == "__main__":
    main()
