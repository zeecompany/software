# AURCO Inventory Manager v2.28.27

## Material Requests: receive stock directly
In **Requests & Preparation**, select one or more linked request lines and click **Receive Stock**. Enter the actual quantities received, optionally unit costs, supplier, warehouse and recipient, then confirm. A finalized Goods Receipt is posted to the normal stock ledger, with the request number in its remarks and reference by default; zero quantities are skipped. Unknown lines must first be linked or added to the Item Master. Receiving does not automatically prepare or deliver materials: review the refreshed availability and prepare/process when ready. Existing documents and stock-reversal workflows remain available.

## Delivery and ready-list improvements
- Selecting a ready line now uses its unique request-line ID, avoiding accidental selection of other lines with the same item code on the same request.
- A warning asks for confirmation before combining different projects/sites into one Delivery Note. Individual PR references remain on their respective lines.
- The user guide and in-app manual explain the workflow.
- Pin pypdf below version 7 because version 7 removed an API used by existing PDF annotation tools.

Tests: 1,457 checks passed, including receipt validation, ledger posting, no automatic delivery, and selection of duplicate item-code lines.
