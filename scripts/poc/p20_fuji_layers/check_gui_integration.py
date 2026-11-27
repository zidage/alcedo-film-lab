"""Verify the P20 model in the real P6 Qt worker, control changes and export.

Input: the selected boats RAW and its P18 2048-pixel AP1 reference. Output:
local GUI snapshots, TIFF/JSON export and checks under build/tmp/p20_gui/.
Use the offscreen Qt platform for a deterministic window test. No lower input
resolution or spectral grid is used. Limits are declared before the run.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import replace
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import numpy as np
import tifffile
from PySide6.QtCore import QObject, QTimer, Slot
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/poc/p6_mvp_gui"))
import mvp_pipeline as mp
from p6_mvp_gui import MainWindow
from fuji_layers import LayerParameters

OUT = ROOT / "build/tmp/p20_gui"
RAW = Path(
    "D:/Projects/pu-erh_lab/alcedo_studio/tests/resources/sample_images/raw/cc sa 4.0/IMG_9830.CR2"
)
LIMITS = dict(
    standalone_largest_code=0.02,
    standalone_p999_code=0.005,
    repeat_difference=0.0,
    changed_mean_code=0.001,
    neutral_reference=1e-12,
)


def check_control_updates() -> list[dict]:
    """Check optical, prior and display changes on a synthetic spatial target."""
    pipeline = mp.Pipeline()
    settings = mp.RenderSettings(
        method="light_table",
        reversal="fuji_astia_100f",
        scene_light="reference",
        exposure_ev=0.0,
        contrast=0.0,
        saturation=1.0,
    )
    target = np.tile(
        np.array(
            [
                [0.003, 0.003, 0.003],
                [2.0, 0.01, 0.01],
                [0.01, 2.0, 0.01],
                [0.01, 0.01, 2.0],
                [2.0, 2.0, 2.0],
            ],
            dtype=np.float32,
        ),
        (32, 410, 1),
    )[:, :2048]
    baseline = pipeline.render_array(target, settings)
    rows = []
    for changes in (
        dict(scene_flare=0.015),
        dict(enlarger_flare=0.015),
        dict(layer_spread_scale=2.0),
        dict(halation_scale=3.0, halation_um=100.0),
        dict(spectral_prior="measured_reflectance"),
        dict(gamut_compress=not settings.gamut_compress),
    ):
        # Request the original before each variant, so a missing cache-key
        # field would return that original instance and fail this comparison.
        original = pipeline.light_table_model(settings)
        changed = replace(settings, **changes)
        model = pipeline.light_table_model(changed)
        assert model is not original
        expected_options = mp.light_table_options(changed)
        for name in (
            "scene_flare",
            "layer_spread_um",
            "halation",
            "halation_um",
            "gamut_compress",
            "light_spectra",
        ):
            assert getattr(model.base.options, name) == getattr(
                expected_options, name
            ), name
        assert model.base.loupe_flare == expected_options.enlarger_flare
        image = pipeline.render_array(target, changed)
        assert np.isfinite(image).all() and ((image >= 0) & (image <= 1)).all()
        difference = float(np.abs(image - baseline).mean() * 255.0)
        assert difference > LIMITS["changed_mean_code"], (changes, difference)
        rows.append(
            dict(changes=changes, distinct_model=True, mean_code_difference=difference)
        )
        print(json.dumps(rows[-1]), flush=True)
    return rows


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    controls = check_control_updates()
    # The GUI must reproduce the standalone P20 process, with the same neutral
    # grade and RAW decode used for its review images.
    ap1 = np.load(ROOT / "build/tmp/p18_astia/requested_review/boats_ap1.npy")
    independent = mp.FujiLayers("fuji_astia_100f")
    expected = independent.render(ap1)[0]
    reference_neutral = independent.neutral_exposures(LayerParameters())
    app = QApplication(sys.argv[:1])
    # The offscreen Windows platform does not discover system fonts here.
    font_path = Path(os.environ["WINDIR"]) / "Fonts/segoeui.ttf"
    font_id = QFontDatabase.addApplicationFont(str(font_path))
    if font_id < 0:
        raise RuntimeError(f"Cannot load the GUI-check font: {font_path}")
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font_id)[0], 9))
    window = MainWindow()
    window.show()
    observations = []
    original_model = window.worker.pipeline._model

    def observed_model(tag, build):
        model = original_model(tag, build)
        observations.append(dict(tag=tag, identity=id(model), model=model))
        return model

    window.worker.pipeline._model = observed_model
    state = dict(limits=LIMITS, controls=controls, phases=[], errors=[])
    phase = [0]
    previous = [None]
    model_ids = []

    def configure(index: int) -> None:
        changes = []
        if index == 0:
            changes = [
                (window.method, "light_table"),
                (window.reversal, "fuji_astia_100f"),
                (window.light, "reference"),
            ]
        elif index == 2:
            changes = [(window.reversal, "fuji_velvia_50")]
        elif index == 3:
            changes = [(window.reversal, "fuji_velvia_100")]
        elif index == 4:
            changes = [(window.reversal, "fuji_provia_100f")]
        elif index == 5:
            changes = [(window.reversal, "fuji_astia_100f"), (window.light, "tungsten")]
        elif index == 6:
            changes = [(window.light, mp.AS_SHOT)]
        elif index == 7:
            changes = [
                (window.reversal, "kodak_ektachrome_e100"),
                (window.light, "reference"),
            ]
        for widget, value in changes:
            widget.blockSignals(True)
            widget.setCurrentIndex(widget.findData(value))
            widget.blockSignals(False)
        if index == 0:
            for widget, value in (
                (window.exposure, 0.0),
                (window.contrast, 0.0),
                (window.saturation, 1.0),
            ):
                widget.blockSignals(True)
                widget.setValue(value)
                widget.blockSignals(False)
        strength = 0.36 if index == 1 else 0.24
        spin = window.controls["fuji_layer_strength"]
        spin.blockSignals(True)
        spin.setValue(strength)
        spin.blockSignals(False)
        window._update_visibility()
        if index == 0:
            window.load(RAW)
        else:
            window.schedule()

    def finish() -> None:
        state["all_passed"] = not state["errors"] and len(state["phases"]) == 8
        summary = ROOT / "results/p20_fuji_layers/gui_checks.json"
        summary.parent.mkdir(parents=True, exist_ok=True)
        for path in (OUT / "gui_checks.json", summary):
            path.write_text(
                json.dumps(state, indent=1) + "\n", encoding="utf-8", newline="\n"
            )
        window.close()
        app.exit(0 if state["all_passed"] else 1)

    def failed(message: str) -> None:
        state["errors"].append(message)
        QTimer.singleShot(0, window, finish)

    class Results(QObject):
        @Slot(object, object)
        def receive(self, image: np.ndarray, record: dict) -> None:
            try:
                index = phase[0]
                assert np.isfinite(image).all() and ((image >= 0) & (image <= 1)).all()
                assert max(image.shape[:2]) == 2048
                selected = record["settings"]["reversal"]
                rendering = record["reversal_rendering"]
                model = observations[-1]["model"]
                if index < 7:
                    assert isinstance(model, mp.FujiLayers)
                    assert rendering["model"] == "fuji_layers_p20"
                    assert rendering["strength"] == (0.36 if index == 1 else 0.24)
                    assert window.groups["Reversal"].isVisible()
                    assert not window.controls["inhibition_scale"].isEnabled()
                else:
                    assert isinstance(model, mp.rf.ReversalPreview)
                    assert rendering["model"] == "reversal_light_table_p9"
                    assert not window.groups["Reversal"].isVisible()
                entry = dict(
                    phase=index,
                    stock=selected,
                    rendering=rendering,
                    scene_light=record["settings"]["scene_light"],
                    shape=list(image.shape),
                )
                if index == 0:
                    difference = np.abs(image - expected) * 255.0
                    entry["standalone_largest_code"] = float(difference.max())
                    entry["standalone_p999_code"] = float(
                        np.percentile(difference, 99.9)
                    )
                    assert difference.max() <= LIMITS["standalone_largest_code"]
                    assert (
                        np.percentile(difference, 99.9)
                        <= LIMITS["standalone_p999_code"]
                    )
                    previous[0] = image.copy()
                    model_ids.append(id(model))
                    written = mp.write_outputs(image, record, OUT / "gui_astia.tif")
                    restored = json.loads(written[1].read_text())
                    assert restored["reversal_rendering"] == rendering
                    assert np.array_equal(
                        tifffile.imread(written[0]),
                        (image * 65535.0 + 0.5).astype(np.uint16),
                    )
                    entry["export_exact_uint16"] = True
                    window.grab().save(str(OUT / "gui_astia.png"))
                elif index == 1:
                    assert id(model) == model_ids[0]
                    difference = float(np.abs(image - previous[0]).mean() * 255.0)
                    assert difference > LIMITS["changed_mean_code"]
                    entry["strength_changed_mean_code"] = difference
                    entry["same_model_instance"] = True
                elif index in (5, 6):
                    value = model.neutral_exposures(LayerParameters())
                    error = float(np.abs(value - reference_neutral).max())
                    assert error <= LIMITS["neutral_reference"]
                    entry["D55_neutral_reference_difference"] = error
                state["phases"].append(entry)
                print(json.dumps(entry), flush=True)
                if index == 7:
                    QTimer.singleShot(0, window, finish)
                else:
                    phase[0] += 1
                    QTimer.singleShot(0, window, lambda: configure(phase[0]))
            except Exception as error:
                failed(f"{type(error).__name__}: {error}")

        @Slot(str)
        def error(self, message: str) -> None:
            failed(message)

    receiver = Results()
    window.worker.finished.connect(receiver.receive)
    window.worker.failed.connect(receiver.error)
    QTimer.singleShot(
        300000, window, lambda: failed("GUI integration check exceeded 300 seconds")
    )
    QTimer.singleShot(0, window, lambda: configure(0))
    app.exec()
    if not state.get("all_passed"):
        raise AssertionError(state)
    print(
        "PASS P20 Qt preview, four Fuji stocks, cache, strength, lights, E100 and TIFF/JSON export",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
