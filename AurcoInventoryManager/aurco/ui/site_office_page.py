"""Site Model Office page — portacabin setups, register, dispatch, pictures."""
from __future__ import annotations

import datetime as _dt
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
                               QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QSpinBox, QDoubleSpinBox, QTableWidget,
                               QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from ..core import documents as D
from ..core import site_office as SO
from ..core.database import Database
from . import widgets as W
from .common import ShareBar, date_edit, iso


class CabinDialog(QDialog):
    """Add / edit one portacabin, its fitted material and its pictures."""

    def __init__(self, sdb: SO.SiteOfficeDB, cabin_id: int | None = None,
                 parent=None):
        super().__init__(parent)
        self.sdb = sdb
        self.cabin_id = cabin_id
        self.row = SO.get_cabin(sdb, cabin_id) or {}
        self.setWindowTitle("Site Model Office — " +
                            ("Edit Portacabin" if cabin_id else "New Portacabin"))
        self.resize(760, 640)
        v = QVBoxLayout(self)
        g = self.row.get
        f = QFormLayout()
        self.cabin_no = QLineEdit(str(g("cabin_no", "") or
                                      ("" if cabin_id else sdb.next_cabin_no())))
        self.cabin_no.setReadOnly(True)
        self.name = QLineEdit(str(g("name", "") or ""))
        self.name.setPlaceholderText("e.g. 1 Managers office (12 MTR)")
        self.units = QDoubleSpinBox(); self.units.setRange(0, 9999)
        self.units.setDecimals(2); self.units.setValue(float(g("units", 1) or 1))
        setups = SO.list_setups(sdb)
        self.setup = W.combo([s["name"] for s in setups], editable=False,
                             current=next((s["name"] for s in setups
                                           if s["id"] == g("setup_id")), ""))
        self._setup_ids = {s["name"]: s["id"] for s in setups}
        self.size = W.combo(SO.SIZES, editable=True,
                            current=str(g("size_text", "") or ""))
        self.purpose = QLineEdit(str(g("purpose", "") or ""))
        self.purpose.setPlaceholderText("Managers office / Staff office / Mess hall / Store / Toilets ...")
        self.status = W.combo(SO.STATUSES, editable=False,
                              current=str(g("status", "") or SO.ST_PREP))
        self.site = QLineEdit(str(g("current_site", "") or ""))
        self.project = QLineEdit(str(g("project", "") or ""))
        self.built = date_edit(str(g("built_date", "") or None) or None)
        self.sent = date_edit(str(g("sent_date", "") or None) or None)
        self.received_by = QLineEdit(str(g("received_by", "") or ""))
        self.prepared_by = QLineEdit(str(g("prepared_by", "") or sdb.current_user))
        self.remarks = QPlainTextEdit(str(g("remarks", "") or ""))
        self.remarks.setMaximumHeight(60)
        for lbl, wd in (("Cabin No.", self.cabin_no),
                        ("Container Details", self.name), ("Units", self.units),
                        ("Material Setup (template)", self.setup), ("Size", self.size),
                        ("Purpose / Type", self.purpose), ("Status", self.status),
                        ("Current Site", self.site), ("Project", self.project),
                        ("Built / Prepared Date", self.built), ("Sent Date", self.sent),
                        ("Received By", self.received_by),
                        ("Prepared By", self.prepared_by), ("Remarks", self.remarks)):
            f.addRow(lbl, wd)
        v.addLayout(f)

        v.addWidget(QLabel("<b>Material fitted in this cabin</b> — quantities from "
                           "the selected setup list (edit the list itself on the "
                           "Material Setups tab):"))
        self.mat_table = QTableWidget(0, 2)
        self.mat_table.setHorizontalHeaderLabels(["Material", "Qty"])
        self.mat_table.horizontalHeader().setStretchLastSection(True)
        v.addWidget(self.mat_table, 1)
        self.setup.currentTextChanged.connect(lambda _t: self._load_materials())
        self._load_materials()

        # pictures
        prow = QHBoxLayout()
        prow.addWidget(QLabel("<b>Pictures:</b>"))
        prow.addWidget(W.button("📷  Add Picture...", slot=self._add_photo))
        prow.addWidget(W.button("🖼  Open", slot=self._open_photo))
        prow.addWidget(W.button("🗑  Remove", slot=self._del_photo))
        prow.addStretch(1)
        v.addLayout(prow)
        self.photo_list = QTableWidget(0, 3)
        self.photo_list.setHorizontalHeaderLabels(["File", "Caption", "Added"])
        self.photo_list.horizontalHeader().setStretchLastSection(True)
        self.photo_list.setMaximumHeight(110)
        v.addWidget(self.photo_list)
        self._reload_photos()

        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(self._save)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    # ------------------------------------------------------------- materials
    def _setup_id(self):
        return self._setup_ids.get(self.setup.currentText())

    def _load_materials(self):
        have = SO.cabin_items(self.sdb, self.cabin_id) if self.cabin_id else {}
        mats = SO.setup_materials(self.sdb, self._setup_id())
        for m in have:                       # keep fitted items not in setup
            if m not in mats:
                mats.append(m)
        self.mat_table.setRowCount(len(mats))
        for r, m in enumerate(mats):
            self.mat_table.setItem(r, 0, QTableWidgetItem(m))
            spin = QDoubleSpinBox(); spin.setRange(0, 1e9); spin.setDecimals(2)
            spin.setValue(float(have.get(m, 0)))
            self.mat_table.setCellWidget(r, 1, spin)

    def _items(self) -> dict:
        out = {}
        for r in range(self.mat_table.rowCount()):
            name = self.mat_table.item(r, 0).text().strip() \
                if self.mat_table.item(r, 0) else ""
            spin = self.mat_table.cellWidget(r, 1)
            if name and spin is not None and spin.value():
                out[name] = spin.value()
        return out

    # ---------------------------------------------------------------- photos
    def _reload_photos(self):
        photos = SO.list_photos(self.sdb, self.cabin_id) if self.cabin_id else []
        self.photo_list.setRowCount(len(photos))
        for r, p in enumerate(photos):
            self.photo_list.setItem(r, 0, QTableWidgetItem(Path(p["path"]).name))
            self.photo_list.setItem(r, 1, QTableWidgetItem(p.get("caption") or ""))
            self.photo_list.setItem(r, 2, QTableWidgetItem(p.get("added_at") or ""))
        self._photos = photos

    def _need_saved(self) -> bool:
        if self.cabin_id:
            return True
        W.error_box(self, "Save the cabin first (Save button), then re-open it "
                          "to add pictures.")
        return False

    def _add_photo(self):
        if not self._need_saved():
            return
        files, _ = QFileDialog.getOpenFileNames(
            self, "Select cabin picture(s)", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.webp);;All files (*)")
        for f in files or []:
            try:
                SO.add_photo(self.sdb, self.cabin_id, f)
            except Exception as exc:  # noqa: BLE001
                W.error_box(self, str(exc))
        self._reload_photos()

    def _sel_photo(self):
        r = self.photo_list.currentRow()
        if r < 0 or r >= len(getattr(self, "_photos", [])):
            W.error_box(self, "Select a picture first.")
            return None
        return self._photos[r]

    def _open_photo(self):
        p = self._sel_photo()
        if p:
            D.open_path(Path(p["path"]))

    def _del_photo(self):
        p = self._sel_photo()
        if p and W.confirm(self, f"Remove picture {Path(p['path']).name}?"):
            SO.delete_photo(self.sdb, int(p["id"]))
            self._reload_photos()

    # ------------------------------------------------------------------ save
    def _save(self):
        if not self.name.text().strip():
            W.error_box(self, "Container Details is required — e.g. "
                              "'1 Managers office (12 MTR)'.")
            return
        data = {
            "name": self.name.text().strip(), "units": self.units.value(),
            "setup_id": self._setup_id(),
            "size_text": self.size.currentText().strip(),
            "purpose": self.purpose.text().strip(),
            "status": self.status.currentText(),
            "current_site": self.site.text().strip(),
            "project": self.project.text().strip(),
            "built_date": iso(self.built), "sent_date": iso(self.sent),
            "received_by": self.received_by.text().strip(),
            "prepared_by": self.prepared_by.text().strip(),
            "remarks": self.remarks.toPlainText().strip(),
            "batch_id": self.row.get("batch_id"),
        }
        try:
            self.cabin_id = SO.save_cabin(self.sdb, data, self.cabin_id,
                                          items=self._items())
        except Exception as exc:  # noqa: BLE001
            W.error_box(self, str(exc))
            return
        self.accept()


class SendDialog(QDialog):
    """Send / move one cabin to a site, with date + receiver."""

    def __init__(self, sdb: SO.SiteOfficeDB, cabin: dict, parent=None):
        super().__init__(parent)
        self.sdb, self.cabin = sdb, cabin
        self.setWindowTitle(f"Send {cabin['cabin_no']} to Site")
        self.resize(480, 300)
        v = QVBoxLayout(self)
        f = QFormLayout()
        self.site = QLineEdit(cabin.get("current_site") or "")
        self.date = date_edit(None)
        self.received_by = QLineEdit(cabin.get("received_by") or "")
        self.status = W.combo([SO.ST_SENT, SO.ST_AT_SITE], editable=False)
        self.remarks = QPlainTextEdit(); self.remarks.setMaximumHeight(70)
        for lbl, wd in (("Send to Site", self.site), ("Sent Date", self.date),
                        ("Received By", self.received_by),
                        ("Status after sending", self.status),
                        ("Remarks", self.remarks)):
            f.addRow(lbl, wd)
        v.addLayout(f)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(self._save); bb.rejected.connect(self.reject)
        v.addWidget(bb)

    def _save(self):
        if not self.site.text().strip():
            W.error_box(self, "Enter the site the cabin is sent to.")
            return
        SO.send_cabin(self.sdb, int(self.cabin["id"]), self.site.text().strip(),
                      iso(self.date), self.received_by.text().strip(),
                      self.remarks.toPlainText().strip(),
                      self.status.currentText())
        self.accept()


class SetupDialog(QDialog):
    """Create / edit a material setup (template) — one material per line."""

    def __init__(self, sdb: SO.SiteOfficeDB, setup_id: int | None = None,
                 parent=None):
        super().__init__(parent)
        self.sdb, self.setup_id = sdb, setup_id
        row = next((s for s in SO.list_setups(sdb) if s["id"] == setup_id), None)
        self.setWindowTitle("Site Model Office — Material Setup")
        self.resize(560, 520)
        v = QVBoxLayout(self)
        f = QFormLayout()
        self.name = QLineEdit(row["name"] if row else "")
        self.desc = QLineEdit(row["description"] if row else "")
        f.addRow("Setup Name", self.name)
        f.addRow("Description", self.desc)
        v.addLayout(f)
        v.addWidget(QLabel("Material list — one material per line. This list "
                           "becomes the columns of the portacabin sheet:"))
        self.materials = QPlainTextEdit("\n".join(
            SO.setup_materials(sdb, setup_id) if setup_id else SO.DEFAULT_MATERIALS))
        v.addWidget(self.materials, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(self._save); bb.rejected.connect(self.reject)
        v.addWidget(bb)

    def _save(self):
        mats = [ln.strip() for ln in self.materials.toPlainText().splitlines()
                if ln.strip()]
        try:
            SO.save_setup(self.sdb, self.name.text(), mats, self.setup_id,
                          self.desc.text().strip())
        except Exception as exc:  # noqa: BLE001
            W.error_box(self, str(exc))
            return
        self.accept()


class SiteOfficePage(QWidget):
    dataChanged = Signal()

    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self.db = db
        self.sdb = SO.get_db(getattr(db, "current_user", "admin"))
        self.cabins: list[dict] = []
        self.last_file: Path | None = None
        self.setObjectName("Page")
        v = QVBoxLayout(self)
        v.setContentsMargins(16, 12, 16, 12)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._dashboard_tab(), "📊 Dashboard")
        self.tabs.addTab(self._register_tab(), "🏢 Portacabin Register")
        self.tabs.addTab(self._setups_tab(), "🧰 Material Setups")
        self.tabs.addTab(self._dispatch_tab(), "🚚 Dispatch && Movements")
        self.tabs.addTab(self._import_tab(), "⬆ Import Sheet")
        self.tabs.addTab(self._reports_tab(), "📈 Reports")
        v.addWidget(self.tabs, 1)
        v.addWidget(ShareBar(db, lambda: self.last_file, self))
        self.refresh_all()

    # -------------------------------------------------------------- dashboard
    def _dashboard_tab(self):
        page = QWidget(); outer = QVBoxLayout(page); outer.setSpacing(10)
        outer.addWidget(QLabel(
            "🏢 <b>Site Model Office Dashboard</b> — portacabins prepared, ready, "
            "sent to sites and the material fitted in them. Its own register; "
            "no stock effect."))
        grid = QGridLayout(); grid.setSpacing(10)
        self.cards = {}
        defs = [("total_units", "Portacabins Made", "🏢", "#0b3d6b"),
                ("ready_units", "Ready / In Stock", "✅", "#1e7d46"),
                ("sent_units", "Sent to Sites", "🚚", "#b26a00"),
                ("at_site_units", "At Site", "📍", "#6a1b9a"),
                ("prep_units", "In Preparation", "🛠", "#455a64"),
                ("sites", "Sites Served", "🗺", "#00695c"),
                ("material_qty", "Material Items Fitted", "🧰", "#283593"),
                ("photos", "Pictures Filed", "📷", "#ad1457")]
        for i, (key, lbl, glyph, color) in enumerate(defs):
            card = W.StatCard(lbl, "0", glyph, color)
            self.cards[key] = card
            grid.addWidget(card, i // 4, i % 4)
        outer.addLayout(grid)
        row = QHBoxLayout()
        self.dash_text = QLineEdit(); self.dash_text.setPlaceholderText(
            "Search cabins / sites...")
        self.dash_text.textChanged.connect(lambda _t: self.reload_dashboard())
        self.dash_status = W.combo(["All statuses"] + SO.STATUSES, editable=False)
        self.dash_status.currentIndexChanged.connect(lambda _i: self.reload_dashboard())
        row.addWidget(self.dash_text, 1); row.addWidget(self.dash_status)
        row.addWidget(W.button("↺  Reset", slot=self._reset_dash))
        outer.addLayout(row)
        cols = QHBoxLayout()
        self.t_by_status = W.DataTable(); self.t_by_size = W.DataTable()
        self.t_by_site = W.DataTable(); self.t_mat = W.DataTable()
        for title, t in (("By Status", self.t_by_status), ("By Size", self.t_by_size),
                         ("By Site", self.t_by_site),
                         ("Material Fitted (total)", self.t_mat)):
            box = QVBoxLayout(); box.addWidget(QLabel(f"<b>{title}</b>"))
            box.addWidget(t); wdg = QWidget(); wdg.setLayout(box); cols.addWidget(wdg)
        outer.addLayout(cols, 1)
        outer.addWidget(QLabel("<b>Recent movements</b>"))
        self.t_recent = W.DataTable(); self.t_recent.setMaximumHeight(170)
        outer.addWidget(self.t_recent)
        return page

    def _reset_dash(self):
        self.dash_text.clear(); self.dash_status.setCurrentIndex(0)
        self.reload_dashboard()

    def _dash_filters(self):
        return {"text": self.dash_text.text().strip(),
                "status": "" if self.dash_status.currentIndex() == 0
                else self.dash_status.currentText()}

    def reload_dashboard(self):
        d = SO.dashboard_data(self.sdb, self._dash_filters())
        vals = {"total_units": d["total_units"], "ready_units": d["ready_units"],
                "sent_units": d["sent_units"], "at_site_units": d["at_site_units"],
                "prep_units": d["prep_units"], "sites": d["sites"],
                "material_qty": d["material_qty"], "photos": d["photos"]}
        for k, card in self.cards.items():
            val = vals.get(k, 0)
            card.set_value(int(val) if float(val) == int(float(val)) else val)
        self.t_by_status.fill(["Status", "Cabins"],
                              [[k, v] for k, v in d["by_status"].items()])
        self.t_by_size.fill(["Size", "Cabins"],
                            [[k, v] for k, v in d["by_size"].items()])
        self.t_by_site.fill(["Site", "Cabins"],
                            [[k, v] for k, v in d["by_site"].items()])
        self.t_mat.fill(["Material", "Total Qty"],
                        [[k, v] for k, v in sorted(d["material_totals"].items(),
                                                   key=lambda kv: -kv[1])])
        self.t_recent.fill(["Date", "Cabin", "Action", "From", "To", "Person"],
                           [[m.get("move_date") or "", m.get("cabin_no") or "",
                             m.get("action") or "", m.get("from_site") or "",
                             m.get("to_site") or "", m.get("person") or ""]
                            for m in d["recent_movements"]])

    # --------------------------------------------------------------- register
    def _register_tab(self):
        page = QWidget(); v = QVBoxLayout(page); v.setSpacing(8)
        act = QHBoxLayout()
        act.addWidget(W.button("➕  New Portacabin", "Primary", self.new_cabin))
        act.addWidget(W.button("✏  Edit", slot=self.edit_cabin))
        act.addWidget(W.button("📋  Duplicate", slot=self.duplicate_cabin))
        act.addWidget(W.button("🚚  Send to Site...", slot=self.send_cabin))
        act.addWidget(W.button("📷  Add Picture...", slot=self.add_picture))
        act.addWidget(W.button("🗑  Delete", slot=self.delete_cabin))
        act.addStretch(1)
        act.addWidget(W.button("🌟  Load Screenshot Example", slot=self.load_example))
        v.addLayout(act)
        sheet = QHBoxLayout()
        sheet.addWidget(QLabel("<b>Sheet (Excel / PDF / CSV / Print):</b>"))
        sheet.addWidget(W.button("⬆  Import Excel / CSV...", slot=self.import_sheet))
        sheet.addWidget(W.button("⬇  Template", slot=self.download_template))
        sheet.addWidget(W.button("📊  Excel", slot=lambda: self.export_matrix("xlsx")))
        sheet.addWidget(W.button("📄  PDF", slot=lambda: self.export_matrix("pdf")))
        sheet.addWidget(W.button("🧾  CSV", slot=lambda: self.export_matrix("csv")))
        sheet.addWidget(W.button("🖨  Print", slot=lambda: self.export_matrix("print")))
        sheet.addStretch(1)
        v.addLayout(sheet)
        frow = QHBoxLayout()
        self.q_text = QLineEdit(); self.q_text.setPlaceholderText(
            "Search cabin no / details / site / project / receiver...")
        self.q_text.textChanged.connect(lambda _t: self.reload_register())
        self.q_status = W.combo(["All statuses"] + SO.STATUSES, editable=False)
        self.q_size = W.combo(["All sizes"] + SO.SIZES, editable=False)
        self.q_site = W.combo(["All sites"], editable=False)
        for wd in (self.q_status, self.q_size, self.q_site):
            wd.currentIndexChanged.connect(lambda _i: self.reload_register())
        frow.addWidget(self.q_text, 1); frow.addWidget(self.q_status)
        frow.addWidget(self.q_size); frow.addWidget(self.q_site)
        frow.addWidget(W.button("↺  Reset", slot=self._reset_register))
        v.addLayout(frow)
        self.t_reg = W.DataTable()
        self.t_reg.doubleClicked.connect(self.edit_cabin)
        v.addWidget(self.t_reg, 1)
        self.lbl_reg = QLabel("")
        v.addWidget(self.lbl_reg)
        return page

    def _reset_register(self):
        self.q_text.clear()
        for wd in (self.q_status, self.q_size, self.q_site):
            wd.setCurrentIndex(0)
        self.reload_register()

    def _filters(self):
        return {"text": self.q_text.text().strip(),
                "status": "" if self.q_status.currentIndex() == 0
                else self.q_status.currentText(),
                "size_text": "" if self.q_size.currentIndex() == 0
                else self.q_size.currentText(),
                "current_site": "" if self.q_site.currentIndex() == 0
                else self.q_site.currentText()}

    def reload_register(self):
        title, cols, rows = SO.matrix_report(self.sdb, self._filters())
        self.cabins = SO.list_cabins(self.sdb, self._filters())
        self.t_reg.fill(cols, rows)
        units = sum(float(c.get("units") or 1) for c in self.cabins)
        self.lbl_reg.setText(f"{len(self.cabins)} cabin record(s) · {units:g} "
                             "portacabin(s) · double-click a row to edit")
        sites = ["All sites"] + SO.distinct(self.sdb, "current_site")
        cur = self.q_site.currentText()
        self.q_site.blockSignals(True)
        self.q_site.clear(); self.q_site.addItems(sites)
        idx = self.q_site.findText(cur)
        self.q_site.setCurrentIndex(idx if idx >= 0 else 0)
        self.q_site.blockSignals(False)

    def _sel_cabin(self) -> dict | None:
        vals = self.t_reg.selected_row_values()
        if not vals:
            W.error_box(self, "Select a portacabin row first.")
            return None
        for c in self.cabins:
            if c["cabin_no"] == vals[0]:
                return c
        # the wide matrix may be filtered/sorted differently — fall back to DB
        row = self.sdb.one("SELECT id FROM cabins WHERE cabin_no=?", (vals[0],))
        return SO.get_cabin(self.sdb, int(row[0])) if row else None

    def new_cabin(self):
        if CabinDialog(self.sdb, parent=self).exec() == QDialog.Accepted:
            self.refresh_all(); self.dataChanged.emit()

    def edit_cabin(self):
        c = self._sel_cabin()
        if c and CabinDialog(self.sdb, int(c["id"]), self).exec() == QDialog.Accepted:
            self.refresh_all(); self.dataChanged.emit()

    def duplicate_cabin(self):
        c = self._sel_cabin()
        if not c:
            return
        data = {k: c.get(k) for k in ("name", "units", "setup_id", "size_text",
                                      "purpose", "current_site", "project",
                                      "prepared_by", "remarks")}
        data.update({"status": SO.ST_PREP, "built_date": SO.today(),
                     "sent_date": "", "received_by": ""})
        SO.save_cabin(self.sdb, data, items=dict(c.get("items") or
                                                 SO.cabin_items(self.sdb, int(c["id"]))))
        self.refresh_all(); self.dataChanged.emit()
        W.toast(self, "Portacabin duplicated as a new record.")

    def send_cabin(self):
        c = self._sel_cabin()
        if c and SendDialog(self.sdb, c, self).exec() == QDialog.Accepted:
            self.refresh_all(); self.dataChanged.emit()

    def add_picture(self):
        c = self._sel_cabin()
        if not c:
            return
        files, _ = QFileDialog.getOpenFileNames(
            self, "Select cabin picture(s)", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.webp);;All files (*)")
        for f in files or []:
            try:
                SO.add_photo(self.sdb, int(c["id"]), f)
            except Exception as exc:  # noqa: BLE001
                W.error_box(self, str(exc))
        if files:
            self.refresh_all(); self.dataChanged.emit()
            W.toast(self, f"Picture(s) filed under {c['cabin_no']}.")

    def delete_cabin(self):
        c = self._sel_cabin()
        if c and W.confirm(self, f"Delete {c['cabin_no']} — {c['name']}?\n\n"
                                 "Its material, movements and pictures go with it."):
            SO.delete_cabin(self.sdb, int(c["id"]))
            self.refresh_all(); self.dataChanged.emit()

    def load_example(self):
        n = SO.load_example(self.sdb)
        self.refresh_all(); self.dataChanged.emit()
        W.info_box(self, f"{n} example cabin(s) loaded from the screenshot sheet "
                         "(Managers office, Staff office, Mess halls, Store, "
                         "Toilets) with the exact material quantities."
                   if n else "The screenshot example cabins are already loaded.",
                   "Site Model Office")

    # ------------------------------------------------------------ sheet in/out
    def import_sheet(self):
        f, _ = QFileDialog.getOpenFileName(
            self, "Import the portacabin sheet (wide format)", "",
            "Spreadsheets and text (*.xlsx *.xlsm *.csv *.txt);;All files (*)")
        if not f:
            return
        try:
            headers, rows = SO.read_file(f)
        except Exception as exc:  # noqa: BLE001
            W.error_box(self, f"Could not read that file.\n\n{exc}")
            return
        if not rows:
            W.error_box(self, "No data rows were found in that file.")
            return
        name, ok = _ask_name(self, "Material setup name for this sheet",
                             f"Imported Setup {_dt.date.today():%Y-%m-%d}")
        if not ok:
            return
        try:
            ins, sk, _sid = SO.import_wide_sheet(self.sdb, headers, rows, name)
        except Exception as exc:  # noqa: BLE001
            W.error_box(self, f"The import failed.\n\n{exc}")
            return
        self.refresh_all(); self.dataChanged.emit()
        W.info_box(self, f"{ins} portacabin(s) imported and a material setup "
                         f"'{name}' was created from the sheet columns."
                   + (f"\n{sk} row(s) skipped (blank / Total)." if sk else ""),
                   "Import complete")

    def download_template(self):
        cols, rows = SO.template_rows()
        f = D.export_excel(self.db, "Site Model Office Template", cols, rows,
                           Path(D.config.folder(SO.FOLDER)) /
                           "Site_Model_Office_Template.xlsx", totals=False)
        W.toast(self, f"Template saved: {f.name}")
        D.open_path(f)

    def export_matrix(self, kind: str):
        title, cols, rows = SO.matrix_report(self.sdb, self._filters())
        if not rows:
            W.error_box(self, "There is nothing on screen to export.")
            return
        if kind == "print":
            f = D.report_pdf(self.db, title, cols, rows)
            self.last_file = f
            D.print_file(self.db, f)
            W.toast(self, "Portacabin sheet sent to the printer.")
            return
        fn = {"pdf": D.report_pdf, "xlsx": D.export_excel, "csv": D.export_csv}[kind]
        self.last_file = fn(self.db, title, cols, rows)
        W.toast(self, f"Exported — {self.last_file.name}")
        D.open_path(self.last_file)

    # ----------------------------------------------------------------- setups
    def _setups_tab(self):
        page = QWidget(); v = QVBoxLayout(page); v.setSpacing(8)
        v.addWidget(QLabel(
            "A <b>material setup</b> is the list of material needed to prepare a "
            "portacabin. It becomes the columns of the sheet and the quantity "
            "grid on every cabin. Create as many setups as you need — one per "
            "cabin type, project or client."))
        act = QHBoxLayout()
        act.addWidget(W.button("➕  New Setup", "Primary", self.new_setup))
        act.addWidget(W.button("✏  Edit Setup", slot=self.edit_setup))
        act.addWidget(W.button("🗑  Delete Setup", slot=self.delete_setup))
        act.addStretch(1)
        v.addLayout(act)
        self.t_setups = W.DataTable()
        self.t_setups.doubleClicked.connect(self.edit_setup)
        v.addWidget(self.t_setups, 1)
        v.addWidget(QLabel("<b>Materials in the selected setup:</b>"))
        self.t_setup_items = W.DataTable(); self.t_setup_items.setMaximumHeight(220)
        v.addWidget(self.t_setup_items)
        self.t_setups.itemSelectionChanged.connect(self._show_setup_items)
        return page

    def reload_setups(self):
        self.setups = SO.list_setups(self.sdb)
        rows = []
        for s in self.setups:
            mats = SO.setup_materials(self.sdb, s["id"])
            used = int(self.sdb.scalar(
                "SELECT COUNT(*) FROM cabins WHERE setup_id=?", (s["id"],), 0))
            rows.append([s["name"], len(mats), used,
                         "Yes" if s.get("description") else "",
                         s.get("description") or ""])
        self.t_setups.fill(["Setup Name", "Materials", "Cabins Using It",
                            "", "Description"], rows)
        self._show_setup_items()

    def _sel_setup(self):
        r = self.t_setups.currentRow()
        if r < 0 or r >= len(getattr(self, "setups", [])):
            return None
        name = self.t_setups.selected_row_values()
        return next((s for s in self.setups if name and s["name"] == name[0]), None)

    def _show_setup_items(self):
        s = self._sel_setup()
        mats = SO.setup_materials(self.sdb, s["id"]) if s else []
        self.t_setup_items.fill(["#", "Material"],
                                [[i + 1, m] for i, m in enumerate(mats)])

    def new_setup(self):
        if SetupDialog(self.sdb, parent=self).exec() == QDialog.Accepted:
            self.refresh_all(); self.dataChanged.emit()

    def edit_setup(self):
        s = self._sel_setup()
        if not s:
            W.error_box(self, "Select a setup first.")
            return
        if SetupDialog(self.sdb, int(s["id"]), self).exec() == QDialog.Accepted:
            self.refresh_all(); self.dataChanged.emit()

    def delete_setup(self):
        s = self._sel_setup()
        if s and W.confirm(self, f"Delete setup '{s['name']}'?\n\nCabins keep "
                                 "their fitted material; only the template goes."):
            SO.delete_setup(self.sdb, int(s["id"]))
            self.refresh_all(); self.dataChanged.emit()

    # --------------------------------------------------------------- dispatch
    def _dispatch_tab(self):
        page = QWidget(); v = QVBoxLayout(page); v.setSpacing(8)
        v.addWidget(QLabel(
            "<b>Dispatch &amp; movements</b> — every cabin sent to a site, moved "
            "or returned, with site, date and receiver. Send from the Register "
            "tab (🚚 Send to Site) and the full track appears here."))
        act = QHBoxLayout()
        act.addWidget(W.button("📊  Excel", slot=lambda: self.export_dispatch("xlsx")))
        act.addWidget(W.button("📄  PDF", slot=lambda: self.export_dispatch("pdf")))
        act.addWidget(W.button("🧾  CSV", slot=lambda: self.export_dispatch("csv")))
        act.addWidget(W.button("🖨  Print", slot=lambda: self.export_dispatch("print")))
        act.addStretch(1)
        v.addLayout(act)
        self.t_sent = W.DataTable()
        v.addWidget(QLabel("<b>Cabins sent to / at sites</b>"))
        v.addWidget(self.t_sent, 1)
        v.addWidget(QLabel("<b>Full movement track</b>"))
        self.t_moves = W.DataTable()
        v.addWidget(self.t_moves, 1)
        return page

    def reload_dispatch(self):
        _t, cols, rows = SO.dispatch_report(self.sdb, self._filters())
        self.t_sent.fill(cols, rows)
        _t2, cols2, rows2 = SO.movements_report(self.sdb)
        self.t_moves.fill(cols2, rows2)

    def export_dispatch(self, kind: str):
        title, cols, rows = SO.dispatch_report(self.sdb, self._filters())
        if not rows:
            W.error_box(self, "No dispatched cabins to export yet.")
            return
        self._export(title, cols, rows, kind)

    # ----------------------------------------------------------------- import
    def _import_tab(self):
        page = QWidget(); v = QVBoxLayout(page); v.setSpacing(8)
        v.addWidget(QLabel(
            "Import the <b>wide portacabin sheet</b> — the same layout as the "
            "site Excel: first column <b>Container Details</b>, then one column "
            "per material (Split AC 1 TON, Window AC, Stools, Chairs...), and "
            "Remarks last. AURCO creates a material setup from the columns and "
            "one cabin record per row, with sizes and unit counts read from "
            "the cabin name (e.g. '1 Managers office (12 MTR)')."))
        row = QHBoxLayout()
        row.addWidget(W.button("⬆  Import Excel / CSV...", "Primary",
                               self.import_sheet))
        row.addWidget(W.button("⬇  Download Template (screenshot format)",
                               slot=self.download_template))
        row.addWidget(W.button("🌟  Load Screenshot Example", slot=self.load_example))
        row.addStretch(1)
        v.addLayout(row)
        v.addWidget(QLabel("<b>Import history</b>"))
        self.t_hist = W.DataTable()
        v.addWidget(self.t_hist, 1)
        return page

    def reload_history(self):
        rows = [[r[0], r[1], r[2], r[3], r[4]] for r in self.sdb.query(
            "SELECT id, ts, source, rows, skipped FROM batches ORDER BY id DESC")]
        self.t_hist.fill(["Batch", "When", "Source", "Imported", "Skipped"], rows)

    # ---------------------------------------------------------------- reports
    def _reports_tab(self):
        page = QWidget(); v = QVBoxLayout(page); v.setSpacing(8)
        row = QHBoxLayout()
        self.r_name = W.combo(SO.REPORT_LIST, editable=False)
        row.addWidget(QLabel("Report")); row.addWidget(self.r_name, 1)
        row.addWidget(W.button("▶  Run", "Primary", self.run_report))
        row.addWidget(W.button("📊  Excel", slot=lambda: self.export_report("xlsx")))
        row.addWidget(W.button("📄  PDF", slot=lambda: self.export_report("pdf")))
        row.addWidget(W.button("🧾  CSV", slot=lambda: self.export_report("csv")))
        row.addWidget(W.button("🖨  Print", slot=lambda: self.export_report("print")))
        v.addLayout(row)
        self.t_rep = W.DataTable()
        v.addWidget(self.t_rep, 1)
        return page

    def run_report(self):
        title, cols, rows = SO.build_report(self.sdb, self.r_name.currentText(),
                                            self._filters())
        self.rep_title, self.rep_cols, self.rep_rows = title, cols, rows
        self.t_rep.fill(cols, rows)

    def export_report(self, kind: str):
        self.run_report()
        self._export(self.rep_title, self.rep_cols, self.rep_rows, kind)

    def _export(self, title, cols, rows, kind):
        if kind == "print":
            f = D.report_pdf(self.db, title, cols, rows)
            self.last_file = f
            D.print_file(self.db, f)
            W.toast(self, "Sent to the printer.")
            return
        fn = {"pdf": D.report_pdf, "xlsx": D.export_excel, "csv": D.export_csv}[kind]
        self.last_file = fn(self.db, title, cols, rows)
        W.toast(self, f"Exported — {self.last_file.name}")
        D.open_path(self.last_file)

    # ------------------------------------------------------------------ misc
    def refresh_all(self):
        self.sdb.current_user = getattr(self.db, "current_user", "admin") or "admin"
        self.reload_dashboard()
        self.reload_register()
        self.reload_setups()
        self.reload_dispatch()
        self.reload_history()


def _ask_name(parent, label: str, default: str):
    from PySide6.QtWidgets import QInputDialog
    return QInputDialog.getText(parent, "Site Model Office", label, text=default)
