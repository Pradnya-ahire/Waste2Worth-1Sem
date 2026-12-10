# Waste2Worth – Turning Waste into Worth

A Smart Hub-Based Platform for Scrap Collection and Transparent Waste Valuation (FY-MCA Capstone Project, IMCC Pune).

## Tech Stack
- **Backend:** Python, Django 5.2 LTS, Django REST Framework
- **Database:** MySQL (`waste2worth_db`)
- **Frontend:** HTML5, CSS3, JavaScript (served via Django templates and static files)

## Folder Structure
```text
Waste2Worth-sem1/
├── backend/
│   ├── accounts/       # M1: Custom User model, role profiles, authentication
│   ├── waste2worth/    # Django project settings, URLs, WSGI/ASGI
│   └── manage.py
├── frontend/           # Django HTML templates and static assets (css, js, images)
├── .env.example        # Environment variable template (copy to .env locally)
├── .gitignore
└── requirements.txt
```

## Local Setup
1. Activate the virtual environment (`.venv`) and install dependencies:
   ```powershell
   .\.venv\Scripts\pip.exe install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and fill in your local MySQL credentials (`DB_NAME=waste2worth_db`).
3. Ensure MySQL Server has the database created:
   ```sql
   CREATE DATABASE IF NOT EXISTS waste2worth_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```
4. Verify the setup:
   ```powershell
   .\.venv\Scripts\python.exe backend\manage.py check
   ```
