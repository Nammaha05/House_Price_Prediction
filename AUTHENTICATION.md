# Authentication setup

The app uses Supabase Auth for password storage, email confirmation, and
session tokens. Passwords are sent to Supabase over HTTPS and are never stored
by this app. The Supabase anon key is not a service-role key, but keep the
local secrets file out of source control.

## Configure Supabase

1. Create a Supabase project and open **Project Settings > API**.
2. Copy the project URL and the project's anon/public key.
3. In **Authentication > Providers**, enable Email. To redirect directly to
   the prediction page immediately after signup, disable **Confirm email**.
   If email confirmation is enabled, users must confirm their address and then
   log in before entering the app. Keeping confirmation enabled is preferable
   when verifying email ownership is important; configure SMTP for production.
4. Configure an SMTP provider before sending production confirmation emails;
   the default email service is intended for testing.
5. In **Authentication > URL Configuration**, set the site URL and allowed
   redirect URLs for your deployed app if you use email confirmation links.

## Configure this project

From the project directory, create your local secrets file:

```powershell
Copy-Item .streamlit\secrets.toml.example .streamlit\secrets.toml
```

Replace the example URL and anon key in `.streamlit\secrets.toml` with the
values from your Supabase project. Do not commit this file. The `.gitignore`
entry already excludes it.

Run the app from the project directory:

```powershell
.\venv\Scripts\python.exe -m streamlit run app.py
```

The app keeps the access and refresh tokens in Streamlit server-side session
state, refreshes expiring sessions, and requests provider-side logout when a
user signs out. Use HTTPS when deploying, keep the Supabase project credentials
in the deployment's secret manager, and configure Supabase Auth rate limits
and email security settings for production.
