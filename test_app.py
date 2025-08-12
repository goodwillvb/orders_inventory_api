from fastapi import FastAPI, HTTPException, status, Path, Request
from product_schema import ProductCreate, Product, ProductUpdate 
from order_schema import OrderCreate, Order, OrderStatus, OrderStatusUpdate
import os, hmac, hashlib, json


app = FastAPI(
    title="Orders & Inventory API",
    version="0.1.0",
    description="Assignment API with Products and Orders (in-memory for learning).",
)

@app.get("/health")
async def health_check():
    return {"status": "OK! healthy"}

#add in-memory variables for storing products and orders
PRODUCTS = [] #will store Product objects
NEXT_ID = 1 #global variable to track the next available ID

ORDERS = []
NEXT_ORDER_ID = 1

#Webhook secret for signature verification
#In production, this should be a secure secret stored in environment variables or a secure vault.
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "dev_secret")  # set real one in prod
SEEN_EVENT_IDS: set[str] = set()

@app.post("/dev/sign", tags=["webhooks"])
async def dev_sign(request: Request):
    raw = await request.body()
    sig = hmac.new(WEBHOOK_SECRET.encode(), raw, hashlib.sha256).hexdigest()
    # return the exact header value you should send
    return {"signature": f"sha256={sig}"}


#Function to verify webhook signature
def verify_signature(raw_body: bytes, sig_header: str | None) -> bool:
    # Expect header like: X-Signature: sha256=<hex>
    if not sig_header or not sig_header.startswith("sha256="):
        return False
    sent = sig_header.split("=", 1)[1]
    expected = hmac.new(WEBHOOK_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(sent, expected)



#PRODUCTS ENDPOINTS 
#create product (POST /products)
@app.post("/products", response_model=Product, status_code=status.HTTP_201_CREATED, tags=["products"])
def create_product(product: ProductCreate):
    global NEXT_ID

    # Check if SKU already exists
    if any(p.sku == product.sku for p in PRODUCTS):
        raise HTTPException(status_code=409, detail="SKU already exists")
    
    # Create new product with the next available ID
    new_product = Product(
        id=NEXT_ID,
        sku=product.sku,
        name=product.name,
        price=product.price,
        stock=product.stock)
    
    # Add the new product to the in-memory list
    PRODUCTS.append(new_product)
    NEXT_ID += 1  # Increment the ID for the next product

    return new_product

#list products (GET /products)  
@app.get("/products", response_model=list[Product], tags=["products"])
def get_products():
    return PRODUCTS
 

#get one product (404 if missing)
@app.get("/products/{product_id}", response_model=Product, tags=["products"])
def get_product(product_id: int = Path(..., ge=1)):
    product = next((p for p in PRODUCTS if p.id == product_id), None)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product

#delete a product (204 or 404)
@app.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["products"])
def delete_product(product_id: int = Path(..., ge=1)):
    global PRODUCTS
    product = next((p for p in PRODUCTS if p.id == product_id), None)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    #Remove the product from the in-memory list
    PRODUCTS = [p for p in PRODUCTS if p.id != product_id]
    return None

#Update a product (partial allowed)
# We’ll use PUT /products/{id} but treat it like a partial update
# Rules:
# 404 if product id doesn’t exist.
# If change sku to one that already exists on a different product → 409.
# Only update fields that are not None.
@app.put("/products/{product_id}", response_model=Product, tags=["products"])
def update_product(product_id: int, product_update: ProductUpdate):
    global PRODUCTS

    # Find the product to update or raise 404 if not found
    product = next((p for p in PRODUCTS if p.id == product_id), None)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    # Check if SKU is being updated and if it already exists
    if product_update.sku and any(p.sku == product_update.sku and p.id != product_id for p in PRODUCTS):
        raise HTTPException(status_code=409, detail="SKU already exists")

    # Update the product fields that are provided
    if product_update.sku is not None:
        product.sku = product_update.sku
    if product_update.name is not None:
        product.name = product_update.name
    if product_update.price is not None:
        if product_update.price <= 0:
            raise HTTPException(status_code=422, detail="Price must be greater than 0")
        product.price = product_update.price
    if product_update.stock is not None:
        if product_update.stock < 0:
            raise HTTPException(status_code=422, detail="Stock must be greater than or equal to 0")
        product.stock = product_update.stock

    return product



#ORDERS ENDPOINTS
#Create order (POST /orders)
@app.post("/orders", response_model=Order, status_code=status.HTTP_201_CREATED, tags=["orders"])
def create_order(order: OrderCreate):
    global NEXT_ORDER_ID

    # 1) Find product or 404
    product = next((p for p in PRODUCTS if p.id == order.product_id), None)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")

    # 2) Check stock or 409
    if product.stock < order.quantity:
        raise HTTPException(status_code=409, detail="Insufficient stock")

    # 3) Reduce stock "atomically" within this request
    product.stock -= order.quantity

    # 4) Create the order
    new_order = Order(
        id=NEXT_ORDER_ID,
        product_id=order.product_id,
        quantity=order.quantity,
        status=OrderStatus.PENDING,  # explicit, even though default exists
    )
    ORDERS.append(new_order)
    NEXT_ORDER_ID += 1
    return new_order

#List orders (GET /orders)
@app.get("/orders", response_model=list[Order], tags=["orders"])
def get_orders():
    return ORDERS   

#Get one order (404 if missing)
@app.get("/orders/{order_id}", response_model=Order, tags=["orders"])
def get_order(order_id: int = Path(..., ge=1)):
    #check if order exists
    order = next((o for o in ORDERS if o.id == order_id), None)
    # if order is None:
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order    

#Update order status (PUT /orders/{order_id}/status)
#Extra rule: you can’t set SHIPPED unless the order is already PAID
@app.put("/orders/{order_id}/status", response_model=Order, tags=["orders"])
def update_order_status(
    order_id: int = Path(..., ge=1),
    status_update: OrderStatusUpdate = None): # required by default (no default value)
    
    #find order or 404
    order = next((o for o in ORDERS if o.id == order_id), None)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    #business rule: can't ship unless paid
    if status_update.status == OrderStatus.SHIPPED and order.status != OrderStatus.PAID:
        raise HTTPException(status_code=409, detail="Order must be PAID before SHIPPED")

    #apply
    order.status = status_update.status
    return order

#Webhook endpoint for payment events (POST /webhooks/payment)
#This endpoint will handle incoming payment events from a payment provider.
@app.post("/webhooks/payment", tags=["webhooks"])
async def payment_webhook(request: Request):
    raw = await request.body()
    sig = request.headers.get("X-Signature")

    # 1) signature check
    if not verify_signature(raw, sig):
        raise HTTPException(status_code=401, detail="Invalid signature")

    # 2) parse JSON
    try:
        event = json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    event_id = event.get("id")
    if not event_id:
        raise HTTPException(status_code=400, detail="Missing event id")

    # 3) idempotency (replay protection)
    if event_id in SEEN_EVENT_IDS:
        raise HTTPException(status_code=409, detail="Event already processed")
    SEEN_EVENT_IDS.add(event_id)

    # 4) handle event
    if event.get("type") == "payment_succeeded":
        order_id = event.get("order_id")
        order = next((o for o in ORDERS if o.id == order_id), None)
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        order.status = OrderStatus.PAID

    return {"received": True}

