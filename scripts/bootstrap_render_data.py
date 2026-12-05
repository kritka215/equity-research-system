"""Bootstrap data/processed/ on Render first boot if DATA_ARCHIVE_URL is configured."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import tarfile
import tempfile
import urllib.error
import urllib.request
import zipfile


REQUIRED_COMPANIES = ("NKE", "MSFT", "HINDUNILVR", "JPM", "ADS")
TARGET_DIR = Path("data/processed")


def missing_required_snapshots(base_dir: Path = TARGET_DIR) -> list[str]:
    """Return list of primary companies missing integrated_research snapshot."""
    missing = []
    for slug in REQUIRED_COMPANIES:
        if not (base_dir / "integrated_research" / slug / "company_snapshot.json").is_file():
            missing.append(slug)
    return missing


def _validate_archive_member_path(name: str, is_symlink: bool = False) -> None:
    if is_symlink:
        raise ValueError(f"Unsafe symlink entry in archive: {name}")
    normalized = name.replace("\\", "/")
    while normalized.startswith("./"):
        normalized = normalized[2:]
    if name.startswith("/") or name.startswith("\\") or ":" in normalized.split("/")[0]:
        raise ValueError(f"Unsafe absolute path in archive: {name}")
    parts = [p for p in normalized.split("/") if p]
    if ".." in parts:
        raise ValueError(f"Unsafe path traversal entry in archive: {name}")


def _extract_archive_safely(archive_path: Path, target_dir: Path, is_zip: bool) -> None:
    """Safely extract tar/zip archive into target_dir without nested processed/processed/."""
    target_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as stage_tmp:
        stage_root = Path(stage_tmp)
        if is_zip:
            with zipfile.ZipFile(archive_path, "r") as zf:
                for info in zf.infolist():
                    _validate_archive_member_path(info.filename)
                zf.extractall(stage_root)
        else:
            with tarfile.open(archive_path, "r:*") as tf:
                for member in tf.getmembers():
                    _validate_archive_member_path(
                        member.name,
                        is_symlink=(member.issym() or member.islnk()),
                    )
                tf.extractall(stage_root, filter="data")

        # Determine if archive had a top-level "processed/" wrapper or "data/processed/" wrapper
        if (stage_root / "data" / "processed").is_dir():
            src_root = stage_root / "data" / "processed"
        elif (stage_root / "processed").is_dir():
            src_root = stage_root / "processed"
        else:
            src_root = stage_root

        for item in src_root.iterdir():
            dest = target_dir / item.name
            if item.is_dir():
                shutil.copytree(item, dest, dirs_exist_ok=True)
            else:
                shutil.copy2(item, dest)


def _sanitized_url_label(url: str) -> str:
    """Return scheme + host only so presigned query tokens are never logged."""
    base = url.split("?", 1)[0]
    parts = base.split("/")
    return "/".join(parts[:3]) if len(parts) >= 3 else "<redacted-url>"


def bootstrap(target_dir: Path = TARGET_DIR, archive_url: str | None = None) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    target_dir.parent.joinpath("raw").mkdir(parents=True, exist_ok=True)
    target_dir.parent.joinpath("external").mkdir(parents=True, exist_ok=True)

    missing_before = missing_required_snapshots(target_dir)
    if not missing_before:
        print(f"[bootstrap] All 5 primary company datasets present at {target_dir.resolve()}")
        return

    url = (archive_url if archive_url is not None else os.environ.get("DATA_ARCHIVE_URL", "")).strip()
    if not url:
        raise RuntimeError(
            f"Missing processed datasets for {missing_before} at {target_dir.resolve()} "
            "and DATA_ARCHIVE_URL is unset."
        )

    lower_base = url.lower().split("?", 1)[0]
    if not (url.startswith("https://") or url.startswith("http://") or url.startswith("file://")):
        raise ValueError("Invalid DATA_ARCHIVE_URL scheme (expected https://, http://, or file://).")

    is_zip = lower_base.endswith(".zip")
    suffix = ".zip" if is_zip else ".tar.gz"

    with tempfile.TemporaryDirectory() as dl_tmp:
        tmp_path = Path(dl_tmp) / f"processed_data{suffix}"
        safe_label = _sanitized_url_label(url)
        print(f"[bootstrap] Downloading processed data archive from {safe_label}...")
        try:
            urllib.request.urlretrieve(url, tmp_path)
        except Exception as exc:
            raise RuntimeError(f"Failed to download archive from {safe_label}: {type(exc).__name__}") from exc

        print(f"[bootstrap] Extracting archive safely into {target_dir.resolve()}...")
        try:
            _extract_archive_safely(tmp_path, target_dir, is_zip=is_zip)
        except (tarfile.TarError, zipfile.BadZipFile, ValueError) as exc:
            raise RuntimeError(f"Corrupt or unsafe archive: {exc}") from exc

    missing_after = missing_required_snapshots(target_dir)
    if missing_after:
        raise RuntimeError(
            f"Archive extracted to {target_dir.resolve()} but required datasets are still missing: {missing_after}"
        )
    print(f"[bootstrap] Restored all 5 primary company datasets into {target_dir.resolve()}")


def main() -> None:
    try:
        bootstrap()
    except Exception as exc:
        print(f"[bootstrap] ERROR: {exc}")
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
