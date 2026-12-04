import pandas as pd


def load_raw(path="data/raw/timetable.xlsx"):
    return pd.read_excel(path, sheet_name="timetable_long")


def sheet_profile(df):
    rows = []
    for column in df.columns:
        examples = df[column].dropna().astype(str).head(3).tolist()
        rows.append({
            "column": column,
            "type": str(df[column].dtype),
            "nulls": int(df[column].isna().sum()),
            "unique_count": int(df[column].nunique(dropna=True)),
            "examples": " | ".join(examples),
        })
    return pd.DataFrame(rows)
