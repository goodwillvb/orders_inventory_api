# Orders & Inventory API

Tiny FastAPI service for Products & Orders with a signed payment webhook (HMAC-SHA256).  
Storage is **in-memory** (data resets on restart). Built for learning.

## Features
- Products CRUD with validation and clear error codes
- Orders with stock decrement and status updates
- HMAC-verified payment webhook (`/webhooks/payment`) with replay protection
- OpenAPI docs at `/docs`

## Tech
FastAPI • Pydantic v2 • Uvicorn • Python 3.11+

---

## Quick Start (local)

```bash
# 1) clone and enter the repo
git clone https://github.com/goodwillvb/orders_inventory_api.git
cd orders_inventory_api

# 2) create & activate a virtual env
python -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows (PowerShell):
# .\.venv\Scripts\Activate.ps1

# 3) install deps
pip install -r requirements.txt

# 4) set a dev secret (example)
export WEBHOOK_SECRET=dev_secret

# 5) run
uvicorn test_app:app --reload
# open http://127.0.0.1:8000/docs

## Environment Variables
WEBHOOK_SECRET (required): HMAC key used to verify the webhook signature.

(Dev helper) A /dev/sign endpoint is provided for local testing only; do not expose it in production.


## Endpoints
Health
GET /health → {"status":"OK! healthy"}

Products (tag: products)
POST /products (201) — create

GET /products (200) — list

GET /products/{id} (200/404) — get one

PUT /products/{id} (200/404/409) — partial update

DELETE /products/{id} (204/404) — delete

Orders (tag: orders)
POST /orders (201/404/409) — create (decrements product stock)

GET /orders (200) — list

GET /orders/{id} (200/404) — get one

PUT /orders/{id}/status (200/404/409) — update status
Rule: cannot set SHIPPED unless the order is already PAID.

Webhooks (tag: webhooks)
POST /webhooks/payment (200/400/401/404/409)
Verifies X-Signature: sha256=<hex> for the exact JSON body using WEBHOOK_SECRET.
On {"type":"payment_succeeded","order_id":<id>}, sets that order to PAID.
Duplicate event IDs are ignored (idempotency).

Dev helper (local only):
POST /dev/sign returns a valid X-Signature for any JSON body:
response → {"signature":"sha256=<hex>"}

Error Catalog
Endpoint	Condition	Status	Body
GET /products/{id}	product not found	404	{"detail":"Product not found"}
POST /products	duplicate sku	409	{"detail":"SKU already exists"}
PUT /products/{id}	product not found	404	{"detail":"Product not found"}
sku clashes	409	{"detail":"SKU already exists"}
DELETE /products/{id}	product not found	404	{"detail":"Product not found"}
POST /orders	product not found	404	{"detail":"Product not found"}
insufficient stock	409	{"detail":"Insufficient stock"}
GET /orders/{id}	order not found	404	{"detail":"Order not found"}
PUT /orders/{id}/status	order not found	404	{"detail":"Order not found"}
ship before paid	409	{"detail":"Order must be PAID before SHIPPED"}
POST /webhooks/payment	bad JSON	400	{"detail":"Invalid JSON"}
missing event id	400	{"detail":"Missing event id"}
bad signature	401	{"detail":"Invalid signature"}
order not found	404	{"detail":"Order not found"}
replayed event id	409	{"detail":"Event already processed"}
Any	validation fail	422	Standard Pydantic error object
