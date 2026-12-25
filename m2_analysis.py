
import json
import pandas as pd

# ==================================================
# 1. LOAD DATA
# ==================================================

orders = pd.read_csv("data/cleaned_orders.csv")
rider_cost = pd.read_csv("data/cost_rider_by_hour.csv")
stores = pd.read_csv("data/stores.csv")

with open("data/cost_sheet.json", "r") as file:
    cost_sheet = json.load(file)

print("\n--- DATA OVERVIEW ---")
print("Orders:", orders.shape)
print("Rider costs:", rider_cost.shape)
print("Stores:", stores.shape)
print("Cost sheet:", cost_sheet)

# ==================================================
# 2. DEFINE NIGHT-SERVICE PERIOD
# ==================================================

orders["created_at_ist"] = pd.to_datetime(
    orders["created_at_ist"]
)

orders["hour"] = orders["created_at_ist"].dt.hour
orders["date"] = orders["created_at_ist"].dt.date

LAUNCH_DATE = pd.Timestamp("2026-09-28").date()
END_DATE = pd.Timestamp("2026-11-22").date()

night_orders = orders[
    (orders["hour"] >= 0) &
    (orders["hour"] < 4) &
    (orders["date"] >= LAUNCH_DATE) &
    (orders["date"] <= END_DATE)
].copy()

total_nights = (END_DATE - LAUNCH_DATE).days + 1

print("\n--- NIGHT SERVICE PERIOD ---")
print("Start date:", LAUNCH_DATE)
print("End date:", END_DATE)
print("Total nights:", total_nights)
print("Night records:", len(night_orders))

print("\nNight records by hour:")
print(night_orders["hour"].value_counts().sort_index())

print("\nNight records by city:")
print(night_orders["city_clean"].value_counts())

print("\nNight records by status:")
print(night_orders["status"].value_counts())

# ==================================================
# 3. DELIVERED ORDER REVENUE
# ==================================================

delivered = night_orders[
    night_orders["status"] == "DELIVERED"
].copy()

delivered["net_revenue"] = (
    cost_sheet["gross_margin_on_goods"]
    * (delivered["gmv"] - delivered["discount"])
    + delivered["delivery_fee"]
)

print("\n--- DELIVERED ORDER REVENUE ---")
print("Delivered orders:", len(delivered))
print("Total GMV:", delivered["gmv"].sum())
print("Total discounts:", delivered["discount"].sum())
print("Total net revenue:", delivered["net_revenue"].sum())

# ==================================================
# 4. RIDER AND PACKAGING COSTS
# ==================================================

delivered = delivered.merge(
    rider_cost,
    on="hour",
    how="left",
    validate="many_to_one"
)

if delivered["rider_cost_per_order"].isna().any():
    raise ValueError("Some delivered orders have missing rider costs.")

delivered["packaging_cost"] = (
    cost_sheet["packaging_cost_per_order"]
)

delivered["total_delivery_cost"] = (
    delivered["packaging_cost"]
    + delivered["rider_cost_per_order"]
)

delivered["contribution_before_store"] = (
    delivered["net_revenue"]
    - delivered["total_delivery_cost"]
)

print("\n--- DELIVERY COSTS ---")
print("Packaging cost:", delivered["packaging_cost"].sum())
print("Rider cost:", delivered["rider_cost_per_order"].sum())
print("Total delivery cost:", delivered["total_delivery_cost"].sum())
print(
    "Contribution before store cost:",
    delivered["contribution_before_store"].sum()
)

# ==================================================
# 5. NIGHT STORE COSTS
# ==================================================

night_stores = stores[
    stores["night_enabled"] == True
].copy()

night_stores["city_clean"] = (
    night_stores["city"].str.strip().str.lower()
)

store_cost_per_night = (
    cost_sheet["night_store_cost_per_store_per_night_inr"]
)

city_store_counts = (
    night_stores.groupby("city_clean")["store_id"].nunique()
)

total_store_night_cost = (
    len(night_stores)
    * total_nights
    * store_cost_per_night
)

print("\n--- STORE COSTS ---")
print("Night-enabled stores:", len(night_stores))
print("Total nights:", total_nights)
print("Total store-night cost:", total_store_night_cost)

print("\nNight-enabled stores by city:")
print(city_store_counts)

# ==================================================
# 6. CITY-WISE PROFITABILITY
# ==================================================

city_results = delivered.groupby("city_clean").agg(
    orders=("order_id", "count"),
    revenue=("net_revenue", "sum"),
    delivery_cost=("total_delivery_cost", "sum")
).reset_index()

city_results["cm_before_store_cost"] = (
    city_results["revenue"]
    - city_results["delivery_cost"]
)

city_results["store_count"] = (
    city_results["city_clean"]
    .map(city_store_counts)
    .fillna(0)
)

city_results["store_cost"] = (
    city_results["store_count"]
    * total_nights
    * store_cost_per_night
)

city_results["final_cm_before_refunds"] = (
    city_results["cm_before_store_cost"]
    - city_results["store_cost"]
)

print("\n--- CITY-WISE PROFITABILITY BEFORE REFUNDS ---")
print(city_results.round(2).to_string(index=False))

print(
    "\nTotal contribution before refunds:",
    city_results["final_cm_before_refunds"].sum()
)

# ==================================================
# 7. REFUND LINKAGE AND ADJUSTMENTS
# ==================================================

# Find all refund records in the cleaned dataset.
refunds = orders[
    orders["status"] == "REFUNDED"
].copy()

# Remove the -R suffix to identify the original order.
refunds["original_order_id"] = (
    refunds["order_id"].str.replace(
        r"-R$", "", regex=True
    )
)

# Match refund records to their original orders.
original_orders = orders[
    ["order_id", "city_clean", "created_at_ist", "status"]
].copy()

linked_refunds = refunds.merge(
    original_orders,
    left_on="original_order_id",
    right_on="order_id",
    how="left",
    suffixes=("_refund", "_original")
)

# Only include refunds linked to delivered night-service orders.
night_delivered_ids = set(delivered["order_id"])

linked_refunds = linked_refunds[
    linked_refunds["original_order_id"].isin(night_delivered_ids)
].copy()

linked_refunds["refund_revenue"] = (
    cost_sheet["gross_margin_on_goods"]
    * (
        linked_refunds["gmv"]
        - linked_refunds["discount"]
    )
    + linked_refunds["delivery_fee"]
)

refund_results = linked_refunds.groupby(
    "city_clean_original"
).agg(
    refund_records=("order_id_refund", "count"),
    refund_amount=("refund_revenue", "sum")
).reset_index()

print("\n--- MATCHED REFUND ADJUSTMENTS ---")
print("Matched refunds:", len(linked_refunds))
print(refund_results.round(2).to_string(index=False))

# Add refund adjustments to city profitability.
city_results = city_results.merge(
    refund_results,
    left_on="city_clean",
    right_on="city_clean_original",
    how="left"
)

city_results["refund_records"] = (
    city_results["refund_records"].fillna(0)
)

city_results["refund_amount"] = (
    city_results["refund_amount"].fillna(0)
)

city_results["final_cm_after_refunds"] = (
    city_results["final_cm_before_refunds"]
    + city_results["refund_amount"]
)

print("\n--- FINAL CITY-WISE PROFITABILITY ---")
print(city_results.round(2).to_string(index=False))

print(
    "\nTOTAL CONTRIBUTION AFTER REFUNDS:",
    city_results["final_cm_after_refunds"].sum()
)

# ==================================================
# 8. ZERO-ORDER STORE-NIGHT ANALYSIS
# ==================================================

dates = pd.date_range(
    start=LAUNCH_DATE,
    end=END_DATE,
    freq="D"
)

store_nights = pd.MultiIndex.from_product(
    [night_stores["store_id"], dates],
    names=["store_id", "date"]
).to_frame(index=False)

# Exclude refund adjustment records from order counts.
actual_orders = night_orders[
    night_orders["status"] != "REFUNDED"
].copy()

actual_orders["date"] = (
    actual_orders["created_at_ist"].dt.date
)

store_counts = actual_orders.groupby(
    ["store_id", "date"]
).size().reset_index(name="order_count")

store_nights["date"] = store_nights["date"].dt.date

store_nights = store_nights.merge(
    store_counts,
    on=["store_id", "date"],
    how="left"
)

store_nights["order_count"] = (
    store_nights["order_count"]
    .fillna(0)
    .astype(int)
)

store_nights["store_cost"] = store_cost_per_night

print("\n--- STORE-NIGHT ANALYSIS ---")
print("Total store-nights:", len(store_nights))
print(
    "Total store-night cost:",
    store_nights["store_cost"].sum()
)
print(
    "Zero-order store-nights:",
    (store_nights["order_count"] == 0).sum()
)

print("\nStore-night summary:")
print(
    store_nights.groupby("store_id").agg(
        total_nights=("date", "count"),
        zero_order_nights=(
            "order_count",
            lambda x: (x == 0).sum()
        ),
        total_orders=("order_count", "sum")
    ).to_string()
)

print("\n--- ZERO-ORDER STORE-NIGHTS ---")

zero_nights = store_nights[
    store_nights["order_count"] == 0
]

print(
    zero_nights[
        ["store_id", "date", "order_count"]
    ].to_string(index=False)
)

# ==================================================
# 9. FINAL M2 SUMMARY
# ==================================================

print("\n========== M2 FINAL SUMMARY ==========")
print("Analysis nights:", total_nights)
print("Night-enabled stores:", len(night_stores))
print("Delivered night orders:", len(delivered))
print("Total net revenue:", round(delivered["net_revenue"].sum(), 2))
print("Total delivery costs:", round(delivered["total_delivery_cost"].sum(), 2))
print("Total fixed store costs:", round(total_store_night_cost, 2))
print(
    "Total matched refund adjustments:",
    round(linked_refunds["refund_revenue"].sum(), 2)
)
print(
    "Total contribution after refunds:",
    round(city_results["final_cm_after_refunds"].sum(), 2)
)
print("======================================")


# ==================================================
# 10. STORE-WISE PROFITABILITY
# ==================================================

store_results = delivered.groupby("store_id").agg(
    orders=("order_id", "count"),
    revenue=("net_revenue", "sum"),
    delivery_cost=("total_delivery_cost", "sum"),
    contribution=("contribution_before_store", "sum")
).reset_index()

store_results = night_stores[
    ["store_id", "city"]
].merge(
    store_results,
    on="store_id",
    how="left"
)

store_results = store_results.fillna(0)

store_results["store_fixed_cost"] = (
    total_nights * store_cost_per_night
)

store_results["final_contribution"] = (
    store_results["contribution"]
    - store_results["store_fixed_cost"]
)

print("\n--- STORE-WISE PROFITABILITY ---")
print(
    store_results.sort_values(
        "final_contribution"
    ).round(2).to_string(index=False)
)

#orders per store per night
store_results["orders_per_night"] = (
    store_results["orders"] / total_nights
)

print("\n--- STORE ORDER EFFICIENCY ---")
print(
    store_results[
        ["store_id", "city", "orders", "orders_per_night"]
    ].sort_values(
        "orders_per_night", ascending=False
    ).round(2).to_string(index=False)
)

#how many orders does each store need per night to cover its cost
store_results["contribution_per_order"] = (
    store_results["contribution"] / store_results["orders"]
)

store_results["break_even_orders_per_night"] = (
    store_results["store_fixed_cost"]
    / store_results["contribution_per_order"]
    / total_nights
)

print("\n--- BREAK-EVEN ANALYSIS ---")
print(
    store_results[
        [
            "store_id",
            "city",
            "orders_per_night",
            "break_even_orders_per_night"
        ]
    ].round(2).to_string(index=False)
)

#orders gap
store_results["additional_orders_needed"] = (
    store_results["break_even_orders_per_night"]
    - store_results["orders_per_night"]
)

print("\n--- ORDERS GAP TO BREAK EVEN ---")
print(
    store_results[
        ["store_id", "city", "additional_orders_needed"]
    ].round(2).to_string(index=False)
)