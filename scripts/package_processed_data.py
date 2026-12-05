"""Package data/processed/ into processed_data.tar.gz for Render upload."""

from __future__ import annotations

from pathlib import Path
import tarfile


def main() -> None:
    src_dir = Path("data/processed")
    if not src_dir.exists():
        raise SystemExit("data/processed directory not found.")
    out_file = Path("processed_data.tar.gz")
    with tarfile.open(out_file, "w:gz") as tf:
        tf.add(src_dir, arcname="processed")
    size_mb = out_file.stat().st_size / (1024 * 1024)
    print(f"Created {out_file.resolve()} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
