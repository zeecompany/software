# AURCO Inventory Manager v2.28.29

## Pictures on Delivery Notes from the picking list
When creating a Delivery Note from Ready to Deliver, add pictures/PDFs from files or paste an image or copied file from the clipboard. The dialog shows pending attachments and offers Clear. The DN stores each attachment in its document-specific folder and merges it into the official PDF when attachment merging is enabled in the DN layout. Cancelling removes managed staging copies without moving or deleting the user's original files. If attachment filing or PDF generation fails after the DN is posted, the operator is warned that stock was already deducted, preventing an accidental duplicate delivery.

## Readable actions on smaller screens
- Material Request action rows scroll horizontally instead of squeezing their many buttons.
- Application pages have scrollable viewports for smaller windows, shared action buttons retain their size hints and offer label/help tooltips, and the DN dialog scrolls vertically when needed.
- The internal line ID is omitted from picking-list PDF/Excel exports.

Tests: ALL 1,476 CHECKS PASSED, including file and clipboard attachments, merged PDF pages, cancellation/original-file safety, and scrollable controls.
