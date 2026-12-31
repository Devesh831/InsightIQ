import argparse
import logging

from app.etl.pipeline import run_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="Load named table CSVs into InsightIQ")
    parser.add_argument("source_dir", help="folder containing customers.csv, products.csv, etc.")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()
    logging.basicConfig(level=args.log_level.upper())
    print(run_pipeline(args.source_dir))


if __name__ == "__main__":
    main()
