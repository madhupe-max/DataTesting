from __future__ import annotations

import argparse
import csv
import random
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

SEED_URL = "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/master/data/constituents.csv"
FALLBACK_TICKERS = [
    "AAPL",
    "MSFT",
    "AMZN",
    "GOOGL",
    "META",
    "NVDA",
    "TSLA",
    "JPM",
    "V",
    "JNJ",
]


def fetch_tickers(url: str, cache_file: Path) -> list[str]:
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(url, timeout=15) as response:
            text = response.read().decode("utf-8")
        cache_file.write_text(text, encoding="utf-8")
    except Exception:
        if cache_file.exists():
            text = cache_file.read_text(encoding="utf-8")
        else:
            return FALLBACK_TICKERS

    rows = list(csv.DictReader(text.splitlines()))
    tickers = sorted({(row.get("Symbol") or "").strip() for row in rows if row.get("Symbol")})
    return tickers or FALLBACK_TICKERS


def random_row(idx: int, tickers: list[str], start_date: datetime) -> list[str]:
    account_id = f"ACC{idx % 350000:07d}"
    trade_date = (start_date + timedelta(days=(idx % 30))).strftime("%Y-%m-%d")
    symbol = random.choice(tickers)
    side = "BUY" if random.random() < 0.5 else "SELL"
    quantity = random.randint(1, 5000)
    price = round(random.uniform(5.0, 850.0), 2)
    market_value = round(quantity * price, 2)
    cash_available = round(random.uniform(1000, 500000), 2)
    margin_used = round(random.uniform(0, 200000), 2)
    daily_pnl = round(random.uniform(-25000, 25000), 2)
    open_positions = random.randint(0, 120)
    risk_score = round(random.uniform(0.0, 1.0), 4)
    status = random.choice(["ACTIVE", "ACTIVE", "ACTIVE", "SUSPENDED", "CLOSED"])

    return [
        account_id,
        trade_date,
        symbol,
        side,
        str(quantity),
        f"{price:.2f}",
        f"{market_value:.2f}",
        f"{cash_available:.2f}",
        f"{margin_used:.2f}",
        f"{daily_pnl:.2f}",
        str(open_positions),
        f"{risk_score:.4f}",
        status,
    ]


def build_source_feed(source_file: Path, tickers: list[str], min_size_mb: int, rng_seed: int) -> int:
    random.seed(rng_seed)
    source_file.parent.mkdir(parents=True, exist_ok=True)
    min_bytes = min_size_mb * 1024 * 1024

    header = [
        "account_id",
        "trade_date",
        "symbol",
        "side",
        "quantity",
        "price",
        "market_value",
        "cash_available",
        "margin_used",
        "daily_pnl",
        "open_positions",
        "risk_score",
        "status",
    ]

    start_date = datetime(2026, 1, 1)
    rows = 0
    with source_file.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        while f.tell() < min_bytes:
            writer.writerow(random_row(rows, tickers, start_date))
            rows += 1

    return rows


def build_target_feed(source_file: Path, target_file: Path, rng_seed: int, change_rate: float = 0.01) -> dict[str, int]:
    random.seed(rng_seed + 1)
    target_file.parent.mkdir(parents=True, exist_ok=True)

    modified = 0
    dropped = 0
    added = 0

    with source_file.open("r", newline="", encoding="utf-8") as src, target_file.open(
        "w", newline="", encoding="utf-8"
    ) as tgt:
        reader = csv.DictReader(src)
        fieldnames = reader.fieldnames or []
        writer = csv.DictWriter(tgt, fieldnames=fieldnames)
        writer.writeheader()

        for row in reader:
            r = random.random()

            # Small percent of rows are dropped to mimic missing records.
            if r < change_rate / 3:
                dropped += 1
                continue

            # Small percent of rows are modified to mimic data drift.
            if r < change_rate:
                row["cash_available"] = f"{max(0.0, float(row['cash_available']) * random.uniform(0.95, 1.08)):.2f}"
                row["daily_pnl"] = f"{float(row['daily_pnl']) + random.uniform(-500.0, 500.0):.2f}"
                row["status"] = random.choice(["ACTIVE", "SUSPENDED", "CLOSED"])
                modified += 1

            writer.writerow(row)

            # Occasionally add a near-duplicate/new key row to mimic inserts.
            if random.random() < (change_rate / 4):
                row2 = row.copy()
                row2["trade_date"] = "2026-02-15"
                row2["symbol"] = random.choice(["AAPL", "MSFT", "NVDA", "JPM"])
                writer.writerow(row2)
                added += 1

    return {"modified": modified, "dropped": dropped, "added": added}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate sample source/target trading account feed files.")
    parser.add_argument("--min-size-mb", type=int, default=100, help="Minimum size of source file in MB.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducible output.")
    parser.add_argument("--data-dir", default="data", help="Directory for feed files.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    data_dir = Path(args.data_dir)
    source_file = data_dir / "stock_accounts_source.csv"
    target_file = data_dir / "stock_accounts_target.csv"
    ticker_cache = data_dir / "sp500_constituents.csv"

    tickers = fetch_tickers(SEED_URL, ticker_cache)
    rows = build_source_feed(source_file, tickers, args.min_size_mb, args.seed)
    changes = build_target_feed(source_file, target_file, args.seed)

    source_size_mb = source_file.stat().st_size / (1024 * 1024)
    target_size_mb = target_file.stat().st_size / (1024 * 1024)

    print(f"Seed ticker list source: {SEED_URL}")
    print(f"Tickers loaded: {len(tickers)}")
    print(f"Source file: {source_file} ({source_size_mb:.2f} MB, rows={rows})")
    print(f"Target file: {target_file} ({target_size_mb:.2f} MB)")
    print(
        "Target changes summary: "
        f"modified={changes['modified']}, dropped={changes['dropped']}, added={changes['added']}"
    )


if __name__ == "__main__":
    main()
