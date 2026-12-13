"""Checks on the S3 helpers. A stand-in replaces the real S3 client."""

from pathlib import Path

from second_opinion.data_loading import storage


class FakeS3Client:
    def __init__(self):
        self.calls = []

    def upload_file(self, local_path, bucket, key):
        self.calls.append(("upload", local_path, bucket, key))

    def download_file(self, bucket, key, local_path):
        self.calls.append(("download", bucket, key, local_path))
        Path(local_path).write_text("content")


def use_fake_s3(monkeypatch):
    client = FakeS3Client()
    monkeypatch.setattr(storage, "get_bucket_and_client", lambda: ("test-bucket", client))
    return client


def test_upload_sends_the_file_to_the_bucket(monkeypatch, tmp_path):
    client = use_fake_s3(monkeypatch)
    local_file = tmp_path / "model.joblib"
    local_file.write_text("content")

    address = storage.upload_file(local_file, "lending/models/model.joblib")

    assert address == "s3://test-bucket/lending/models/model.joblib"
    assert client.calls == [("upload", str(local_file), "test-bucket", "lending/models/model.joblib")]


def test_download_creates_the_folder_and_saves_the_file(monkeypatch, tmp_path):
    use_fake_s3(monkeypatch)
    target = tmp_path / "new_folder" / "model.joblib"

    result = storage.download_file("lending/models/model.joblib", target)

    assert result == target
    assert target.read_text() == "content"
