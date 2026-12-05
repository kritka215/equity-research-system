"""Executable deployment-readiness tests for Render packaging, bootstrap, health, and PDF runtime."""

from __future__ import annotations

import json
from pathlib import Path
import tarfile
import urllib.request
from http.server import ThreadingHTTPServer
import threading

import pytest

from scripts.bootstrap_render_data import bootstrap, missing_required_snapshots
from src.api.report_pdf import generate_research_report_pdf_bytes
from src.api.server import ResearchAPIHandler, load_company_bundle


def _build_minimal_valid_tar(tar_path: Path, wrapper: str = "processed") -> None:
    src_root = Path("data/processed")
    with tarfile.open(tar_path, "w:gz") as tf:
        for slug in ("NKE", "MSFT", "HINDUNILVR", "JPM", "ADS"):
            snap = src_root / "integrated_research" / slug / "company_snapshot.json"
            assert snap.exists(), f"Missing real snapshot for {slug}"
            arc = f"{wrapper}/integrated_research/{slug}/company_snapshot.json" if wrapper else f"integrated_research/{slug}/company_snapshot.json"
            tf.add(snap, arcname=arc)


def test_bootstrap_fails_explicitly_on_missing_invalid_failed_and_corrupt(tmp_path: Path):
    target = tmp_path / "data" / "processed"

    # 1. Missing DATA_ARCHIVE_URL
    with pytest.raises(RuntimeError, match="DATA_ARCHIVE_URL is unset"):
        bootstrap(target_dir=target, archive_url="")

    # 2. Invalid URL scheme
    with pytest.raises(ValueError, match="Invalid DATA_ARCHIVE_URL scheme"):
        bootstrap(target_dir=target, archive_url="ftp://example.com/data.tar.gz")

    # 3. Failed download (unreachable / 404 local file)
    with pytest.raises(RuntimeError, match="Failed to download archive"):
        bootstrap(target_dir=target, archive_url=(tmp_path / "nonexistent.tar.gz").as_uri())

    # 4. Corrupt archive
    corrupt = tmp_path / "corrupt.tar.gz"
    corrupt.write_bytes(b"not-a-valid-tar-archive")
    with pytest.raises(RuntimeError, match="Corrupt or unsafe archive"):
        bootstrap(target_dir=target, archive_url=corrupt.as_uri())


def test_bootstrap_rejects_path_traversal_and_symlinks(tmp_path: Path):
    target = tmp_path / "data" / "processed"
    evil_tar = tmp_path / "evil.tar.gz"
    payload = tmp_path / "p.txt"
    payload.write_text("x", encoding="utf-8")

    with tarfile.open(evil_tar, "w:gz") as tf:
        tf.add(payload, arcname="../escape.txt")

    with pytest.raises(RuntimeError, match="Unsafe path traversal"):
        bootstrap(target_dir=target, archive_url=evil_tar.as_uri())
    assert not (tmp_path / "data" / "escape.txt").exists()

    sym_tar = tmp_path / "sym.tar.gz"
    with tarfile.open(sym_tar, "w:gz") as tf:
        info = tarfile.TarInfo("processed/bad_link")
        info.type = tarfile.SYMTYPE
        info.linkname = "/etc/passwd"
        tf.addfile(info)

    with pytest.raises(RuntimeError, match="Unsafe symlink"):
        bootstrap(target_dir=target, archive_url=sym_tar.as_uri())


def test_bootstrap_restores_without_nested_processed_directory(tmp_path: Path):
    tar_path = tmp_path / "processed_data.tar.gz"
    _build_minimal_valid_tar(tar_path, wrapper="processed")

    target = tmp_path / "data" / "processed"
    bootstrap(target_dir=target, archive_url=tar_path.as_uri())

    assert missing_required_snapshots(target) == []
    assert not (target / "processed").exists(), "Must never nest data/processed/processed/"
    assert (target / "integrated_research" / "NKE" / "company_snapshot.json").is_file()


def test_health_endpoint_distinguishes_healthy_vs_degraded(tmp_path: Path, monkeypatch):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), ResearchAPIHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        # 1. Healthy against real workspace data/processed
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health") as resp:
            assert resp.status == 200
            body = json.loads(resp.read().decode("utf-8"))
            assert body["status"] == "ok"
            assert body["data_processed_present"] is True
            assert body["companies_ready"] == 5

        # 2. Degraded (503) when data/processed is missing
        monkeypatch.chdir(tmp_path)
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health")
        assert exc_info.value.code == 503
        deg_body = json.loads(exc_info.value.read().decode("utf-8"))
        assert deg_body["status"] == "degraded"
        assert deg_body["data_processed_present"] is False
        assert len(deg_body["missing_companies"]) == 5
    finally:
        srv.shutdown()
        srv.server_close()


def test_pdf_generation_works_for_all_five_companies():
    for ticker in ("NKE", "MSFT", "HINDUNILVR.NS", "JPM", "ADS.DE"):
        b = load_company_bundle(ticker)
        pdf_bytes = generate_research_report_pdf_bytes(b)
        assert pdf_bytes.startswith(b"%PDF"), f"{ticker} PDF invalid header"
        assert len(pdf_bytes) > 50_000, f"{ticker} PDF unexpectedly small"
