import os
import sys
from time import monotonic

import pytest

from xsound_cli.main import main

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.mark.parametrize(
    ("command", "code", "text"),
    [
        ("--model go eq classical", 0, "Offline only"),
        ("--model plus2 eq classical", 1, "Choose a preset"),
        ("--model go --demo --apply eq jazz", 0, "Confirmed Jazz"),
        ("--demo --apply voice 1 0 0 1 1", 0, "Pairing=off"),
        ("--apply eq rock", 1, "specify --device"),
        ("--trace demo", 0, "TX 08 ee"),
        ("eq custom -9 0 0 0 0 0 0 0 0", 1, "nine whole numbers"),
        ("--model go status", 1, "paired Classic"),
    ],
)
def test_cli(command, code, text, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["xsound", *command.split()])
    assert main() == code
    output = capsys.readouterr()
    assert text in output.out + output.err


def test_audit_rejects_wrong_build(tmp_path, monkeypatch):
    path = tmp_path / "base.apk"
    path.write_bytes(b"other")
    monkeypatch.setattr(sys, "argv", ["xsound", "audit", str(path)])
    assert main() == 1


def test_desktop_drafts_and_model_switch():
    from xsound_desktop.main import Desk, QApplication

    app = QApplication.instance() or QApplication([])
    window = Desk()

    def wait():
        until = monotonic() + 3
        while window.busy and monotonic() < until:
            app.processEvents()
        assert not window.busy

    try:
        assert window.mode.currentText() == "Demo"
        window.flat.click()
        window.refresh.click()
        wait()
        assert window.sliders[0].value() == 3  # draft discarded
        window.sliders[0].setValue(-2)
        window.save_eq.click()
        wait()
        assert "Confirmed in simulation" in window.notice.text()
        window.model_box.setCurrentIndex(0)
        assert window.mode.findText("BLE") == -1
        assert window.sliders[0].value() == 3
        assert window.preset.findText("Classical") > 0
        window.preset.setCurrentText("Jazz")
        window.save_eq.click()
        wait()
        assert window.preset.currentText() == "Jazz"
        window.model_box.setCurrentIndex(1)
        assert window.sliders[0].value() == -2
        window.mode.setCurrentText("BLE")
        assert not window.save_eq.isEnabled()
        assert not window.save_voice.isEnabled()
    finally:
        window.close()
    assert not window.worker.is_alive()


def test_desktop_prompt_and_timer_actions():
    from xsound_desktop.main import Desk, QApplication

    app = QApplication.instance() or QApplication([])
    window = Desk()
    try:
        window.duration.setText("25:80")
        window.save_sleep.click()
        assert "23:59" in window.notice.text() and not window.busy
        window.duration.setText("1:45")
        for action in [window.save_sleep, window.save_idle, window.save_voice, window.refresh]:
            if action == window.save_idle:
                window.idle.setChecked(False)
            if action == window.save_voice:
                window.flags[1].setChecked(False)
            action.click()
            until = monotonic() + 3
            while window.busy and monotonic() < until:
                app.processEvents()
            assert not window.busy
        assert not window.idle.isChecked()
        assert not window.flags[1].isChecked()
        assert window.duration.text() == "1:45"
    finally:
        window.close()
