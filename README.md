# Waste2Worth

Waste2Worth is a web-based platform that connects people who want to sell or donate recyclable waste with scrap collectors and collection hubs.

## Technologies Used

- **Frontend:** HTML, CSS, JavaScript
- **Backend:** Python, Django, Django REST Framework
- **Database:** MySQL

## Main Modules

- **Admin:** Manages users, collection hubs, materials and pickup requests.
- **Collection Hub:** Manages requests, collectors and recyclable waste inventory.
- **Scrap Collector:** Views assigned pickups and updates collection details.

## Project Structure

```text
Waste2Worth/
│
├── backend/
│   ├── core/
│   ├── w2w/
│   ├── manage.py
│   └── requirements.txt
│
├── frontend/
│   ├── admin/
│   ├── collection-hub/
│   ├── scrap-collector/
│   ├── css/
│   └── js/
│
└── README.md
```

## Setup Instructions

1. Clone or download the project.
2. Open the project folder in the terminal.
3. Create and activate a virtual environment.
4. Install dependencies:

```bash
pip install -r backend/requirements.txt
```

5. Configure the MySQL database in Django settings.
6. Run database migrations:

```bash
cd backend
python manage.py migrate
```

7. Start the Django development server:

```bash
python manage.py runserver
```

8. Open the following URLs in your browser:

   - **Collection Hub Dashboard:** http://127.0.0.1:8000/collection-hub/dashboard.html
   - **Scrap Collector Dashboard:** http://127.0.0.1:8000/scrap-collector/dashboard.html
   - **Admin Dashboard:** http://127.0.0.1:8000/admin/dashboard.html
   - **API:** http://127.0.0.1:8000/api/requests/
   
## Project Purpose

The goal of Waste2Worth is to encourage recycling by making scrap collection, donation, pickup tracking and inventory management easier.
