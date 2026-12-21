"""Checks that the Docker files keep secrets and data out of the image."""

from pathlib import Path


def lines_of(name: str) -> list[str]:
    return [line.strip() for line in Path(name).read_text(encoding="utf-8").splitlines()]


def test_secrets_data_and_models_are_not_copied_into_the_image():
    ignored = lines_of(".dockerignore")
    for entry in (".env", ".env.*", "data/", "models/", ".git/"):
        assert entry in ignored


def test_the_image_does_not_run_as_root():
    assert "USER appuser" in lines_of("Dockerfile")


def test_compose_file_takes_secrets_from_the_environment():
    text = Path("docker-compose.yml").read_text(encoding="utf-8")
    for name in ("POSTGRES_PASSWORD", "PINECONE_API_KEY", "ANTHROPIC_API_KEY", "LANGSMITH_API_KEY"):
        # Every secret is written as ${NAME...}, never as a value.
        for line in text.splitlines():
            if line.strip().startswith(f"{name}:"):
                assert "${" + name in line


def test_test_tools_are_not_in_the_runtime_requirements():
    runtime = Path("requirements.txt").read_text(encoding="utf-8")
    assert "pytest" not in runtime
    assert "-r requirements.txt" in Path("requirements-dev.txt").read_text(encoding="utf-8")
