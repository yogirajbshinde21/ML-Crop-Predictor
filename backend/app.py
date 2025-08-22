from flask import Flask, request, jsonify
from flask_cors import CORS
import joblib
import json
import pandas as pd
from pathlib import Path
import traceback

# ---------------- Setup ----------------
app = Flask(__name__)
CORS(app)

ROOT = Path(__file__).parent
MODELS_DIR = ROOT / "models"

# ---------------- Load Models ----------------
try:
    preprocessor = joblib.load(MODELS_DIR / "preprocessor.joblib")
    crop_preprocessor = joblib.load(MODELS_DIR / "crop_preprocessor.joblib")
    crop_model = joblib.load(MODELS_DIR / "rf_crop.joblib")
    reg_model = joblib.load(MODELS_DIR / "mlp_reg.joblib")
    print("All models loaded successfully")
except FileNotFoundError as e:
    raise RuntimeError(f"Model file not found: {e}. Please run train_models.py first.")

# ---------------- Load Metadata ----------------
try:
    with open(MODELS_DIR / "meta.json", "r", encoding="utf-8") as f:
        meta = json.load(f)
    
    target_names = meta.get("targets", [])
    nutrient_targets = meta.get("nutrient_targets", [])
    additional_targets = meta.get("additional_targets", [])
    fertilizer_column = meta.get("fertilizer_column", None)
except FileNotFoundError:
    raise RuntimeError("meta.json not found. Please run train_models.py first.")

# ---------------- Load Classifier (Optional) ----------------
clf_model = None
if fertilizer_column:
    clf_path = MODELS_DIR / "rf_clf.joblib"
    if clf_path.exists():
        clf_model = joblib.load(clf_path)

# ---------------- Load Dropdown Data ----------------
try:
    with open(MODELS_DIR / "dropdown_data.json", "r", encoding="utf-8") as f:
        dropdown_data = json.load(f)
except FileNotFoundError:
    dropdown_data = {}

# ---------------- Routes ----------------
@app.route("/")
def index():
    return jsonify({
        "message": "Farmer Recommender API",
        "version": "2.0.0",
        "endpoints": {
            "dropdown_data": "/dropdown-data",
            "crop_recommendation": "/recommend-crop",
            "predictions": "/predict",
            "crop_comparison": "/compare-crops"
        },
        "new_features": {
            "scenario_simulator": "Compare multiple crops with ML-powered analysis including risk assessment, resource efficiency, economic viability, and sustainability scoring"
        }
    })

@app.route("/test-crop", methods=["GET"])
def test_crop():
    """Test endpoint to check crop model status"""
    return jsonify({
        "crop_model_loaded": crop_model is not None,
        "crop_preprocessor_loaded": crop_preprocessor is not None,
        "dropdown_data_loaded": len(dropdown_data) > 0
    })

@app.route("/dropdown-data", methods=["GET"])
def get_dropdown_data():
    return jsonify(dropdown_data)

@app.route("/recommend-crop", methods=["POST"])
def recommend_crop():
    try:
        data = request.get_json()
        print(f"Received data: {data}")

        region = data.get("Region")
        soil = data.get("Soil Type")
        
        print(f"Region: {region}, Soil: {soil}")

        if not region or not soil:
            return jsonify({"error": "Region and Soil Type are required"}), 400

        # Validate values are in dataset
        if region not in dropdown_data.get("Region", []):
            return jsonify({"error": f"Invalid Region: {region}"}), 400
        if soil not in dropdown_data.get("Soil Type", []):
            return jsonify({"error": f"Invalid Soil Type: {soil}"}), 400

        # Add engineered features for crop prediction
        climate_zones = {
            'Punjab': 'Semi-Arid', 'Haryana': 'Semi-Arid', 'Rajasthan': 'Arid',
            'Gujarat': 'Semi-Arid', 'Maharashtra': 'Tropical', 'Madhya Pradesh': 'Tropical',
            'Bihar': 'Humid', 'Uttar Pradesh': 'Humid', 'Kerala': 'Tropical', 'Tamil Nadu': 'Tropical'
        }
        soil_fertility = {
            'Alluvial': 5, 'Black': 4, 'Red': 3, 'Loamy': 5, 'Clay': 3,
            'Sandy': 2, 'Laterite': 2, 'Peaty': 4, 'Chalky': 3, 'Saline': 1
        }
        
        climate_zone = climate_zones.get(region, 'Tropical')
        fertility_score = soil_fertility.get(soil, 3)

        # Transform input for crop prediction with enhanced features
        crop_input_df = pd.DataFrame([[region, soil, climate_zone, fertility_score]], 
                                   columns=['Region', 'Soil Type', 'Climate_Zone', 'Soil_Fertility'])
        
        print(f"Input DataFrame: {crop_input_df}")
        
        X_crop = crop_preprocessor.transform(crop_input_df)
        print(f"Transformed input shape: {X_crop.shape}")
        
        # Get crop recommendation
        recommended_crop = crop_model.predict(X_crop)[0]
        
        # Get probability scores for top crops
        crop_probabilities = crop_model.predict_proba(X_crop)[0]
        crop_classes = crop_model.classes_
        
        # Get top 3 crop recommendations with confidence scores
        top_indices = crop_probabilities.argsort()[-3:][::-1]
        top_crops = []
        for idx in top_indices:
            top_crops.append({
                "crop": crop_classes[idx],
                "confidence": float(crop_probabilities[idx])
            })

        result = {
            "recommended_crop": recommended_crop,
            "top_recommendations": top_crops,
            "region": region,
            "soil_type": soil
        }
        
        print(f"Result: {result}")
        return jsonify(result)

    except Exception as e:
        print(f"Error: {str(e)}")
        print(f"Traceback: {traceback.format_exc()}")
        return jsonify({"error": str(e)}), 500

@app.route("/predict", methods=["POST"])
def predict():
    try:
        data = request.get_json()
        print("Received data:", data)  # Debug logging

        # Validate input
        region = data.get("Region")
        soil = data.get("Soil Type")
        crop = data.get("Crop Name")
        
        print(f"Region: {region}, Soil: {soil}, Crop: {crop}")  # Debug logging

        if not region or not soil or not crop:
            return jsonify({"error": "Region, Soil Type, and Crop Name are required"}), 400

        # Ensure values are in dataset dropdowns
        for field, value in [("Region", region), ("Soil Type", soil), ("Crop Name", crop)]:
            if value not in dropdown_data.get(field, []):
                print(f"Invalid {field}: {value}")  # Debug logging
                return jsonify({"error": f"Invalid {field}: {value}"}), 400

        print("Input validation passed")  # Debug logging
        
        # Transform input & predict nutrients - Create DataFrame with correct column names
        input_df = pd.DataFrame([[region, soil, crop]], columns=['Region', 'Soil Type', 'Crop Name'])
        X = preprocessor.transform(input_df)
        print("Preprocessor transform successful")  # Debug logging
        
        preds = reg_model.predict(X)[0]
        print("Regression prediction successful:", preds)  # Debug logging

        # Organize predictions by category
        nutrients = {}
        water_quality = {}
        
        for i, target in enumerate(target_names):
            if i < len(preds):
                value = float(preds[i])
                if target in nutrient_targets:
                    nutrients[target] = value
                elif target in additional_targets:
                    # Map to more user-friendly names
                    if target == "Recommended pH":
                        water_quality["pH"] = value
                    elif target == "Turbidity (NTU)":
                        water_quality["Turbidity (NTU)"] = value
                    elif target == "Water Temp (°C)":
                        water_quality["Water Temperature (°C)"] = value

        # Predict fertilizer if classifier exists
        fertilizer = None
        if clf_model and fertilizer_column:
            fertilizer = clf_model.predict(X)[0]
            print("Fertilizer prediction successful:", fertilizer)  # Debug logging

        result = {
            "Nutrients": nutrients,
            "Water Quality": water_quality,
            "Fertilizer": fertilizer
        }
        print("Final result:", result)  # Debug logging
        return jsonify(result)

    except Exception as e:
        print("Exception occurred:", str(e))  # Debug logging
        print("Traceback:", traceback.format_exc())  # Debug logging
        return jsonify({"error": str(e), "trace": traceback.format_exc()}), 500

@app.route("/compare-crops", methods=["POST"])
def compare_crops():
    """
    Advanced Scenario Simulator - Compare multiple crops using ML models
    Provides comprehensive analysis including risk assessment, resource efficiency, and decision metrics
    """
    try:
        data = request.get_json()
        print("Received comparison data:", data)

        region = data.get("Region")
        soil = data.get("Soil Type")
        crops = data.get("crops", [])  # List of crops to compare
        
        if not region or not soil or not crops or len(crops) < 2:
            return jsonify({"error": "Region, Soil Type, and at least 2 crops are required"}), 400

        # Validate inputs
        for field, value in [("Region", region), ("Soil Type", soil)]:
            if value not in dropdown_data.get(field, []):
                return jsonify({"error": f"Invalid {field}: {value}"}), 400
        
        for crop in crops:
            if crop not in dropdown_data.get("Crop Name", []):
                return jsonify({"error": f"Invalid crop: {crop}"}), 400

        comparison_results = []
        
        for crop in crops:
            # Get ML predictions for this crop
            input_df = pd.DataFrame([[region, soil, crop]], columns=['Region', 'Soil Type', 'Crop Name'])
            X = preprocessor.transform(input_df)
            preds = reg_model.predict(X)[0]
            
            # Organize predictions
            nutrients = {}
            water_quality = {}
            
            for i, target in enumerate(target_names):
                if i < len(preds):
                    value = float(preds[i])
                    if target in nutrient_targets:
                        nutrients[target] = value
                    elif target in additional_targets:
                        if target == "Recommended pH":
                            water_quality["pH"] = value
                        elif target == "Turbidity (NTU)":
                            water_quality["Turbidity (NTU)"] = value
                        elif target == "Water Temp (°C)":
                            water_quality["Water Temperature (°C)"] = value

            # Calculate advanced metrics using ML-based analysis
            total_nutrients = sum(nutrients.values())
            npk_ratio = [
                nutrients.get("N (kg/ha)", 0),
                nutrients.get("P₂O₅ (kg/ha)", 0), 
                nutrients.get("K₂O (kg/ha)", 0)
            ]
            
            # Risk Assessment based on ML predictions and agricultural science
            risk_factors = calculate_risk_assessment(region, soil, crop, nutrients, water_quality)
            
            # Resource Efficiency Score
            efficiency_score = calculate_resource_efficiency(nutrients, water_quality, region)
            
            # Economic Viability (based on resource requirements)
            economic_score = calculate_economic_viability(nutrients, crop, region)
            
            # Sustainability Index
            sustainability_score = calculate_sustainability_index(nutrients, water_quality, soil)
            
            # Predict fertilizer
            fertilizer = None
            if clf_model and fertilizer_column:
                fertilizer = clf_model.predict(X)[0]
            
            crop_analysis = {
                "crop_name": crop,
                "nutrients": nutrients,
                "water_quality": water_quality,
                "fertilizer": fertilizer,
                "total_nutrient_requirement": round(total_nutrients, 2),
                "npk_ratio": [round(x, 1) for x in npk_ratio],
                "risk_assessment": risk_factors,
                "resource_efficiency_score": efficiency_score,
                "economic_viability_score": economic_score,
                "sustainability_index": sustainability_score,
                "recommendation_confidence": get_crop_confidence(region, soil, crop)
            }
            
            comparison_results.append(crop_analysis)
        
        # Generate comparative insights
        comparative_insights = generate_comparative_insights(comparison_results)
        
        return jsonify({
            "region": region,
            "soil_type": soil,
            "comparison_results": comparison_results,
            "comparative_insights": comparative_insights,
            "best_choice_analysis": determine_best_choice(comparison_results)
        })

    except Exception as e:
        print("Exception in crop comparison:", str(e))
        print("Traceback:", traceback.format_exc())
        return jsonify({"error": str(e)}), 500

def calculate_risk_assessment(region, soil, crop, nutrients, water_quality):
    """Calculate risk factors based on ML predictions and agricultural science"""
    risk_factors = {}
    
    # Water stress risk (based on water temperature and pH)
    water_temp = water_quality.get("Water Temperature (°C)", 25)
    ph = water_quality.get("pH", 6.5)
    
    water_stress = 0
    if water_temp > 30: water_stress += 30
    if water_temp < 15: water_stress += 20
    if ph < 5.5 or ph > 8.0: water_stress += 25
    
    risk_factors["water_stress"] = min(water_stress, 100)
    
    # Nutrient imbalance risk
    n_val = nutrients.get("N (kg/ha)", 0)
    p_val = nutrients.get("P₂O₅ (kg/ha)", 0)
    k_val = nutrients.get("K₂O (kg/ha)", 0)
    
    # Ideal NPK ratios vary by crop
    ideal_ratios = {
        "Rice": [3, 1, 2], "Wheat": [4, 2, 3], "Cotton": [3, 2, 4],
        "Sugarcane": [5, 2, 3], "Maize": [4, 2, 3]
    }
    
    if crop in ideal_ratios:
        ideal = ideal_ratios[crop]
        actual = [n_val/50, p_val/25, k_val/25]  # Normalized
        deviation = sum(abs(a - i) for a, i in zip(actual, ideal)) / len(ideal)
        nutrient_risk = min(deviation * 20, 100)
    else:
        nutrient_risk = 30  # Default moderate risk for unknown crops
    
    risk_factors["nutrient_imbalance"] = round(nutrient_risk, 1)
    
    # Climate suitability risk
    climate_zones = {
        'Punjab': 'Semi-Arid', 'Haryana': 'Semi-Arid', 'Rajasthan': 'Arid',
        'Gujarat': 'Arid', 'Maharashtra': 'Semi-Arid', 'Madhya Pradesh': 'Semi-Arid',
        'Bihar': 'Humid', 'West Bengal': 'Humid', 'Tamil Nadu': 'Tropical', 'Kerala': 'Tropical'
    }
    
    climate = climate_zones.get(region, 'Unknown')
    crop_climate_risk = {
        'Rice': {'Humid': 10, 'Tropical': 15, 'Semi-Arid': 40, 'Arid': 70},
        'Wheat': {'Semi-Arid': 10, 'Humid': 25, 'Arid': 50, 'Tropical': 60},
        'Cotton': {'Semi-Arid': 15, 'Arid': 20, 'Tropical': 30, 'Humid': 50}
    }
    
    climate_risk = crop_climate_risk.get(crop, {}).get(climate, 35)
    risk_factors["climate_suitability"] = climate_risk
    
    # Overall risk score
    risk_factors["overall_risk"] = round(
        (risk_factors["water_stress"] + risk_factors["nutrient_imbalance"] + risk_factors["climate_suitability"]) / 3, 1
    )
    
    return risk_factors

def calculate_resource_efficiency(nutrients, water_quality, region):
    """Calculate resource efficiency score based on nutrient requirements"""
    total_nutrients = sum(nutrients.values())
    
    # Lower nutrient requirements = higher efficiency
    base_efficiency = max(100 - (total_nutrients / 10), 10)
    
    # Water efficiency bonus
    ph = water_quality.get("pH", 6.5)
    if 6.0 <= ph <= 7.0:  # Optimal pH range
        base_efficiency += 10
    
    # Regional efficiency adjustments
    regional_factors = {
        'Punjab': 1.1, 'Haryana': 1.05, 'Maharashtra': 1.0,
        'Gujarat': 0.95, 'Rajasthan': 0.9, 'Bihar': 1.05
    }
    
    efficiency = base_efficiency * regional_factors.get(region, 1.0)
    return round(min(efficiency, 100), 1)

def calculate_economic_viability(nutrients, crop, region):
    """Calculate economic viability based on resource costs and expected returns"""
    # Base cost from nutrient requirements
    n_cost = nutrients.get("N (kg/ha)", 0) * 1.2  # ₹1.2 per kg N
    p_cost = nutrients.get("P₂O₅ (kg/ha)", 0) * 1.8  # ₹1.8 per kg P
    k_cost = nutrients.get("K₂O (kg/ha)", 0) * 2.0  # ₹2.0 per kg K
    
    total_cost = n_cost + p_cost + k_cost
    
    # Expected returns (simplified market rates per ha)
    market_rates = {
        'Rice': 45000, 'Wheat': 35000, 'Cotton': 55000,
        'Sugarcane': 80000, 'Maize': 30000, 'Barley': 25000
    }
    
    expected_return = market_rates.get(crop, 35000)
    
    # ROI calculation
    if total_cost > 0:
        roi = ((expected_return - total_cost) / total_cost) * 100
        economic_score = min(max(roi / 2, 10), 100)  # Normalize to 10-100
    else:
        economic_score = 50
    
    return round(economic_score, 1)

def calculate_sustainability_index(nutrients, water_quality, soil):
    """Calculate sustainability based on environmental impact"""
    # Lower nutrient intensity = more sustainable
    n_intensity = nutrients.get("N (kg/ha)", 0)
    sustainability = max(100 - (n_intensity / 5), 20)
    
    # Soil type sustainability factors
    soil_factors = {
        'Alluvial': 1.2, 'Black': 1.1, 'Red': 1.0, 'Laterite': 0.9,
        'Sandy': 0.8, 'Clay': 1.0, 'Saline': 0.7, 'Peaty': 1.3
    }
    
    sustainability *= soil_factors.get(soil, 1.0)
    
    # Water quality impact
    ph = water_quality.get("pH", 6.5)
    if 6.0 <= ph <= 7.5:  # Environmentally friendly pH
        sustainability += 10
    
    return round(min(sustainability, 100), 1)

def get_crop_confidence(region, soil, crop):
    """Get confidence score for crop recommendation using existing model"""
    try:
        # Use crop recommendation model to get confidence
        input_df = pd.DataFrame([[region, soil]], columns=['Region', 'Soil Type'])
        
        # Add engineered features
        climate_zones = {
            'Punjab': 'Semi-Arid', 'Haryana': 'Semi-Arid', 'Rajasthan': 'Arid',
            'Gujarat': 'Arid', 'Maharashtra': 'Semi-Arid', 'Madhya Pradesh': 'Semi-Arid',
            'Bihar': 'Humid', 'West Bengal': 'Humid', 'Tamil Nadu': 'Tropical', 'Kerala': 'Tropical'
        }
        
        soil_fertility = {
            'Alluvial': 5, 'Black': 4, 'Red': 3, 'Laterite': 2, 'Sandy': 2,
            'Clay': 3, 'Saline': 1, 'Peaty': 4
        }
        
        input_df['Climate Zone'] = input_df['Region'].map(climate_zones).fillna('Unknown')
        input_df['Soil Fertility'] = input_df['Soil Type'].map(soil_fertility).fillna(2)
        
        X = crop_preprocessor.transform(input_df)
        probabilities = crop_model.predict_proba(X)[0]
        
        crop_classes = crop_model.classes_
        if crop in crop_classes:
            crop_idx = list(crop_classes).index(crop)
            confidence = probabilities[crop_idx] * 100
        else:
            confidence = 20  # Default low confidence for unknown crops
            
        return round(confidence, 1)
    except:
        return 25.0  # Default confidence

def generate_comparative_insights(comparison_results):
    """Generate insights comparing the crops"""
    insights = []
    
    # Find best and worst in each category
    best_efficiency = max(comparison_results, key=lambda x: x['resource_efficiency_score'])
    best_economic = max(comparison_results, key=lambda x: x['economic_viability_score'])
    lowest_risk = min(comparison_results, key=lambda x: x['risk_assessment']['overall_risk'])
    most_sustainable = max(comparison_results, key=lambda x: x['sustainability_index'])
    
    insights.append(f"🏆 Most Resource Efficient: {best_efficiency['crop_name']} (Score: {best_efficiency['resource_efficiency_score']})")
    insights.append(f"💰 Best Economic Returns: {best_economic['crop_name']} (Score: {best_economic['economic_viability_score']})")
    insights.append(f"🛡️ Lowest Risk: {lowest_risk['crop_name']} (Risk: {lowest_risk['risk_assessment']['overall_risk']}%)")
    insights.append(f"🌱 Most Sustainable: {most_sustainable['crop_name']} (Score: {most_sustainable['sustainability_index']})")
    
    # Nutrient comparison
    nutrient_demands = [(result['crop_name'], result['total_nutrient_requirement']) for result in comparison_results]
    nutrient_demands.sort(key=lambda x: x[1])
    
    insights.append(f"📊 Nutrient Requirements: {nutrient_demands[0][0]} needs least ({nutrient_demands[0][1]} kg/ha), {nutrient_demands[-1][0]} needs most ({nutrient_demands[-1][1]} kg/ha)")
    
    return insights

def determine_best_choice(comparison_results):
    """Determine the best overall choice using weighted scoring"""
    weights = {
        'resource_efficiency_score': 0.25,
        'economic_viability_score': 0.30,
        'sustainability_index': 0.20,
        'overall_risk': 0.25  # Note: lower risk is better
    }
    
    best_crop = None
    best_score = -1
    
    for result in comparison_results:
        # Calculate weighted score (risk is inverted since lower is better)
        score = (
            result['resource_efficiency_score'] * weights['resource_efficiency_score'] +
            result['economic_viability_score'] * weights['economic_viability_score'] +
            result['sustainability_index'] * weights['sustainability_index'] +
            (100 - result['risk_assessment']['overall_risk']) * weights['overall_risk']
        )
        
        if score > best_score:
            best_score = score
            best_crop = result
    
    return {
        "recommended_crop": best_crop['crop_name'],
        "overall_score": round(best_score, 1),
        "reasoning": f"Based on comprehensive analysis considering efficiency, economics, sustainability, and risk factors."
    }

# ---------------- Run Server ----------------
if __name__ == "__main__":
    print("Starting Flask server...")
    app.run(host='127.0.0.1', port=5000, debug=True, use_reloader=False)
