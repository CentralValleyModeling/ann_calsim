import re
from pathlib import Path

import joblib
import numpy as np


_OUTPUTS = {
    "RSAC092": "emm", "RSAN018": "jpt", "ROLD024": "orrsl", "RSAC081": "collins",
    "RSAN007": "antioch", "SLMZU011": "beldan", "CVP_INTAKE": "CVPintake",
    "MIDR_INTAKE": "middleriver", "OLDR_CCF": "CCFBintake", "VICT_INTAKE": "VICTintake",
    "X2_DIS": "x2",
}
_EC_FEATURES = ("dcc", "exports", "sac", "sjr", "tide", "net_dcd", "smscg")
_EC_KEYS = ("DXC", "EXP", "SAC", "SJR", "SFtide", "DICU", "VernEC")
_NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eEdD][+-]?\d+)?"


def _pairs(scaler, features, station):
    names = tuple(getattr(scaler, "feature_names_in_", features))
    if names != features:
        raise ValueError(f"{station}: expected scaler features {features}, got {names}")
    scales, offsets = np.asarray(scaler.scale_), np.asarray(scaler.min_)
    if scales.shape != (len(features),) or scales.shape != offsets.shape:
        raise ValueError(f"{station}: expected one scale and offset per feature in {features}")
    if not (np.isfinite(scales).all() and np.isfinite(offsets).all()):
        raise ValueError(f"{station}: non-finite scaler values")
    pairs = [(f"{s:.10f}", f"{o:.8f}") for s, o in zip(scales, offsets)]
    if any(float(s) <= 0 for s, _ in pairs):
        raise ValueError(f"{station}: non-positive scale at Fortran export precision")
    return pairs


def _update_scope(source, scope, updates):
    if not updates:
        return source
    declaration = scope == "ann"
    begin = rf"module[ \t]+{scope}\b" if declaration else rf"function[ \t]+{scope}[ \t]*\("
    end = "contains" if declaration else rf"end[ \t]+function[ \t]+{scope}\b"
    blocks = list(re.finditer(rf"^[ \t]*{begin}.*?(?=^[ \t]*{end})", source, re.I | re.M | re.S))
    if len(blocks) != 1:
        raise ValueError(f"Expected one Fortran scope {scope}, found {len(blocks)}")
    block = blocks[0].group()
    prefix, sep = (r"real[ \t]*::[ \t]*", ",") if declaration else ("", ";")
    for key, (scale, offset) in updates.items():
        pattern = (
            rf"^([ \t]*{prefix}{key}_scale[ \t]*=[ \t]*)({_NUMBER})"
            rf"([ \t]*{sep}[ \t]*{key}_offset[ \t]*=[ \t]*)({_NUMBER})"
            rf"(?=[ \t]*;?[ \t]*(?:!|[\r\n]|$))"
        )
        def replace(m):
            # X2's gate override historically has eight decimals, not ten.
            if scope == "calcX2daily" and key == "SAC":
                if float(m[2].lower().replace("d", "e")) == float(scale):
                    return m[1] + m[2] + m[3] + offset
            return m[1] + scale + m[3] + offset

        block, count = re.subn(pattern, replace, block, flags=re.I | re.M)
        if count != 1:
            raise ValueError(f"{scope}: expected one active {key} scale/offset pair, found {count}")
    return source[:blocks[0].start()] + block + source[blocks[0].end():]


def export_ann_scales(stations, model_dir=".", template_dir=".", output_dir="exported_fnets"):
    """Write ann.f90 from the selected stations' trusted, saved MinMaxScaler pairs."""
    template = Path(template_dir) / "ann.f90"
    target = Path(output_dir) / template.name
    if target.resolve() == template.resolve():
        raise ValueError(f"Output would overwrite the template: {template}")
    declarations, ec, x2 = {}, {}, {}
    owners = {}
    for station in stations:
        if station not in _OUTPUTS:
            raise ValueError(f"No ann.f90 output scale mapping for {station}")
        xs, ys = joblib.load(Path(model_dir) / f"{station}-xyscaler.dump")
        if station == "X2_DIS":
            exp, gate, tide = _pairs(xs, ("NDOI", "smscg", "tide"), station)
            x2.update(EXP=exp, SAC=gate)
            shared = {"SFtide": tide}
            output_feature = station
        else:
            shared = dict(zip(_EC_KEYS, _pairs(xs, _EC_FEATURES, station)))
            ec.update(EXP=shared["EXP"], SAC=shared["SAC"])
            output_feature = f"{station}_EC"
        for key, pair in shared.items():
            if key in owners and declarations[key] != pair:
                raise ValueError(f"Conflicting shared {key} scalers for {owners[key]} and {station}")
            declarations[key], owners[key] = pair, station
        declarations[_OUTPUTS[station]], = _pairs(ys, (output_feature,), station)
    if not declarations:
        raise ValueError("Select at least one station for ann.f90 export")
    source = template.read_bytes().decode("latin-1")  # Preserve all original bytes, including comments.
    for scope, updates in (("ann", declarations), ("calcdaily", ec), ("calcX2daily", x2)):
        source = _update_scope(source, scope, updates)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(source.encode("latin-1"))
    return target
