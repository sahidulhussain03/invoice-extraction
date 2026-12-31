from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def save_pdf(data: bytes, digest: str) -> str:
    """Store the file under its hash and return the path relative to the project."""
    relative = Path("uploads") / f"{digest}.pdf"
    (ROOT / relative).parent.mkdir(exist_ok=True)
    (ROOT / relative).write_bytes(data)
    return relative.as_posix()
