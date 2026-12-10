from pathlib import Path
from tempfile import mkdtemp


def train_and_export(data_dir, output_base, studies, settings, log, *, train_slice, test_slice):
    """Train selected stations and return the new run directory containing their models."""
    import numpy as np
    import pandas as pd
    from tensorflow import keras

    import annutilsr
    from ann_scale_export import export_ann_scales
    from fnet_export import FNET_FILES, export_fnet

    data = {}
    for x2 in {station == "X2_DIS" for station in settings}:
        targets = [s if x2 else f"{s}_EC" for s in settings if (s == "X2_DIS") == x2]
        inputs, outputs = [], []
        for label, ec_in, ec_out, x2_in, x2_out in studies:
            in_file, out_file = (x2_in, x2_out) if x2 else (ec_in, ec_out)
            x, y = [pd.read_csv(Path(data_dir) / name, index_col=0, parse_dates=True)
                    for name in (in_file, out_file)]
            expected = ["NDOI", "smscg", "tide"] if x2 else [
                "dcc", "exports", "sac", "sjr", "tide", "net_dcd", "smscg"]
            if list(x.columns) != expected:
                raise ValueError(f"{label}: expected predictors in this order: {expected}")
            missing = set(targets).difference(y.columns)
            if missing:
                raise ValueError(f"{label}: {out_file} lacks {', '.join(sorted(missing))}")
            inputs.append(x)
            outputs.append(y)
        data[x2] = inputs, outputs

    run = Path(mkdtemp(prefix="ann_run_", dir=output_base))
    models = run / "models"
    models.mkdir()
    log(f"Run directory: {run}")
    templates = Path(__file__).resolve().parent
    mapped = []
    for station, (batch, epochs) in settings.items():
        x2 = station == "X2_DIS"
        inputs, outputs = data[x2]
        target = station if x2 else f"{station}_EC"
        log(f"Training {station}: batch size {batch}, maximum {epochs} epochs")
        (x, y), _, xs, ys = annutilsr.create_training_sets(
            inputs, [df[[target]] for df in outputs],
            calib_slice=train_slice, valid_slice=test_slice)
        x, y = np.asarray(x), np.asarray(y)
        train = np.random.default_rng(1).random(len(x)) < 0.8
        if not train.any() or train.all():
            raise ValueError(f"{station}: not enough calibration samples for training and validation")
        model = keras.Sequential([
            keras.Input(shape=(x.shape[1],)),
            keras.layers.Dense(8, activation="sigmoid"),
            keras.layers.Dense(2, activation="sigmoid"),
            keras.layers.Dense(1),
        ])
        model.compile(optimizer="adam", loss="mse")
        def log_epoch(epoch, logs):
            log(f"{station} | Epoch {epoch + 1}/{epochs} | "
                f"loss: {logs['loss']:.6g} | val_loss: {logs['val_loss']:.6g}")

        history = model.fit(x[train], y[train], validation_data=(x[~train], y[~train]),
                            epochs=epochs, batch_size=batch, verbose=2,
                            callbacks=[keras.callbacks.EarlyStopping(
                                patience=1000, restore_best_weights=True),
                                keras.callbacks.LambdaCallback(on_epoch_end=log_epoch)])
        annutilsr.save_model(str(models / station), model, xs, ys)
        log(f"Saved {station} after {len(history.epoch)} epochs")
        if station in FNET_FILES:
            log(export_fnet(model, station, run / "exported_fnets", templates))
            mapped.append(station)
        else:
            log(f"{station}: no Fortran template mapping; trained model will still be reported")
    if mapped:
        log(export_ann_scales(mapped, models, templates, run / "exported_fnets"))
    return run
