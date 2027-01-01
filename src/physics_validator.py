# -*- coding: utf-8 -*-
"""Helium enthalpy near 1 bar and the workspace mass balance.

Enthalpies come from ``data/abacus_he4``, exported from the ABACUS provider that
CODEX pins. HEPAK governs at and below 4.5 K and its values are not public, so
those states raise instead of returning a guess.
"""
import csv
from pathlib import Path

import numpy as np

TABLE = Path(__file__).resolve().parents[1] / "data" / "abacus_he4" / "points.csv"
HEPAK_MAX_K = 4.5


class HepakRequiredError(ValueError):
    """The state lies where HEPAK governs."""


class HeliumPropertyEngine:
    def __init__(self, table: Path = TABLE):
        with table.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        self._t = np.array([float(r["temperature_k"]) for r in rows])
        self._h = np.array([float(r["enthalpy_j_kg"]) / 1000.0 for r in rows])

    def get_enthalpy(self, temperature_k: float, pressure_bar: float) -> float:
        """Enthalpy in J/g, interpolated at 1 bar (4.6-10 K, 0.95-1.05 bar)."""
        if temperature_k <= HEPAK_MAX_K:
            raise HepakRequiredError(f"HEPAK_REQUIRED: {temperature_k} K is at or below {HEPAK_MAX_K} K")
        if not self._t[0] <= temperature_k <= self._t[-1]:
            raise ValueError(f"{temperature_k} K is outside {self._t[0]:g}-{self._t[-1]:g} K")
        if not 0.95 <= pressure_bar <= 1.05:
            raise ValueError(f"{pressure_bar} bar is outside 0.95-1.05 bar")
        return float(np.interp(temperature_k, self._t, self._h))


def verify_mass_balance(config_data: dict, engine=None) -> dict:
    """Mass flow for the configured heat loads between 4.2 and 4.5 K: Q_total / delta_h.

    Both temperatures need HEPAK. Without an ``engine`` that holds those values the
    status is BLOCKED_HEPAK_REQUIRED and no number is given. The unit defects that
    qps_w111_mass_balance_guard.py records (W/m added to W, g/s labelled kg/s) remain.
    """
    engine = engine or HeliumPropertyEngine()
    heat_loads = config_data['engineering_metrics']['heat_loads']
    total_thermal_load = heat_loads['cryomodule_static_loss']['value'] + heat_loads['dynamic_rf_load']['value']

    t_in, t_out, p_ops = 4.2, 4.5, 1.0
    try:
        h_in = engine.get_enthalpy(t_in, p_ops)
        h_out = engine.get_enthalpy(t_out, p_ops)
    except HepakRequiredError:
        return {
            "calculated_mass_flow_kg_s": None,
            "enthalpy_in_j_g": None,
            "enthalpy_out_j_g": None,
            "system_verification_status": "BLOCKED_HEPAK_REQUIRED",
        }
    required_mass_flow = total_thermal_load / (h_out - h_in)
    return {
        "calculated_mass_flow_kg_s": round(required_mass_flow, 5),
        "enthalpy_in_j_g": round(h_in, 3),
        "enthalpy_out_j_g": round(h_out, 3),
        "system_verification_status": "PASS" if required_mass_flow < 0.2 else "WARN_LIMIT"
    }
