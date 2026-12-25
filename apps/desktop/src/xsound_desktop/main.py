"""Native desktop client. Widget changes are drafts until a named button is clicked."""

import asyncio
import sys
from pathlib import Path
from threading import Thread

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from xsound import services, settings
from xsound.demo import initial_state, simulate
from xsound.links import bluetooth, scan
from xsound.models import MODELS
from xsound.protocol import Op


def label(text, style="meta"):
    return QLabel(text, objectName=style)


def button(text, action, style=""):
    widget = QPushButton(text, objectName=style)
    widget.clicked.connect(action)
    return widget


def row(*items):
    layout = QHBoxLayout()
    for item in items:
        if item is None:
            layout.addStretch()
        else:
            layout.addWidget(item)
    return layout


def card(parent):
    panel = QFrame(objectName="card")
    parent.addWidget(panel)
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(22, 17, 22, 17)
    layout.setSpacing(11)
    return layout


async def operate(connection, model, change):
    async with connection as link:
        if change is None:
            return await services.status(link, model)
        value = await services.apply(link, model, change)
        return services.Status({change.query: value})


class Desk(QWidget):
    # The background loop handles Bluetooth. Only the GUI thread touches widgets.
    finished = Signal(object)

    def __init__(self):
        super().__init__(objectName="desk")
        self.setWindowTitle("XSound Desk")
        self.setStyleSheet(
            Path(__file__)
            .with_name("style.qss")
            .read_text(encoding="utf8")
            .replace("CARETPATH", Path(__file__).with_name("caret.svg").as_posix())
        )
        self.known = {}
        self.states = {m: initial_state() for m in MODELS.values()}
        self.busy = False
        self.loop = asyncio.new_event_loop()
        self.worker = Thread(target=self.loop.run_forever, daemon=True)
        self.worker.start()
        self.finished.connect(self.complete)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 20, 26, 19)
        layout.setSpacing(14)
        self.tag = label("Demo", "tag")
        self.metrics = label("")
        layout.addLayout(row(label("XSound Desk", "title"), self.tag, None, self.metrics))

        self.model_box = QComboBox()
        self.model_box.addItems([m.name for m in MODELS.values()])
        self.model_box.setCurrentIndex(1)
        self.mode = QComboBox()
        self.address = QLineEdit()
        self.address.setMinimumWidth(202)
        self.devices = QComboBox()
        self.devices.setMinimumWidth(195)
        self.scan_button = button("Scan", lambda: self.submit(scan()))
        self.refresh = button("Read status", lambda: self.request(), "primary")
        layout.addLayout(
            row(
                self.model_box,
                self.mode,
                self.address,
                self.devices,
                self.scan_button,
                None,
                self.refresh,
            )
        )

        eq = card(layout)
        self.preset = QComboBox()
        self.preset.currentIndexChanged.connect(self.eq_mode)
        self.save_eq = button("Apply EQ", self.commit_eq, "commit")
        self.flat = button("Flatten", self.flatten)
        eq.addLayout(row(label("Equalizer", "heading"), None, self.preset, self.flat, self.save_eq))
        self.sliders = []
        self.values = []
        bank = QHBoxLayout()
        eq.addLayout(bank)
        for hz in settings.BANDS:
            band = QVBoxLayout()
            bank.addLayout(band, 1)
            slider = QSlider(Qt.Orientation.Vertical, minimum=-8, maximum=8, value=0)
            slider.setMinimumHeight(140)
            slider.setFixedWidth(36)
            slider.setAccessibleName(f"{hz} Hz gain in dB")
            display = label("0", "accent")
            slider.valueChanged.connect(lambda n, d=display: d.setText(f"{n:+d}" if n else "0"))
            for widget in (
                display,
                slider,
                label(f"{hz} Hz" if hz < 1000 else f"{hz / 1000:g} kHz"),
            ):
                band.addWidget(widget, alignment=Qt.AlignmentFlag.AlignHCenter)
            self.sliders.append(slider)
            self.values.append(display)
        self.eq_hint = label("")
        eq.addWidget(self.eq_hint)

        lower = QHBoxLayout()
        layout.addLayout(lower)
        sounds = card(lower)
        self.flags = [QCheckBox(name) for name in settings.PROMPTS]
        self.save_voice = button("Apply prompts", self.commit_voice)
        sounds.addLayout(row(label("Voice prompts", "heading"), None, self.save_voice))
        sounds.addLayout(row(*self.flags[:3], None))
        sounds.addLayout(row(*self.flags[3:], None))

        power = card(lower)
        power.addWidget(label("Power", "heading"))
        self.duration = QLineEdit()
        self.duration.setPlaceholderText("H:MM or off")
        self.duration.setMaximumWidth(120)
        self.save_sleep = button("Set timer", self.commit_sleep)
        power.addLayout(row(label("Sleep"), self.duration, None, self.save_sleep))
        self.idle = QCheckBox("Auto-off when idle")
        self.save_idle = button(
            "Apply idle", lambda: self.request(settings.auto_off(self.idle.isChecked()))
        )
        power.addLayout(row(self.idle, None, self.save_idle))

        self.notice = label("")
        self.notice.setWordWrap(True)
        self.notice.setTextFormat(Qt.TextFormat.PlainText)
        self.notice.setMinimumHeight(38)
        layout.addWidget(self.notice)
        self.model_box.currentIndexChanged.connect(self.choose_model)
        self.mode.currentIndexChanged.connect(self.reset)
        self.address.textChanged.connect(self.invalidate)
        self.devices.currentIndexChanged.connect(self.invalidate)
        self.choose_model()
        self.resize(902, 685)

    @property
    def model(self):
        return tuple(MODELS.values())[self.model_box.currentIndex()]

    def choose_model(self):
        self.preset.clear()
        self.preset.addItems(["Custom", *[p for p in self.model.presets if p]])
        self.mode.blockSignals(True)
        self.mode.clear()
        self.mode.addItems(["Demo", *(["BLE"] if self.model.ble else []), "Linux Classic"])
        self.mode.blockSignals(False)
        self.reset()

    def reset(self):
        mode = self.mode.currentText()
        self.address.clear()
        self.devices.clear()
        self.address.setPlaceholderText("Paired MAC address")
        self.address.setVisible(mode == "Linux Classic")
        self.scan_button.setVisible(mode == "BLE")
        self.devices.setVisible(mode == "BLE")
        self.tag.setText("Simulated" if mode == "Demo" else "Live controls")
        self.invalidate()
        if mode == "Demo":
            state = self.states[self.model]
            self.show_values(
                {k: v for k, v in state.items() if self.model.volume or k != Op.VOLUME}
            )
            self.notice.setText(
                "Demo speaker   /   Changes stay in memory. Choose a Bluetooth connection for live controls."
            )

    def invalidate(self):
        self.metrics.clear()
        self.known = {}
        self.preset.setCurrentIndex(0)
        self.set_curve([0] * 9)
        for flag in self.flags:
            flag.setChecked(False)
        self.duration.clear()
        self.idle.setChecked(False)
        self.enable_known()
        self.notice.setText("Select a speaker and read its status to enable controls.")

    def enable_known(self):
        for op, widgets in [
            (Op.EQ, [self.preset, self.flat, self.save_eq]),
            (Op.PROMPTS, [*self.flags, self.save_voice]),
            (Op.TIMER, [self.duration, self.save_sleep, self.idle, self.save_idle]),
        ]:
            for widget in widgets:
                widget.setEnabled(op in self.known)
        self.eq_mode()

    def set_curve(self, gains):
        for slider, gain in zip(self.sliders, gains, strict=True):
            slider.setValue(gain)

    def eq_mode(self):
        custom = self.preset.currentText() == "Custom"
        for slider, display in zip(self.sliders, self.values, strict=True):
            slider.setEnabled(custom and Op.EQ in self.known)
            display.setText((f"{slider.value():+d}" if slider.value() else "0") if custom else "–")
        if self.preset.currentIndex() < 0:
            return
        self.eq_hint.setText(
            "Gain in dB   /   −8 to +8    •    Changes wait for Apply EQ."
            if custom
            else "The speaker stores this preset. Its individual band values are unavailable."
        )

    def flatten(self):
        self.preset.setCurrentIndex(0)
        self.set_curve([0] * 9)

    def commit_eq(self):
        name = self.preset.currentText()
        change = (
            settings.custom([s.value() for s in self.sliders])
            if name == "Custom"
            else settings.preset(self.model, name)
        )
        self.request(change)

    def commit_voice(self):
        self.request(settings.prompts([int(f.isChecked()) for f in self.flags]))

    def commit_sleep(self):
        try:
            self.request(settings.sleep_timer(self.duration.text().strip()))
        except ValueError as exc:
            self.notice.setText(str(exc))

    def request(self, change=None):
        mode = self.mode.currentText()
        if mode == "Demo":
            link = simulate(self.states[self.model])
        elif mode == "BLE":
            if not self.devices.currentText():
                self.notice.setText("Scan and select a Plus 2 before reading.")
                return
            link = bluetooth(self.model, device=self.devices.currentText())
        else:
            link = bluetooth(self.model, classic=self.address.text().strip())
        if change is None:
            self.invalidate()
        self.submit(operate(link, self.model, change))

    def submit(self, job):
        self.busy = True
        self.setEnabled(False)
        self.notice.setText("Waiting for the speaker…")
        task = asyncio.run_coroutine_threadsafe(job, self.loop)
        task.add_done_callback(self.finished.emit)

    def complete(self, task):
        self.busy = False
        self.setEnabled(True)
        try:
            result = task.result()
        except Exception as exc:
            self.invalidate()
            self.notice.setText(str(exc) or "No reply. Check status before trying again.")
            return
        if isinstance(result, list):
            self.devices.clear()
            self.devices.addItems([d.address for d, _ in result])
            self.notice.setText(
                "Select an ID and read status."
                if result
                else "No Plus 2 found. Close the phone controller and retry."
            )
            return
        self.show_values(result.values)
        missing = ", ".join(k.name for k in result.errors)
        self.notice.setText(
            "Unavailable fields   /   " + missing
            if missing
            else "Confirmed in simulation."
            if self.mode.currentText() == "Demo"
            else "Speaker state confirmed."
        )

    def show_values(self, values):
        self.known.update(values)
        self.metrics.setText(
            "     •     ".join(
                f"{op.name.title()}  {settings.describe(self.model, op, self.known[op])}"
                for op in (Op.BATTERY, Op.FIRMWARE, Op.VOLUME)
                if op in self.known
            )
        )
        if Op.EQ in values:
            eq = values[Op.EQ]
            if eq[0] == settings.CUSTOM:
                self.preset.setCurrentIndex(0)
                self.set_curve([b - 8 for b in eq[1:]])
            else:
                self.set_curve([0] * 9)
                self.preset.setCurrentIndex(self.preset.findText(self.model.preset_name(eq[0])))
                if self.preset.currentIndex() < 0:
                    self.known.pop(Op.EQ, None)
                    self.eq_hint.setText(
                        f"Unknown preset {eq[0]}. EQ disabled until a supported preset is active."
                    )
        if Op.TIMER in values:
            self.duration.setText(settings.timer_text(values[Op.TIMER]))
            self.idle.setChecked(bool(values[Op.TIMER][2]))
        if Op.PROMPTS in values:
            for flag, bit in zip(self.flags, values[Op.PROMPTS], strict=True):
                flag.setChecked(bool(bit))
        self.enable_known()

    def closeEvent(self, event):
        if self.busy:
            event.ignore()
            self.notice.setText("Finish the current Bluetooth operation before closing.")
            return
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.worker.join()
        self.loop.close()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = Desk()
    window.show()
    return app.exec()
