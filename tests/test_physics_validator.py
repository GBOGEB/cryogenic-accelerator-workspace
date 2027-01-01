"""The workspace engine returns ABACUS values or says why it cannot."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from physics_validator import HeliumPropertyEngine, HepakRequiredError, verify_mass_balance  # noqa: E402

CONFIG = yaml.safe_load((ROOT / "config" / "engineering_data.yaml").read_text(encoding="utf-8"))


def test_enthalpy_rise_has_a_physical_size():
    engine = HeliumPropertyEngine()
    rise = engine.get_enthalpy(10.0, 1.0) - engine.get_enthalpy(5.0, 1.0)
    assert rise == pytest.approx(28.73, abs=0.01)  # the retired polynomial gave 952 J/g


@pytest.mark.parametrize("temperature, pressure", [(4.55, 1.0), (10.1, 1.0), (5.0, 1.2), (float("nan"), 1.0)])
def test_states_outside_the_table_are_refused(temperature, pressure):
    with pytest.raises(ValueError):
        HeliumPropertyEngine().get_enthalpy(temperature, pressure)


def test_hepak_range_is_refused_and_blocks_the_balance():
    with pytest.raises(HepakRequiredError):
        HeliumPropertyEngine().get_enthalpy(4.5, 1.0)
    result = verify_mass_balance(CONFIG)
    assert result["system_verification_status"] == "BLOCKED_HEPAK_REQUIRED"
    assert result["calculated_mass_flow_kg_s"] is None


def test_balance_runs_when_hepak_values_are_supplied():
    class Hepak:
        def get_enthalpy(self, temperature_k, pressure_bar):
            return {4.2: 0.0, 4.5: 32.0}[temperature_k]

    assert verify_mass_balance(CONFIG, Hepak())["calculated_mass_flow_kg_s"] == 0.5


def test_generator_keeps_the_physics_module(tmp_path):
    work = tmp_path / "w"
    shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".git"))
    before = (work / "src" / "physics_validator.py").read_bytes()
    subprocess.run([sys.executable, "-X", "utf8", "workspace_build.py"], cwd=work, check=True, capture_output=True)
    assert (work / "src" / "physics_validator.py").read_bytes() == before
