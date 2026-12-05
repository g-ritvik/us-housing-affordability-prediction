
import json
from datetime import datetime

import joblib
import numpy as np
import pandas as pd

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

from src.utils.model_utils import PROJECT_ROOT, SELECTED_FEATURES


# ============================================================
# 1. API CONFIGURATION
# ============================================================
ARTIFACT_PATH = (
    PROJECT_ROOT / "artifacts" / "ridge_housing_affordability.joblib"
)

GEOGRAPHY_LOOKUP_PATH = (
    PROJECT_ROOT / "src" / "api" / "data" / "geography_lookup.json"
)

HTML_PATH = PROJECT_ROOT / "src" / "api" / "templates" / "index.html"

app = FastAPI(
    title="US Housing Affordability Prediction API",
    description=(
        "Predicts the percentage of households spending "
        "30% or less of their income on housing, at the ZIP-code level."
    ),
    version="1.0.0"
)

model = joblib.load(ARTIFACT_PATH)

with open(GEOGRAPHY_LOOKUP_PATH, "r", encoding="utf-8") as file:
    geography_records = json.load(file)

VALID_GEOGRAPHIES = {
    (item["State"], item["City"], item["Metro"])
    for item in geography_records
}


# ============================================================
# 2. REQUEST VALIDATION
# ============================================================
class HousingFeatures(BaseModel):
    Month: str = Field(pattern=r"^\d{1,2}/\d{1,2}/\d{4}$")
    State: str = Field(min_length=2, max_length=2)
    City: str = Field(min_length=1)
    Metro: str = Field(min_length=1)

    OwnerPercent: float = Field(ge=0, le=100)
    MedianHomeLengthofResidence: float = Field(ge=0)
    AvgNumberofChildren: float = Field(ge=0)
    AvgHouseholdSize: float = Field(gt=0)
    AvgGenerationsinHousehold: float = Field(gt=0)
    YoungAdultinHouseholdPercent: float = Field(ge=0, le=100)
    SeniorAdultinHouseholdPercent: float = Field(ge=0, le=100)

    model_config = {
        "json_schema_extra": {
            "example": {
                "Month": "7/1/2026",
                "State": "MA",
                "City": "West Springfield",
                "Metro": "Springfield, MA",
                "OwnerPercent": 62.28,
                "MedianHomeLengthofResidence": 11.0,
                "AvgNumberofChildren": 0.57,
                "AvgHouseholdSize": 2.37,
                "AvgGenerationsinHousehold": 1.53,
                "YoungAdultinHouseholdPercent": 7.57,
                "SeniorAdultinHouseholdPercent": 13.49
            }
        }
    }

    @field_validator("Month")
    @classmethod
    def validate_month(cls, value):
        try:
            datetime.strptime(value, "%m/%d/%Y")
        except ValueError:
            raise ValueError(
                "Month must be a valid date in M/D/YYYY format."
            )

        return value


# ============================================================
# 3. WEB INTERFACE
# ============================================================
@app.get("/", include_in_schema=False)
def home():
    return FileResponse(HTML_PATH)

@app.get("/geography")
def get_geography():
    return geography_records


# ============================================================
# 4. PREDICTION ENDPOINT
# ============================================================
@app.post("/predict")
def predict_affordability(features: HousingFeatures):

    geography = (
        features.State,
        features.City,
        features.Metro
    )

    if geography not in VALID_GEOGRAPHIES:
        raise HTTPException(
            status_code=422,
            detail=(
                "The State, City, and Metro combination "
                "was not found in the available dataset."
            )
        )

    input_data = pd.DataFrame(
        [features.model_dump()],
        columns=SELECTED_FEATURES
    )

    raw_prediction = float(model.predict(input_data)[0])
    prediction = float(np.clip(raw_prediction, 0, 100))

    return {
        "predicted_affordability_percentage": round(prediction, 2),
        "raw_prediction": round(raw_prediction, 2),
        "prediction_clipped": raw_prediction != prediction
    }
