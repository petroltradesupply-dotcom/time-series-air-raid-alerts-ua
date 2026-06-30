"""End-to-end pipeline: download -> preprocess -> EDA -> evaluate/forecast.

Run from the repo root:  python src/run_pipeline.py
"""
import download_data
import build_spliced
import eda
import evaluate


def main():
    print("=== 1/4 download (Vadimkin history) ===")
    if not download_data.download():
        print("[pipeline] download unavailable -> using vendored sample fallback")
    print("\n=== 2/4 build spliced series (Vadimkin history + alerts.in.ua fresh month) ===")
    # splices the official fresh last month onto Vadimkin history; if no API pull
    # is present it falls back to pure Vadimkin, so the pipeline always runs.
    build_spliced.main()
    print("\n=== 3/4 EDA ===")
    eda.main()
    print("\n=== 4/4 evaluate + forecast (all 25 oblasts) ===")
    evaluate.evaluate()
    print("\nDone. See outputs/ for figures, metrics.csv and forecasts.csv.")


if __name__ == "__main__":
    main()
