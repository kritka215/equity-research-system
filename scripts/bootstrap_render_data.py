"""Bootstrap data/processed/ on Render first boot if DATA_ARCHIVE_URL is configured."""

from __future__ import annotations

import os
from pathlib import Path
import tarfile
import urllib.request
import zipfile


SENTINEL = Path("data/processed/integrated_research/NKE/company_snapshot.json")
TARGET_DIR = Path("data/processed")


def main() -> None:
    TARGET_DIR.mkdir(parents=True, exist_ok=True)
    if SENTINEL.exists():
        print(f"[bootstrap] Processed datasets already present at {TARGET_DIR.resolve()}")
        return

    archive_url = os.environ.get("DATA_ARCHIVE_URL", "").strip()
    if not archive_url:
        print(
            "[bootstrap] WARNING: data/processed/ is empty and DATA_ARCHIVE_URL is unset. "
            "Upload data/processed/ to the Render persistent disk or set DATA_ARCHIVE_URL."
        )
        return

    is_zip = archive_url.lower().split("?")[0].endswith(".zip")
    tmp_path = Path("/tmp/processed_data.zip" if is_zip else "/tmp/processed_data.tar.gz")
    print(f"[bootstrap] Downloading processed data archive from DATA_ARCHIVE_URL -> {tmp_path}")
    urllib.request.urlretrieve(archive_url, tmp_path)

    print(f"[bootstrap] Extracting archive into {TARGET_DIR.resolve()}...")
    if is_zip:
        with zipfile.ZipFile(tmp_path, "r") as zf:
            zf.extractall(TARGET_DIR.parent if "processed" in zf.namelist()[0] else TARGET_DIR)
    else:
        with tarfile.open(tmp_path, "r:*") as tf:
            first_name = tf.getnames()[0] if tf.getnames() else ""
            dest = TARGET_DIR.parent if first_name.startswith("processed/") or first_name.startswith("./processed/") else TARGET_DIR
            tf.extractall(dest)

    tmp_path.unlink(missing_ok=True)
    print(f"[bootstrap] Done. Sentinel exists={SENTINEL.exists()}")


if __name__ == "__main__":
    main()
