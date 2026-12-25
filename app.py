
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
df = pd.read_csv("cleaned_orders.csv")
df["status"] = df["status"].str.upper()

# ---------------- CITY FILTER ----------------
city = st.sidebar.multiselect(
    "Select City",
    sorted(df["city_clean"].dropna().unique()),
    default=sorted(df["city_clean"].dropna().unique())
)

# Delivered orders
delivered = df[df["status"] == "DELIVERED"].copy()
data = delivered[delivered["city_clean"].isin(city)].copy()

# ---------------- KPI CALCULATIONS ----------------
total_orders = data["order_id"].nunique()

gmv_data = df[
    (df["status"].isin(["DELIVERED", "REFUNDED"])) &
    (df["city_clean"].isin(city))
]

total_gmv = gmv_data["gmv"].sum()

delivered_gmv = data["gmv"].sum()
aov = delivered_gmv / total_orders if total_orders else 0

# On-time delivery
on_time_mask = (
    data["delivered_minutes"].notna() &
    data["promised_minutes"].notna() &
    (data["delivered_minutes"] <= data["promised_minutes"])
)

valid_deliveries = (
    data["delivered_minutes"].notna() &
    data["promised_minutes"].notna()
).sum()

on_time_pct = (
    on_time_mask.sum() / valid_deliveries * 100
    if valid_deliveries else 0
)

# Repeat customer rate
customer_orders = data.groupby("customer_id")["order_id"].nunique()

repeat_rate = (
    (customer_orders > 1).mean() * 100
    if len(customer_orders) else 0
)

# Prepare timestamps
data["created_at_ist"] = pd.to_datetime(
    data["created_at_ist"], errors="coerce"
)

data["hour"] = data["created_at_ist"].dt.hour

# Night orders (12 AM to before 4 AM)
night_orders = data[
    data["hour"].between(0, 3)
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

# ---------------- CITY-WISE ANALYSIS ----------------
st.subheader("📍 City-wise Performance")

city_orders = data.groupby("city_clean")["order_id"].nunique()

st.caption("Delivered orders by city")
st.bar_chart(city_orders)

city_gmv = gmv_data.groupby("city_clean")["gmv"].sum()

st.caption("Net GMV by city (Delivered + Refunded)")
st.bar_chart(city_gmv)

st.divider()

# ---------------- DAY VS NIGHT ANALYSIS ----------------
st.subheader("🌙 Day vs Night Performance")

data["period"] = data["hour"].apply(
    lambda h: "Night" if pd.notna(h) and 0 <= h < 4 else "Day"
)

period_summary = data.groupby("period")["order_id"].nunique()

st.caption("Delivered orders by time period")
st.bar_chart(period_summary)

period_gmv = data.groupby("period")["gmv"].sum()

st.caption("Delivered GMV by time period")
st.bar_chart(period_gmv)

st.divider()

# ---------------- ORDER STATUS ----------------
st.subheader("📦 Order Status Distribution")

status_data = df[df["city_clean"].isin(city)]

status_counts = status_data.groupby("status")["order_id"].nunique()

st.bar_chart(status_counts)

st.divider()

# ---------------- DATA PREVIEW ----------------
st.subheader("🔍 Data Preview")

st.dataframe(
    data.head(10),
    use_container_width=True
)

st.caption("Zippto Night Owl Analytics | Data Analysis Project")
