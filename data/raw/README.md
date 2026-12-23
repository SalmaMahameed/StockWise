# Local source data

Place one copy of the supervisor-provided dataset files in this directory. Keep their original filenames, UTF-8 encoding, and contents. The original archive contains duplicate copies; do not import the same file twice.

The pipeline reads these 11 tables:

```text
suppliers.csv
stores.csv
products.csv
calendar.csv
promotions.csv
train_sales_until_2026_08_31.csv
student_inventory_history.csv
student_purchase_orders_history.csv
student_purchase_order_lines_history.csv
student_inventory_movements_history.csv
holdout_prediction_template.csv
```

The accompanying `DATA_DICTIONARY.csv`, `README_HE.md`, and `dataset_manifest.json` are local dataset documentation, not repository-authored files. Preserve their original language and contents. They are intentionally ignored by Git.

The supplied data are synthetic. Closed-holdout truth labels are not available. Do not rename `_he` source columns or replace blank holdout targets with invented labels.

Do not commit raw files. `.gitignore` is not a safeguard against manual browser uploads.
