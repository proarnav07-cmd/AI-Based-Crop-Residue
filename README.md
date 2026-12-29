# Crop Residue Circular Economy & Stubble Burning Reduction System

A simple Streamlit capstone app for a first-year CS student. It compares
composting, mulching/in-field use, fodder, mushroom farming, biogas, and
biomass sale as alternatives to burning residue.

## Important limits

- All rates, ratios, costs, times, emission factors, and demand examples are
  **SAMPLE starter data**. They are not verified local advice.
- No buyer name or real price is invented.
- Unknown demand is shown as unknown and is never counted as income.
- Gemini explains the Python-calculated results only. It does not calculate.
  The app is designed for the free-tier Gemini API; no paid service is required.
- Check all results with an agriculture officer before spending money.

## Farmer-centered surplus flow

The app does not assume every residue amount is waste. It first asks what the
farmer already uses or sells, then calculates:

```text
true surplus = total residue - already reused residue
```

For field residue, total residue uses the crop ratio. For processing residue
such as rice husk, bran, oilcake, or bagasse, the farmer enters the actual
quantity directly. If the true surplus is zero, the app stops and does not
recommend a fake option.

## Farmer Action Toolkit

After the assessment, the Results page provides an action-readiness score, a
copy-ready message for a buyer, machine owner, or agriculture officer, a
confirmation checklist for acceptance, price, pickup, and safety, and
downloads for the message and ranked comparison CSV. The optional known-contact
field is used in the readiness check; the app never invents a contact.

## Folder structure

```text
crop_residue_app/
├── app.py                 # Streamlit pages and mobile CSS
├── agents.py              # Assessment, Options, Cost/Impact, Action Plan
├── rag.py                 # Tiny local keyword RAG
├── gemini.py              # Optional Gemini API wrapper
├── db.py                  # SQLite history and approval check
├── i18n.py                # English/Hindi labels
├── requirements.txt
├── .env.example
├── .env                   # Model name; key is blank until you add it
├── data/
│   ├── sample_rates.json
│   └── demand_sample.json
├── knowledge/
│   └── *.txt              # SAMPLE starter knowledge
├── tests/test_app.py
├── architecture.md
└── README.md
```

## Setup (Windows PowerShell)

1. Open PowerShell in `D:\c++`.
2. Create and activate a virtual environment:

```powershell
cd D:\c++
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

3. Install packages:

```powershell
python -m pip install -r crop_residue_app\requirements.txt
```

4. Configure Gemini:

- Copy `crop_residue_app\.env.example` to `crop_residue_app\.env`.
- Put your Gemini API key after `GEMINI_API_KEY=`.
- Keep `GEMINI_MODEL=gemini-2.0-flash` or change it to another model enabled
  for your Gemini API account.
- The app still works if the key is blank; it shows a local fallback.

5. Run:

```powershell
python -m streamlit run crop_residue_app\app.py
```

Open the local URL shown by Streamlit.

## Test

```powershell
python -m unittest discover -s crop_residue_app\tests -v
```

The three tests cover:

1. Residue quantity using the stated ratio.
2. Close-sowing rejection of options that take too long.
3. SQLite save approval enforcement.

## Deploy to Streamlit Community Cloud

The app is ready to deploy from a GitHub repository. The repository root must
contain `app.py` and `requirements.txt`; this folder already has that layout.

1. Create a public GitHub repository.
2. Push this folder's `main` branch to that repository.
3. Open Streamlit Community Cloud and choose **New app**.
4. Select the GitHub repository, branch `main`, and main file `app.py`.
5. In **Advanced settings → Secrets**, add:

```toml
GEMINI_API_KEY = "your-key"
GEMINI_MODEL = "gemini-2.0-flash"
```

The key is optional. If it is blank or unavailable, the app uses the local
Python results and shows a Gemini fallback message.

The public GitHub repository is ready for deployment, and the `main` branch
contains the latest Farmer Action Toolkit changes.

## Demo demand

The starter demand file has a demo district named **Demo District** and crop
**Rice**. Use that pair to see a SAMPLE demand and SAMPLE price. It does not
identify a real buyer. Any other district/crop pair is shown as unknown and
income is zero.

## Calculation sources

- Residue: `field area × yield per acre × residue-to-crop ratio`.
- Processing residue: `farmer-entered actual quantity`.
- True surplus: `total residue - already reused residue`.
- Cost: field `area × SAMPLE cost per acre`; processing `surplus × SAMPLE cost per tonne`; plus transport.
- Transport: `distance × transport rate` (rate is INR per km).
- Income: `SAMPLE price × residue tonnes`, only when SAMPLE demand is known.
- Net: `income - cost`.
- Emissions: `residue tonnes × SAMPLE emission factor`.
- Time: `SAMPLE option time`.

The results page shows source and assumptions for every figure.

## Architecture

See [architecture.md](architecture.md).
