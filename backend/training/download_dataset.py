"""Download the pinned dataset revision and verify its checksum."""
from __future__ import annotations

import os

import httpx

from training.common import DATASET_INFO, DOWNLOAD_URL, RAW_FILE, sha256_file


def main() -> None:
    if RAW_FILE.exists():
        actual = sha256_file(RAW_FILE)
        if actual != DATASET_INFO["sha256"]:
            raise SystemExit(f"{RAW_FILE} exists but its checksum is {actual}; expected {DATASET_INFO['sha256']}")
        print(f"Already present and verified: {RAW_FILE}")
        return
    RAW_FILE.parent.mkdir(parents=True, exist_ok=True)
    partial = RAW_FILE.with_suffix(".part")
    try:
        with httpx.stream("GET", DOWNLOAD_URL, follow_redirects=True, timeout=120) as response:
            response.raise_for_status()
            with partial.open("wb") as handle:
                for chunk in response.iter_bytes():
                    handle.write(chunk)
    except httpx.HTTPError as exc:
        partial.unlink(missing_ok=True)
        raise SystemExit(
            f"Download failed ({exc.__class__.__name__}). Place the CSV at {RAW_FILE} manually, or use "
            "`--dataset fixture` in the training scripts to exercise the code on the synthetic fixture."
        ) from exc
    actual = sha256_file(partial)
    if actual != DATASET_INFO["sha256"]:
        partial.unlink()
        raise SystemExit(f"Checksum mismatch: {actual}")
    partial.rename(RAW_FILE)
    os.chmod(RAW_FILE, 0o444)
    print(f"Downloaded and verified {RAW_FILE} (license {DATASET_INFO['license']})")


if __name__ == "__main__":
    main()
