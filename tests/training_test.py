# ignore this
import pandas as pd
from sklearn.model_selection import train_test_split
from catboost import CatBoostRegressor
## from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score
import joblib

df = pd.read_csv("model/observation_national_2009_monthly_averages.csv")

X = df.drop(columns=["monthly_average"])
y = df["monthly_average"]


X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size = 0.2,
    random_state = 230,
)
model =CatBoostRegressor()
model.fit(X_train, y_train)

y_pred = model.predict(X_test)

r2 = r2_score(y_test, y_pred)

print(r2)

