
import streamlit as st
import pandas as pd

# ---------------- PAGE CONFIG ----------------

st.set_page_config(
    page_title="Zippto | Night Owl Analytics",
    page_icon="🌙",
    layout="wide"
)

st.title("🌙 Zippto – Night Owl Analytics")
st.caption("Business Performance Dashboard | Night Delivery & Business Insights")


# ---------------- LOAD DATA ----------------

@st.cache_data
def load_data():
    df = pd.read_csv("cleaned_orders.csv")
    exp = pd.read_csv("experiment_assignment.csv")

    # Clean orders
    df["status"] = df["status"].astype(str).str.upper().str.strip()
    df["city_clean"] = df["city_clean"].astype(str).str.lower().str.strip()
    df["customer_id"] = df["customer_id"].astype(str).str.strip()
    df["order_id"] = df["order_id"].astype(str).str.strip()

    df["created_at_ist"] = pd.to_datetime(
        df["created_at_ist"], errors="coerce"
    )

    # Keep only the official analysis period
    df = df[
        (df["created_at_ist"] >= "2026-09-28")
        & (df["created_at_ist"] < "2026-11-23")
    ].copy()

    # Create week and delivery period
    df["week_start"] = (
        df["created_at_ist"]
        .dt.to_period("W-SUN")
        .dt.start_time
    )

    df["week"] = df["week_start"].dt.strftime("%d %b %Y")
    df["hour"] = df["created_at_ist"].dt.hour

    df["period"] = df["hour"].apply(
        lambda h: "Night" if pd.notna(h) and 0 <= h < 4 else "Day"
    )

    # Find experiment group column
    exp.columns = exp.columns.str.strip()
    possible_group_columns = [
        "experiment_group",
        "experiment_assignment",
        "assignment",
        "group",
        "variant",
        "treatment_group",
        "experiment"
    ]

    group_column = next(
        (c for c in possible_group_columns if c in exp.columns),
        None
    )

    if "customer_id" not in exp.columns or group_column is None:
        raise ValueError(
            "Could not identify customer_id and experiment group columns. "
            f"Available columns: {list(exp.columns)}"
        )

    exp["customer_id"] = exp["customer_id"].astype(str).str.strip()

    exp = exp[["customer_id", group_column]].rename(
        columns={group_column: "experiment_group"}
    )

    exp["experiment_group"] = (
        exp["experiment_group"].astype(str).str.strip()
    )

    # Normalize common group labels
    exp["experiment_group"] = exp["experiment_group"].replace({
        "control": "Control",
        "CONTROL": "Control",
        "free_delivery": "Free Delivery",
        "FREE_DELIVERY": "Free Delivery",
        "free delivery": "Free Delivery",
        "treatment": "Free Delivery"
    })

    # Ensure one assignment per customer
    if exp["customer_id"].duplicated().any():
        raise ValueError(
            "Duplicate customer assignments found in experiment_assignment.csv."
        )

    df = df.merge(
        exp,
        on="customer_id",
        how="inner",
        validate="many_to_one"
    )

    return df


try:
    df = load_data()
except Exception as e:
    st.error(f"Data loading problem: {e}")
    st.stop()


# ---------------- SIDEBAR FILTERS ----------------

st.sidebar.header("Dashboard Filters")

all_cities = sorted(df["city_clean"].dropna().unique())

selected_cities = st.sidebar.multiselect(
    "Select City",
    all_cities,
    default=all_cities
)

week_options = (
    df[["week_start", "week"]]
    .dropna()
    .drop_duplicates()
    .sort_values("week_start")
)

all_weeks = week_options["week"].tolist()

selected_weeks = st.sidebar.multiselect(
    "Select Week",
    all_weeks,
    default=all_weeks
)

all_periods = ["Day", "Night"]

selected_periods = st.sidebar.multiselect(
    "Delivery Period",
    all_periods,
    default=all_periods
)

all_groups = sorted(df["experiment_group"].dropna().unique())

selected_groups = st.sidebar.multiselect(
    "Experiment Group",
    all_groups,
    default=all_groups
)


# ---------------- APPLY FILTERS ----------------

filtered = df[
    df["city_clean"].isin(selected_cities)
    & df["week"].isin(selected_weeks)
    & df["period"].isin(selected_periods)
    & df["experiment_group"].isin(selected_groups)
].copy()

# Delivered orders for operational KPIs
data = filtered[
    filtered["status"] == "DELIVERED"
].copy()

# Delivered + refunded rows for net GMV
gmv_data = filtered[
    filtered["status"].isin(["DELIVERED", "REFUNDED"])
].copy()


# ---------------- KPI CALCULATIONS ----------------

total_orders = data["order_id"].nunique()

total_gmv = gmv_data["gmv"].sum()

delivered_gmv = data["gmv"].sum()

aov = (
    delivered_gmv / total_orders
    if total_orders else 0
)

valid_delivery = (
    data["delivered_minutes"].notna()
    & data["promised_minutes"].notna()
)

on_time = (
    data["delivered_minutes"] <= data["promised_minutes"]
) & valid_delivery

on_time_pct = (
    on_time.sum() / valid_delivery.sum() * 100
    if valid_delivery.sum() else 0
)

customer_orders = data.groupby("customer_id")["order_id"].nunique()

repeat_rate = (
    (customer_orders > 1).mean() * 100
    if len(customer_orders) else 0
)

night_orders = data[
    data["period"] == "Night"
]["order_id"].nunique()


# ---------------- KPI DISPLAY ----------------

st.subheader("Business Overview")

c1, c2, c3 = st.columns(3)

c1.metric("Total Orders", f"{total_orders:,}")
c2.metric("Total GMV", f"₹{total_gmv:,.2f}")
c3.metric("Average Order Value", f"₹{aov:,.2f}")

c4, c5, c6 = st.columns(3)

c4.metric("On-Time Delivery", f"{on_time_pct:.2f}%")
c5.metric("Repeat Customer Rate", f"{repeat_rate:.2f}%")
c6.metric("Night Orders", f"{night_orders:,}")

st.divider()


# ---------------- EXPERIMENT GROUP SUMMARY ----------------

st.subheader("Experiment Group Performance")

group_summary = (
    filtered[filtered["status"] == "DELIVERED"]
    .groupby("experiment_group")
    .agg(
        Total_Orders=("order_id", "nunique"),
        Total_GMV=("gmv", "sum"),
        Customers=("customer_id", "nunique")
    )
    .reset_index()
)

st.dataframe(group_summary, use_container_width=True)

st.divider()


# ---------------- CITY-WISE ANALYSIS ----------------

st.subheader("📍 City-wise Performance")

city_orders = data.groupby("city_clean")["order_id"].nunique()

st.caption("Delivered orders by city")
st.bar_chart(city_orders)

city_gmv = gmv_data.groupby("city_clean")["gmv"].sum()

st.caption("Net GMV by city (Delivered + Refunded)")
st.bar_chart(city_gmv)

st.divider()


# ---------------- WEEKLY ANALYSIS ----------------

st.subheader("📅 Weekly Performance")

weekly_orders = (
    data.groupby("week_start")["order_id"]
    .nunique()
    .sort_index()
)

st.caption("Delivered orders by week")
st.bar_chart(weekly_orders)

st.divider()


# ---------------- DAY VS NIGHT ANALYSIS ----------------

st.subheader("🌙 Day vs Night Performance")

period_orders = data.groupby("period")["order_id"].nunique()

st.caption("Delivered orders by delivery period")
st.bar_chart(period_orders)

period_gmv = data.groupby("period")["gmv"].sum()

st.caption("Delivered GMV by delivery period")
st.bar_chart(period_gmv)

st.divider()


# ---------------- ORDER STATUS ----------------

st.subheader("📦 Order Status Distribution")

status_counts = filtered.groupby("status")["order_id"].nunique()

st.bar_chart(status_counts)

st.divider()


# ---------------- DATA PREVIEW ----------------

st.subheader("🔍 Data Preview")

st.dataframe(
    filtered.head(10),
    use_container_width=True
)

st.caption(
    "Zippto Night Owl Analytics | Analysis period: "
    "28 September – 22 November 2026"
)
