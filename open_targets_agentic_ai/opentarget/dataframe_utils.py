# opentarget/dataframe_utils.py

import pandas as pd
from typing import List
import logging

logger = logging.getLogger(__name__)

CANONICAL_COLS = [
    "gene_id",
    "gene_name",
    "drug_id",
    "drug_name",
    "disease_id",
    "disease_name",
]


def empty_df(*, extra_cols: List[str] = None) -> pd.DataFrame:
    """Create an empty DataFrame with canonical + extra columns."""
    cols = CANONICAL_COLS + (extra_cols or [])
    return pd.DataFrame(columns=cols)


def ensure_cols(df: pd.DataFrame, *, extra_cols: List[str] = None) -> pd.DataFrame:
    """Ensure the DataFrame has all canonical + extra columns, filling missing with None."""
    all_cols = CANONICAL_COLS + (extra_cols or [])
    for c in all_cols:
        if c not in df.columns:
            df[c] = None
    return df[all_cols]
