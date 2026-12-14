
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# ==================================
# 1. LOAD DATASET
# ==================================

data = pd.read_csv(
    "dataset/Metro_Interstate_Traffic_Volume.csv"
)

print("Dataset Loaded Successfully!")
print("Original Shape:", data.shape)


# ==================================
# 2. DATA PREPROCESSING
# ==================================

# Handle missing holiday values
data["holiday"] = data["holiday"].fillna("No Holiday")

# Convert date into datetime
data["date_time"] = pd.to_datetime(
    data["date_time"],
    format="%d-%m-%Y %H:%M"
)

# Extract time features
data["hour"] = data["date_time"].dt.hour
data["day"] = data["date_time"].dt.day
data["month"] = data["date_time"].dt.month
data["day_of_week"] = data["date_time"].dt.dayofweek

print("\nData Cleaning Completed!")
print("Final Shape:", data.shape)
print("\nMissing Values:")
print(data.isnull().sum())


# ==================================
# 3. TRAFFIC STATISTICS
# ==================================

print("\n===== TRAFFIC STATISTICS =====")

print("Average Traffic:",
      data["traffic_volume"].mean())

print("Maximum Traffic:",
      data["traffic_volume"].max())

print("Minimum Traffic:",
      data["traffic_volume"].min())


# ==================================
# 4. TRAFFIC VOLUME DISTRIBUTION
# ==================================

plt.figure(figsize=(9, 5))

sns.histplot(
    data["traffic_volume"],
    bins=30,
    kde=True
)

plt.title("Traffic Volume Distribution")
plt.xlabel("Number of Vehicles")
plt.ylabel("Frequency")

plt.tight_layout()
plt.show()


# ==================================
# 5. TRAFFIC BY HOUR
# ==================================

hourly_traffic = data.groupby("hour")[
    "traffic_volume"
].mean()

plt.figure(figsize=(10, 5))

sns.lineplot(
    x=hourly_traffic.index,
    y=hourly_traffic.values,
    marker="o"
)

plt.title("Average Traffic by Hour")
plt.xlabel("Hour of the Day")
plt.ylabel("Average Vehicle Count")
plt.xticks(range(0, 24))

plt.tight_layout()
plt.show()


# ==================================
# 6. TRAFFIC BY WEATHER
# ==================================

weather_traffic = data.groupby("weather_main")[
    "traffic_volume"
].mean().sort_values(ascending=False)

plt.figure(figsize=(10, 5))

sns.barplot(
    x=weather_traffic.values,
    y=weather_traffic.index
)

plt.title("Average Traffic by Weather")
plt.xlabel("Average Vehicle Count")
plt.ylabel("Weather Condition")

plt.tight_layout()
plt.show()


# ==================================
# 7. TRAFFIC BY DAY OF WEEK
# ==================================

weekday_traffic = data.groupby("day_of_week")[
    "traffic_volume"
].mean()

plt.figure(figsize=(9, 5))

sns.barplot(
    x=weekday_traffic.index,
    y=weekday_traffic.values
)

plt.title("Average Traffic by Day of Week")
plt.xlabel("Day (0 = Monday, 6 = Sunday)")
plt.ylabel("Average Vehicle Count")

plt.tight_layout()
plt.show(block=False)


# ==========================================
# 9. MACHINE LEARNING - RANDOM FOREST
# ==========================================

import os
import joblib
import numpy as np

from sklearn.ensemble import RandomForestRegressor
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline
from sklearn.metrics import mean_absolute_error
from sklearn.metrics import mean_squared_error, r2_score

print("\n===== RANDOM FOREST MODEL TRAINING =====")

# Sort data by date
data = data.sort_values("date_time").reset_index(drop=True)

# Select input features
numeric_features = [
    "temp",
    "rain_1h",
    "snow_1h",
    "clouds_all",
    "hour",
    "day",
    "month",
    "day_of_week"
]

categorical_features = [
    "holiday",
    "weather_main",
    "weather_description"
]

features = numeric_features + categorical_features

# Target variable
X = data[features]
y = data["traffic_volume"]

# Split data chronologically (80% training, 20% testing)
split_index = int(len(data) * 0.8)

X_train = X.iloc[:split_index]
X_test = X.iloc[split_index:]

y_train = y.iloc[:split_index]
y_test = y.iloc[split_index:]

print("Training Records:", len(X_train))
print("Testing Records:", len(X_test))

# Preprocessing categorical features
preprocessor = ColumnTransformer(
    transformers=[
        ("category",
         OneHotEncoder(handle_unknown="ignore"),
         categorical_features),

        ("numbers", "passthrough", numeric_features)
    ]
)

# Create Random Forest model
model = Pipeline(steps=[
    ("preprocessor", preprocessor),

    ("regressor", RandomForestRegressor(
        n_estimators=150,
        random_state=42,
        n_jobs=-1,
        min_samples_leaf=2
    ))
])

# Train model
print("\nTraining Random Forest...")
model.fit(X_train, y_train)

print("Training Completed Successfully!")

# Make predictions
predictions = model.predict(X_test)

# Evaluate model
mae = mean_absolute_error(y_test, predictions)

rmse = np.sqrt(
    mean_squared_error(y_test, predictions)
)

r2 = r2_score(y_test, predictions)

print("\n===== MODEL PERFORMANCE =====")

print("MAE:", round(mae, 2))
print("RMSE:", round(rmse, 2))
print("R2 Score:", round(r2, 4))

# Save trained model
os.makedirs("models", exist_ok=True)

joblib.dump(model, "models/traffic_model_compressed.pkl", compress=3)

print("\nModel saved successfully!")
print("Location: models/traffic_model_compressed.pkl")

print("\n===== ML TRAINING COMPLETED =====")


# ==================================
# 8. IDENTIFY PEAK TRAFFIC HOUR
# ==================================

peak_hour = hourly_traffic.idxmax()

print("\n===== PEAK TRAFFIC ANALYSIS =====")
print("Peak Traffic Hour:", peak_hour)
print("Average Vehicles:", hourly_traffic.max())

print("\nEDA Completed Successfully!")
