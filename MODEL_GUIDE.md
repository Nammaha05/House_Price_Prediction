# House price model inputs and upgrade path

## Current model contract

The existing Linear Regression model expects exactly these eight numeric
features, in this order:

1. `OverallQual`
2. `GrLivArea`
3. `GarageCars`
4. `GarageArea`
5. `TotalBsmtSF`
6. `1stFlrSF`
7. `FullBath`
8. `YearBuilt`

The app verifies this order against both `feature_columns.pkl` and the model's
`feature_names_in_` before predicting. It sends only these values to the
estimator. Its prediction workflow applies `expm1` to the model output and
displays the estimate in USD.

The app does not pass location, property type/BHK, carpet area, built-up area,
bedrooms, half bathrooms, balconies, floors, property age, or parking to this
model. The current input page collects US location for context; property type
and the additional detail fields are no longer requested. Older in-session
history records keep any contextual fields they already contain.
`GrLivArea` is a distinct above-ground living-area feature; carpet area must
not be substituted for it. `FullBath`, garage capacity/area, basement area,
first-floor area, overall quality, and year built are actual model inputs.

## Prediction analysis dashboard

The dashboard visualizes the latest model estimate and the actual feature
values passed to the Ames model. Its area chart compares above-ground living,
first-floor, and basement areas; first-floor area is part of above-ground
living area, so these measures should not be added together. The area pie
chart shows shares of the entered above-ground living, basement, and garage
areas; it is not the property's total area or a quality score.

No market benchmark is bundled with the app. It therefore does not label an
estimate below, around, or above market. That comparison requires verified,
time-specific sold-property data matching the selected location and property
type. Prediction history is held in Streamlit session memory, keyed by the
signed-in user, and can be cleared in the app; it is not persisted to Supabase
or another database.

## Dataset recommendation

For a national US estimate, use licensed transaction-level sold-property data
from an MLS provider or a commercial provider such as ATTOM/CoreLogic, subject
to its licensing and permitted-use terms. A training row should include the
actual sale price and date, state/county/ZIP or another consistent location
identifier, property type, living-area measurements, bedrooms/bathrooms, and
other fields collected consistently across markets.

For an open regional prototype, the King County house-sales dataset
(`kc_house_data.csv`) is a useful Seattle-area example, but it does not
represent all US markets. FHFA House Price Index and Zillow Home Value Index
data are useful for geographic trends, but are aggregate indexes rather than
individual-property sale rows and cannot by themselves train this
property-level predictor.

## Training and integration

1. Define the prediction target explicitly (for example, actual sale price in
   USD) and document units, sale dates, coverage, and data rights.
2. Clean missing values and inconsistent measurements; prevent target leakage.
   Split evaluation data by later sale dates and held-out locations so nearby
   transactions do not make results look artificially strong.
3. Build preprocessing and the estimator as one versioned pipeline. Encode
   location and property type consistently, and evaluate MAE/RMSE overall and
   by region and property type. If training on log sale price, preserve and
   test the inverse transform used at prediction time.
4. Save the new model and its ordered feature schema under new filenames.
   Test the pipeline against held-out examples and the app's input contract
   before proposing it for use.
5. Keep `house_price_model.pkl` and `feature_columns.pkl` unchanged until the
   updated model is reviewed and explicitly approved for replacement.
