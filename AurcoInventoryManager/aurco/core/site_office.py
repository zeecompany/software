"""SITE MODEL OFFICE — portacabin (container) preparation & dispatch register.

Purpose
=======
Preparing a portacabin / site container needs a fixed set of material —
ACs, chairs, tables, stools and so on — as in the site sheet:

    Container Details | Split AC 1 TON | Split AC 1.5 TON | Window AC |
    Stools | Chair without headrest | Chair with Headrest | Tables |
    Side tables | Meeting Room Table | Visitors chairs | Remarks

This module keeps, in its own SQLite file (no stock effect):

  · **Material setups (templates)** — the editable material list used to
    prepare a cabin. The screenshot list is seeded, and any other list
    can be created ("also for others material list we can set
    accordingly") — add / rename / remove materials at any time.
  · **Portacabin register** — how many cabins were made, their size
    (06 MTR / 12 MTR ...), purpose, status, current site, the material
    fitted in each one (the wide matrix of the sheet), build date,
    dispatch date, receiver and remarks.
  · **Dispatch / movement track** — every send / move / return with
    site, date and person.
  · **Pictures** — photos of each cabin, filed under the module folder.
  · **Dashboard + import / export** — Excel / PDF / CSV / print of the
    wide matrix, the cabin register, material summary and dispatches.
    The wide Excel sheet itself can be imported back (the screenshot
    format), creating cabins + materials automatically.
"""
from __future__ import annotations

import csv
import datetime as _dt
import io
import re
import shutil
import sqlite3
from pathlib import Path
from typing import Any, Sequence

from . import config

FOLDER = "Site Model Office"
DB_NAME = "site_office.db"
SCHEMA_VERSION = 1

STATUSES = ["In Preparation", "Ready", "In Stock", "Sent to Site", "At Site",
            "Under Maintenance", "Returned", "Disposed"]
ST_PREP, ST_READY, ST_STOCK = STATUSES[0], STATUSES[1], STATUSES[2]
ST_SENT, ST_AT_SITE = STATUSES[3], STATUSES[4]
SIZES = ["06 MTR", "12 MTR", "09 MTR", "03 MTR", "Custom"]

DEFAULT_SETUP = "Standard Portacabin Setup"
DEFAULT_MATERIALS = [
    "Split AC 1 TON", "Split AC 1.5 TON", "Window AC", "Stools",
    "Chair without headrest", "Chair with Headrest", "Tables", "Side tables",
    "Meeting Room Table", "Visitors chairs",
]

# The user's own sheet (screenshot) as ready-to-load example cabins.
EXAMPLE_CABINS: list[tuple[str, dict[str, float]]] = [
    ("1 Managers office (12 MTR)", {"Split AC 1 TON": 2, "Split AC 1.5 TON": 1,
     "Chair without headrest": 6, "Chair with Headrest": 2, "Tables": 2,
     "Side tables": 2, "Meeting Room Table": 1, "Visitors chairs": 4}),
    ("1 Staff office (12 MTR)", {"Split AC 1 TON": 2, "Chair without headrest": 12}),
    ("1 Staff Mess Hall (06 MTR)", {"Window AC": 1}),
    ("1 Labor Mess Hall (12 MTR)", {"Window AC": 2, "Stools": 50}),
    ("1 Store (12 MTR)", {"Window AC": 1, "Chair without headrest": 1, "Tables": 1}),
    ("2 Toilets (06 MTR)", {}),
]

CABIN_FIELDS = [
    ("cabin_no", "Cabin No."), ("name", "Container Details"), ("units", "Units"),
    ("size_text", "Size"), ("purpose", "Purpose / Type"), ("status", "Status"),
    ("current_site", "Current Site"), ("project", "Project"),
    ("built_date", "Built / Prepared Date"), ("sent_date", "Sent Date"),
    ("received_by", "Received By"), ("prepared_by", "Prepared By"),
    ("remarks", "Remarks"),
]
LABELS = dict(CABIN_FIELDS)

DDL = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS setups (
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE,
    description TEXT DEFAULT '', is_default INTEGER DEFAULT 0,
    created_at TEXT DEFAULT (datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS setup_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    setup_id INTEGER NOT NULL REFERENCES setups(id) ON DELETE CASCADE,
    material TEXT NOT NULL, sort INTEGER DEFAULT 0,
    UNIQUE(setup_id, material));
CREATE TABLE IF NOT EXISTS cabins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cabin_no TEXT NOT NULL UNIQUE, name TEXT NOT NULL DEFAULT '',
    units REAL NOT NULL DEFAULT 1, setup_id INTEGER,
    size_text TEXT DEFAULT '', purpose TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'In Preparation',
    current_site TEXT DEFAULT '', project TEXT DEFAULT '',
    built_date TEXT DEFAULT '', sent_date TEXT DEFAULT '',
    received_by TEXT DEFAULT '', prepared_by TEXT DEFAULT '',
    remarks TEXT DEFAULT '', batch_id INTEGER,
    created_by TEXT DEFAULT '',
    created_at TEXT DEFAULT (datetime('now','localtime')),
    updated_at TEXT DEFAULT (datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS cabin_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cabin_id INTEGER NOT NULL REFERENCES cabins(id) ON DELETE CASCADE,
    material TEXT NOT NULL, qty REAL NOT NULL DEFAULT 0,
    UNIQUE(cabin_id, material));
CREATE TABLE IF NOT EXISTS movements (
    id INTEGER PRIMARY KEY AUTOINCREMENT, cabin_id INTEGER,
    cabin_no TEXT DEFAULT '', action TEXT DEFAULT '',
    from_site TEXT DEFAULT '', to_site TEXT DEFAULT '',
    move_date TEXT DEFAULT '', person TEXT DEFAULT '', remarks TEXT DEFAULT '',
    created_by TEXT DEFAULT '',
    created_at TEXT DEFAULT (datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS photos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cabin_id INTEGER NOT NULL REFERENCES cabins(id) ON DELETE CASCADE,
    path TEXT DEFAULT '', caption TEXT DEFAULT '',
    added_at TEXT DEFAULT (datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT DEFAULT (datetime('now','localtime')), source TEXT DEFAULT '',
    rows INTEGER DEFAULT 0, skipped INTEGER DEFAULT 0, username TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT DEFAULT (datetime('now','localtime')), username TEXT DEFAULT '',
    action TEXT NOT NULL, entity TEXT DEFAULT '', entity_id TEXT DEFAULT '',
    details TEXT DEFAULT '');
"""


def today() -> str:
    return _dt.date.today().isoformat()


def db_path() -> Path:
    return config.folder(FOLDER) / DB_NAME


def photos_root() -> Path:
    p = config.folder(FOLDER) / "Photos"
    p.mkdir(parents=True, exist_ok=True)
    return p


def to_float(v: Any) -> float:
    if v in (None, ""):
        return 0.0
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    t = str(v).strip().lower()
    if t in ("-", "nil", "none", "n/a", "na"):
        return 0.0
    try:
        return float(re.sub(r"[^\d.\-]", "", t) or 0)
    except ValueError:
        return 0.0


def size_from_name(name: str) -> str:
    m = re.search(r"\(?\b(06|6|12|09|9|03|3)\s*MTR\b\)?", str(name or ""), re.I)
    if not m:
        return ""
    n = int(m.group(1))
    return f"{n:02d} MTR"


def units_from_name(name: str) -> float:
    m = re.match(r"\s*(\d+(?:\.\d+)?)\s+", str(name or ""))
    return float(m.group(1)) if m else 1.0


class SiteOfficeDB:
    def __init__(self, path: str | Path | None = None, current_user: str = "admin"):
        self.path = Path(path or db_path())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.current_user = current_user or "admin"
        self.conn.executescript(DDL)
        self.conn.commit()
        self.set_setting("schema_version", str(SCHEMA_VERSION))
        ensure_default_setup(self)

    def close(self):
        self.conn.close()

    def execute(self, sql, params=()):
        return self.conn.execute(sql, params)

    def query(self, sql, params=()) -> list[sqlite3.Row]:
        return list(self.conn.execute(sql, params))

    def one(self, sql, params=()):
        return self.conn.execute(sql, params).fetchone()

    def scalar(self, sql, params=(), default=0):
        r = self.one(sql, params)
        return r[0] if r else default

    def commit(self):
        self.conn.commit()

    def set_setting(self, key, value):
        self.execute("INSERT INTO settings(key,value) VALUES(?,?) "
                     "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                     (key, str(value)))
        self.conn.commit()

    def get_setting(self, key, default=""):
        r = self.one("SELECT value FROM settings WHERE key=?", (key,))
        return str(r[0]) if r else default

    def audit(self, action, entity="", entity_id="", details=""):
        self.execute("INSERT INTO audit(username,action,entity,entity_id,details) "
                     "VALUES(?,?,?,?,?)",
                     (self.current_user, action, entity, entity_id, details))
        self.conn.commit()

    def next_cabin_no(self) -> str:
        year = _dt.date.today().year
        pref = f"SMO-{year}-"
        n = int(self.scalar("SELECT COUNT(*) FROM cabins WHERE cabin_no LIKE ?",
                            (pref + "%",), 0)) + 1
        while self.one("SELECT 1 FROM cabins WHERE cabin_no=?", (f"{pref}{n:04d}",)):
            n += 1
        return f"{pref}{n:04d}"


def get_db(current_user: str = "admin") -> SiteOfficeDB:
    return SiteOfficeDB(current_user=current_user)


# --------------------------------------------------------------------- setups
def ensure_default_setup(db: SiteOfficeDB) -> int:
    row = db.one("SELECT id FROM setups WHERE name=?", (DEFAULT_SETUP,))
    if row:
        return int(row[0])
    cur = db.execute("INSERT INTO setups(name,description,is_default) VALUES(?,?,1)",
                     (DEFAULT_SETUP, "Material list from the site portacabin sheet "
                      "(ACs, chairs, tables, stools...). Edit it any time."))
    sid = int(cur.lastrowid)
    for i, m in enumerate(DEFAULT_MATERIALS):
        db.execute("INSERT OR IGNORE INTO setup_items(setup_id,material,sort) "
                   "VALUES(?,?,?)", (sid, m, i))
    db.commit()
    return sid


def list_setups(db: SiteOfficeDB) -> list[dict]:
    return [dict(r) for r in db.query("SELECT * FROM setups ORDER BY is_default DESC, name")]


def get_setup(db: SiteOfficeDB, setup_id: int | None) -> dict | None:
    if setup_id:
        r = db.one("SELECT * FROM setups WHERE id=?", (setup_id,))
        if r:
            return dict(r)
    r = db.one("SELECT * FROM setups ORDER BY is_default DESC, id LIMIT 1")
    return dict(r) if r else None


def setup_materials(db: SiteOfficeDB, setup_id: int | None) -> list[str]:
    s = get_setup(db, setup_id)
    if not s:
        return list(DEFAULT_MATERIALS)
    return [str(r[0]) for r in db.query(
        "SELECT material FROM setup_items WHERE setup_id=? ORDER BY sort, material",
        (s["id"],))]


def all_materials(db: SiteOfficeDB) -> list[str]:
    """Every material used anywhere (setup lists + fitted cabin items)."""
    seen: list[str] = []
    for sid in [s["id"] for s in list_setups(db)]:
        for m in setup_materials(db, sid):
            if m not in seen:
                seen.append(m)
    for r in db.query("SELECT DISTINCT material FROM cabin_items ORDER BY material"):
        if str(r[0]) not in seen:
            seen.append(str(r[0]))
    return seen


def save_setup(db: SiteOfficeDB, name: str, materials: Sequence[str],
               setup_id: int | None = None, description: str = "") -> int:
    name = str(name or "").strip()
    if not name:
        raise ValueError("Setup name is required.")
    mats = [str(m).strip() for m in materials if str(m).strip()]
    if not mats:
        raise ValueError("Add at least one material to the list.")
    if setup_id:
        db.execute("UPDATE setups SET name=?, description=? WHERE id=?",
                   (name, description, setup_id))
        sid = int(setup_id)
        db.execute("DELETE FROM setup_items WHERE setup_id=?", (sid,))
    else:
        cur = db.execute("INSERT INTO setups(name,description) VALUES(?,?)",
                         (name, description))
        sid = int(cur.lastrowid)
    for i, m in enumerate(mats):
        db.execute("INSERT OR IGNORE INTO setup_items(setup_id,material,sort) "
                   "VALUES(?,?,?)", (sid, m, i))
    db.commit()
    db.audit("SETUP SAVED", "setup", str(sid), f"{name}: {len(mats)} materials")
    return sid


def delete_setup(db: SiteOfficeDB, setup_id: int) -> None:
    db.execute("DELETE FROM setup_items WHERE setup_id=?", (setup_id,))
    db.execute("DELETE FROM setups WHERE id=?", (setup_id,))
    db.commit()
    if not list_setups(db):
        ensure_default_setup(db)
    db.audit("SETUP DELETED", "setup", str(setup_id), "")


# --------------------------------------------------------------------- cabins
def save_cabin(db: SiteOfficeDB, data: dict, cabin_id: int | None = None,
               items: dict[str, float] | None = None) -> int:
    rec = dict(data)
    if not str(rec.get("name") or "").strip():
        raise ValueError("Container Details (cabin name) is required.")
    rec.setdefault("units", units_from_name(rec["name"]))
    rec["units"] = to_float(rec.get("units")) or 1.0
    if not rec.get("size_text"):
        rec["size_text"] = size_from_name(rec["name"])
    rec.setdefault("status", ST_PREP)
    if rec["status"] not in STATUSES:
        rec["status"] = ST_PREP
    cols = ["name", "units", "setup_id", "size_text", "purpose", "status",
            "current_site", "project", "built_date", "sent_date", "received_by",
            "prepared_by", "remarks", "batch_id"]
    if cabin_id:
        old = get_cabin(db, cabin_id) or {}
        sets = ", ".join(f"{c}=?" for c in cols)
        db.execute(f"UPDATE cabins SET {sets}, updated_at=datetime('now','localtime') "
                   "WHERE id=?", [rec.get(c, "") if c != "setup_id" else rec.get(c)
                                  for c in cols] + [cabin_id])
        cid = int(cabin_id)
        if old.get("current_site") != rec.get("current_site") and rec.get("current_site"):
            add_movement(db, cid, old.get("cabin_no", ""), "Moved",
                         old.get("current_site", ""), rec.get("current_site", ""),
                         rec.get("sent_date") or today(), rec.get("received_by", ""),
                         "Site changed on cabin edit")
        db.audit("EDITED", "cabin", str(cid), rec.get("name", ""))
    else:
        rec.setdefault("cabin_no", db.next_cabin_no())
        rec.setdefault("created_by", db.current_user)
        all_cols = ["cabin_no"] + cols + ["created_by"]
        vals = [rec.get(c, "") for c in all_cols]
        cur = db.execute(f"INSERT INTO cabins({','.join(all_cols)}) "
                         f"VALUES({','.join('?' * len(all_cols))})", vals)
        cid = int(cur.lastrowid)
        db.audit("CREATED", "cabin", str(cid), f"{rec['cabin_no']} {rec['name']}")
        add_movement(db, cid, rec["cabin_no"], "Created / Prepared", "",
                     rec.get("current_site", ""), rec.get("built_date") or today(),
                     rec.get("prepared_by", ""), "", commit=False)
    if items is not None:
        db.execute("DELETE FROM cabin_items WHERE cabin_id=?", (cid,))
        for mat, qty in items.items():
            q = to_float(qty)
            if str(mat).strip() and q:
                db.execute("INSERT OR REPLACE INTO cabin_items(cabin_id,material,qty) "
                           "VALUES(?,?,?)", (cid, str(mat).strip(), q))
    db.commit()
    return cid


def get_cabin(db: SiteOfficeDB, cabin_id: int | None) -> dict | None:
    if not cabin_id:
        return None
    r = db.one("SELECT * FROM cabins WHERE id=?", (cabin_id,))
    return dict(r) if r else None


def cabin_items(db: SiteOfficeDB, cabin_id: int) -> dict[str, float]:
    return {str(r[0]): float(r[1]) for r in db.query(
        "SELECT material, qty FROM cabin_items WHERE cabin_id=?", (cabin_id,))}


def delete_cabin(db: SiteOfficeDB, cabin_id: int) -> None:
    row = get_cabin(db, cabin_id)
    if not row:
        return
    for p in list_photos(db, cabin_id):
        _remove_photo_file(p["path"])
    db.execute("DELETE FROM photos WHERE cabin_id=?", (cabin_id,))
    db.execute("DELETE FROM cabin_items WHERE cabin_id=?", (cabin_id,))
    db.execute("DELETE FROM cabins WHERE id=?", (cabin_id,))
    db.commit()
    db.audit("DELETED", "cabin", str(cabin_id), row.get("cabin_no", ""))


def list_cabins(db: SiteOfficeDB, filters: dict | None = None) -> list[dict]:
    f = filters or {}
    sql = "SELECT * FROM cabins WHERE 1=1"
    args: list[Any] = []
    if f.get("text"):
        sql += (" AND (cabin_no LIKE ? OR name LIKE ? OR current_site LIKE ? "
                "OR project LIKE ? OR purpose LIKE ? OR received_by LIKE ?)")
        args += [f"%{f['text']}%"] * 6
    for key, col in (("status", "status"), ("size_text", "size_text"),
                     ("current_site", "current_site")):
        if f.get(key):
            sql += f" AND {col}=?"
            args.append(f[key])
    if f.get("date_from"):
        sql += " AND COALESCE(NULLIF(sent_date,''), built_date)>=?"
        args.append(f["date_from"])
    if f.get("date_to"):
        sql += " AND COALESCE(NULLIF(sent_date,''), built_date)<=?"
        args.append(f["date_to"])
    sql += " ORDER BY COALESCE(NULLIF(built_date,''),'') DESC, cabin_no"
    out = []
    for r in db.query(sql, args):
        d = dict(r)
        d["items"] = cabin_items(db, int(d["id"]))
        d["photo_count"] = int(db.scalar(
            "SELECT COUNT(*) FROM photos WHERE cabin_id=?", (d["id"],), 0))
        out.append(d)
    return out


def send_cabin(db: SiteOfficeDB, cabin_id: int, to_site: str, sent_date: str,
               received_by: str = "", remarks: str = "",
               status: str = ST_SENT) -> None:
    row = get_cabin(db, cabin_id)
    if not row:
        return
    db.execute("UPDATE cabins SET status=?, current_site=?, sent_date=?, "
               "received_by=?, updated_at=datetime('now','localtime') WHERE id=?",
               (status, to_site, sent_date or today(), received_by, cabin_id))
    db.commit()
    add_movement(db, cabin_id, row["cabin_no"], "Sent to Site",
                 row.get("current_site", ""), to_site, sent_date or today(),
                 received_by, remarks)
    db.audit("SENT", "cabin", str(cabin_id), f"{row['cabin_no']} -> {to_site}")


def add_movement(db: SiteOfficeDB, cabin_id: int, cabin_no: str, action: str,
                 from_site: str, to_site: str, move_date: str, person: str,
                 remarks: str, commit: bool = True) -> int:
    cur = db.execute(
        "INSERT INTO movements(cabin_id,cabin_no,action,from_site,to_site,move_date,"
        "person,remarks,created_by) VALUES(?,?,?,?,?,?,?,?,?)",
        (cabin_id, cabin_no, action, from_site, to_site, move_date, person,
         remarks, db.current_user))
    if commit:
        db.commit()
    return int(cur.lastrowid)


def list_movements(db: SiteOfficeDB, cabin_id: int | None = None,
                   limit: int = 300) -> list[dict]:
    if cabin_id:
        rows = db.query("SELECT * FROM movements WHERE cabin_id=? "
                        "ORDER BY move_date DESC, id DESC LIMIT ?", (cabin_id, limit))
    else:
        rows = db.query("SELECT * FROM movements ORDER BY move_date DESC, id DESC "
                        "LIMIT ?", (limit,))
    return [dict(r) for r in rows]


# --------------------------------------------------------------------- photos
def _remove_photo_file(path: str) -> None:
    try:
        p = Path(path)
        if path and p.exists() and config.folder(FOLDER) in p.parents:
            p.unlink()
    except OSError:
        pass


def add_photo(db: SiteOfficeDB, cabin_id: int, src: str | Path,
              caption: str = "") -> str:
    row = get_cabin(db, cabin_id)
    if not row:
        raise ValueError("Save the cabin first, then add pictures.")
    src = Path(src)
    if not src.exists():
        raise ValueError("That picture file was not found.")
    dest_dir = photos_root() / re.sub(r"[^\w\- ]+", "_", row["cabin_no"])
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"{_dt.datetime.now():%Y%m%d_%H%M%S}_{src.name}"
    shutil.copy2(src, dest)
    db.execute("INSERT INTO photos(cabin_id,path,caption) VALUES(?,?,?)",
               (cabin_id, str(dest), caption))
    db.commit()
    db.audit("PHOTO ADDED", "cabin", str(cabin_id), dest.name)
    return str(dest)


def list_photos(db: SiteOfficeDB, cabin_id: int) -> list[dict]:
    return [dict(r) for r in db.query(
        "SELECT * FROM photos WHERE cabin_id=? ORDER BY id", (cabin_id,))]


def delete_photo(db: SiteOfficeDB, photo_id: int) -> None:
    r = db.one("SELECT path FROM photos WHERE id=?", (photo_id,))
    if r:
        _remove_photo_file(str(r[0]))
    db.execute("DELETE FROM photos WHERE id=?", (photo_id,))
    db.commit()


# ------------------------------------------------------------------ dashboard
def dashboard_data(db: SiteOfficeDB, filters: dict | None = None) -> dict:
    cabins = list_cabins(db, filters)
    by_status: dict[str, float] = {}
    by_size: dict[str, float] = {}
    by_site: dict[str, float] = {}
    mat_totals: dict[str, float] = {}
    for c in cabins:
        u = float(c.get("units") or 1)
        by_status[c.get("status") or "—"] = by_status.get(c.get("status") or "—", 0) + u
        if c.get("size_text"):
            by_size[c["size_text"]] = by_size.get(c["size_text"], 0) + u
        if c.get("current_site"):
            by_site[c["current_site"]] = by_site.get(c["current_site"], 0) + u
        for m, q in (c.get("items") or {}).items():
            mat_totals[m] = mat_totals.get(m, 0) + float(q) * u
    return {
        "records": len(cabins), "cabins": cabins,
        "total_units": sum(float(c.get("units") or 1) for c in cabins),
        "ready_units": by_status.get(ST_READY, 0) + by_status.get(ST_STOCK, 0),
        "sent_units": by_status.get(ST_SENT, 0),
        "at_site_units": by_status.get(ST_AT_SITE, 0),
        "prep_units": by_status.get(ST_PREP, 0),
        "sites": len(by_site), "materials_used": len(mat_totals),
        "material_qty": sum(mat_totals.values()),
        "by_status": by_status, "by_size": by_size, "by_site": by_site,
        "material_totals": mat_totals,
        "recent_movements": list_movements(db, limit=12),
        "photos": int(db.scalar("SELECT COUNT(*) FROM photos", (), 0)),
    }


# -------------------------------------------------------------------- reports
def _fmt(v: Any) -> Any:
    if isinstance(v, float):
        return int(v) if v == int(v) else round(v, 2)
    return v if v not in (None, "") else ""


def matrix_report(db: SiteOfficeDB, filters: dict | None = None):
    """The wide sheet itself: Container Details x materials + Total row."""
    cabins = list_cabins(db, filters)
    mats = all_materials(db)
    cols = ["Cabin No.", "Container Details", "Units", "Size"] + mats + ["Remarks"]
    rows, totals = [], {m: 0.0 for m in mats}
    total_units = 0.0
    for c in cabins:
        u = float(c.get("units") or 1)
        total_units += u
        row = [c["cabin_no"], c["name"], _fmt(u), c.get("size_text") or ""]
        for m in mats:
            q = float((c.get("items") or {}).get(m, 0)) * u
            totals[m] += q
            row.append(_fmt(q) if q else "")
        row.append(c.get("remarks") or "")
        rows.append(row)
    if rows:
        rows.append(["", "Total", _fmt(total_units), ""] +
                    [_fmt(totals[m]) if totals[m] else "" for m in mats] + [""])
    return "Site Model Office — Portacabin Material Matrix", cols, rows


def cabins_report(db: SiteOfficeDB, filters: dict | None = None):
    cabins = list_cabins(db, filters)
    cols = [lbl for _k, lbl in CABIN_FIELDS] + ["Pictures"]
    rows = [[_fmt(c.get(k)) if k != "units" else _fmt(float(c.get(k) or 1))
             for k, _l in CABIN_FIELDS] + [c.get("photo_count", 0)] for c in cabins]
    return "Site Model Office — Portacabin Register", cols, rows


def material_summary_report(db: SiteOfficeDB, filters: dict | None = None):
    d = dashboard_data(db, filters)
    rows = [[m, _fmt(q)] for m, q in
            sorted(d["material_totals"].items(), key=lambda kv: -kv[1])]
    return "Site Model Office — Material Summary (all cabins)", \
        ["Material", "Total Qty Fitted"], rows


def dispatch_report(db: SiteOfficeDB, filters: dict | None = None):
    cabins = [c for c in list_cabins(db, filters)
              if c.get("status") in (ST_SENT, ST_AT_SITE) or c.get("sent_date")]
    cols = ["Cabin No.", "Container Details", "Units", "Size", "Status",
            "Sent to Site", "Project", "Sent Date", "Received By", "Remarks"]
    rows = [[c["cabin_no"], c["name"], _fmt(float(c.get("units") or 1)),
             c.get("size_text") or "", c.get("status") or "",
             c.get("current_site") or "", c.get("project") or "",
             c.get("sent_date") or "", c.get("received_by") or "",
             c.get("remarks") or ""] for c in cabins]
    return "Site Model Office — Cabins Sent to Sites", cols, rows


def movements_report(db: SiteOfficeDB):
    cols = ["Date", "Cabin No.", "Action", "From Site", "To Site", "Person", "Remarks"]
    rows = [[m.get("move_date") or "", m.get("cabin_no") or "", m.get("action") or "",
             m.get("from_site") or "", m.get("to_site") or "", m.get("person") or "",
             m.get("remarks") or ""] for m in list_movements(db, limit=1000)]
    return "Site Model Office — Movement / Dispatch Track", cols, rows


REPORT_BUILDERS = {
    "Portacabin Material Matrix (wide sheet)": matrix_report,
    "Portacabin Register": cabins_report,
    "Material Summary (all cabins)": material_summary_report,
    "Cabins Sent to Sites": dispatch_report,
    "Movement / Dispatch Track": movements_report,
}
REPORT_LIST = list(REPORT_BUILDERS)


def build_report(db: SiteOfficeDB, name: str, filters: dict | None = None):
    return REPORT_BUILDERS.get(name, matrix_report)(db, filters)


def distinct(db: SiteOfficeDB, field: str) -> list[str]:
    return [str(r[0]) for r in db.query(
        f"SELECT DISTINCT {field} FROM cabins WHERE COALESCE({field},'')<>'' "
        f"ORDER BY {field}")]


# --------------------------------------------------------------- import sheet
def read_file(path: str | Path) -> tuple[list[str], list[list]]:
    p = Path(path)
    if p.suffix.lower() in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        wb = load_workbook(str(p), read_only=True, data_only=True)
        ws = wb.active
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        wb.close()
    else:
        text = p.read_bytes().decode("utf-8-sig", errors="replace")
        rows = [r for r in csv.reader(io.StringIO(text))]
    rows = [r for r in rows if any(c not in (None, "") for c in r)]
    if not rows:
        return [], []
    headers = [str(h or "").strip() for h in rows[0]]
    return headers, rows[1:]


def template_rows():
    cols = ["Container Details"] + DEFAULT_MATERIALS + ["Remarks"]
    rows = []
    for name, items in EXAMPLE_CABINS:
        rows.append([name] + [items.get(m, "") if items.get(m) else ""
                              for m in DEFAULT_MATERIALS] + [""])
    totals = ["Total"] + [_fmt(sum(i.get(m, 0) * units_from_name(n)
                                    for n, i in EXAMPLE_CABINS)) or ""
                          for m in DEFAULT_MATERIALS] + [""]
    rows.append(totals)
    return cols, rows


def import_wide_sheet(db: SiteOfficeDB, headers: Sequence[str],
                      rows: Sequence[Sequence], setup_name: str = "",
                      username: str = "") -> tuple[int, int, int]:
    """Import the wide portacabin sheet (screenshot format).

    First column = Container Details, the middle columns become the
    material list of a setup, a column headed Remarks is kept as remarks.
    Returns (cabins_imported, skipped, setup_id).
    """
    headers = [str(h or "").strip() for h in headers]
    if not headers:
        raise ValueError("The sheet has no header row.")
    remark_idx = next((i for i, h in enumerate(headers)
                       if h.lower().startswith("remark")), None)
    mat_idx = [i for i in range(1, len(headers))
               if i != remark_idx and headers[i] and
               headers[i].lower() not in ("total",)]
    materials = [headers[i] for i in mat_idx]
    if not materials:
        raise ValueError("No material columns were found in the sheet.")
    setup_name = (setup_name or "").strip() or \
        f"Imported Setup {_dt.date.today():%Y-%m-%d}"
    existing = next((s for s in list_setups(db) if s["name"] == setup_name), None)
    sid = save_setup(db, setup_name, materials,
                     existing["id"] if existing else None,
                     "Imported from Excel sheet")
    cur = db.execute("INSERT INTO batches(source,username) VALUES(?,?)",
                     ("wide sheet import", username or db.current_user))
    batch = int(cur.lastrowid)
    db.commit()
    ins = sk = 0
    for r in rows:
        name = str(r[0] or "").strip() if r else ""
        if not name or name.lower() == "total":
            sk += 1
            continue
        items = {}
        for i in mat_idx:
            q = to_float(r[i]) if i < len(r) else 0.0
            if q:
                items[headers[i]] = q
        remarks = str(r[remark_idx] or "").strip() \
            if remark_idx is not None and remark_idx < len(r) else ""
        try:
            save_cabin(db, {"name": name, "setup_id": sid,
                            "units": units_from_name(name),
                            "size_text": size_from_name(name),
                            "status": ST_PREP, "built_date": today(),
                            "remarks": remarks, "batch_id": batch},
                       items=items)
            ins += 1
        except Exception:  # noqa: BLE001
            sk += 1
    db.execute("UPDATE batches SET rows=?, skipped=? WHERE id=?", (ins, sk, batch))
    db.commit()
    db.audit("IMPORTED", "sheet", str(batch), f"{ins} cabins, setup '{setup_name}'")
    return ins, sk, sid


def load_example(db: SiteOfficeDB) -> int:
    """Load the screenshot's seven cabins (safe to re-run: names skipped)."""
    sid = ensure_default_setup(db)
    have = {c["name"] for c in list_cabins(db)}
    n = 0
    for name, items in EXAMPLE_CABINS:
        if name in have:
            continue
        save_cabin(db, {"name": name, "setup_id": sid,
                        "units": units_from_name(name),
                        "size_text": size_from_name(name), "status": ST_PREP,
                        "built_date": today()}, items=dict(items))
        n += 1
    return n
