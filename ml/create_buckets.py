"""Create the local RustFS buckets without emitting credentials."""
import os

import boto3
from botocore.config import Config


def main():
    if not os.environ.get("AWS_ACCESS_KEY_ID") or not os.environ.get("AWS_SECRET_ACCESS_KEY"):
        raise RuntimeError("Source scripts/ml-shell-env.ps1 first")
    client = boto3.client("s3", endpoint_url=os.environ.get("MLFLOW_S3_ENDPOINT_URL", "http://127.0.0.1:9000"),
                          region_name="us-east-1", config=Config(s3={"addressing_style": "path"}))
    existing = {item["Name"] for item in client.list_buckets()["Buckets"]}
    for name in ("dini-meak-dvc", "dini-meak-mlflow"):
        if name not in existing:
            client.create_bucket(Bucket=name)
        print(f"Bucket ready: {name}")


if __name__ == "__main__":
    main()
