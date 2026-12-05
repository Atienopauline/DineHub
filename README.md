# DineHub — Restaurant Ordering & Management System

A full-stack starter project using **React + Vite** (frontend), **Django + Django REST Framework** (backend), and **SQLite by default / MySQL optional**.

Theme: fresh green + warm orange.

## Included features
- Customer registration and login using token authentication
- Food categories and menu
- Search and category filtering
- Cart and checkout
- Customer order history
- Admin endpoints for menu/order management
- Order status updates
- Table reservations
- Customer reviews
- Responsive green/orange interface

## Requirements
- Python 3.10+
- Node.js 18+
- npm

## 1. Run the backend

Open a terminal in `backend/`:

```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt
python manage.py makemigrations restaurant
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Backend runs at `http://127.0.0.1:8000/`.
Django admin: `http://127.0.0.1:8000/admin/`.

## 2. Run the frontend

Open another terminal in `frontend/`:

```bash
npm install
npm run dev
```

Frontend runs at `http://localhost:5173/`.

## 3. Optional MySQL setup

Create a MySQL database named `dinehub`. Install the MySQL driver already listed in requirements.
Set these environment variables before starting Django:

Windows PowerShell:
```powershell
$env:DB_ENGINE="mysql"
$env:DB_NAME="dinehub"
$env:DB_USER="root"
$env:DB_PASSWORD="your_password"
$env:DB_HOST="127.0.0.1"
$env:DB_PORT="3306"
```

macOS/Linux:
```bash
export DB_ENGINE=mysql
export DB_NAME=dinehub
export DB_USER=root
export DB_PASSWORD=your_password
export DB_HOST=127.0.0.1
export DB_PORT=3306
```

Then run migrations again:
```bash
python manage.py migrate
```

## Demo flow
1. Register a customer in the frontend.
2. Log in.
3. Browse meals and add them to cart.
4. Checkout to create an order.
5. Log in to Django admin to manage menu items and update order status.
6. Use the reservation form to make a table reservation.

## Important notes
- This is a working educational MVP, not a production payment system.
- Checkout records a pending payment; it does **not** charge M-Pesa or a bank card.
- To accept real payments, integrate Safaricom Daraja or a licensed payment provider and verify callbacks on the server.
- For deployment, configure HTTPS, secure secrets, email, backups, validation, and production database settings.
