"""Déploie un index KB construit en staging, puis recharge le backend avec rollback en cas d'échec."""

from __future__ import annotations

import os
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path

REQUIRED = ("entries.json", "answers.json", "docs.json", "texts.json", "vectors.npy", "doc_vectors.npy")


def reload_backend(url: str, key: str) -> None:
    request = urllib.request.Request(
        url.rstrip("/") + "/internal/kb-flow/reload",
        data=b"{}",
        headers={"Content-Type": "application/json", "X-KB-Flow-Key": key},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        if response.status != 200:
            raise RuntimeError(f"Backend reload returned HTTP {response.status}")


def deploy(source: Path, target: Path, reload_url: str, api_key: str) -> None:
    source = source.resolve()
    target = target.resolve()
    missing = [name for name in REQUIRED if not (source / name).is_file()]
    if missing:
        raise RuntimeError(f"Candidate KB is incomplete: {', '.join(missing)}")
    target.parent.mkdir(parents=True, exist_ok=True)
    suffix = str(os.getpid())
    staging = target.parent / f".kb-flow-staging-{suffix}"
    backup = target.parent / f".kb-flow-backup-{suffix}"
    shutil.rmtree(staging, ignore_errors=True)
    shutil.copytree(source, staging)
    moved_current = False
    try:
        if target.exists():
            os.replace(target, backup)
            moved_current = True
        os.replace(staging, target)
        reload_backend(reload_url, api_key)
    except Exception:
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
        if moved_current and backup.exists():
            os.replace(backup, target)
            try:
                reload_backend(reload_url, api_key)
            except (urllib.error.URLError, TimeoutError, RuntimeError):
                pass
        raise
    else:
        if backup.exists():
            shutil.rmtree(backup)
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("Usage: deploy_kb.py <candidate-kb-dir> <active-assistant-dir>")
    api_key = os.environ.get("KB_FLOW_API_KEY", "")
    reload_url = os.environ.get("KB_FLOW_BACKEND_URL", "http://127.0.0.1:8000")
    if not api_key:
        raise SystemExit("KB_FLOW_API_KEY is required")
    deploy(Path(sys.argv[1]), Path(sys.argv[2]) / "kb", reload_url, api_key)
    print("KB déployée et rechargée sans redémarrer le modèle de langue.")


if __name__ == "__main__":
    main()
