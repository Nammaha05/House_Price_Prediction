# House Price Prediction

A machine learning-based web application that predicts house prices using property features. Users can enter house details, get estimated prices, and explore visualizations to understand property values.

## Features
- User signup and login
- House price prediction using Machine Learning
- Prediction history
- Interactive charts and visualizations
- Simple and user-friendly interface

## Technologies Used
- Python
- Streamlit
- Scikit-learn
- Pandas, NumPy
- Matplotlib
- Supabase (Authentication and Database)

## Machine Learning Model
Linear Regression is used to predict house prices based on selected property features.

## Run Locally

1. Clone the repository:
   ```bash
   git clone YOUR_REPOSITORY_URL
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Configure your Supabase credentials in Streamlit secrets.
4. Run the application:
   ```bash
   streamlit run app.py
   ```

##Live link: https://house-price-prediction-x874.onrender.com/

## Dataset
The model is trained using the Ames Housing dataset.

## Note
Predicted prices are estimates and may differ from actual market prices.
