from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import plotly.graph_objects as go
import plotly.express as px

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_PATH = BASE_DIR / "data" / "dataset.csv"
STATIC_DIR = BASE_DIR / "outputs" / "static"
ANIMATION_DIR = BASE_DIR / "outputs" / "animations"
TABLE_DIR = BASE_DIR / "outputs" / "tables"

DATE_COL = "Timestamp"
AMBIENT = "Ambient [degC]"
CURRENT = "Current [A]"
TOP_OIL = "Top oil [degC]"
BOTTOM_OIL = "Bottom oil [degC]"
HOTSPOT = "Hot-spot HV [degC]"
HOTSPOT_LV = "Hot-spot LV [degC]"

REQUIRED = [DATE_COL, AMBIENT, CURRENT, TOP_OIL, BOTTOM_OIL, HOTSPOT]

def load_dataset(path=DATA_PATH):
    """Load the original CSV and verify the columns needed for this analysis."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Dataset not found: {path}")
    df = pd.read_csv(path)
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError("Required dataset columns are missing: " + ", ".join(missing))
    return df

def standardize_data(df):
    """Parse timestamps and convert required measurements to numeric values."""
    data = df.copy()
    data[DATE_COL] = pd.to_datetime(data[DATE_COL], errors="coerce")
    conversion_failures = {}
    for col in REQUIRED[1:]:
        original_nonblank = data[col].notna()
        converted = pd.to_numeric(data[col], errors="coerce")
        conversion_failures[col] = int((original_nonblank & converted.isna()).sum())
        data[col] = converted
    return data, conversion_failures

def apply_unique_filter(df):
    """Proposed unique subset: retain January through June 2024."""
    start = pd.Timestamp("2024-01-01")
    end = pd.Timestamp("2024-07-01")
    filtered = df.loc[(df[DATE_COL] >= start) & (df[DATE_COL] < end)].copy()
    return filtered

def clean_data(df):
    """Remove exact duplicates and rows missing required analysis fields."""
    before = len(df)
    duplicates = int(df.duplicated().sum())
    data = df.drop_duplicates().copy()
    missing_before = {c: int(data[c].isna().sum()) for c in REQUIRED}
    data = data.dropna(subset=REQUIRED).copy()
    data = data.sort_values(DATE_COL).reset_index(drop=True)
    summary = {
        "rows_before_cleaning": before,
        "duplicate_rows_removed": duplicates,
        "missing_values_before_cleaning": missing_before,
        "rows_removed_for_missing_required_values": before - duplicates - len(data),
        "rows_after_cleaning": len(data),
    }
    return data, summary

def descriptive_statistics(df):
    """Calculate sample statistics (ddof=1) and IQR outlier counts."""
    results = {}
    for col in [AMBIENT, CURRENT, TOP_OIL, BOTTOM_OIL, HOTSPOT]:
        s = df[col].dropna()
        if len(s) < 2:
            raise ValueError(f"At least two valid observations are required for {col}.")
        q1, q3 = s.quantile([0.25, 0.75])
        iqr = q3 - q1
        low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        results[col] = {
            "count": int(s.count()),
            "mean": float(s.mean()),
            "median": float(s.median()),
            "std_sample": float(s.std(ddof=1)),
            "variance_sample": float(s.var(ddof=1)),
            "skewness": float(s.skew()),
            "range": float(s.max() - s.min()),
            "iqr": float(iqr),
            "outlier_count_iqr": int(((s < low) | (s > high)).sum()),
            "minimum": float(s.min()),
            "maximum": float(s.max()),
        }
    return results

def correlation_analysis(df):
    """Pearson correlation between ambient and HV hot-spot temperatures."""
    pair = df[[AMBIENT, HOTSPOT]].dropna()
    if len(pair) < 2 or pair[AMBIENT].nunique() < 2 or pair[HOTSPOT].nunique() < 2:
        corr = None
    else:
        corr = float(pair[AMBIENT].corr(pair[HOTSPOT], method="pearson"))
    return {"variables": [AMBIENT, HOTSPOT], "pearson_r": corr, "n": int(len(pair))}

def group_comparison(df):
    """Compare Q1 and Q2 of the proposed Jan-Jun subset."""
    data = df.copy()
    data["Quarter"] = data[DATE_COL].dt.quarter.map({1: "Q1 (Jan-Mar)", 2: "Q2 (Apr-Jun)"})
    output = {}
    for group, part in data.groupby("Quarter", dropna=True):
        output[group] = {
            "count": int(len(part)),
            "mean_hotspot_c": float(part[HOTSPOT].mean()),
            "median_hotspot_c": float(part[HOTSPOT].median()),
            "mean_ambient_c": float(part[AMBIENT].mean()),
            "mean_current_a": float(part[CURRENT].mean()),
        }
    return output

def make_static_graphs(df):
    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    paths = []

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(df[HOTSPOT].dropna(), bins=30, edgecolor="black")
    ax.set(title="Distribution of HV Hot-Spot Temperature", xlabel="Hot-spot temperature (°C)", ylabel="Frequency")
    fig.tight_layout()
    p = STATIC_DIR / "01_hotspot_histogram.png"
    fig.savefig(p, dpi=160); plt.close(fig); paths.append(p.name)

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.scatter(df[AMBIENT], df[HOTSPOT], alpha=0.45, s=12)
    ax.set(title="Ambient Temperature vs HV Hot-Spot Temperature", xlabel="Ambient temperature (°C)", ylabel="HV hot-spot temperature (°C)")
    fig.tight_layout()
    p = STATIC_DIR / "02_ambient_vs_hotspot.png"
    fig.savefig(p, dpi=160); plt.close(fig); paths.append(p.name)

    fig, ax = plt.subplots(figsize=(9, 5))
    labels = ["Top oil", "Bottom oil", "HV hot-spot", "LV hot-spot"]
    cols = [TOP_OIL, BOTTOM_OIL, HOTSPOT, HOTSPOT_LV]
    available = [c for c in cols if c in df.columns]
    labels = [l for l, c in zip(labels, cols) if c in available]
    ax.boxplot([df[c].dropna() for c in available], labels=labels, showfliers=True)
    ax.set(title="Transformer Temperature Comparison", ylabel="Temperature (°C)")
    fig.tight_layout()
    p = STATIC_DIR / "03_temperature_boxplot.png"
    fig.savefig(p, dpi=160); plt.close(fig); paths.append(p.name)
    return paths

def make_animations(df):
    ANIMATION_DIR.mkdir(parents=True, exist_ok=True)
    # Keep animation payloads manageable while preserving chronological order.
    sample = df.sort_values(DATE_COL).iloc[::max(1, len(df)//240)].copy()
    sample = sample.head(250)

    # Animation 1: chronological temperature reveal.
    fig1 = go.Figure()
    fig1.add_trace(go.Scatter(x=sample[DATE_COL], y=sample[HOTSPOT], mode="lines+markers",
                              name="HV hot-spot", line=dict(width=2)))
    fig1.add_trace(go.Scatter(x=sample[DATE_COL], y=sample[AMBIENT], mode="lines",
                              name="Ambient", line=dict(width=2)))
    frames1 = []
    for i in range(2, len(sample)+1):
        frames1.append(go.Frame(data=[
            go.Scatter(x=sample[DATE_COL].iloc[:i], y=sample[HOTSPOT].iloc[:i]),
            go.Scatter(x=sample[DATE_COL].iloc[:i], y=sample[AMBIENT].iloc[:i])
        ], name=str(i)))
    fig1.frames = frames1
    fig1.update_layout(title="Animation 1: Temperature Progression (chronological sample)",
        xaxis_title="Timestamp", yaxis_title="Temperature (°C)", template="plotly_white",
        updatemenus=[dict(type="buttons", buttons=[
            dict(label="Play", method="animate", args=[None, {"frame": {"duration": 70, "redraw": True}, "fromcurrent": True}]),
            dict(label="Pause", method="animate", args=[[None], {"mode": "immediate", "frame": {"duration": 0}, "transition": {"duration": 0}}])
        ])])
    fig1.write_html(str(ANIMATION_DIR / "01_temperature_progression.html"), include_plotlyjs=True)

    # Animation 2: cumulative current vs hot-spot scatter.
    fig2 = go.Figure(data=[go.Scatter(x=[], y=[], mode="markers",
        marker=dict(size=7, color=[], colorscale="Viridis", showscale=True, colorbar=dict(title="Current (A)")),
        name="Observations")])
    frames2 = []
    for i in range(2, len(sample)+1):
        frames2.append(go.Frame(data=[go.Scatter(
            x=sample[CURRENT].iloc[:i], y=sample[HOTSPOT].iloc[:i],
            marker=dict(color=sample[CURRENT].iloc[:i], colorscale="Viridis", showscale=True)
        )], name=str(i)))
    fig2.frames = frames2
    fig2.update_layout(title="Animation 2: Current vs Hot-Spot Observations (cumulative reveal)",
        xaxis_title="Current (A)", yaxis_title="HV hot-spot temperature (°C)", template="plotly_white",
        updatemenus=[dict(type="buttons", buttons=[
            dict(label="Play", method="animate", args=[None, {"frame": {"duration": 70, "redraw": True}, "fromcurrent": True}]),
            dict(label="Pause", method="animate", args=[[None], {"mode": "immediate", "frame": {"duration": 0}, "transition": {"duration": 0}}])
        ])])
    fig2.write_html(str(ANIMATION_DIR / "02_current_hotspot_reveal.html"), include_plotlyjs=True)
    return ["01_temperature_progression.html", "02_current_hotspot_reveal.html"]

def run_pipeline():
    raw = load_dataset()
    standardized, conversion_failures = standardize_data(raw)
    filtered = apply_unique_filter(standardized)
    if filtered.empty:
        raise ValueError("The proposed January-June 2024 filter returned no observations.")
    cleaned, cleaning = clean_data(filtered)
    if len(cleaned) < 2:
        raise ValueError("Not enough valid observations remain after cleaning.")
    stats = descriptive_statistics(cleaned)
    corr = correlation_analysis(cleaned)
    groups = group_comparison(cleaned)
    static_files = make_static_graphs(cleaned)
    animation_files = make_animations(cleaned)

    TABLE_DIR.mkdir(parents=True, exist_ok=True)
    cleaned.to_csv(TABLE_DIR / "cleaned_dataset.csv", index=False)
    summary = {
        "project_title": "Transformer Thermal Anomalies",
        "topic_id": "GRD-02",
        "dataset_file": "data/dataset.csv",
        "dataset_rows_original": int(len(raw)),
        "proposed_filter": "Timestamp >= 2024-01-01 and Timestamp < 2024-07-01",
        "filtered_rows": int(len(filtered)),
        "final_rows": int(len(cleaned)),
        "conversion_failures": conversion_failures,
        "cleaning": cleaning,
        "statistics": stats,
        "correlation": corr,
        "groups": groups,
        "static_graphs": static_files,
        "animations": animation_files,
        "variance_convention": "Sample variance and sample standard deviation (ddof=1).",
        "outlier_method": "IQR rule: below Q1-1.5*IQR or above Q3+1.5*IQR; flagged, not automatically removed."
    }
    with open(TABLE_DIR / "results.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, allow_nan=False)
    return summary, cleaned
