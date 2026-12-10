# Cloud & GitHub Deployment Guide ($0 Tier)

This guide keeps proprietary Opta `.txt` feeds private while hosting a live interactive Streamlit app and a clean public GitHub repository.

---

## 1. Create a Private Cloud Bucket for Raw Opta Feeds

Pick either **Cloudflare R2** (10 GB free, zero egress fees) or **Supabase Storage** (1 GB free, S3-compatible).

### Option A: Cloudflare R2
1. Sign in to Cloudflare -> **R2 Object Storage** -> **Create bucket** (e.g. `rugby-opta-private`, private access).
2. Under **Manage R2 API Tokens**, create an **Object Read & Write** token for that bucket and copy:
   - `Account ID` -> Endpoint URL is `https://<ACCOUNT_ID>.r2.cloudflarestorage.com`
   - `Access Key ID`
   - `Secret Access Key`
3. Upload your `opta_*.txt` files into prefix `opta_raw/` inside the bucket (via R2 dashboard upload or AWS CLI / `boto3`).

### Option B: Local Sync via CLI
Set environment variables in `.env` (never commit `.env`):

```bash
RUGBY_STORAGE_BACKEND=s3
RUGBY_BUCKET=rugby-opta-private
RUGBY_S3_ENDPOINT_URL=https://<ACCOUNT_ID>.r2.cloudflarestorage.com
RUGBY_S3_PREFIX=opta_raw/
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
AWS_DEFAULT_REGION=auto
```

Then pull raw feeds and build the DuckDB + Parquet warehouse:

```bash
.venv/bin/python -m rugby_platform.cli sync-down --dest-dir ./data/raw
RUGBY_RAW_DIR=./data/raw .venv/bin/python -m rugby_platform.cli build-all --simulate
.venv/bin/python -m rugby_platform.cli sync-up
```

---

## 2. Deploy the Live App on Streamlit Community Cloud

1. Push `super-rugby-npc-analytics` to GitHub.
2. Go to [share.streamlit.io](https://share.streamlit.io) -> **New app**.
3. Set:
   - **Repository:** `<YOUR_GITHUB_USERNAME>/super-rugby-npc-analytics`
   - **Branch:** `main`
   - **Main file path:** `app/streamlit_app.py`
4. Open **Advanced settings -> Secrets** and paste your private bucket credentials (read-only token recommended):

```toml
RUGBY_STORAGE_BACKEND = "s3"
RUGBY_BUCKET = "rugby-opta-private"
RUGBY_S3_ENDPOINT_URL = "https://<ACCOUNT_ID>.r2.cloudflarestorage.com"
RUGBY_S3_PREFIX = "opta_raw/"
AWS_ACCESS_KEY_ID = "your_read_only_access_key"
AWS_SECRET_ACCESS_KEY = "your_read_only_secret_key"
AWS_DEFAULT_REGION = "auto"
```

If secrets are omitted, `app/streamlit_app.py` automatically falls back to generating and loading the deterministic synthetic demo dataset so the live app always boots without crashing.

---

## 3. Git Setup & Pushing to GitHub

If this is your first time pushing from your Mac:

```bash
git config --global user.name "Jasper Lawry"
git config --global user.email "jasper.sefu@gmail.com"
```

Create two empty repositories on GitHub (no README/gitignore initialization):
1. `super-rugby-npc-analytics` (your flagship repo)
2. `<YOUR_GITHUB_USERNAME>` (special profile repo whose `README.md` renders on your GitHub profile page)

Push `super-rugby-npc-analytics`:

```bash
cd "/Users/Jasper/Desktop/Job Search/github-portfolio/super-rugby-npc-analytics"
git remote add origin https://github.com/<YOUR_GITHUB_USERNAME>/super-rugby-npc-analytics.git
git push -u origin main
```

Push your Profile README repo:

```bash
cd "/Users/Jasper/Desktop/Job Search/github-portfolio/profile-readme"
git remote add origin https://github.com/<YOUR_GITHUB_USERNAME>/<YOUR_GITHUB_USERNAME>.git
git push -u origin main
```
