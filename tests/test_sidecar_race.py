from pathlib import Path

import pytest
from qq_knowledge import storage


@pytest.mark.parametrize("scenario", ["removed", "replaced", "denied"])
def test_sidecar_disappearance_only_is_tolerated(tmp_path, monkeypatch, scenario):
    guard = storage.DatabaseGuard(tmp_path / "private/index.sqlite3")
    path = Path(str(guard.path) + "-shm")
    path.write_bytes(b"synthetic")
    real = storage._check_sidecar

    def check(target, **kwargs):
        if target != path:
            return real(target, **kwargs)
        if scenario == "denied":
            raise PermissionError("synthetic denied")
        path.unlink()
        if scenario == "replaced":
            path.write_bytes(b"synthetic replacement")
        raise FileNotFoundError("synthetic concurrent cleanup")

    monkeypatch.setattr(storage, "_check_sidecar", check)
    try:
        if scenario == "removed":
            guard.check()
        else:
            with pytest.raises(OSError):
                guard.check()
    finally:
        guard.close()
