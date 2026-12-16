"""Wait for an HTTP service to become responsive (returns exit code 0 on success, 1 on timeout)."""

from __future__ import annotations

import sys
import time
import urllib.request


def wait_for_service(url: str, timeout_seconds: float = 15.0) -> bool:
    start_time = time.time()
    while time.time() - start_time < timeout_seconds:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ExhibitionLauncher/1.0"})
            with urllib.request.urlopen(req, timeout=1.0) as resp:
                if resp.status in (200, 304):
                    return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


if __name__ == "__main__":
    target_url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000/health"
    timeout = float(sys.argv[2]) if len(sys.argv) > 2 else 15.0
    success = wait_for_service(target_url, timeout)
    sys.exit(0 if success else 1)
