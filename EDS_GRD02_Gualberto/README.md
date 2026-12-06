# Engineering Data Analytics Web Application — GRD-02

A Flask application for exploring transformer thermal and electrical measurements.

## Dataset
- `data/dataset.csv`: copied from `Barug2025_sensordata.csv`.
- `data/calculated.csv`: optional supporting calculated measurements; not used in the primary pipeline.
- Primary dataset has 8,592 hourly records from 2024-01-01 00:00 through 2024-12-31 23:00.

## Important research note
The application currently uses a proposed unique filter: January–June 2024, with Q1 and Q2 comparison groups. Obtain instructor approval before treating this filter as approved. The file does not include a separate equipment ID, so the current comparison is by time period, not by equipment.

## Setup (Windows PowerShell)
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Open `.env` and replace the SECRET_KEY with a long random value. Do not commit `.env`.

## Run
```powershell
python app.py
```
Open the local address printed by Flask, normally http://127.0.0.1:5000.

Create an account through **Create account**, then sign in. SQLite database is created automatically in `instance/users.db`.

## Regenerate analysis
Sign in and press **Run analysis** on the dashboard. Outputs are generated from `data/dataset.csv`:
- 3 PNG static graphs in `outputs/static/`
- 2 self-contained Plotly HTML animations in `outputs/animations/`
- cleaned CSV and JSON results in `outputs/tables/`

## Analysis conventions
- Missing values in required analysis columns are excluded after applying the proposed time filter.
- Exact duplicate rows are removed.
- Standard deviation and variance use sample convention (`ddof=1`).
- Outliers use the IQR rule and are flagged, not automatically removed.
- Pearson correlation measures association, not causation.

## Security
Passwords are hashed. Login, registration, logout, and analysis routes use Flask-WTF CSRF protection. Dashboard, data preview, downloads, and generated outputs require login. Change the development secret key before use and never publish account databases or secrets.

## Known limitations
- The selected subset/filter needs instructor approval.
- No separate equipment identifier is present in the primary file.
- No fault threshold is asserted by the application; thermal limits require a cited engineering standard or dataset documentation.
- The app is a local academic demonstration, not a production deployment.
