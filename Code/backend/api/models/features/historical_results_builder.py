"""Access the generated historical race results dataset."""

import pandas as pd
from api.config.paths import DATA_PATH

HISTORICAL_RESULTS_PATH = DATA_PATH / "historical_results" / "race_results.parquet"


def load_historical_results() -> pd.DataFrame:
    if not HISTORICAL_RESULTS_PATH.is_file():
        raise FileNotFoundError(
            f"Historical race results not found: {HISTORICAL_RESULTS_PATH}"
        )
    return pd.read_parquet(HISTORICAL_RESULTS_PATH)


if __name__ == "__main__":
    results = load_historical_results()
    print(f"Loaded {len(results)} race results")
    print(results.columns.tolist())
