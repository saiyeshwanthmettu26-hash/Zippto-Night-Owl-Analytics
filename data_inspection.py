
import pandas as pd

# Load the main orders dataset
orders = pd.read_csv("data/orders.csv")

# 1. Dataset size
print("Total rows and columns:", orders.shape)

# 2. Column names
print("\nColumn names:")
print(orders.columns.tolist())

# 3. First 5 records
print("\nFirst 5 records:")
print(orders.head())

# 4. Data types and missing values
print("\nDataset information:")
orders.info()

print("\nMissing values:")
print(orders.isnull().sum())

# 5. Duplicate records
print("\nDuplicate rows:", orders.duplicated().sum())



# Check duplicate order IDs
print("\nDUPLICATE ORDER IDs:")
print(orders["order_id"].duplicated().sum())

# Check missing promised minutes
print("\nMISSING PROMISED MINUTES:")
print(orders[orders["promised_minutes"].isna()].head(10))

# Check promo code values
print("\nPROMO CODE SAMPLE:")
print(orders["promo_code"].value_counts(dropna=False).head(10))

# Check order status
print("\nORDER STATUS:")
print(orders["status"].value_counts(dropna=False))


print("\nDUPLICATE ORDER ID COUNT:")
print(orders["order_id"].duplicated().sum())

print("\nEXAMPLE DUPLICATE ORDERS:")
duplicate_orders = orders[
    orders["order_id"].duplicated(keep=False)
]

print(duplicate_orders.head(10).to_string())

print("\nPROMISED MINUTES DATA TYPE:")
print(orders["promised_minutes"].dtype)

print("\nMISSING PROMISED MINUTES:")
print(orders["promised_minutes"].isna().sum())


# Count how frequently each order ID appears

order_counts = orders["order_id"].value_counts()

print("\nORDER IDs APPEARING MORE THAN ONCE:")
print(order_counts[order_counts > 1].value_counts())

# Show one order ID with repeated records
repeated_id = order_counts[order_counts > 1].index[0]

print("\nEXAMPLE REPEATED ORDER:")
print(
    orders[orders["order_id"] == repeated_id].to_string(index=False)
)


print("\nSOURCE SYSTEM DISTRIBUTION:")
print(duplicate_orders["source_system"].value_counts())

print("\nCITY SPELLING VARIATIONS:")
print(duplicate_orders["city"].value_counts())

print("\nCHECK DUPLICATE ORDER IDs:")
print(duplicate_orders["order_id"].nunique())


# Count timestamps ending with Z (UTC)

utc_count = orders["created_at"].str.endswith("Z").sum()

print("UTC timestamp records:", utc_count)

print("\nSample UTC records:")
print(
    orders[orders["created_at"].str.endswith("Z")]
    [["order_id", "created_at", "source_system"]]
    .head(10)
)

# Convert mixed timestamp formats into UTC first
orders["created_at_ist"] = (
    pd.to_datetime(
        orders["created_at"],
        format="mixed",
        utc=True
    )
    .dt.tz_convert("Asia/Kolkata")
)

print("\nCONVERTED TIMESTAMPS:")
print(orders[["created_at", "created_at_ist"]].head(10))



raw = orders["created_at"]

is_utc = raw.str.endswith("Z")

orders["created_at_ist"] = pd.Series(
    pd.NaT,
    index=orders.index,
    dtype="datetime64[ns, Asia/Kolkata]"
)

# Convert legacy_pos timestamps from UTC to IST
orders.loc[is_utc, "created_at_ist"] = (
    pd.to_datetime(raw[is_utc], utc=True)
    .dt.tz_convert("Asia/Kolkata")
)

# App timestamps are already IST
orders.loc[~is_utc, "created_at_ist"] = (
    pd.to_datetime(raw[~is_utc])
    .dt.tz_localize("Asia/Kolkata")
)

print(orders[["source_system", "created_at", "created_at_ist"]].head(10))


# Select all rows having repeated order IDs
duplicate_orders = orders[
    orders["order_id"].duplicated(keep=False)
]


# 1. Find repeated order IDs
duplicate_orders = orders[
    orders["order_id"].duplicated(keep=False)
]

# 2. Find IDs appearing in multiple systems
source_check = duplicate_orders.groupby("order_id")[
    "source_system"
].nunique()

cross_system_ids = source_check[
    source_check > 1
].index

# 3. Extract matching records
cross_system_orders = orders[
    orders["order_id"].isin(cross_system_ids)
]

# 4. Sort and display matching records together
cross_system_orders_sorted = cross_system_orders.sort_values(
    ["order_id", "source_system"]
)

print(
    cross_system_orders_sorted[
        [
            "order_id",
            "source_system",
            "created_at_ist",
            "city",
            "status",
            "gmv",
            "discount",
            "delivery_fee"
        ]
    ].head(20).to_string(index=False)
)


# Compare important business columns for each repeated ID

check_columns = [
    "created_at_ist",
    "status",
    "gmv",
    "discount",
    "delivery_fee"
]

comparison = cross_system_orders.groupby("order_id")[
    check_columns
].nunique()

# Count IDs where at least one compared column differs
mismatched_ids = comparison[
    (comparison > 1).any(axis=1)
]

print("Total cross-system IDs:", len(comparison))
print("Fully matching IDs:", len(comparison) - len(mismatched_ids))
print("Mismatched IDs:", len(mismatched_ids))

print("\nMismatch details:")
print(mismatched_ids.head(10))


# Select IDs repeated within the same source system
same_system_orders = duplicate_orders[
    ~duplicate_orders["order_id"].isin(cross_system_ids)
]

print("Rows:", len(same_system_orders))

print("\nRepeated IDs by source:")
print(same_system_orders["source_system"].value_counts())

print("\nExamples:")
print(
    same_system_orders[
        [
            "order_id",
            "source_system",
            "created_at_ist",
            "city",
            "status",
            "gmv",
            "discount",
            "delivery_fee"
        ]
    ].sort_values("order_id").head(20).to_string(index=False)
)

same_system_comparison = same_system_orders.groupby("order_id").agg(
    row_count=("order_id", "size"),
    timestamp_count=("created_at_ist", "nunique"),
    status_count=("status", "nunique"),
    gmv_count=("gmv", "nunique"),
    discount_count=("discount", "nunique"),
    fee_count=("delivery_fee", "nunique")
)

mismatched_same_system = same_system_comparison[
    (same_system_comparison["timestamp_count"] > 1) |
    (same_system_comparison["status_count"] > 1) |
    (same_system_comparison["gmv_count"] > 1) |
    (same_system_comparison["discount_count"] > 1) |
    (same_system_comparison["fee_count"] > 1)
]

print("Total repeated IDs:", len(same_system_comparison))
print("Matching IDs:", len(same_system_comparison) - len(mismatched_same_system))
print("Mismatched IDs:", len(mismatched_same_system))

print("\nMismatch examples:")
print(mismatched_same_system.head(10))

orders["city_clean"] = (
    orders["city"]
    .str.strip()
    .str.lower()
    .replace({
        "bangalore": "bengaluru",
        "blr": "bengaluru",
        "bombay": "mumbai",
        "gurgaon": "gurugram",
        "hyd": "hyderabad"
    })
)

check_df = orders.copy()

check_df["city"] = orders["city_clean"]

duplicate_check = check_df[
    check_df["order_id"].duplicated(keep=False)
]

all_columns_check = duplicate_check.groupby("order_id").nunique()

# Count columns having different values within each order ID
mismatch_counts = all_columns_check.gt(1).sum(axis=1)

print(
    "IDs with differences in any column:",
    (mismatch_counts > 0).sum()
)

print("\nColumns with differences:")

print(
    all_columns_check.gt(1)
    .sum()
    .sort_values(ascending=False)
)


# Keep app records first when an order exists in both systems
orders_sorted = orders.sort_values(
    by="source_system",
    key=lambda col: col.map({
        "app": 0,
        "legacy_pos": 1
    }),
    kind="stable"
)

# Remove repeated order IDs
orders_clean = orders_sorted.drop_duplicates(
    subset="order_id",
    keep="first"
).copy()

print("Original rows:", len(orders))
print("Cleaned rows:", len(orders_clean))
print("Rows removed:", len(orders) - len(orders_clean))
print(
    "Remaining duplicate IDs:",
    orders_clean["order_id"].duplicated().sum()
)

# Check test and genuine orders
print("Test order counts:")
print(orders_clean["is_test"].value_counts())

print("\nTest orders by city:")
print(
    orders_clean[orders_clean["is_test"] == True]
    ["city_clean"]
    .value_counts()
)


 # Remove test orders from business analysis
orders_business = orders_clean[
    orders_clean["is_test"] == False
].copy()

print("Before removing test orders:", len(orders_clean))
print("Test orders removed:",
      (orders_clean["is_test"] == True).sum())
print("Genuine orders:", len(orders_business))

print("\nRemaining test orders:",
      orders_business["is_test"].sum())

print("Order status counts:")
print(orders_business["status"].value_counts())

print("\nGMV statistics by status:")
print(
    orders_business.groupby("status")["gmv"]
    .agg(["count", "sum", "mean"])
)

print("\nNegative GMV rows:")
print((orders_business["gmv"] < 0).sum())

print("\nNegative discount rows:")
print((orders_business["discount"] < 0).sum())

cancelled = orders_business[
    orders_business["status"] == "CANCELLED"
]

print("CANCELLED ORDER SUMMARY:")

print(
    cancelled[
        ["gmv", "discount", "delivery_fee",
         "promised_minutes", "delivered_minutes"]
    ].describe()
)

print("\nSAMPLE CANCELLED ORDERS:")

print(
    cancelled[
        ["order_id", "gmv", "discount",
         "delivery_fee", "delivered_minutes"]
    ].head(10)
)


refunded = orders_business[
    orders_business["status"] == "REFUNDED"
]

print("REFUNDED ORDER SUMMARY:")

print(
    refunded[
        ["gmv", "discount", "delivery_fee",
         "promised_minutes", "delivered_minutes"]
    ].describe()
)

print("\nSAMPLE REFUNDED ORDERS:")

print(
    refunded[
        ["order_id", "gmv", "discount",
         "delivery_fee", "delivered_minutes"]
    ].head(10)
)

refund_ids = refunded["order_id"].str.replace(
    "-R", "", regex=False
)

original_exists = refund_ids.isin(
    orders_business["order_id"]
)

print("Total refund records:", len(refunded))
print("Original orders found:", original_exists.sum())
print("Original orders missing:", (~original_exists).sum())


#verify refund amount to check  whether every refund exatly reverses its orgignal orders gmv
refund_check = refunded[
    ["order_id", "gmv"]
].copy()

refund_check["original_order_id"] = (
    refund_check["order_id"].str.replace(
        "-R", "", regex=False
    )
)

original_gmv = orders_business[
    ["order_id", "gmv"]
].rename(columns={
    "order_id": "original_order_id",
    "gmv": "original_gmv"
})

refund_check = refund_check.merge(
    original_gmv,
    on="original_order_id",
    how="left"
)

refund_check["amount_difference"] = (
    refund_check["original_gmv"] +
    refund_check["gmv"]
)

print("Exact full refunds:",
      (refund_check["amount_difference"].abs() < 0.01).sum())

print("Partial or mismatched refunds:",
      (refund_check["amount_difference"].abs() >= 0.01).sum())


print("Final business dataset:")
print("Rows:", len(orders_business))
print("Duplicate order IDs:",
      orders_business["order_id"].duplicated().sum())
print("Test orders:",
      orders_business["is_test"].sum())

orders_business.to_csv(
    "data/cleaned_orders.csv",
    index=False
)

print("Cleaned dataset saved successfully!")


import os

print(os.listdir("data"))