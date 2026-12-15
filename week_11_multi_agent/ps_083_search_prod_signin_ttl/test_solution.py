from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps083_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
DiskSearchTools = mod.DiskSearchTools
parse_duration_to_seconds = mod.parse_duration_to_seconds
find_prod_signin_ttl = mod.find_prod_signin_ttl


def _seed_repo(root: Path) -> None:
    (root / "config").mkdir(parents=True, exist_ok=True)
    (root / "src").mkdir(parents=True, exist_ok=True)
    (root / "config" / "staging.yaml").write_text("signin_ttl_seconds: 86400\n", encoding="utf-8")
    (root / "config" / "dev.env").write_text("SIGNIN_TTL=7d\n", encoding="utf-8")
    (root / "config" / "prod.yaml").write_text(
        "# signin_ttl_seconds: 3600  # deprecated 1h value\nsignin_session_ttl: 15m\n",
        encoding="utf-8",
    )
    (root / "src" / "auth.py").write_text(
        "import os\nSIGNIN_TTL = int(os.getenv('SIGNIN_TTL_SECONDS', '3600'))\n",
        encoding="utf-8",
    )


def test_finds_prod_ttl_ignoring_staging_comments_and_code_default(tmp_path: Path) -> None:
    _seed_repo(tmp_path)
    tools = DiskSearchTools(tmp_path)
    finding = find_prod_signin_ttl(tools)
    assert finding.ttl_seconds == 900
    assert finding.source_file == "config/prod.yaml"
    assert len(tools.queries_made) >= 1


def test_falls_back_to_code_default_if_only_nonprod_configs_exist(tmp_path: Path) -> None:
    (tmp_path / "config").mkdir()
    (tmp_path / "src").mkdir()
    (tmp_path / "config" / "local.env").write_text("SIGNIN_TTL=24h\n", encoding="utf-8")
    (tmp_path / "src" / "auth.py").write_text(
        "import os\nTTL = os.getenv('SIGNIN_TTL', '30m')\n",
        encoding="utf-8",
    )
    tools = DiskSearchTools(tmp_path)
    finding = find_prod_signin_ttl(tools)
    assert finding.ttl_seconds == 1800
    assert finding.source_file == "src/auth.py"


def test_parse_duration_variants_and_missing_raises(tmp_path: Path) -> None:
    assert parse_duration_to_seconds("900") == 900
    assert parse_duration_to_seconds("15m") == 900
    assert parse_duration_to_seconds("2h") == 7200
    with pytest.raises(ValueError):
        parse_duration_to_seconds("soon")

    (tmp_path / "README.md").write_text("Nothing configured here.\n", encoding="utf-8")
    with pytest.raises(ValueError):
        find_prod_signin_ttl(DiskSearchTools(tmp_path))
