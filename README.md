# Tenant Ledger
- **Configuration:** All required environment variables and database credentials are provided in `.env` for demonstration purposes.
- **Install & Run:** Execute `pip install -r requirements.txt` followed by `python -m src.main`. Swagger UI: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).
- **Login:**** Send a `POST` request to `/api/auth/login` with the pre-created demo user's **Email:** `john.smith@northbridge.example` and **Password:** `8eyfsviouea8`. Copy the `access_token` from the response, click **Authorize** in Swagger UI, and paste the token to access protected APIs.
- **Ingestion:** Submit the public Google Sheets URL through `POST /api/ingestion/sheets`. The API validates the records and ingests valid transactions into the `transactions` table.
- **Google Sheet:** [Sample Transaction Data](https://docs.google.com/spreadsheets/d/1NOk5b264TKbYwQvMQSOtFKmbryPT25oit0vwrINA7-Y/edit?gid=0#gid=0)
- **Monthly Summary:** Send a GET request to `/api/transactions/monthly-summary` with **client_id:** `3005dd44-2c27-411e-a869-ba3ccf1e26b6`, **month:** `December`, and **year:** `2026` as per google sheet records.
- **Tests:** Automated tests are not implemented in this submission.