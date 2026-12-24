# AURCO Inventory Manager v2.28.30

## Portrait A4 Material Request PDFs
Material Request checks and saved-request PDFs now use portrait A4, including matching portrait letterhead and footer. Wide tables are divided into labeled sections with repeated line/item identifiers so all fields remain available without stretching beyond the paper. The existing availability wording and colors are retained. Internal line IDs are excluded from saved-request PDF and Excel output. User-entered item text with special characters is safely rendered.

## Delivery Note supporting documents
Clipboard-pasted items in the DN supporting-document list are displayed as **Attachment No. 1**, **Attachment No. 2**, etc., corresponding to their positions in the complete attachment list. The same label is used on appended image pages. Uploaded files retain their names. Labels are presentation-only: existing attachment files are not renamed or moved, preserving links. Regenerate existing Delivery Note PDFs to apply the updated labels.

Tests: ALL 1,485 CHECKS PASSED, including A4 portrait page dimensions and text bounds, multi-page/wide reports, status wording, original file preservation, and generated DN attachment labels.
