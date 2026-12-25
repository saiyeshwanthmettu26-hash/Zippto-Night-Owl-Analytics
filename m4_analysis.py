import duckdb

con = duckdb.connect()
result = con.execute("""
SELECT
    experiment_group,
    COUNT(*) AS assigned_users
FROM read_csv_auto('data/experiment_assignment.csv')
GROUP BY experiment_group
""").fetchdf()

print("\n--- M4: EXPERIMENT GROUP CHECK ---")
print(result.to_string(index=False))

#statistical 
import pandas as pd
from scipy.stats import ttest_ind

assignments = pd.read_csv("data/experiment_assignment.csv")
orders = pd.read_csv("data/cleaned_orders.csv")

orders["hour"] = pd.to_datetime(orders["created_at_ist"]).dt.hour
night_orders = orders[
    (orders["hour"].isin([0, 1, 2, 3])) &
    (orders["status"].isin(["DELIVERED", "CANCELLED"]))
]

counts = night_orders.groupby("customer_id").size()

users = assignments[["customer_id", "experiment_group"]].copy()
users["night_orders"] = users["customer_id"].map(counts).fillna(0)

free = users.loc[users["experiment_group"] == "free_delivery", "night_orders"]
control = users.loc[users["experiment_group"] == "control", "night_orders"]

test = ttest_ind(free, control, equal_var=False)

print("\n--- M4: STATISTICAL TEST ---")
print("Free delivery average:", free.mean())
print("Control average:", control.mean())
print("P-value:", test.pvalue)


#business implication night orders 
result = con.execute("""
SELECT
    a.experiment_group,
    COUNT(*) AS night_delivered_orders,
    ROUND(SUM(o.delivery_fee), 2) AS delivery_fee_collected,
    ROUND(AVG(o.delivery_fee), 2) AS avg_delivery_fee
FROM read_csv_auto('data/experiment_assignment.csv') a
JOIN read_csv_auto('data/cleaned_orders.csv') o
    ON a.customer_id = o.customer_id
WHERE EXTRACT(HOUR FROM o.created_at_ist) IN (0, 1, 2, 3)
  AND o.status = 'DELIVERED'
GROUP BY a.experiment_group
ORDER BY a.experiment_group
""").fetchdf()

print("\n--- M4: DELIVERY FEE IMPACT ---")
print(result.to_string(index=False))

#financial impact

# M4: FINANCIAL IMPACT BY EXPERIMENT GROUP

import pandas as pd

assignments = pd.read_csv("data/experiment_assignment.csv")
orders = pd.read_csv("data/cleaned_orders.csv")
rider_costs = pd.read_csv("data/cost_rider_by_hour.csv")

# Identify night orders
orders["hour"] = pd.to_datetime(orders["created_at_ist"]).dt.hour

night = orders[
    (orders["hour"].isin([0, 1, 2, 3])) &
    (orders["status"] == "DELIVERED")
].copy()

# Attach rider cost for each order
night = night.merge(rider_costs, on="hour", how="left")

# Calculate contribution per order
night["contribution"] = (
    0.22 * (night["gmv"] - night["discount"])
    + night["delivery_fee"]
    - night["rider_cost_per_order"]
    - 7
)


# Attach experiment groups
night = night.merge(
    assignments[["customer_id", "experiment_group"]],
    on="customer_id",
    how="inner"
)

# Count all assigned users, including users with zero orders
user_summary = assignments.groupby("experiment_group")["customer_id"].nunique()

results = night.groupby("experiment_group").agg(
    delivered_orders=("order_id", "count"),
    total_contribution=("contribution", "sum")
)

results["assigned_users"] = user_summary
results["contribution_per_user"] = (
    results["total_contribution"] / results["assigned_users"]
)

print("\n--- M4: FINANCIAL IMPACT ---")
print(results.round(2).to_string())

# Estimate difference at the treatment-group size
difference = (
    results.loc["free_delivery", "contribution_per_user"]
    - results.loc["control", "contribution_per_user"]
)

extra_impact = difference * results.loc["free_delivery", "assigned_users"]

print("\nContribution difference per assigned user:", round(difference, 2))
print("Estimated impact across free-delivery group:", round(extra_impact, 2))


#randomization

import pandas as pd

assignments = pd.read_csv("data/experiment_assignment.csv")

print("\n--- RANDOMISATION CHECK ---")

print("\nCustomers in each group:")
print(assignments["experiment_group"].value_counts())

print("\nAssignment dates:")
print(assignments.groupby(
    ["assigned_at", "experiment_group"]
).size().unstack(fill_value=0))

print("\nDuplicate customer assignments:")
print(assignments["customer_id"].duplicated().sum())





# M4: CONVERSION RATE Conversion rate means the percentage of assigned customers who placed at least one night order.

import pandas as pd

assignments = pd.read_csv("data/experiment_assignment.csv")
orders = pd.read_csv("data/cleaned_orders.csv")

orders["hour"] = pd.to_datetime(orders["created_at_ist"]).dt.hour

night_orders = orders[
    (orders["hour"].isin([0, 1, 2, 3])) &
    (orders["status"].isin(["DELIVERED", "CANCELLED"]))
]

customers_with_orders = night_orders.groupby("customer_id").size()

assignments["placed_night_order"] = (
    assignments["customer_id"].isin(customers_with_orders.index)
)

result = assignments.groupby("experiment_group").agg(
    assigned_customers=("customer_id", "nunique"),
    converted_customers=("placed_night_order", "sum")
)

result["conversion_rate_pct"] = (
    result["converted_customers"] / result["assigned_customers"] * 100
)

print("\n--- M4: CONVERSION RATE ---")
print(result.round(2).to_string())


#AOV means the average amount customers spend on one order.

# M4: AVERAGE ORDER VALUE

import pandas as pd

assignments = pd.read_csv("data/experiment_assignment.csv")
orders = pd.read_csv("data/cleaned_orders.csv")

orders["hour"] = pd.to_datetime(orders["created_at_ist"]).dt.hour

night = orders[
    (orders["hour"].isin([0, 1, 2, 3])) &
    (orders["status"] == "DELIVERED")
]

night = night.merge(
    assignments[["customer_id", "experiment_group"]],
    on="customer_id"
)

result = night.groupby("experiment_group").agg(
    delivered_orders=("order_id", "count"),
    total_gmv=("gmv", "sum"),
    average_order_value=("gmv", "mean")
)

print("\n--- M4: AOV ---")
print(result.round(2).to_string())



# M4: 95% CONFIDENCE INTERVALS

import pandas as pd
import numpy as np

assignments = pd.read_csv("data/experiment_assignment.csv")
orders = pd.read_csv("data/cleaned_orders.csv")
rider_costs = pd.read_csv("data/cost_rider_by_hour.csv")

orders["hour"] = pd.to_datetime(orders["created_at_ist"]).dt.hour

# Keep night orders (00:00 to 03:59)
night = orders[orders["hour"].isin([0, 1, 2, 3])].copy()

# Frequency and conversion: delivered + cancelled orders
genuine = night[night["status"].isin(["DELIVERED", "CANCELLED"])]

counts = genuine.groupby("customer_id").size()

# Delivered orders for AOV and margin
delivered = night[night["status"] == "DELIVERED"].copy()

delivered = delivered.merge(
    rider_costs,
    on="hour",
    how="left"
)

delivered["contribution"] = (
    0.22 * (delivered["gmv"] - delivered["discount"])
    + delivered["delivery_fee"]
    - delivered["rider_cost_per_order"]
    - 7
)

# Build one row per assigned customer
users = assignments[["customer_id", "experiment_group"]].copy()

users["orders"] = users["customer_id"].map(counts).fillna(0)

users["converted"] = (users["orders"] > 0).astype(int)

# Customer-level AOV components
aov_data = delivered.groupby("customer_id").agg(
    gmv_sum=("gmv", "sum"),
    order_count=("order_id", "count"),
    margin=("contribution", "sum")
)

users = users.merge(
    aov_data,
    on="customer_id",
    how="left"
)

users[["gmv_sum", "order_count", "margin"]] = (
    users[["gmv_sum", "order_count", "margin"]].fillna(0)
)

control = users[users["experiment_group"] == "control"].reset_index(drop=True)
free = users[users["experiment_group"] == "free_delivery"].reset_index(drop=True)

# Bootstrap confidence intervals
rng = np.random.default_rng(42)
iterations = 2000

def calculate_metrics(sample):
    conversion = sample["converted"].mean()
    frequency = sample["orders"].mean()

    total_orders = sample["order_count"].sum()
    aov = (
        sample["gmv_sum"].sum() / total_orders
        if total_orders > 0 else 0
    )

    margin = sample["margin"].mean()

    return np.array([conversion, frequency, aov, margin])

differences = []

for _ in range(iterations):
    control_sample = control.iloc[
        rng.integers(0, len(control), len(control))
    ]

    free_sample = free.iloc[
        rng.integers(0, len(free), len(free))
    ]

    differences.append(
        calculate_metrics(free_sample)
        - calculate_metrics(control_sample)
    )

differences = np.array(differences)

names = [
    "Conversion rate difference",
    "Frequency difference (orders/customer)",
    "AOV difference (₹)",
    "Contribution difference per assigned customer (₹)"
]

print("\n--- M4: 95% CONFIDENCE INTERVALS ---")

for i, name in enumerate(names):
    lower = np.percentile(differences[:, i], 2.5)
    upper = np.percentile(differences[:, i], 97.5)
    estimate = differences[:, i].mean()

    print(f"{name}:")
    print(f"  Difference: {estimate:.4f}")
    print(f"  95% CI: ({lower:.4f}, {upper:.4f})")



# M4: WEEKLY NOVELTY EFFECT
#check whether the free-delivery effect continued over time or was strongest only during the first few weeks.

import pandas as pd

assignments = pd.read_csv("data/experiment_assignment.csv")
orders = pd.read_csv("data/cleaned_orders.csv")

orders["created_at_ist"] = pd.to_datetime(orders["created_at_ist"])

night = orders[
    (orders["created_at_ist"].dt.hour.isin([0, 1, 2, 3])) &
    (orders["status"].isin(["DELIVERED", "CANCELLED"]))
].copy()

night = night.merge(
    assignments[["customer_id", "experiment_group"]],
    on="customer_id"
)

# Week starting Monday
night["week"] = (
    night["created_at_ist"]
    .dt.to_period("W-SUN")
    .apply(lambda x: x.start_time.date())
)

weekly_orders = night.groupby(
    ["week", "experiment_group"]
).size().unstack(fill_value=0)

# Divide by all assigned customers in each group
group_sizes = assignments["experiment_group"].value_counts()

weekly_orders["control_per_user"] = (
    weekly_orders["control"] / group_sizes["control"]
)

weekly_orders["free_per_user"] = (
    weekly_orders["free_delivery"] / group_sizes["free_delivery"]
)

weekly_orders["lift_pct"] = (
    (weekly_orders["free_per_user"] /
     weekly_orders["control_per_user"] - 1) * 100
)

print("\n--- M4: WEEKLY NOVELTY EFFECT ---")
print(weekly_orders.round(4).to_string())
