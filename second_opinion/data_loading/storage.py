"""Uploads and downloads files in the project's S3 bucket."""

import os
from pathlib import Path

import boto3
from dotenv import load_dotenv


def get_bucket_and_client():
    """Read the bucket name and region from .env and create an S3 client."""
    load_dotenv(".env")
    client = boto3.client("s3", region_name=os.environ["AWS_REGION"])
    return os.environ["S3_BUCKET"], client


def upload_file(local_path: Path, key: str) -> str:
    """Upload a local file to S3 and return its S3 address."""
    bucket, client = get_bucket_and_client()
    client.upload_file(str(local_path), bucket, key)
    return f"s3://{bucket}/{key}"


def download_file(key: str, local_path: Path) -> Path:
    """Download a file from S3 to a local path."""
    bucket, client = get_bucket_and_client()
    Path(local_path).parent.mkdir(parents=True, exist_ok=True)
    client.download_file(bucket, key, str(local_path))
    return Path(local_path)
