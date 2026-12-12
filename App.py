import os
import certifi
import pandas as pd
import numpy as np
import plotly.express as px
import streamlit as st
import mysql.connector
from mysql.connector import Error

st.set_page_config(
    page_title="Urban Pulse | NYC 311 Intelligence",
    page_icon="🏙️",
    layout="wide",
)


# ---------------------------------------------------------
# Database Connection & Cached Data Loader
# ---------------------------------------------------------
def get_db_config():
    """Read TiDB/MySQL credentials from Streamlit secrets or environment variables."""
    keys = ["TIDB_HOST", "TIDB_PORT", "TIDB_USER", "TIDB_PASSWORD", "TIDB_DB"]
    cfg = {}
    for k in keys:
        if k in st.secrets:
            cfg[k] = st.secrets[k]
        else:
            cfg[k] = os.getenv(k)
    return cfg


@st.cache_data(ttl=600, show_spinner="Loading NYC 311 data from TiDB Cloud...")
def load_data():
    cfg = get_db_config()
    if not cfg.get("TIDB_HOST") or not cfg.get("TIDB_USER"):
        raise RuntimeError(
            "Database credentials not found. Configure TIDB_HOST, TIDB_USER, "
            "TIDB_PASSWORD, and TIDB_DB in .streamlit/secrets.toml or environment variables."
        )

    conn = mysql.connector.connect(
        host=cfg["TIDB_HOST"],
        port=int(cfg.get("TIDB_PORT") or 4000),
        user=cfg["TIDB_USER"],
        password=cfg["TIDB_PASSWORD"],
        database=cfg.get("TIDB_DB") or "urban_pulse_db",
        ssl_ca=certifi.where(),
        ssl_verify_cert=True,
        ssl_verify_identity=True,
        use_pure=True,
        connection_timeout=30,
    )
    try:
        query = """
            SELECT
                unique_key, created_date, closed_date, agency,
                complaint_type, descriptor, borough, status,
                latitude, longitude, has_valid_coords,
                is_closed, resolution_hours,
                created_year, created_month, created_weekday, created_hour
            FROM service_requests;
        """
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query)
        rows = cursor.fetchall()
        df = pd.DataFrame(rows)
    finally:
        cursor.close()
        conn.close()

    if not df.empty:
        df["created_date"] = pd.to_datetime(df["created_date"], errors="coerce")
        df["closed_date"] = pd.to_datetime(df["closed_date"], errors="coerce")
        df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
        df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
        df["resolution_hours"] = pd.to_numeric(df["resolution_hours"], errors="coerce")
        df["is_closed"] = df["is_closed"].astype(int)
        df["has_valid_coords"] = df["has_valid_coords"].astype(int)

    return df

    conn = mysql.connector.connect(
        host=cfg["TIDB_HOST"],
        port=int(cfg.get("TIDB_PORT") or 4000),
        user=cfg["TIDB_USER"],
        password=cfg["TIDB_PASSWORD"],
        database=cfg.get("TIDB_DB") or "urban_pulse_db",
        ssl_ca="/etc/ssl/certs/ca-certificates.crt",
        ssl_verify_cert=True,
        ssl_verify_identity=True,
        connection_timeout=30,
    )
    try:
        query = """
            SELECT
                unique_key, created_date, closed_date, agency,
                complaint_type, descriptor, borough, status,
                latitude, longitude, has_valid_coords,
                is_closed, resolution_hours,
                created_year, created_month, created_weekday, created_hour
            FROM service_requests;
        """
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query)
        rows = cursor.fetchall()
        df = pd.DataFrame(rows)
    finally:
        cursor.close()
        conn.close()

    if not df.empty:
        df["created_date"] = pd.to_datetime(df["created_date"], errors="coerce")
        df["closed_date"] = pd.to_datetime(df["closed_date"], errors="coerce")
        df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
        df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
        df["resolution_hours"] = pd.to_numeric(df["resolution_hours"], errors="coerce")
        df["is_closed"] = df["is_closed"].astype(int)
        df["has_valid_coords"] = df["has_valid_coords"].astype(int)

    return df


# ---------------------------------------------------------
# Load Data with Connection Error Handling
# ---------------------------------------------------------
try:
    df = load_data()
except (Error, RuntimeError, Exception) as exc:
    st.error(f"Database Connection Error: {exc}")
    st.info(
        "Verify that your TiDB Cloud cluster is active, IP access allows your client, "
        "and credentials are properly set in `.streamlit/secrets.toml`."
    )
    st.stop()

if df.empty:
    st.warning("The `service_requests` table returned 0 records.")
    st.stop()


# ---------------------------------------------------------
# Sidebar Navigation & Global Filters
# ---------------------------------------------------------
st.sidebar.title("🏙️ Urban Pulse NYC")
page = st.sidebar.radio(
    "Analyst Navigation",
    [
        "1. Executive KPI Overview",
        "2. Agency & Category Workload",
        "3. Resolution Time & Outliers",
        "4. Temporal & Geographic Patterns",
        "5. Filtered Data Explorer",
    ],
)

st.sidebar.markdown("---")
st.sidebar.subheader("Global Filters")

min_date = df["created_date"].min().date()
max_date = df["created_date"].max().date()
date_range = st.sidebar.date_input(
    "Created Date Range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)

borough_options = sorted(df["borough"].dropna().unique().tolist())
selected_boroughs = st.sidebar.multiselect(
    "Borough",
    options=borough_options,
    default=borough_options,
)

top_complaints = df["complaint_type"].value_counts().head(25).index.tolist()
all_complaints = sorted(df["complaint_type"].dropna().unique().tolist())
selected_complaints = st.sidebar.multiselect(
    "Complaint Type (leave empty for all)",
    options=all_complaints,
    default=[],
)

# Apply Filters
filtered = df.copy()
if isinstance(date_range, tuple) and len(date_range) == 2:
    start_dt, end_dt = date_range
    filtered = filtered[
        (filtered["created_date"].dt.date >= start_dt)
        & (filtered["created_date"].dt.date <= end_dt)
    ]

if selected_boroughs:
    filtered = filtered[filtered["borough"].isin(selected_boroughs)]
else:
    filtered = filtered.iloc[0:0]

if selected_complaints:
    filtered = filtered[filtered["complaint_type"].isin(selected_complaints)]

# Empty-State Handling
if filtered.empty:
    st.warning("No service requests match the current filter selection. Adjust your sidebar filters.")
    st.stop()


# ---------------------------------------------------------
# Five Required Top-Level KPIs
# ---------------------------------------------------------
st.title("Urban Pulse: Citizen Complaint Intelligence & Resolution Analytics")
st.caption("Interactive analytical view of NYC 311 Service Requests stored in TiDB Cloud / MySQL.")

total_requests = int(filtered["unique_key"].nunique())
closed_mask = filtered["is_closed"] == 1
closed_count = int(closed_mask.sum())
open_requests = total_requests - closed_count
recorded_closure_pct = (closed_count / total_requests * 100.0) if total_requests > 0 else 0.0

valid_durations = filtered.loc[closed_mask, "resolution_hours"].dropna()
median_resolution = float(valid_durations.median()) if not valid_durations.empty else np.nan
over_72h_pct = (
    float((valid_durations > 72.0).mean() * 100.0) if not valid_durations.empty else np.nan
)

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Total Requests", f"{total_requests:,}")
k2.metric("Recorded Closure", f"{recorded_closure_pct:.1f}%")
k3.metric("Open Requests", f"{open_requests:,}")
k4.metric(
    "Median Resolution",
    f"{median_resolution:.2f} hrs" if pd.notna(median_resolution) else "N/A",
)
k5.metric(
    "Over 72 Hours",
    f"{over_72h_pct:.1f}%" if pd.notna(over_72h_pct) else "N/A",
)

with st.expander("KPI Definitions & Responsible Interpretation Notes"):
    st.markdown(
        """
        - **Total Requests:** Distinct `unique_key` records in the filtered view.
        - **Recorded Closure:** Percentage of filtered records with a valid `closed_date` (`is_closed = 1`). Recorded closure indicates ticket completion, not resident satisfaction.
        - **Open Requests:** Filtered records not yet marked closed (`is_closed = 0`, including `In Progress`, `Open`, and `Assigned`).
        - **Median Resolution:** Median elapsed hours from creation to closure among valid closed records (preferred over mean due to strong right-skewness).
        - **Over 72 Hours:** Share of valid closed records exceeding the project's illustrative **72-hour** analytical benchmark (not a universal citywide SLA).
        """
    )

st.markdown("---")


# ---------------------------------------------------------
# Page 1: Executive KPI Overview
# ---------------------------------------------------------
if page == "1. Executive KPI Overview":
    col_a, col_b = st.columns(2)

    with col_a:
        st.subheader("Top 10 Complaint Categories")
        top10 = (
            filtered["complaint_type"]
            .value_counts()
            .head(10)
            .reset_index()
        )
        top10.columns = ["Complaint Type", "Requests"]
        fig_top10 = px.bar(
            top10.sort_values("Requests"),
            x="Requests",
            y="Complaint Type",
            orientation="h",
            color_discrete_sequence=["#2b5c8f"],
        )
        fig_top10.update_layout(height=400, margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig_top10, use_container_width=True)

    with col_b:
        st.subheader("Request Volume & Closure Rate by Borough")
        boro_df = (
            filtered.groupby("borough", as_index=False)
            .agg(
                Requests=("unique_key", "count"),
                Closure_Rate=("is_closed", lambda s: round(s.mean() * 100, 1)),
            )
            .sort_values("Requests", ascending=False)
        )
        fig_boro = px.bar(
            boro_df,
            x="borough",
            y="Requests",
            text="Closure_Rate",
            color="Closure_Rate",
            color_continuous_scale="Blues",
            labels={"borough": "Borough", "Closure_Rate": "Closure %"},
        )
        fig_boro.update_traces(texttemplate="%{text}% closed", textposition="outside")
        fig_boro.update_layout(height=400, margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig_boro, use_container_width=True)

    st.subheader("Recorded Status Breakdown")
    status_df = filtered["status"].value_counts().reset_index()
    status_df.columns = ["Status", "Requests"]
    fig_status = px.bar(
        status_df,
        x="Status",
        y="Requests",
        color="Status",
        color_discrete_sequence=px.colors.qualitative.Set2,
    )
    fig_status.update_layout(height=320, showlegend=False)
    st.plotly_chart(fig_status, use_container_width=True)


# ---------------------------------------------------------
# Page 2: Agency & Category Workload
# ---------------------------------------------------------
elif page == "2. Agency & Category Workload":
    st.subheader("Agency Workload vs. Median Resolution Time")
    agency_summary = (
        filtered.groupby("agency", as_index=False)
        .agg(
            Total_Requests=("unique_key", "count"),
            Closed_Requests=("is_closed", "sum"),
            Closure_Rate_Pct=("is_closed", lambda s: round(s.mean() * 100, 2)),
            Median_Resolution_Hrs=("resolution_hours", "median"),
            Mean_Resolution_Hrs=("resolution_hours", "mean"),
        )
        .sort_values("Total_Requests", ascending=False)
    )
    st.dataframe(agency_summary.round(2), use_container_width=True)

    st.subheader("High-Volume & Long-Resolution Complaint Categories")
    cat_summary = (
        filtered.groupby("complaint_type", as_index=False)
        .agg(
            Total_Volume=("unique_key", "count"),
            Closed_Count=("is_closed", "sum"),
            Median_Resolution_Hrs=("resolution_hours", "median"),
        )
    )
    cat_plot = cat_summary[cat_summary["Closed_Count"] >= 20].dropna(subset=["Median_Resolution_Hrs"])
    if not cat_plot.empty:
        fig_scatter = px.scatter(
            cat_plot,
            x="Total_Volume",
            y="Median_Resolution_Hrs",
            size="Closed_Count",
            hover_name="complaint_type",
            color="Median_Resolution_Hrs",
            color_continuous_scale="Viridis",
            labels={
                "Total_Volume": "Total Request Volume",
                "Median_Resolution_Hrs": "Median Resolution (Hours)",
            },
        )
        fig_scatter.update_layout(height=450)
        st.plotly_chart(fig_scatter, use_container_width=True)


# ---------------------------------------------------------
# Page 3: Resolution Time & Outliers
# ---------------------------------------------------------
elif page == "3. Resolution Time & Outliers":
    if valid_durations.empty:
        st.info("No closed records with valid resolution durations in the selected filter.")
    else:
        q1 = float(valid_durations.quantile(0.25))
        q3 = float(valid_durations.quantile(0.75))
        iqr = q3 - q1
        upper_fence = q3 + 1.5 * iqr
        outlier_count = int((valid_durations > upper_fence).sum())

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Q1 (25th Pct)", f"{q1:.2f} hrs")
        c2.metric("Q3 (75th Pct)", f"{q3:.2f} hrs")
        c3.metric("IQR Upper Fence", f"{upper_fence:.2f} hrs")
        c4.metric("High Outliers (> Fence)", f"{outlier_count:,}")

        col_l, col_r = st.columns(2)
        with col_l:
            fig_hist = px.histogram(
                valid_durations,
                nbins=50,
                title="Distribution of Valid Resolution Hours",
                labels={"value": "Resolution Hours"},
                color_discrete_sequence=["#1b9e77"],
            )
            fig_hist.add_vline(x=median_resolution, line_dash="dash", line_color="orange", annotation_text="Median")
            fig_hist.add_vline(x=upper_fence, line_dash="dot", line_color="red", annotation_text="IQR Fence")
            st.plotly_chart(fig_hist, use_container_width=True)

        with col_r:
            fig_box = px.box(
                valid_durations,
                orientation="h",
                title="Boxplot & IQR Outlier Spread",
                labels={"value": "Resolution Hours"},
                color_discrete_sequence=["#7570b3"],
            )
            st.plotly_chart(fig_box, use_container_width=True)


# ---------------------------------------------------------
# Page 4: Temporal & Geographic Patterns
# ---------------------------------------------------------
elif page == "4. Temporal & Geographic Patterns":
    st.subheader("Daily Request Volume Trend")
    daily = (
        filtered.groupby(filtered["created_date"].dt.date)
        .size()
        .reset_index(name="Requests")
    )
    daily.columns = ["Date", "Requests"]
    fig_line = px.line(daily, x="Date", y="Requests", markers=True)
    fig_line.update_layout(height=340)
    st.plotly_chart(fig_line, use_container_width=True)

    st.subheader("Demand Heatmap: Weekday vs. Hour of Day")
    weekday_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    hm = (
        filtered.groupby(["created_weekday", "created_hour"])
        .size()
        .unstack(fill_value=0)
        .reindex(weekday_order)
    )
    fig_hm = px.imshow(
        hm,
        labels=dict(x="Hour of Day (0–23)", y="Weekday", color="Requests"),
        color_continuous_scale="YlGnBu",
        aspect="auto",
    )
    st.plotly_chart(fig_hm, use_container_width=True)

    st.subheader("Geographic Complaint Map (Sample of Valid Coordinates)")
    geo_valid = filtered[
        (filtered["has_valid_coords"] == 1)
        & filtered["latitude"].notna()
        & filtered["longitude"].notna()
    ][["latitude", "longitude"]]

    if geo_valid.empty:
        st.info("No records with valid coordinates in the current selection.")
    else:
        sample_map = geo_valid.sample(n=min(len(geo_valid), 5000), random_state=42)
        st.caption(f"Displaying {len(sample_map):,} of {len(geo_valid):,} valid geocoded requests.")
        st.map(sample_map)


# ---------------------------------------------------------
# Page 5: Filtered Data Explorer
# ---------------------------------------------------------
elif page == "5. Filtered Data Explorer":
    st.subheader(f"Filtered Service Requests Preview (Showing top 200 of {len(filtered):,} rows)")
    preview_cols = [
        "unique_key", "created_date", "closed_date", "agency",
        "complaint_type", "descriptor", "borough", "status", "resolution_hours"
    ]
    st.dataframe(filtered[preview_cols].head(200), use_container_width=True)

    csv_export = filtered[preview_cols].head(5000).to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download Filtered Sample (up to 5,000 rows CSV)",
        data=csv_export,
        file_name="urban_pulse_filtered_sample.csv",
        mime="text/csv",
    )