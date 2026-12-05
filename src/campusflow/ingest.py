import pandas as pd


def load_raw(path="data/raw/timetable.xlsx", sheet_name="timetable_long"):
    source = str(path).lower()
    if source.endswith(".csv"):
        return pd.read_csv(path)
    if source.endswith((".xlsx", ".xlsm")):
        return pd.read_excel(path, sheet_name=sheet_name)
    raise ValueError("Timetable input must be a .csv, .xlsx, or .xlsm file")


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
