# Waste2Worth – Smart Hub-Based Platform for Scrap Collection and Transparent Waste Valuation
FY MCA Capstone · Group 33 · Django + Django REST Framework + MySQL + HTML/CSS/JavaScript

## Folder structure
`backend/` Django code (`core`, `waste2worth`, `manage.py`, `media`) · `frontend/` pages and assets (`templates`, `static`) · config files stay in the root. Run all commands from the root.

## 1. Run it
**Quick setup:** double-click/run `setup.bat` (Windows) or `./setup.sh` (Mac/Linux). It creates the virtual
environment (`venv`), installs the requirements and creates `.env`. Or do it by hand:
```bash
python -m venv venv
venv\Scripts\activate            # Windows   (Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env           # Mac/Linux: cp .env.example .env   then edit DB_PASSWORD
```
Always activate the venv (`venv\Scripts\activate`) in every new terminal before running `backend/manage.py`.
**MySQL:** create an empty database first →  `CREATE DATABASE waste2worth CHARACTER SET utf8mb4;`
(No MySQL on your laptop? set `DB_ENGINE=sqlite` in `.env` – everything works the same.)
```bash
python backend/manage.py migrate
python backend/manage.py seed_demo       # demo hubs, collectors, customers, rates, sample requests
python backend/manage.py runserver
```
Open http://127.0.0.1:8000/

## 2. Demo logins (password `Demo@1234`, admin `Admin@123`)
| Role | Email |
|---|---|
| Admin | admin@waste2worth.in |
| Collection Hub | kothrud@waste2worth.in (also baner@, hadapsar@ …) – pending hub: greencircle@ |
| Scrap Collector | rohan@waste2worth.in, sameer@ (available), priya@ (unavailable), akash@ (pending approval) |
| Customer | rhea@waste2worth.in, neha@, amit@ |

Tap the role tiles on the login page to auto-fill them. Create your own admin with
`python backend/manage.py create_admin --email you@x.in --password Strong@123` (admins have no public registration).
For real use run **without** `seed_demo` and set `DEMO_MODE=0`.

## 3. Scope coverage (all 5 modules of the approved proposal)
| Module | Implemented |
|---|---|
| M1 Auth & roles | Register Customer / Collector / Hub; customer instant, collector needs **Hub** approval, hub needs **Admin** approval; admin created manually; login verifies credentials + status, redirects by role; role-protected pages; logout |
| M2 Customer | View materials & rates; find hubs by **area/PIN**; select hub; Sell / Donate request with materials, approx. quantity, **photo upload**, address, preferred time; estimated value (Sell only); status tracking timeline; request history; actual weight + final amount |
| M3 Hub | Approve/reject requests; approve/reject collector association; mark collectors Available/Unavailable; **Round-Robin** auto-assignment; reassign; monitor status; verify material & weight; **inventory update**; completed requests |
| M4 Collector | See assigned pickups & customer details; On the way → Collected; actual weight; final amount = weight × company buying rate; cash paid → **Payment Completed**; Submitted to Hub; Donate skips payment |
| M5 Admin | Dashboard counts; approve/reject hubs; activate/deactivate customers & collectors; add/update/remove materials; market + company buying rates (history kept); monitor all requests |

Request status flow (data dictionary): `REQUESTED → APPROVED → ON_THE_WAY → COLLECTED → SUBMITTED_TO_HUB → COMPLETED` (or `REJECTED`).
Database tables/columns follow `Final_Waste2Worth_Data_Dictionary.docx` (15 tables). Passwords are hashed by Django.
A small DRF API is included: `/api/rates/` and `/api/hubs/?q=411038` (used by the new-request page).
Design follows the Figma file (colours, layout, sidebar, cards, mobile bottom-sheet modals; English / हिन्दी / मराठी label switcher).

**Forgot password:** login page → “Forgot password?” → enter email → a 1-hour reset link is e-mailed.
By default (`EMAIL_BACKEND=console` in `.env`) the e-mail is **printed in the terminal running `runserver`** –
copy the link from there. For real e-mails set `EMAIL_BACKEND=smtp` plus the `EMAIL_*` values (see `.env.example`).

## 4. How Round-Robin works (for your viva)
`backend/core/services_ops.py → next_collector()`: take the hub's **approved + available** collectors ordered by id, find the collector
who received the hub's most recent assignment (highest `round_robin_seq`), and give the next one in the list; after the
last collector it wraps to the first. Unavailable collectors are skipped. If nobody is available the request stays
*Approved* in "Waiting for a collector" and is assigned automatically as soon as a collector becomes available
(or via **Assign now**). Reassignments keep history in `collector_assignment`.

## 5. Notes
* `hub_id` in `collection_hub` is the unique hub identifier; foreign keys in `pickup_request`, `hub_collector` and `hub_inventory` reference it, as in the dictionary.
* Uploaded photos are stored in `backend/media/`. Run tests with `python backend/manage.py test` (full end-to-end flow).
* Django admin (for developers only): `/django-admin/` with the admin account.

## 6. Git (team of two)
```bash
git clone <your-repo-url>       # teammate: clone, then run setup.bat / setup.sh
git checkout -b feature/<name>  # work on a branch
git add . && git commit -m "Describe the change"
git push -u origin feature/<name>
```
`.gitignore` already excludes `venv/`, `.env` (your DB password), `db.sqlite3`, uploaded photos and `__pycache__`.
Never commit `.env`; each teammate keeps their own copy made from `.env.example`.
