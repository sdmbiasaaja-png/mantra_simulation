import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PyQt5.QtWidgets import QApplication
from hmi.main_window import OffshoreControlWindow


class FakeLink:
    def __init__(self):
        self.calls = []

    def set_controller_type(self, law):
        self.calls.append(law)


@pytest.mark.parametrize("force", [False, True])
def test_armed_repeated_request_requires_confirmation(tmp_path, force):
    app = QApplication.instance() or QApplication([])
    link = FakeLink()
    win = OffshoreControlWindow(ros_link=link, blackbox_dir=str(tmp_path))
    try:
        assert win.btn_ff_chip.text() == "FF: N/A"
        assert "not confirmed" in win.btn_ff_chip.toolTip()
        win.request_law_family_switch("LQRI")
        assert link.calls == ["FF_LQRI"]
        win.update_state({"connected": True, "armed": True})
        win.select_controller_architecture("FF_LQRI", force=force)
        assert link.calls == ["FF_LQRI"]
        assert win._pending_backend_law == "FF_LQRI"
        win.confirm_pending_law_switch()
        assert link.calls == ["FF_LQRI", "FF_LQRI"]
        win.request_law_family_switch("LQRI")
        assert len(link.calls) == 2
        assert win._pending_backend_law == "FF_LQRI"
        win.cancel_pending_law_switch()
        win.on_ff_toggled(True)
        assert len(link.calls) == 2
        assert win._pending_backend_law == "FF_LQRI"
        win.cancel_pending_law_switch()
        assert len(link.calls) == 2
    finally:
        win.close()
        app.processEvents()
