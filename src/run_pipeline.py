"""End-to-end pipeline: download -> preprocess -> EDA -> evaluate/forecast.

Run from the repo root:  python src/run_pipeline.py
"""
import download_data
import preprocess
import eda
import evaluate


def main():
    print("=== 1/4 download ===")
    if not download_data.download():
        print("[pipeline] download unavailable -> using vendored sample fallback")
    print("\n=== 2/4 preprocess ===")
    preprocess.preprocess()
    print("\n=== 3/4 EDA ===")
    eda.main()
    print("\n=== 4/4 evaluate + forecast ===")
    evaluate.evaluate()
    print("\nDone. See outputs/ for figures, metrics.csv and forecasts.csv.")


if __name__ == "__main__":
    main()
