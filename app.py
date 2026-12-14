
import streamlit as st
import pandas as pd
import numpy as np
import joblib
import re
import time
from datetime import date, datetime

import auth_service

# Page configuration
st.set_page_config(
    page_title="House Price Prediction System",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.html(
    """
    <style>
    [data-testid="stLayoutWrapper"]:has(> .st-key-main_header) {
        position: sticky;
        top: 0;
        z-index: 1000;
        background: var(--background-color);
        border-bottom: 1px solid var(--secondary-background-color);
    }

    .st-key-main_header {
        padding: 0.75rem 1rem;
        margin-bottom: 1rem;
    }

    .st-key-main_header h1 {
        margin: 0;
        font-size: clamp(1.5rem, 3vw, 2.25rem);
    }

    .page-section-anchor {
        height: 0;
        scroll-margin-top: 7rem;
    }
    </style>
    """
)

MODEL_FEATURE_COLUMNS = [
    "OverallQual",
    "GrLivArea",
    "GarageCars",
    "GarageArea",
    "TotalBsmtSF",
    "1stFlrSF",
    "FullBath",
    "YearBuilt",
]

US_STATES = [
    "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado",
    "Connecticut", "Delaware", "District of Columbia", "Florida", "Georgia",
    "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky",
    "Louisiana", "Maine", "Maryland", "Massachusetts", "Michigan",
    "Minnesota", "Mississippi", "Missouri", "Montana", "Nebraska", "Nevada",
    "New Hampshire", "New Jersey", "New Mexico", "New York",
    "North Carolina", "North Dakota", "Ohio", "Oklahoma", "Oregon",
    "Pennsylvania", "Rhode Island", "South Carolina", "South Dakota",
    "Tennessee", "Texas", "Utah", "Vermont", "Virginia", "Washington",
    "West Virginia", "Wisconsin", "Wyoming",
]

US_STATE_CITIES = {
    "Alabama": ["Birmingham", "Montgomery", "Huntsville"],
    "Alaska": ["Anchorage", "Fairbanks", "Juneau"],
    "Arizona": ["Phoenix", "Tucson", "Mesa"],
    "Arkansas": ["Little Rock", "Fayetteville", "Fort Smith"],
    "California": ["Los Angeles", "San Diego", "San Francisco", "Sacramento"],
    "Colorado": ["Denver", "Colorado Springs", "Boulder"],
    "Connecticut": ["Bridgeport", "New Haven", "Hartford"],
    "Delaware": ["Wilmington", "Dover", "Newark"],
    "District of Columbia": ["Washington, DC"],
    "Florida": ["Jacksonville", "Miami", "Tampa", "Orlando"],
    "Georgia": ["Atlanta", "Savannah", "Augusta"],
    "Hawaii": ["Honolulu", "Hilo", "Kailua"],
    "Idaho": ["Boise", "Meridian", "Nampa"],
    "Illinois": ["Chicago", "Aurora", "Naperville"],
    "Indiana": ["Indianapolis", "Fort Wayne", "Evansville"],
    "Iowa": ["Ames", "Des Moines", "Cedar Rapids", "Iowa City"],
    "Kansas": ["Wichita", "Overland Park", "Topeka"],
    "Kentucky": ["Louisville", "Lexington", "Bowling Green"],
    "Louisiana": ["New Orleans", "Baton Rouge", "Shreveport"],
    "Maine": ["Portland", "Lewiston", "Bangor"],
    "Maryland": ["Baltimore", "Frederick", "Rockville"],
    "Massachusetts": ["Boston", "Worcester", "Springfield"],
    "Michigan": ["Detroit", "Grand Rapids", "Ann Arbor"],
    "Minnesota": ["Minneapolis", "Saint Paul", "Rochester"],
    "Mississippi": ["Jackson", "Gulfport", "Southaven"],
    "Missouri": ["Kansas City", "St. Louis", "Springfield"],
    "Montana": ["Billings", "Missoula", "Bozeman"],
    "Nebraska": ["Omaha", "Lincoln", "Bellevue"],
    "Nevada": ["Las Vegas", "Reno", "Henderson"],
    "New Hampshire": ["Manchester", "Nashua", "Concord"],
    "New Jersey": ["Newark", "Jersey City", "Paterson"],
    "New Mexico": ["Albuquerque", "Las Cruces", "Santa Fe"],
    "New York": ["New York City", "Buffalo", "Rochester", "Albany"],
    "North Carolina": ["Charlotte", "Raleigh", "Greensboro"],
    "North Dakota": ["Fargo", "Bismarck", "Grand Forks"],
    "Ohio": ["Columbus", "Cleveland", "Cincinnati"],
    "Oklahoma": ["Oklahoma City", "Tulsa", "Norman"],
    "Oregon": ["Portland", "Eugene", "Salem"],
    "Pennsylvania": ["Philadelphia", "Pittsburgh", "Allentown"],
    "Rhode Island": ["Providence", "Warwick", "Cranston"],
    "South Carolina": ["Charleston", "Columbia", "Greenville"],
    "South Dakota": ["Sioux Falls", "Rapid City", "Aberdeen"],
    "Tennessee": ["Nashville", "Memphis", "Knoxville"],
    "Texas": ["Houston", "Dallas", "Austin", "San Antonio"],
    "Utah": ["Salt Lake City", "Provo", "Ogden"],
    "Vermont": ["Burlington", "South Burlington", "Rutland"],
    "Virginia": ["Virginia Beach", "Richmond", "Arlington"],
    "Washington": ["Seattle", "Spokane", "Tacoma"],
    "West Virginia": ["Charleston", "Huntington", "Morgantown"],
    "Wisconsin": ["Milwaukee", "Madison", "Green Bay"],
    "Wyoming": ["Cheyenne", "Casper", "Laramie"],
}

COUNTRY_CODE = "US"

st.session_state.setdefault("auth_view", "landing")
st.session_state.setdefault("auth_session", None)
st.session_state.setdefault("auth_notice", None)
st.session_state.setdefault("scroll_target", None)
st.session_state.setdefault("scroll_request_id", 0)
st.session_state.setdefault("guest_prediction_history", [])


def _section_anchor(section_id):
    st.html(
        f'<div id="{section_id}" class="page-section-anchor" aria-hidden="true"></div>'
    )


def _scroll_to_section(section_id):
    st.iframe(
        f"""
        <div data-scroll-request="{st.session_state['scroll_request_id']}"></div>
        <script>
        (() => {{
            let attempts = 0;
            const scrollWhenReady = () => {{
                const target = window.parent.document.getElementById("{section_id}");
                if (target) {{
                    target.scrollIntoView({{ behavior: "smooth", block: "start" }});
                    return;
                }}
                if (attempts < 30) {{
                    attempts += 1;
                    window.setTimeout(scrollWhenReady, 100);
                }}
            }};
            window.setTimeout(scrollWhenReady, 100);
        }})();
        </script>
        """,
        height=1,
        alt="Property details navigation",
    )


def _request_section_scroll(section_id):
    st.session_state["scroll_target"] = section_id
    st.session_state["scroll_request_id"] += 1
    st.rerun()


def _show_auth_landing():
    notice = st.session_state.get("auth_notice")
    if notice:
        st.info(notice)
        st.session_state["auth_notice"] = None

    signup_col, login_col = st.columns(2)
    with signup_col:
        with st.container(border=True, height="stretch"):
            st.subheader("Create an account", icon=":material/person_add:")
            st.write("New here? Sign up to start exploring property estimates.")
            if st.button("Sign up", key="go_signup", type="primary", width="stretch"):
                st.session_state["auth_view"] = "signup"
                st.rerun()

    with login_col:
        with st.container(border=True, height="stretch"):
            st.subheader("Welcome back", icon=":material/login:")
            st.write("Already have an account? Log in to continue.")
            if st.button("Login", key="go_login", width="stretch"):
                st.session_state["auth_view"] = "login"
                st.rerun()


def _show_signup():
    st.title("Create your account", icon=":material/person_add:")
    st.caption("Sign up to access personalized house price predictions.")

    with st.form("signup_form"):
        name = st.text_input("Full name", key="signup_name", max_chars=120)
        email = st.text_input("Email address", key="signup_email", max_chars=254)
        password = st.text_input(
            "Password",
            type="password",
            key="signup_password",
            help="Use at least 8 characters.",
        )
        submitted = st.form_submit_button(
            "Create account",
            key="signup_submit",
            type="primary",
            width="stretch",
        )

    if submitted:
        name = name.strip()
        email = email.strip()
        if not name or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            st.error("Enter your name and a valid email address.")
        elif len(password) < 8:
            st.error("Choose a password with at least 8 characters.")
        else:
            try:
                config = auth_service.get_supabase_config()
                if config is None:
                    raise auth_service.AuthServiceError(
                        "Set up Supabase Auth using the instructions in AUTHENTICATION.md."
                    )
                user_session = auth_service.sign_up(config, name, email, password)
            except auth_service.AuthServiceError as error:
                st.error(str(error))
            else:
                if user_session is not None:
                    st.session_state["auth_session"] = user_session
                    st.session_state["auth_view"] = "home"
                else:
                    st.session_state["auth_notice"] = (
                        "Your account was created. Check your email to confirm it, "
                        "then log in."
                    )
                    st.session_state["auth_view"] = "login"
                if user_session is not None:
                    _request_section_scroll("property-details")
                st.rerun()

    if st.button("Back to welcome", key="signup_back", icon=":material/arrow_back:"):
        st.session_state["auth_view"] = "landing"
        st.rerun()


def _show_login():
    st.title("Log in", icon=":material/login:")
    st.caption("Log in to continue to your house price predictions.")

    notice = st.session_state.get("auth_notice")
    if notice:
        st.info(notice)
        st.session_state["auth_notice"] = None

    with st.form("login_form"):
        email = st.text_input("Email address", key="login_email", max_chars=254)
        password = st.text_input(
            "Password",
            type="password",
            key="login_password",
        )
        submitted = st.form_submit_button(
            "Login",
            key="login_submit",
            type="primary",
            width="stretch",
        )

    if submitted:
        email = email.strip()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or not password:
            st.error("Enter a valid email address and password.")
        else:
            try:
                config = auth_service.get_supabase_config()
                if config is None:
                    raise auth_service.AuthServiceError(
                        "Set up Supabase Auth using the instructions in AUTHENTICATION.md."
                    )
                st.session_state["auth_session"] = auth_service.sign_in(
                    config, email, password
                )
                st.session_state["auth_view"] = "home"
            except auth_service.AuthServiceError as error:
                st.error(str(error))
            else:
                _request_section_scroll("property-details")

    if st.button("Back to welcome", key="login_back", icon=":material/arrow_back:"):
        st.session_state["auth_view"] = "landing"
        st.rerun()


@st.dialog("Ready to Predict?", width="small")
def _show_predict_dialog():
    st.write("Choose how you would like to continue.")

    with st.container(horizontal=True, horizontal_alignment="distribute"):
        if st.button(
            "Continue Without Signup or Login",
            key="continue_as_guest",
            type="primary",
        ):
            _request_section_scroll("property-details")
        if st.button("First Signup or Login", key="continue_to_auth"):
            st.session_state["auth_view"] = "landing"
            _request_section_scroll("signup-login")


auth_session = st.session_state.get("auth_session")
if auth_session is not None:
    if (
        not isinstance(auth_session, dict)
        or auth_session.get("expires_at", 0) <= time.time() + 60
    ):
        try:
            config = auth_service.get_supabase_config()
            if config is None:
                raise auth_service.AuthServiceError(
                    "Authentication settings are missing. Please log in again."
                )
            st.session_state["auth_session"] = auth_service.refresh_session(
                config, auth_session
            )
        except auth_service.AuthServiceError as error:
            st.session_state["auth_session"] = None
            st.session_state["auth_view"] = "login"
            st.session_state["auth_notice"] = (
                f"Your session expired. Please log in again. {error}"
            )
            auth_session = None
        else:
            auth_session = st.session_state["auth_session"]

is_authenticated = auth_session is not None

with st.container(
    horizontal=True,
    horizontal_alignment="distribute",
    vertical_alignment="center",
    key="main_header",
):
    st.title("HOUSE PRICE PREDICTION")
    if st.button(
        "PREDICT",
        key="predict_header",
        type="primary",
        icon=":material/analytics:",
    ):
        if is_authenticated:
            _request_section_scroll("property-details")
        _show_predict_dialog()

_section_anchor("website-introduction")
st.header("Website Introduction", icon=":material/home:")
with st.container(border=True):
    st.write(
        "Predict house prices easily using property details and machine learning. Explore estimated prices and understand the factors that influence property value."
        "You can explore the predictor as a guest, or sign up or log in to keep predictions in your own session."
    )
    st.caption(
        "Choose a location and enter the eight model values, then review your estimate and analysis below."
    )

_section_anchor("signup-login")
st.header("Signup / Login", icon=":material/account_circle:")
with st.container(border=True):
    if is_authenticated:
        st.subheader("You're signed in", icon=":material/check_circle:")
        st.write(
            f"Welcome, **{auth_session['user']['name']}**. "
            "Your prediction history is kept separately for your account."
        )
        if st.button(
            "Continue to property details",
            key="continue_authenticated",
            type="primary",
        ):
            _request_section_scroll("property-details")
    else:
        auth_view = st.session_state.get("auth_view")
        if auth_view == "signup":
            _show_signup()
        elif auth_view == "login":
            _show_login()
        else:
            st.session_state["auth_view"] = "landing"
            _show_auth_landing()

if is_authenticated:
    with st.sidebar:
        st.write(f"Signed in as **{auth_session['user']['name']}**")
        st.caption(auth_session["user"]["email"])
        if st.button("Log out", key="logout", icon=":material/logout:"):
            try:
                config = auth_service.get_supabase_config()
                if config is None:
                    raise auth_service.AuthServiceError(
                        "Authentication settings are missing."
                    )
                auth_service.log_out(config, auth_session)
            except auth_service.AuthServiceError as error:
                st.session_state["auth_notice"] = (
                    "You are signed out of this app, but the provider could not "
                    f"revoke the session: {error}"
                )
            else:
                st.session_state["auth_notice"] = "You are now signed out."
            st.session_state["auth_session"] = None
            st.session_state["auth_view"] = "landing"
            st.rerun()

if is_authenticated:
    user_id = auth_session["user"].get("id")
    prediction_histories = st.session_state.setdefault(
        "prediction_histories_by_user", {}
    )
    prediction_history = (
        prediction_histories.setdefault(user_id, [])
        if isinstance(user_id, str) and user_id
        else []
    )
else:
    prediction_history = st.session_state["guest_prediction_history"]

# Load the trained Machine Learning model
model = joblib.load('house_price_model.pkl')

# Load the feature columns
feature_columns = joblib.load('feature_columns.pkl')

model_feature_names = getattr(model, "feature_names_in_", None)
if (
    feature_columns != MODEL_FEATURE_COLUMNS
    or getattr(model, "n_features_in_", None) != len(MODEL_FEATURE_COLUMNS)
    or model_feature_names is None
    or list(model_feature_names) != MODEL_FEATURE_COLUMNS
):
    st.error(
        "The model and feature_columns.pkl do not match the expected eight "
        "Ames Housing features. Prediction is disabled to prevent invalid input."
    )
    st.stop()

current_year = date.today().year


def _show_prediction_dashboard(predictions):
    st.header(
        "House Price Analysis and Visualization Dashboard",
        icon=":material/analytics:",
    )
    if not predictions:
        st.info("Submit a valid prediction to see its analysis and session history.")
        return

    latest = predictions[-1]
    price = latest["price"]
    model_values = latest["model_values"]

    with st.container(border=True):
        st.subheader("Predicted price analysis", icon=":material/price_check:")
        st.caption(
            f"Latest successful prediction submitted at {latest['created_at']} "
            "(local time)."
        )
        st.metric("Predicted house price (USD)", f"${price:,.2f}")
        st.write(
            f"The existing Ames Housing model estimated **${price:,.2f}** for "
            f"the submitted model inputs in **{latest['location']}**."
        )
        st.caption(
            "This is a model estimate, not a guaranteed sale price. Location is "
            "displayed for context and is not a model input."
        )

        with st.expander("Entered property details", expanded=True):
            st.markdown("**Values passed to the existing model**")
            model_columns = st.columns(4)
            for index, feature_name in enumerate(MODEL_FEATURE_COLUMNS):
                model_columns[index % 4].metric(
                    feature_name,
                    f"{model_values[feature_name]:,}",
                    border=True,
                )

    with st.container(border=True):
        st.subheader("House quality and feature analysis", icon=":material/home_work:")
        st.caption(
            "The area chart uses the actual area inputs sent to the model. It "
            "does not represent a calculated or objective quality score."
        )

        area_data = pd.DataFrame(
            {
                "Model area feature": [
                    "Above-ground living area",
                    "First-floor area",
                    "Basement area",
                ],
                "Area (sq ft)": [
                    model_values["GrLivArea"],
                    model_values["1stFlrSF"],
                    model_values["TotalBsmtSF"],
                ],
            }
        )
        area_pie_data = pd.DataFrame(
            {
                "Area component": [
                    "Above-ground living area",
                    "Basement area",
                    "Garage area",
                ],
                "Area (sq ft)": [
                    model_values["GrLivArea"],
                    model_values["TotalBsmtSF"],
                    model_values["GarageArea"],
                ],
            }
        )
        area_pie_data = area_pie_data[area_pie_data["Area (sq ft)"] > 0]

        area_chart_col, pie_chart_col = st.columns(2)
        with area_chart_col:
            st.echarts_chart(
                {
                    "title": {
                        "text": "Areas supplied to the model",
                        "left": "center",
                    },
                    "tooltip": {
                        "trigger": "axis",
                        "valueFormatter": "%,d sq ft",
                    },
                    "dataset": {"source": area_data},
                    "xAxis": {"type": "category", "name": "Area feature"},
                    "yAxis": {
                        "type": "value",
                        "name": "Area (sq ft)",
                        "axisLabel": {"formatter": "{value} sq ft"},
                    },
                    "series": [
                        {
                            "type": "bar",
                            "encode": {
                                "x": "Model area feature",
                                "y": "Area (sq ft)",
                            },
                        }
                    ],
                },
                alt=(
                    "Above-ground living, first-floor, and basement areas entered "
                    "for the latest prediction"
                ),
            )
        with pie_chart_col:
            st.echarts_chart(
                {
                    "title": {
                        "text": "Share of entered model-area values",
                        "left": "center",
                    },
                    "tooltip": {
                        "trigger": "item",
                        "valueFormatter": "%,d sq ft",
                    },
                    "legend": {"orient": "vertical", "left": "left"},
                    "dataset": {"source": area_pie_data},
                    "series": [
                        {
                            "type": "pie",
                            "radius": "60%",
                            "encode": {
                                "itemName": "Area component",
                                "value": "Area (sq ft)",
                            },
                            "label": {
                                "show": True,
                                "formatter": "{b}: {d}%",
                            },
                        }
                    ],
                },
                alt=(
                    "Percentage shares of the entered above-ground living, "
                    "basement, and garage area values"
                ),
            )
        st.caption(
            "The pie shows shares of three entered area features, not the property's "
            "total area. First-floor area is omitted from it because it overlaps "
            "above-ground living area. The area bar chart's values should not be "
            "added together."
        )

    with st.container(border=True):
        st.subheader("Prediction history", icon=":material/history:")
        st.caption(
            "History is held in Streamlit session memory, scoped to this "
            "signed-in user or guest session, and is not persisted to Supabase "
            "or a database."
        )
        history_rows = [
            {
                "Date and time (local)": prediction["created_at"],
                "Predicted price (USD)": prediction["price"],
                "Location": prediction["location"],
            }
            for prediction in reversed(predictions)
        ]
        history_frame = pd.DataFrame(history_rows)
        st.dataframe(
            history_frame,
            hide_index=True,
            column_config={
                "Predicted price (USD)": st.column_config.NumberColumn(
                    "Predicted price (USD)",
                    format="$%.2f",
                )
            },
            alt="Previous house price estimates from this signed-in user's session",
        )

        if st.button(
            "Clear my prediction history",
            key="clear_prediction_history",
            type="secondary",
        ):
            predictions.clear()
            st.rerun()


_section_anchor("property-details")
scroll_target = st.session_state.get("scroll_target")
if scroll_target == "property-details":
    st.session_state["scroll_target"] = None
    _scroll_to_section(scroll_target)
st.header(
    "Property Details and House Price Prediction",
    icon=":material/home:",
)
if is_authenticated:
    st.caption(
        f"Welcome, {auth_session['user']['name']}. Add property details, then "
        "review the eight inputs used by the existing Ames Housing model."
    )
else:
    st.caption(
        "Add property details as a guest, then review the eight inputs used by "
        "the existing Ames Housing model."
    )

with st.container(border=True):
    st.subheader("Property location", icon=":material/location_on:")
    location_col, city_col = st.columns(2)
    with location_col:
        state = st.selectbox(
            "State",
            ["Choose a state", *US_STATES],
            key="property_state",
        )
    with city_col:
        if state in US_STATE_CITIES:
            city_choice = st.selectbox(
                "City",
                [*US_STATE_CITIES[state], "Other / enter manually"],
                key="property_city_choice",
            )
            if city_choice == "Other / enter manually":
                city = st.text_input(
                    "Enter city",
                    key="property_city_manual",
                    max_chars=120,
                )
            else:
                city = city_choice
        else:
            st.selectbox(
                "City",
                ["Choose a state first"],
                disabled=True,
                key="property_city_choice",
            )
            city = ""

    locality = st.text_input(
        "Area / locality",
        key="property_locality",
        max_chars=120,
        help="Enter a neighborhood, district, or ZIP code if known.",
    )

with st.container(border=True):
    st.subheader("Inputs used by the existing Ames model", icon=":material/model_training:")
    st.caption(
        "Only these eight values are sent to the model, in its existing feature "
        "order and units."
    )
    model_col1, model_col2 = st.columns(2)

    with model_col1:
        overall_qual = st.slider(
            "Overall house quality (OverallQual)",
            min_value=1,
            max_value=10,
            value=5,
            key="model_overall_qual",
        )
        gr_liv_area = st.number_input(
            "Above-ground living area (GrLivArea, sq ft)",
            min_value=100,
            max_value=10000,
            value=1500,
            key="model_gr_liv_area",
            help="This is a distinct model feature; it is not substituted with carpet area.",
        )
        garage_cars = st.number_input(
            "Garage capacity (GarageCars)",
            min_value=0,
            max_value=5,
            value=2,
            step=1,
            key="model_garage_cars",
        )
        garage_area = st.number_input(
            "Garage area (GarageArea, sq ft)",
            min_value=0,
            max_value=2000,
            value=400,
            key="model_garage_area",
        )

    with model_col2:
        total_bsmt_sf = st.number_input(
            "Basement area (TotalBsmtSF, sq ft)",
            min_value=0,
            max_value=5000,
            value=800,
            key="model_total_bsmt_sf",
        )
        first_flr_sf = st.number_input(
            "First-floor area (1stFlrSF, sq ft)",
            min_value=100,
            max_value=5000,
            value=1000,
            key="model_first_flr_sf",
        )
        full_bath = st.number_input(
            "Full bathrooms (FullBath)",
            min_value=0,
            max_value=5,
            value=2,
            step=1,
            key="model_full_bath",
        )
        year_built = st.number_input(
            "Year built (YearBuilt)",
            min_value=1800,
            max_value=current_year,
            value=min(2000, current_year),
            step=1,
            key="model_year_built",
        )

if st.button("Predict House Price"):
    model_values = {
        "OverallQual": overall_qual,
        "GrLivArea": gr_liv_area,
        "GarageCars": garage_cars,
        "GarageArea": garage_area,
        "TotalBsmtSF": total_bsmt_sf,
        "1stFlrSF": first_flr_sf,
        "FullBath": full_bath,
        "YearBuilt": year_built,
    }
    validation_errors = []

    if state not in US_STATES:
        validation_errors.append("Choose a US state.")
    if not city.strip():
        validation_errors.append("Choose or enter a city for that state.")

    model_ranges = {
        "OverallQual": (1, 10),
        "GrLivArea": (100, 10000),
        "GarageCars": (0, 5),
        "GarageArea": (0, 2000),
        "TotalBsmtSF": (0, 5000),
        "1stFlrSF": (100, 5000),
        "FullBath": (0, 5),
        "YearBuilt": (1800, current_year),
    }
    for feature_name, feature_value in model_values.items():
        minimum, maximum = model_ranges[feature_name]
        if (
            not isinstance(feature_value, (int, np.integer))
            or not minimum <= feature_value <= maximum
        ):
            validation_errors.append(f"Check the {feature_name} value.")

    if validation_errors:
        st.error("Please review the inputs: " + " ".join(validation_errors))
    else:
        input_data = pd.DataFrame(
            [[model_values[feature] for feature in feature_columns]],
            columns=feature_columns,
            dtype="int64",
        )
        predicted_log_price = model.predict(input_data)[0]

        if not np.isfinite(predicted_log_price):
            st.error("The model returned an invalid estimate. Please review the inputs.")
        else:
            predicted_price = np.expm1(predicted_log_price)
            if not np.isfinite(predicted_price) or predicted_price <= 0:
                st.error("The model returned an invalid USD price estimate.")
            else:
                location_parts = [locality.strip(), city.strip(), state, COUNTRY_CODE]
                location_display = ", ".join(part for part in location_parts if part)
                prediction_history.append(
                    {
                        "created_at": datetime.now().astimezone().isoformat(
                            timespec="seconds"
                        ),
                        "price": float(predicted_price),
                        "location": location_display,
                        "model_values": {
                            feature: int(model_values[feature])
                            for feature in feature_columns
                        },
                    }
                )

_section_anchor("house-price-analysis")
_show_prediction_dashboard(prediction_history)
st.caption(
    "The current model was trained on Ames Housing data. Use its estimate as "
    "a reference, not a guaranteed market price."
)

scroll_target = st.session_state.get("scroll_target")
if scroll_target == "signup-login":
    st.session_state["scroll_target"] = None
    _scroll_to_section(scroll_target)

# #backup

# import streamlit as st
# import pandas as pd
# import numpy as np
# import joblib

# # Page configuration
# st.set_page_config(
#     page_title="House Price Prediction System",
#     page_icon="🏠",
#     layout="wide",
#     initial_sidebar_state="collapsed"
# )

# # Custom CSS Styling

# st.markdown("""
# <style>

# .main {
#     background-color: #f5f7fb;
# }

# h1 {
#     color: #1f3c88;
#     text-align: center;
# }

# h2, h3 {
#     color: #2c3e50;
# }

# .stButton > button {
#     width: 100%;
#     background-color: #1f3c88;
#     color: white;
#     font-size: 18px;
#     font-weight: bold;
#     border-radius: 10px;
#     padding: 10px;
# }

# .stButton > button:hover {
#     background-color: #162d65;
#     color: white;
# }

# </style>
# """, unsafe_allow_html=True)

# # Load the trained Machine Learning model
# model = joblib.load('house_price_model.pkl')

# # Load the feature columns
# feature_columns = joblib.load('feature_columns.pkl')

# st.success("Machine Learning Model Loaded Successfully!")

# # Website title
# st.title("🏠 House Price Prediction System")

# # Introduction
# st.write(
#     "Welcome to the House Price Prediction System! "
#     "Enter the house details to predict its estimated sale price."
# )

# st.divider()

# # House Details Input Form

# st.subheader("Enter House Details")

# col1, col2 = st.columns(2)

# with col1:
#     overall_qual = st.slider(
#         "Overall Quality (1-10)",
#         min_value=1,
#         max_value=10,
#         value=5
#     )

#     gr_liv_area = st.number_input(
#         "Above Ground Living Area (sq ft)",
#         min_value=100,
#         max_value=10000,
#         value=1500
#     )

#     garage_cars = st.number_input(
#         "Garage Capacity (Cars)",
#         min_value=0,
#         max_value=5,
#         value=2
#     )

#     garage_area = st.number_input(
#         "Garage Area (sq ft)",
#         min_value=0,
#         max_value=2000,
#         value=400
#     )

# with col2:
#     total_bsmt_sf = st.number_input(
#         "Total Basement Area (sq ft)",
#         min_value=0,
#         max_value=5000,
#         value=800
#     )

#     first_flr_sf = st.number_input(
#         "First Floor Area (sq ft)",
#         min_value=100,
#         max_value=5000,
#         value=1000
#     )

#     full_bath = st.number_input(
#         "Number of Full Bathrooms",
#         min_value=0,
#         max_value=5,
#         value=2
#     )

#     year_built = st.number_input(
#         "Year Built",
#         min_value=1800,
#         max_value=2026,
#         value=2000
#     )
# # Predict Button

# if st.button("Predict House Price"):

#     # Create input DataFrame
#     input_data = pd.DataFrame({
#         'OverallQual': [overall_qual],
#         'GrLivArea': [gr_liv_area],
#         'GarageCars': [garage_cars],
#         'GarageArea': [garage_area],
#         'TotalBsmtSF': [total_bsmt_sf],
#         '1stFlrSF': [first_flr_sf],
#         'FullBath': [full_bath],
#         'YearBuilt': [year_built]
#     })

#     # Predict house price
#     predicted_log_price = model.predict(input_data)

#     # Convert prediction to original price
#     predicted_price = np.expm1(predicted_log_price[0])

#     st.success("House Price Prediction Completed!")

#     st.subheader("Estimated House Price")

#     st.metric(
#     label="Predicted House Price",
#     value=f"${predicted_price:,.2f}"
#     )
 
#     st.info(
#     "This is an estimated price generated by the "
#     "Machine Learning model. Actual market prices may vary."
#     )
    
# st.subheader("Predict House Price")

# st.write("Our Machine Learning model uses Linear Regression to predict house prices.")
