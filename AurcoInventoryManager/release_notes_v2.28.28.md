# AURCO Inventory Manager v2.28.28

## Edit Available Stock in PR item details
In Material Requests → Requests & Preparation, double-click the **Available Stock** cell for a linked request item and enter the quantity available to that line. Give a reason and confirm the impact shown on the inventory balance. A normal, audited stock adjustment is posted, and the request availability is refreshed. This is a correction to the shared stock item, not a separate private PR balance; use **Receive Stock** to record newly received goods.

Existing reservations for other requests are preserved. A line's availability cannot be reduced below its own prepared quantity; unprepare it first if required. Changes require stock-adjustment permission, and stale edits are rejected if stock or reservations have changed. Unknown items must first be linked to the Item Master.

## Reservation correction
Partially Marked request lines now count as reserved, preventing the same prepared stock from being promised to another request. Cancelled lines no longer count as other lines' reservations within the same request.

Tests: ALL 1,466 CHECKS PASSED, including live field editing, adjustment ledger, invalid and stale input, and reservation safety.
