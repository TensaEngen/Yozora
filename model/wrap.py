from flask import Flask, json, request, jsonify
import joblib
import pandas as pd
# from streamlit import columns
# from streamlit import columns
Yozora = Flask(__name__)    


model = joblib.load("model/Yozora_model")
# Categorical_data =["region_code","location_name", "item_name","indicator_name","measure_name","base_period","unit"]


FIELDS = ["region_code","location_name","item_code","item_name","indicator_name","measure_name","base_period","unit,month","monthly_average","observation_count"]

@Yozora.route("/predict", methods = ["POST"])
def predict():
    data = request.get_json(silent = True)
    if not isinstance(data,dict) or any(f not in data for f in FIELDS):
        return jsonify(error = f"Required fields: {FIELDS}"), 400
    try:
        row = pd.DataFrame([data], columns = FIELDS)
        cols = row.select_dtypes(exclude="number").columns
        row = pd.get_dummies(row, columns = cols)
        row = row.reindex(columns = columns, fill_value=0)
        result = model.predict(row).tolist()[0]
    except (ValueError, TypeError) as e:
        return jsonify(error = str(e)), 400
    return jsonify(prediction=result)    
 

#     row = pd.DataFrame([data])



# def index():
#     return "fawkkkkkkkk"
@Yozora.route("/")
def if_it_works():
    return jsonify (fields = FIELDS)

if __name__ == "__main__":
    Yozora.run(port=5000)