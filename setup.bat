@echo off
REM One-time setup on Windows
python -m venv venv
call venv\Scripts\activate
pip install -r requirements.txt
if not exist .env copy .env.example .env
echo.
echo Edit .env (DB_PASSWORD, or set DB_ENGINE=sqlite), then run:
echo   venv\Scripts\activate
echo   python backend/manage.py migrate
echo   python backend/manage.py seed_demo
echo   python backend/manage.py runserver
