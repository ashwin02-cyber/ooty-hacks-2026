
import pandas as pd

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report

# 1. Create sample environmental data
data = {
    "temperature": [
        20, 25, 30, 35, 38, 40, 22, 28,
        32, 37, 42, 18, 26, 34, 39, 41,
        23, 31, 36, 43
    ],
    "humidity": [
        80, 70, 60, 40, 25, 20, 85, 65,
        50, 30, 15, 90, 75, 45, 22, 18,
        82, 55, 35, 10
    ],
    "wind_speed": [
        5, 8, 10, 15, 25, 30, 4, 9,
        12, 20, 35, 3, 7, 14, 28, 32,
        6, 11, 18, 40
    ],
    "risk": [
        "Low", "Low", "Low", "Medium", "High",
        "High", "Low", "Low", "Medium", "High",
        "High", "Low", "Low", "Medium", "High",
        "High", "Low", "Medium", "High", "High"
    ]
}

df = pd.DataFrame(data)

# 2. Separate input features and output label
X = df[["temperature", "humidity", "wind_speed"]]
y = df["risk"]

# 3. Split training and testing data
X_train, X_test, y_train, y_test = train_test_split(
    X, y,
    test_size=0.25,
    random_state=42,
    stratify=y
)

# 4. Create the machine learning model
model = RandomForestClassifier(
    n_estimators=100,
    random_state=42
)

# 5. Train the model
model.fit(X_train, y_train)

# 6. Test the model
predictions = model.predict(X_test)

accuracy = accuracy_score(y_test, predictions)

print("Model Accuracy:", accuracy)
print("\nClassification Report:")
print(classification_report(y_test, predictions))

# 7. Predict a new observation
new_data = pd.DataFrame({
    "temperature": [39],
    "humidity": [18],
    "wind_speed": [28]
})

result = model.predict(new_data)

print("Predicted Fire Risk:", result[0])
