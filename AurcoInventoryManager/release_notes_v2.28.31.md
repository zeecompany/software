# AURCO Inventory Manager v2.28.31

## Material Request portrait PDF: legend colors on item names
Material Request check and saved-request PDFs now use one item table instead of separate item-detail sections. Item names and their backgrounds follow the same availability legend: green (Full Available), amber (Partial Available), red (Not Available), and purple (Item Not Found). The status is also printed as text for grayscale printing and accessibility. Other item fields are kept as labeled details beneath their corresponding item name; core quantities stay in columns. Long lists can continue across portrait A4 pages without repeating a second section. The existing DN attachment labels remain unchanged.

Tests: ALL 1,490 CHECKS PASSED, including all four foreground/background color pairs, correct per-item status, preservation of extra details, single-table PDF text, A4 dimensions and page bounds, and attachment regressions.
