# Multi-Vendor Digital Marketplace (Django + DRF + Stripe)

Production-ready foundation for a **multi-vendor digital marketplace**:
vendors upload digital products, customers purchase and download files, and vendors/admin get analytics.

## Features (mapped to your requirements)

### User roles & RBAC
- **Customers** (default role): browse products, add to cart, purchase, download.
- **Vendors**: onboarding via **Stripe Connect**, manage their products, view sales analytics.
- **Admins**: approve vendors (enable selling), moderate products, view platform stats.
- Implemented with a custom `accounts.User` model using a `role` field (simple, explicit RBAC).

### Vendor registration flow (Stripe Connect)
- Vendors submit business details via `/accounts/register/vendor/`.
- The system creates a **Stripe Connect Express** account and stores `stripe_account_id`.
- Vendors are blocked from selling until the admin approves their `VendorProfile`.

### Product management
- CRUD via API (`/api/products/`) and vendor UI pages (`/vendor/products/`).
- Product lifecycle: **Draft → Pending Review → Published / Rejected**.
- File restrictions for uploads:
  - Digital file types: `PDF`, `ZIP`, `MP3`, `MP4`, `ePUB`
  - Max size: **500MB**
- Thumbnail/preview support via `preview_image`.
- CSV import/export via API:
  - Export: `GET /api/products/export_csv/`
  - Import: `POST /api/products/import_csv/` (multipart form field `file`)

### Customer marketplace + downloads
- Public browse/list with search + filters (DRF + vanilla JS).
- Product detail includes sample file link when available.
- Paywall enforced during download:
  - Purchase grants download access via `commerce.Purchase` + `download_token`.
  - Refunded orders revoke access.

### Payments (Stripe)
- Stripe Checkout Sessions used for payment collection.
- Webhooks handle async events:
  - `checkout.session.completed` → mark order paid, grant purchases
  - `charge.refunded` → revoke purchases
- Split payments modeled as:
  - **90% vendor / 10% platform** (configurable with `PLATFORM_FEE_PERCENT`)
- Connect transfers:
  - after successful payment, the system creates transfers to each vendor destination account.

### Analytics dashboard
- Vendor analytics API: `/api/vendor/analytics/` (weekly, monthly, yearly + key metrics).
- Exports:
  - CSV: `/api/vendor/analytics/export_csv/`
  - PDF: `/api/vendor/analytics/export_pdf/`
- Real-time-style notifications (polling):
  - `/api/vendor/notifications/` (updates every ~15s on the analytics page)

## Tech Stack
- Backend: **Django 5.2+**, **Django REST Framework**
- Auth: Django built-in sessions + custom `accounts.User.role`
- Frontend: **vanilla JavaScript** (no framework)
- Payments: **Stripe API** (Checkout Sessions, Webhooks, Connect Transfers)
- Data files:
  - Digital files via Django `FileField`
  - Preview via Django `ImageField`
- Dev DB: SQLite (default)
- Prod DB: MySQL supported via `DATABASE_URL` env var (requires `mysqlclient` system deps)

## Repository layout
Top-level apps:
- `accounts/`: users, roles, vendor profile, vendor onboarding pages
- `catalog/`: products, categories/tags, reviews, product validation + moderation
- `commerce/`: cart, checkout/order models, Stripe webhook fulfillment, analytics endpoints, vendor storefront pages
- `config/`: Django settings, URL routing, root templates

## Setup (local development)

### 1) Create venv + install dependencies
```bash
cd /Users/barshan/Documents/djangomarketplace
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

### 2) Configure environment variables
Copy the example:
```bash
cp .env.example .env
```

Important:
- Use **test** keys first (recommended).
- Set `STRIPE_LIVE_MODE` accordingly.

### 3) Migrate + run
```bash
python manage.py makemigrations
python manage.py migrate
python manage.py runserver
```

### 4) Create an admin user
```bash
python manage.py createsuperuser
```

## How to run Stripe webhooks locally
In one terminal:
```bash
stripe listen --forward-to localhost:8000/webhooks/stripe/
```
Use the webhook secret from `STRIPE_*_WEBHOOK_SECRET`.

## Key URLs
- Admin: `GET /admin/`
- Public storefront:
  - Home: `/`
  - Browse products: `/products/`
  - Product detail: `/products/<slug>/`
  - Vendor storefront: `/vendors/<vendor_id>/`
- Customer flows:
  - Cart: `/cart/`
  - Checkout: `/checkout/`
  - Checkout success: `/checkout/success/`
  - Purchases/library: `/purchases/`
  - Paywall page: `/payment-required/<product_id>/`
  - Download: `/download/<product_id>/`
- Vendor UI:
  - Dashboard: `/vendor/`
  - Products: `/vendor/products/`
  - Analytics: `/vendor/analytics/`

## API endpoints (DRF)
Base path: `/api/`

### Products / Categories
- `GET /api/products/` list (search + filters; only `published` by default)
- `GET /api/products/<slug>/` retrieve product
- `POST /api/products/` create (vendor role + onboarding approved)
- `POST /api/products/<slug>/reviews/` submit review (purchase gated)
- `POST /api/products/<slug>/moderate/` (admin)
- CSV:
  - `GET /api/products/export_csv/`
  - `POST /api/products/import_csv/` with multipart `file`
- Vendor listing (includes drafts): add `?mine=1`
  - `GET /api/products/?mine=1`
- Categories:
  - `GET /api/categories/`

### Cart
- `GET /api/cart/` list cart
- `POST /api/cart/add/` add item (`product_id`, `quantity`)
- `POST /api/cart/remove/` remove item (`product_id`)
- (Optional) `POST /api/cart/set_quantity/`

### Vendor analytics + notifications
- `GET /api/vendor/analytics/`
- `GET /api/vendor/analytics/export_csv/`
- `GET /api/vendor/analytics/export_pdf/`
- `GET /api/vendor/notifications/` with optional `?since=<last_id>`
- `POST /api/vendor/notifications/mark_read/`

### Platform stats (admin only)
- `GET /api/platform/stats/`

## Data model summary
### `accounts`
- `User`: `role` = customer/vendor/admin
- `VendorProfile`:
  - `approval_status` (pending/approved/rejected)
  - `stripe_account_id`
  - `can_sell` derived from approval + connected account

### `catalog`
- `Product`: digital file + preview image + status lifecycle + sales/rating cached counters
- `Review`: purchase-gated review (reviewing requires an active purchase)
- `Category`, `Tag`

### `commerce`
- `Cart`, `CartItem`
- `Order`, `OrderLine`
- `Purchase`:
  - `download_token` used for link validation
  - `is_active` toggled by webhook fulfillment/refunds
- `VendorSaleNotification`: notification feed per vendor
- `Dispute` (placeholder for dispute management UI + admin workflow)

## Security & correctness notes
- Stripe webhook signature verification is enabled via `STRIPE_WEBHOOK_SECRET`.
- Downloads are gated by:
  - ownership check (`has_purchased`)
  - optional token validation (`download_token`)
- Digital uploads validated by:
  - file extension allowlist
  - MIME type allowlist (best-effort; browsers sometimes send `application/octet-stream`)
  - hard size cap (500MB)
- Webhook fulfillment is idempotent-ish:
  - order is marked `paid` if not already paid
  - purchases are created with `get_or_create`

## Deployment notes (production)
1. Set `DEBUG=False`
2. Configure `ALLOWED_HOSTS`
3. Set `DATABASE_URL` for MySQL (and install `mysqlclient` with system deps)
4. Configure static/media storage (in this scaffold, media is stored locally under `media/`)
5. Use real Stripe keys + `STRIPE_LIVE_MODE=True`
6. Ensure the webhook endpoint is reachable by Stripe

## Troubleshooting
- **CORS issues**: adjust `CORS_ORIGINS` / `CSRF_TRUSTED_ORIGINS` in env.
- **Vendor cannot publish**: vendor must be approved + have a connected Stripe account.
- **Download blocked**: confirm the webhook event is received and processed (paid/refunded toggles `Purchase.is_active`).

