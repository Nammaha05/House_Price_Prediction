import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import auth_service


AUTH_CONFIG = {
    "url": "https://example.supabase.co",
    "anon_key": "test-anon-key",
}
MODEL_FEATURES = [
    "OverallQual",
    "GrLivArea",
    "GarageCars",
    "GarageArea",
    "TotalBsmtSF",
    "1stFlrSF",
    "FullBath",
    "YearBuilt",
]


def make_session():
    return {
        "access_token": "test-access-token",
        "refresh_token": "test-refresh-token",
        "expires_at": time.time() + 3600,
        "user": {
            "id": "test-user-id",
            "name": "Taylor User",
            "email": "taylor@example.com",
        },
    }


class AuthenticationFlowTests(unittest.TestCase):
    def create_app(self):
        app = AppTest.from_file(str(PROJECT_ROOT / "app.py"))
        app.run(timeout=10)
        self.assertFalse(app.exception)
        return app

    def test_single_page_sections_and_logged_out_predict_navigation(self):
        app = self.create_app()
        self.assertEqual(
            [element.value for element in app.header],
            [
                "Website Introduction",
                "Signup / Login",
                "Property Details and House Price Prediction",
                "House Price Analysis and Visualization Dashboard",
            ],
        )
        self.assertEqual(
            [element.value for element in app.title],
            ["HOUSE PRICE PREDICTION"],
        )
        self.assertTrue(app.button(key="predict_header"))
        self.assertTrue(app.button(key="go_signup"))
        self.assertTrue(app.button(key="go_login"))
        self.assertTrue(app.selectbox(key="property_state"))

        app.button(key="predict_header").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(app.button(key="continue_as_guest"))
        self.assertTrue(app.button(key="continue_to_auth"))

        app.button(key="continue_as_guest").click().run()
        self.assertFalse(app.exception)
        self.assertIsNone(app.session_state["scroll_target"])
        self.assertTrue(
            any(
                'document.getElementById("property-details")' in element.value
                for element in app.html
            )
        )

        app.button(key="predict_header").click().run()
        app.button(key="continue_to_auth").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["auth_view"], "landing")
        self.assertEqual(app.session_state["scroll_target"], None)
        self.assertTrue(app.button(key="go_signup"))
        self.assertTrue(app.button(key="go_login"))
        self.assertFalse(
            any(text_input.key == "login_email" for text_input in app.text_input)
        )
        self.assertFalse(
            any(text_input.key == "signup_name" for text_input in app.text_input)
        )
        self.assertTrue(
            any(
                'document.getElementById("signup-login")' in element.value
                for element in app.html
            )
        )

        app.button(key="go_signup").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(app.text_input(key="signup_name"))
        self.assertTrue(app.text_input(key="signup_email"))
        self.assertTrue(app.text_input(key="signup_password"))

        app.button(key="signup_back").click().run()
        self.assertFalse(app.exception)
        app.button(key="go_login").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(app.text_input(key="login_email"))
        self.assertTrue(app.text_input(key="login_password"))
        app.button(key="login_back").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(app.button(key="go_signup"))

    def test_signup_with_email_confirmation_returns_to_login(self):
        app = self.create_app()
        app.button(key="go_signup").click().run()
        app.text_input(key="signup_name").set_value("Taylor User")
        app.text_input(key="signup_email").set_value("taylor@example.com")
        app.text_input(key="signup_password").set_value("a-secure-password")

        with (
            patch.object(auth_service, "get_supabase_config", return_value=AUTH_CONFIG),
            patch.object(auth_service, "sign_up", return_value=None) as sign_up,
        ):
            app.form_submit_button(key="signup_submit").click().run()

        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["auth_view"], "login")
        self.assertTrue(app.text_input(key="login_email"))
        self.assertTrue(app.info)
        sign_up.assert_called_once_with(
            AUTH_CONFIG, "Taylor User", "taylor@example.com", "a-secure-password"
        )

    def test_signup_without_email_confirmation_opens_prediction_home(self):
        app = self.create_app()
        app.button(key="go_signup").click().run()
        app.text_input(key="signup_name").set_value("Taylor User")
        app.text_input(key="signup_email").set_value("taylor@example.com")
        app.text_input(key="signup_password").set_value("a-secure-password")

        with (
            patch.object(auth_service, "get_supabase_config", return_value=AUTH_CONFIG),
            patch.object(auth_service, "sign_up", return_value=make_session()),
        ):
            app.form_submit_button(key="signup_submit").click().run()

        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["auth_view"], "home")
        self.assertIsNone(app.session_state["scroll_target"])
        self.assertTrue(app.slider)
        self.assertTrue(app.button(key="continue_authenticated"))

        app.button(key="continue_authenticated").click().run()
        self.assertFalse(app.exception)
        self.assertIsNone(app.session_state["scroll_target"])
        self.assertTrue(
            any(
                'document.getElementById("property-details")' in element.value
                and "scrollIntoView" in element.value
                for element in app.html
            )
        )

        app.button(key="predict_header").click().run()
        self.assertFalse(app.exception)
        self.assertFalse(
            any(button.key == "continue_as_guest" for button in app.button)
        )
        self.assertTrue(
            any(
                'document.getElementById("property-details")' in element.value
                and "scrollIntoView" in element.value
                for element in app.html
            )
        )

    def test_authenticated_navigation_buttons_scroll_to_property_details(self):
        app = AppTest.from_file(str(PROJECT_ROOT / "app.py"))
        app.session_state["auth_session"] = make_session()
        app.run(timeout=10)
        self.assertFalse(app.exception)

        app.button(key="predict_header").click().run()
        self.assertFalse(app.exception)
        self.assertFalse(
            any(button.key == "continue_as_guest" for button in app.button)
        )
        self.assertTrue(
            any(
                'document.getElementById("property-details")' in element.value
                and "scrollIntoView" in element.value
                for element in app.html
            )
        )

        app.button(key="continue_authenticated").click().run()
        self.assertFalse(app.exception)
        self.assertIsNone(app.session_state["scroll_target"])
        self.assertTrue(
            any(
                'document.getElementById("property-details")' in element.value
                and "scrollIntoView" in element.value
                for element in app.html
            )
        )

    def test_login_scrolls_to_prediction_and_logout_returns_to_single_page(self):
        app = self.create_app()
        app.button(key="go_login").click().run()
        app.text_input(key="login_email").set_value("taylor@example.com")
        app.text_input(key="login_password").set_value("a-secure-password")

        with (
            patch.object(auth_service, "get_supabase_config", return_value=AUTH_CONFIG),
            patch.object(auth_service, "sign_in", return_value=make_session()),
        ):
            app.form_submit_button(key="login_submit").click().run()

        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["auth_view"], "home")
        self.assertIsNone(app.session_state["scroll_target"])
        self.assertTrue(app.slider)
        self.assertTrue(app.button(key="logout"))
        self.assertTrue(
            any(
                'document.getElementById("property-details")' in element.value
                for element in app.html
            )
        )
        app.button(key="predict_header").click().run()
        self.assertFalse(
            any(button.key == "continue_as_guest" for button in app.button)
        )
        app.selectbox(key="property_state").select("Iowa").run()
        next(
            button
            for button in app.main.button
            if button.label == "Predict House Price"
        ).click().run()
        self.assertFalse(app.exception)
        self.assertTrue(app.metric)

        with (
            patch.object(auth_service, "get_supabase_config", return_value=AUTH_CONFIG),
            patch.object(auth_service, "log_out") as log_out,
        ):
            app.sidebar.button(key="logout").click().run()

        self.assertFalse(app.exception)
        self.assertIsNone(app.session_state["auth_session"])
        self.assertEqual(app.session_state["auth_view"], "landing")
        self.assertTrue(app.button(key="go_login"))
        self.assertTrue(app.selectbox(key="property_state"))
        log_out.assert_called_once()

    def test_unauthenticated_home_state_keeps_all_sections_visible(self):
        app = AppTest.from_file(str(PROJECT_ROOT / "app.py"))
        app.session_state["auth_view"] = "home"
        app.run(timeout=10)
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["auth_view"], "landing")
        self.assertTrue(app.button(key="go_signup"))
        self.assertTrue(app.selectbox(key="property_state"))
        self.assertEqual(len(app.header), 4)

    def test_prediction_preserves_model_contract_and_history_with_simplified_inputs(self):
        prediction_calls = []
        legacy_prediction = {
            "created_at": "2026-01-01T10:00:00-05:00",
            "price": 175000.0,
            "location": "Ames, Iowa, US",
            "property_type": "3 BHK",
            "property_details": {"locality": "Historic district"},
            "model_values": dict.fromkeys(MODEL_FEATURES, 5),
        }

        class FakeModel:
            n_features_in_ = 8
            feature_names_in_ = MODEL_FEATURES

            def predict(self, frame):
                prediction_calls.append(frame.copy())
                return [12.0]

        app = AppTest.from_file(str(PROJECT_ROOT / "app.py"))
        app.session_state["auth_session"] = make_session()
        app.session_state["prediction_histories_by_user"] = {
            "test-user-id": [legacy_prediction]
        }
        with patch(
            "joblib.load",
            side_effect=lambda path: (
                FakeModel() if path == "house_price_model.pkl" else MODEL_FEATURES
            ),
        ):
            app.run(timeout=10)
            self.assertFalse(app.exception)
            input_labels = [
                widget.label
                for widget in [*app.selectbox, *app.number_input, *app.slider]
            ]
            self.assertNotIn("Select a property type", input_labels)
            self.assertFalse(
                any(
                    label in input_labels
                    for label in (
                        "Carpet area (sq ft)",
                        "Built-up area (sq ft)",
                        "Number of bedrooms",
                        "Parking availability",
                    )
                )
            )
            self.assertNotIn(
                "Property type",
                [element.value for element in app.subheader],
            )
            self.assertNotIn(
                "Additional property details",
                [element.value for element in app.subheader],
            )

            next(
                button
                for button in app.main.button
                if button.label == "Predict House Price"
            ).click().run()
            self.assertTrue(app.error)
            self.assertEqual(prediction_calls, [])

            app.selectbox(key="property_state").select("Iowa").run()
            next(
                button
                for button in app.main.button
                if button.label == "Predict House Price"
            ).click().run()

        self.assertFalse(app.exception)
        self.assertEqual(
            sum(button.label == "Predict House Price" for button in app.main.button),
            1,
        )
        self.assertEqual(len(prediction_calls), 1)
        input_frame = prediction_calls[0]
        self.assertEqual(list(input_frame.columns), MODEL_FEATURES)
        self.assertTrue(all(str(dtype) == "int64" for dtype in input_frame.dtypes))
        self.assertEqual(
            input_frame.iloc[0].tolist(),
            [5, 1500, 2, 400, 800, 1000, 2, 2000],
        )
        self.assertTrue(app.metric)
        history_by_user = app.session_state["prediction_histories_by_user"]
        self.assertEqual(len(history_by_user["test-user-id"]), 2)
        self.assertEqual(history_by_user["test-user-id"][0], legacy_prediction)
        saved_prediction = history_by_user["test-user-id"][1]
        self.assertEqual(
            saved_prediction["model_values"],
            dict(zip(MODEL_FEATURES, input_frame.iloc[0])),
        )
        self.assertNotIn("property_type", saved_prediction)
        self.assertNotIn("property_details", saved_prediction)
        self.assertEqual(len(app.echarts_chart), 2)
        metric_labels = [metric.label for metric in app.metric]
        for removed_card_label in (
            "Area / locality",
            "Bedrooms",
            "Full bathrooms",
            "Half bathrooms",
            "Balconies",
            "Carpet area",
            "Built-up area",
            "Floor information",
            "Property age",
            "Year built",
            "Overall quality input (Ames scale)",
            "Above-ground living area",
            "Garage capacity",
            "Basement area",
        ):
            self.assertNotIn(removed_card_label, metric_labels)
        pie_chart = next(
            chart
            for chart in app.echarts_chart
            if chart.spec["series"][0]["type"] == "pie"
        )
        self.assertTrue(pie_chart.spec["legend"])
        self.assertEqual(
            pie_chart.spec["series"][0]["label"]["formatter"],
            "{b}: {d}%",
        )
        pie_source = pie_chart.spec["dataset"]["source"]
        pie_data = pie_chart.datasets[pie_source["name"]]
        self.assertEqual(
            list(pie_data["Area (sq ft)"]),
            [1500, 800, 400],
        )
        history_frame = app.dataframe[0].value
        self.assertEqual(len(history_frame), 2)
        self.assertEqual(
            list(history_frame.columns),
            ["Date and time (local)", "Predicted price (USD)", "Location"],
        )
        self.assertNotIn("Price reasonableness", [element.value for element in app.subheader])
        self.assertFalse(
            any(
                "market comparison is unavailable" in item.value.lower()
                for item in app.info
            )
        )
        self.assertEqual(
            history_by_user["test-user-id"][0]["property_type"],
            "3 BHK",
        )

        other_session = make_session()
        other_session["user"]["id"] = "different-user-id"
        app.session_state["auth_session"] = other_session
        app.run(timeout=10)
        self.assertFalse(app.exception)
        self.assertEqual(history_by_user["different-user-id"], [])
        self.assertFalse(app.dataframe)

        app.session_state["auth_session"] = make_session()
        app.run(timeout=10)
        app.button(key="clear_prediction_history").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(history_by_user["test-user-id"], [])

    def test_guest_prediction_uses_separate_session_history(self):
        prediction_calls = []

        class FakeModel:
            n_features_in_ = 8
            feature_names_in_ = MODEL_FEATURES

            def predict(self, frame):
                prediction_calls.append(frame.copy())
                return [12.0]

        app = AppTest.from_file(str(PROJECT_ROOT / "app.py"))
        with patch(
            "joblib.load",
            side_effect=lambda path: (
                FakeModel() if path == "house_price_model.pkl" else MODEL_FEATURES
            ),
        ):
            app.run(timeout=10)
            app.selectbox(key="property_state").select("Iowa").run()
            next(
                button
                for button in app.main.button
                if button.label == "Predict House Price"
            ).click().run()

        self.assertFalse(app.exception)
        self.assertEqual(len(prediction_calls), 1)
        self.assertEqual(len(app.session_state["guest_prediction_history"]), 1)
        self.assertNotIn("prediction_histories_by_user", app.session_state)
        self.assertEqual(len(app.echarts_chart), 2)

        app.session_state["auth_session"] = make_session()
        app.run(timeout=10)
        self.assertFalse(app.exception)
        self.assertEqual(
            app.session_state["prediction_histories_by_user"]["test-user-id"],
            [],
        )
        self.assertFalse(app.dataframe)


if __name__ == "__main__":
    unittest.main()
