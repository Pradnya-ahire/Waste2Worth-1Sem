#!/usr/bin/env bash
# One-time setup on Mac/Linux
set -e
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
[ -f .env ] || cp .env.example .env
echo
echo "Edit .env (DB_PASSWORD, or set DB_ENGINE=sqlite), then run:"
echo "  source venv/bin/activate"
echo "  python backend/manage.py migrate && python backend/manage.py seed_demo && python backend/manage.py runserver"
