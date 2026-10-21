# AURCO Inventory Manager v2.28.26 — Site Model Office

## New module: Site Model Office (Ctrl+Shift+S)
A separate module for preparing **portacabins (containers)** for sites, built
from the site sheet (Container Details × Split AC 1 TON, Split AC 1.5 TON,
Window AC, Stools, Chair without headrest, Chair with Headrest, Tables,
Side tables, Meeting Room Table, Visitors chairs, Remarks). Its own database
under `Site Model Office/`; no stock effect.

- **Material Setups** — the editable material list needed to prepare a cabin.
  The screenshot list is seeded as the *Standard Portacabin Setup*; materials
  can be added / renamed / removed, and unlimited other setups can be created
  for other cabin types, projects or clients. A setup becomes the columns of
  the sheet and the quantity grid on every cabin.
- **Portacabin Register** — how many cabins were made and how many sent:
  cabin no. (auto SMO-YYYY-…), Container Details, units, size (06/12 MTR,
  read automatically from the name), purpose, status (In Preparation, Ready,
  In Stock, Sent to Site, At Site, Under Maintenance, Returned, Disposed),
  current site, project, built date, sent date, received by, prepared by,
  remarks and the material fitted in each cabin. Duplicate, edit and
  **Send to Site** (site + date + receiver) are built in.
- **Pictures** — attach photos per cabin; filed under
  `Site Model Office/Photos/<cabin no>/` and shown on the cabin form.
- **Dispatch & Movements** — every creation, send, move and return with
  site, date and person, plus the list of cabins currently sent/at sites.
- **Dashboard** — portacabins made, ready/in stock, sent, at site, in
  preparation, sites served, material fitted totals, breakdowns by status,
  size, site and material, and recent movements.
- **Import / Export (Excel, PDF, CSV, Print)** — the register is the wide
  sheet itself with a Total row. Import reads the same wide Excel/CSV sheet
  back (columns become a material setup, each row becomes a cabin, sizes and
  unit counts read from the cabin name). A template in the screenshot format
  and **Load Screenshot Example** (the six reference cabins with their exact
  quantities, Totals verified: Split AC 1 TON 4, Stools 50, Window AC 4,
  Visitors chairs 4) are included. Reports: material matrix, cabin register,
  material summary, cabins sent to sites, movement/dispatch track.

Docs: in-app manual + `docs/USER_GUIDE.md` §3h. Tests: **ALL 1450 CHECKS
PASSED** (19 new checks for this module).
