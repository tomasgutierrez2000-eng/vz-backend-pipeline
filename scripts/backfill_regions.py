#!/usr/bin/env python3
"""
Backfill region for businesses that have region=NULL or region='unknown'.

Run from the repo root after any active scrape has finished:
    python3 scripts/backfill_regions.py

Optional: pass a custom DB path as the first argument:
    python3 scripts/backfill_regions.py /path/to/vz_pipeline.db
"""
import sqlite3
import sys
from pathlib import Path

# Allow running from repo root without installing the package
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.scraping.normalizer import assign_region

DB_DEFAULT = Path(__file__).parent.parent / "vz_pipeline.db"


def main():
    db_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DB_DEFAULT
    if not db_path.exists():
        print(f"DB not found: {db_path}")
        sys.exit(1)

    conn = sqlite3.connect(str(db_path), timeout=30)
    c = conn.cursor()

    c.execute(
        "SELECT id, latitude, longitude, city, address "
        "FROM businesses WHERE region IS NULL OR region = 'unknown'"
    )
    rows = c.fetchall()
    print(f"Businesses to backfill: {len(rows)}")

    updated = 0
    no_match = 0
    for id_, lat, lon, city, address in rows:
        region = assign_region(lat, lon, city, address)
        if region:
            c.execute("UPDATE businesses SET region=? WHERE id=?", (region, id_))
            updated += 1
        else:
            no_match += 1

    conn.commit()
    print(f"Updated:   {updated}")
    print(f"No match:  {no_match} (kept as NULL)")

    print("\nRegion distribution after backfill:")
    c.execute(
        "SELECT COALESCE(region, '(null)'), count(*) "
        "FROM businesses GROUP BY region ORDER BY count(*) DESC"
    )
    for region, count in c.fetchall():
        print(f"  {region}: {count}")

    conn.close()


if __name__ == "__main__":
    main()
