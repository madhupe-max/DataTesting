# Data Feed Generation and Comparison

This project simulates a realistic stock-account feed migration scenario and validates source vs target data quality with pandas.

It has two core scripts:

1. `generate_feeds.py` creates large synthetic CSV feeds:
   - A source feed (`data/stock_accounts_source.csv`)
   - A target feed (`data/stock_accounts_target.csv`) derived from source with intentional drift
2. `compare_feeds.py` compares source and target feeds and writes reconciliation outputs into `output/`.

## Quick Start

Run this from project root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 generate_feeds.py --min-size-mb 100 --seed 42
python3 compare_feeds.py
```

Then open `output/comparison_report.txt` for the summary and the CSV files in `output/` for details.

## What This Project Is Useful For

- Data migration testing
- Feed reconciliation validation
- Data quality checks for changed, missing, and new records
- Generating deterministic synthetic test data at scale

## Project Structure

```text
.
├── compare_feeds.py
├── generate_feeds.py
├── requirements.txt
├── data/
│   ├── sp500_constituents.csv
│   ├── stock_accounts_source.csv
│   └── stock_accounts_target.csv
└── output/
    ├── changed_records.csv
    ├── comparison_report.txt
    ├── missing_in_target.csv
    └── new_in_target.csv
```

## Data Model

Both source and target feeds use these columns:

- `account_id`
- `trade_date`
- `symbol`
- `side`
- `quantity`
- `price`
- `market_value`
- `cash_available`
- `margin_used`
- `daily_pnl`
- `open_positions`
- `risk_score`
- `status`

Comparison key columns are:

- `account_id`
- `trade_date`
- `symbol`

## Prerequisites

- Python 3.9+
- pip

Dependency:

- `pandas>=2.2.0`

## Setup

From project root, create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Generate Sample Feeds

Default command (creates at least a 100 MB source file):

```bash
python3 generate_feeds.py
```

Useful options:

```bash
python3 generate_feeds.py --min-size-mb 200 --seed 42 --data-dir data
```

Arguments:

- `--min-size-mb` minimum source file size in MB (default: `100`)
- `--seed` random seed for reproducible output (default: `42`)
- `--data-dir` directory where generated files are written (default: `data`)

### How Feed Generation Works

- Ticker symbols are fetched from:
  - `https://raw.githubusercontent.com/datasets/s-and-p-500-companies/master/data/constituents.csv`
- If network fetch fails:
  - Uses cached `data/sp500_constituents.csv` if available
  - Falls back to a built-in ticker list otherwise
- Target feed simulates data drift using a small change rate:
  - Some source rows are dropped (missing records)
  - Some rows are modified (`cash_available`, `daily_pnl`, `status`)
  - Some additional rows are inserted (new records)

## Compare Source vs Target

Run comparison:

```bash
python3 compare_feeds.py
```

With explicit file paths:

```bash
python3 compare_feeds.py \
  --source data/stock_accounts_source.csv \
  --target data/stock_accounts_target.csv \
  --output-dir output
```

Arguments:

- `--source` source CSV path
- `--target` target CSV path
- `--output-dir` output directory for reconciliation artifacts

## Comparison Logic

The comparator performs:

1. Row and column profiling
2. Source/target schema difference checks
3. Duplicate key detection using (`account_id`, `trade_date`, `symbol`)
4. Outer-join classification into:
   - Missing in target
   - New in target
   - Matching keys on both sides
5. Per-column change counts for numeric and non-numeric fields
6. Numeric total delta summary (`target - source`)

Numeric comparisons are tolerance-based using absolute delta `> 1e-9`.

## Outputs

The comparator writes these files under `output/`:

- `comparison_report.txt`
  - Full summary report (counts, schema differences, column-level changes, numeric deltas)
- `changed_records.csv`
  - Rows where keys match but one or more compared columns differ
- `missing_in_target.csv`
  - Rows present only in source
- `new_in_target.csv`
  - Rows present only in target

## Typical Workflow

1. Generate or regenerate feeds
2. Run comparator
3. Review `output/comparison_report.txt`
4. Drill into detailed CSVs for root-cause analysis

## Reproducibility Tips

- Keep `--seed` fixed when validating repeatability
- Keep `--min-size-mb` fixed for benchmark consistency
- Version-control your scripts and output report snapshots when comparing logic changes

## Troubleshooting

- If `python` is not found, use `python3`
- If dependencies are missing, run:

```bash
pip install -r requirements.txt
```

- If ticker download fails, script will use cached data or fallback tickers automatically

## Future Enhancements (Optional)

- Add configurable tolerance thresholds per numeric column
- Add CLI option for target `change_rate`
- Add partitioned/chunked comparison for very large files
- Add automated tests for compare logic and report generation
