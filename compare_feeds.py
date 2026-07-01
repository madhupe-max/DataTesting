from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

KEY_COLS = ["account_id", "trade_date", "symbol"]
NUMERIC_COMPARE_COLS = [
    "quantity",
    "price",
    "market_value",
    "cash_available",
    "margin_used",
    "daily_pnl",
    "open_positions",
    "risk_score",
]
OTHER_COMPARE_COLS = ["side", "status"]


def _load_feed(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    for col in NUMERIC_COMPARE_COLS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def compare_feeds(source_path: Path, target_path: Path, output_dir: Path) -> dict[str, object]:
    output_dir.mkdir(parents=True, exist_ok=True)

    source = _load_feed(source_path)
    target = _load_feed(target_path)

    report: dict[str, object] = {}

    report["source_rows"] = int(len(source))
    report["target_rows"] = int(len(target))
    report["source_columns"] = list(source.columns)
    report["target_columns"] = list(target.columns)

    report["columns_only_in_source"] = sorted(set(source.columns) - set(target.columns))
    report["columns_only_in_target"] = sorted(set(target.columns) - set(source.columns))

    source_dupes = int(source.duplicated(subset=KEY_COLS, keep=False).sum())
    target_dupes = int(target.duplicated(subset=KEY_COLS, keep=False).sum())
    report["duplicate_key_rows_source"] = source_dupes
    report["duplicate_key_rows_target"] = target_dupes

    merged = source.merge(target, on=KEY_COLS, how="outer", suffixes=("_src", "_tgt"), indicator=True)

    source_only = merged[merged["_merge"] == "left_only"]
    target_only = merged[merged["_merge"] == "right_only"]
    both = merged[merged["_merge"] == "both"].copy()

    report["missing_in_target_count"] = int(len(source_only))
    report["new_in_target_count"] = int(len(target_only))

    changed_mask = pd.Series(False, index=both.index)
    changed_columns: dict[str, int] = {}

    for col in NUMERIC_COMPARE_COLS + OTHER_COMPARE_COLS:
        src_col = f"{col}_src"
        tgt_col = f"{col}_tgt"
        if src_col not in both.columns or tgt_col not in both.columns:
            continue

        diff = both[src_col] != both[tgt_col]
        if col in NUMERIC_COMPARE_COLS:
            diff = (both[src_col].fillna(-99999999.0) - both[tgt_col].fillna(-99999999.0)).abs() > 1e-9

        changed_columns[col] = int(diff.sum())
        changed_mask = changed_mask | diff

    changed = both.loc[changed_mask].copy()

    report["changed_matching_keys_count"] = int(len(changed))
    report["changed_columns_counts"] = changed_columns

    for col in NUMERIC_COMPARE_COLS:
        src_col = f"{col}_src"
        tgt_col = f"{col}_tgt"
        if src_col in both.columns and tgt_col in both.columns:
            report[f"sum_delta_{col}"] = float((both[tgt_col].fillna(0) - both[src_col].fillna(0)).sum())

    changed_out = output_dir / "changed_records.csv"
    missing_out = output_dir / "missing_in_target.csv"
    new_out = output_dir / "new_in_target.csv"

    changed.to_csv(changed_out, index=False)
    source_only.to_csv(missing_out, index=False)
    target_only.to_csv(new_out, index=False)

    report_file = output_dir / "comparison_report.txt"
    with report_file.open("w", encoding="utf-8") as f:
        f.write("Pandas Feed Comparison Report\n")
        f.write("=" * 40 + "\n")
        f.write(f"Source: {source_path}\n")
        f.write(f"Target: {target_path}\n\n")
        f.write(f"Source rows: {report['source_rows']}\n")
        f.write(f"Target rows: {report['target_rows']}\n")
        f.write(f"Duplicate key rows (source): {report['duplicate_key_rows_source']}\n")
        f.write(f"Duplicate key rows (target): {report['duplicate_key_rows_target']}\n")
        f.write(f"Missing in target: {report['missing_in_target_count']}\n")
        f.write(f"New in target: {report['new_in_target_count']}\n")
        f.write(f"Changed matching keys: {report['changed_matching_keys_count']}\n")
        f.write(f"Columns only in source: {report['columns_only_in_source']}\n")
        f.write(f"Columns only in target: {report['columns_only_in_target']}\n\n")

        f.write("Changed column counts:\n")
        for col, count in changed_columns.items():
            f.write(f"  - {col}: {count}\n")

        f.write("\nNumeric total deltas (target - source):\n")
        for col in NUMERIC_COMPARE_COLS:
            key = f"sum_delta_{col}"
            if key in report:
                f.write(f"  - {col}: {report[key]:.4f}\n")

        f.write("\nOutput files:\n")
        f.write(f"  - {changed_out}\n")
        f.write(f"  - {missing_out}\n")
        f.write(f"  - {new_out}\n")

    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare two stock account feed CSVs with pandas.")
    parser.add_argument("--source", default="data/stock_accounts_source.csv", help="Path to source CSV.")
    parser.add_argument("--target", default="data/stock_accounts_target.csv", help="Path to target CSV.")
    parser.add_argument("--output-dir", default="output", help="Directory for comparison output files.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    report = compare_feeds(Path(args.source), Path(args.target), Path(args.output_dir))

    print("Comparison complete")
    print(f"Source rows: {report['source_rows']}")
    print(f"Target rows: {report['target_rows']}")
    print(f"Missing in target: {report['missing_in_target_count']}")
    print(f"New in target: {report['new_in_target_count']}")
    print(f"Changed matching keys: {report['changed_matching_keys_count']}")
    print("See output/comparison_report.txt for full details.")


if __name__ == "__main__":
    main()
