import re
from io import StringIO
from pathlib import Path

import numpy as np
import pandas as pd
from tensorflow import keras


FNET_FILES = {
    "SLMZU011": "fnet_Beldan.f90",
    "ROLD024": "fnet_ORRSL.f90",
    "RSAN018": "fnet_JP.f90",
    "RSAC081": "fnet_CO.f90",
    "RSAC092": "fnet_emm.f90",
    "CVP_INTAKE": "fnet_CVP_intake.f90",
    "MIDR_INTAKE": "fnet_MidR_intake.f90",
    "OLDR_CCF": "fnet_CCFB_intake.f90",
    "RSAN007": "fnet_antioch.f90",
    "VICT_INTAKE": "fnet_Victoria_intake.f90",
    "X2_DIS": "fnet_X2.f90",
}

_NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eEdD][+-]?\d+)?"


def _replace_array(source, name, values, dimensions):
    matches = list(re.finditer(
        rf"(?im)^real,\s*dimension\(([\d, ]+)\)\s*::\s*{name}\s*=\s*&\s*"
        r"(?:reshape\()?\(/(?P<body>[^/]+)/\)",
        source,
    ))
    if len(matches) != 1:
        raise ValueError(f"Expected one initializer for {name}; found {len(matches)}")
    match = matches[0]
    if tuple(map(int, match[1].split(","))) != dimensions:
        raise ValueError(f"{name}: model requires Fortran dimensions {dimensions}")
    if not np.isfinite(values).all():
        raise ValueError(f"{name}: non-finite model coefficients")

    # Match the legacy CSV round-trip and pandas display precision, without disk I/O.
    csv = pd.DataFrame(values).to_csv(header=False, index=False)
    tokens = pd.read_csv(StringIO(csv), header=None).to_string(header=False, index=False).split()
    body = match["body"]
    if len(tokens) != values.size or len(re.findall(_NUMBER, body)) != values.size:
        raise ValueError(f"{name}: expected {values.size} coefficients")
    numbers = iter(tokens)
    start, end = match.span("body")
    return source[:start] + re.sub(_NUMBER, lambda _: next(numbers), body) + source[end:]


def export_fnet(model, station, output_dir="exported_fnets", template_dir="."):
    """Write a station's FNET using the formatting of its existing Fortran module."""
    filename = FNET_FILES[station]
    template = Path(template_dir) / filename
    target = Path(output_dir) / filename
    if target.resolve() == template.resolve():
        raise ValueError(f"Output would overwrite the template: {template}")
    if not isinstance(model, keras.Sequential) or len(model.layers) != 3:
        raise ValueError(f"{station}: expected a sequential model with three Dense layers")

    source = template.read_bytes().decode("utf-8")
    for i, (layer, name, activation) in enumerate(zip(
        model.layers, ("input", "hidden1", "hidden2"), ("sigmoid", "sigmoid", "linear")
    ), start=1):
        if not isinstance(layer, keras.layers.Dense) or layer.get_config()["activation"] != activation or not layer.use_bias:
            raise ValueError(f"{station}: layer {i} must be Dense with bias and {activation} activation")
        kernel, bias = layer.get_weights()
        # Keras kernel rows supply the columns of the Fortran matrix.
        source = _replace_array(source, name, kernel.T if i == 3 else kernel, kernel.T.shape)
        source = _replace_array(source, f"bias{i}", bias.reshape(1, -1), bias.shape)

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(source.encode("utf-8"))
    return target
