# OpenEats

## Team Name

**Team: OpenDash**

## Python Version

This project requires:

```
Python 3.12+
```

## Setup

Clone the repository:

```bash
git clone https://github.com/RealUltra/OpenEats
cd OpenEats
```

## Development

### Virtual Environment

Create a virtual environment:

#### Linux / macOS

```bash
python3 -m venv backend/.venv
source backend/.venv/bin/activate
```

#### Windows

```powershell
python -m venv backend\.venv
backend\.venv\Scripts\Activate.ps1
```

### Install Dependencies

Install the required dependencies:

```bash
pip install -r backend/requirements.txt
```

### Configure the JWT Signing Key

Create a local environment file for development and tests:

```powershell
Copy-Item .env.example .env
```

Generate a secret with `python -c "import secrets; print(secrets.token_urlsafe(48))"` and put it in `.env` as `JWT_SECRET_KEY`. The key must be at least 32 bytes. Keep `.env` private; it is ignored by Git.

### Sample Data (Optional, First Run Only)

To use the sample data, rename `backend/sample-data` to `backend/data`.

#### Linux / macOS

```bash
mv backend/sample-data backend/data
```

#### Windows

```powershell
Rename-Item backend/sample-data backend/data
```

If you already have a `backend/data` folder, re-copy the files from `backend/sample-data` to use the current sample data.

### Demo Accounts

The sample data has one account for each role, all with the password `password123`:

| Email | Role | Can do |
|---|---|---|
| `customer@openeats.com` | `customer` | browse, cart, checkout, see their own orders |
| `owner@openeats.com` | `owner` | manage the restaurants they own (all sample restaurants) and see their orders |
| `admin@openeats.com` | `admin` | manage any restaurant and see any order |

New registrations are always customers. Owner and admin accounts are only created in the data files.

### Running the API

Start the application with:

```bash
fastapi dev --entrypoint backend.app.main:main
```

The application will be available at:

```
http://127.0.0.1:8000
```

### Running the Web UI

#### Prerequisites

Install Node.js and npm.

#### Start the development server

From the repository root, go into the frontend directory:

```bash
cd frontend
```

Install the packages:

```bash
npm install
```

Start the Web UI:

```bash
npm run dev
```

Open the URL printed by Vite (normally `http://localhost:5173/`).

## Production

For the M3 prebuilt-image submission, see [Milestone 3 deployment](docs/milestone3/README.md).

### Prerequisites

Install Docker with Docker Compose.

### Sample Data (Optional)

Docker Compose enables `ADD_DEMO_DATA` by default to provide demonstration accounts, restaurants, and drivers. Set it to `false` to start without adding demo data:

```bash
ADD_DEMO_DATA=false docker compose up --build -d
```

On PowerShell, use `$env:ADD_DEMO_DATA = "false"` before `docker compose up --build -d`.
Existing records are preserved, and sample records are added only when their IDs are missing. Turning the flag off does not remove previously added data from the `data` directory. The directory must be writable by container user `1000:1000`.

| Role | Email | Password |
|---|---|---|
| Customer | `customer@openeats.com` | `password123` |
| Owner | `owner@openeats.com` | `password123` |
| Admin | `admin@openeats.com` | `password123` |

### Start the Application

Compose uses a demo signing key by default. For a non-demo deployment, set `JWT_SECRET_KEY` in the environment to a unique secret of at least 32 bytes.

From the repository root, run:

```bash
docker compose up --build -d
```

To run the prebuilt M3 images without rebuilding, load the archives and start Compose:

```bash
docker load -i frontend-m3.tar
docker load -i backend-m3.tar
docker compose up --no-build -d
```

To export locally built images for submission:

```bash
docker save -o frontend-m3.tar openeats-frontend:m3
docker save -o backend-m3.tar openeats-backend:m3
```

### Open the Application

```text
http://127.0.0.1:8000/
```

### Stop the Application

```bash
docker compose down
```

## Using the UI

On the startup screen, choose **Customer** to browse restaurants or **Restaurant** to select an existing restaurant or create a new one. The restaurant view has tabs for general details and menu items.

## API Endpoints

The API provides the following endpoints:

Customer login returns a bearer token. Include it in the `Authorization` header when calling the `/customers/me`, `/cart`, and `/orders/me` endpoints. In Swagger at `/api/v1/docs`, use **Authorize** and paste the `access_token` value from the login response; Swagger adds the `Bearer` prefix.

Orders progress through `placed` → `preparing` → `ready_for_delivery` → `out_for_delivery` → `delivered`. Restaurant owners/admins advance the fulfillment states one step at a time; delivery updates the final two states. Customers can cancel their own placed orders. Restaurant owners/admins can cancel orders through `ready_for_delivery` and must provide a reason. Cancelling an order also cancels its pending or assigned delivery; an order cannot be cancelled after pickup. Status changes, cancellation/completion timestamps, and the original order details remain part of the stored order.

| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/health` | `Checks if the API is running. Returns 200.` |
| GET | `/api/v1/restaurants` | `Lists all active restaurants. Returns 200, 400 for an invalid sort_by field, 422 for invalid query parameters, or 500 if restaurant data is invalid.` |
| GET | `/api/v1/restaurants?{query}` | `Lists active restaurants matching name=...&hasMenu=...&sort_by=...&sort_desc=.... Returns 200, 400 for an invalid sort_by field, 422 for invalid query parameters, or 500 if restaurant data is invalid.` |
| GET | `/api/v1/restaurants/me` | `Lists restaurants managed by the signed-in owner, or all restaurants for an admin, including inactive restaurants. Returns 200 with a list, 401 if not signed in, or 403 if not an owner or admin.` |
| GET | `/api/v1/restaurants/{restaurant_id}` | `Retrieves an active restaurant by ID. Returns 200, 404 if not found or inactive, or 500 if restaurant data contains invalid JSON.` |
| GET | `/api/v1/restaurants/{restaurant_id}/orders` | `Lists a restaurant's orders for its owner or an admin. Returns 200, 401 if not signed in, 403 if not authorized, or 404 if the restaurant is not found.` |
| POST | `/api/v1/restaurants` | `Creates a restaurant. Returns 201, 401 if not signed in, 403 if the account is not an owner, 409 if the same name and address already exist, or 422 for invalid input.` |
| PATCH | `/api/v1/restaurants/{restaurant_id}` | `Updates only the fields sent. Returns 200, 401 if not signed in, 403 if not the restaurant owner, 404 for an unknown ID, 409 for a duplicate, or 422 for invalid input.` |
| PATCH | `/api/v1/restaurants/{restaurant_id}/status` | `Activates or deactivates the restaurant. Only its owner can change status; send {"isActive": true} or {"isActive": false}. Returns 200, 401 if not signed in, 403 if not the restaurant owner, 404 if the restaurant is not found, or 422 for invalid input.` |
| POST | `/api/v1/restaurants/{restaurant_id}/menu-items` | `Creates a new menu item. Returns 201, 401 if not signed in, 403 if not the restaurant owner, 404 if the restaurant is not found, or 422 for invalid input.` |
| PATCH | `/api/v1/restaurants/{restaurant_id}/menu-items/{menu_item_id}` | `Updates a menu item's fields. Returns 200, 401 if not signed in, 403 if not the restaurant owner, 404 if the item or restaurant is not found, or 422 for invalid input.` |
| DELETE | `/api/v1/restaurants/{restaurant_id}/menu-items/{menu_item_id}` | `Deletes a specific menu item. Returns 204 on success, 401 if not signed in, 403 if not the restaurant owner, or 404 if the item or restaurant is not found.` |
| POST | `/api/v1/customers` | `Registers a customer. Returns 201 (without the password), 409 if the email is already registered, 422 for invalid input.` |
| POST | `/api/v1/login` | `Authenticates a customer and returns a bearer access token. Returns 200, 401 for invalid credentials or a deactivated account, 422 for invalid input.` |
| POST | `/api/v1/logout` | `Logs out a customer and invalidates their token. Returns 200, or 401 if not signed in or the token is invalid.` |
| GET | `/api/v1/customers/me` | `Returns the signed-in customer's info. Returns 200, or 401 if not signed in.` |
| GET | `/api/v1/customers/{customer_id}/orders` | `Returns orders for the specified customer ID. Requires authentication; returns 200, 401 if not signed in, or 403 if not permitted to view those orders.` |
| PATCH | `/api/v1/customers/me` | `Updates the signed-in customer's name, email, telephone or delivery address. Returns 200, 401, 409 if the email is taken, 422 for invalid input.` |
| DELETE | `/api/v1/customers/me` | `Deactivates the signed-in customer's account (kept but marked inactive). Returns 204, 401 if not signed in.` |
| GET | `/api/v1/cart` | `Returns the signed-in customer's active cart (creates an empty one the first time) with current prices, subtotal and total. Returns 200, 401 if not signed in.` |
| POST | `/api/v1/cart/items` | `Adds a menu item (or increases its quantity). Returns 200, 401, 404 for an unknown item, 409 if it's out of stock, from another restaurant or would go over 99, 422 for an invalid quantity.` |
| PATCH | `/api/v1/cart/items/{menu_item_id}` | `Sets an item's quantity (1-99). Returns 200, 401, 404 if the item isn't in the cart or was removed from the menu, 409 if raising the quantity of an out of stock item, 422 for an invalid quantity.` |
| DELETE | `/api/v1/cart/items/{menu_item_id}` | `Removes an item from the cart. Returns 200 with the updated cart, 401, 404 if the item isn't in the cart.` |
| DELETE | `/api/v1/cart` | `Clears the cart. Returns 200 with the empty cart, 401 if not signed in.` |
| GET | `/api/v1/orders/{order_id}` | `Returns the order with the specified ID. Requires authentication. returns 200, 401 if not signed in, 403 if not permitted to view the order, or 404 if not found.` |
| GET | `/api/v1/orders/me` | `Returns all orders belonging to the signed-in customer. Returns 200, or 401 if not signed in.` |
| PATCH | `/api/v1/orders/{order_id}/status` | `Advances an order from placed to preparing or from preparing to ready_for_delivery. Restaurant owner or admin only; transitions cannot be skipped. Returns 200, 401, 403, 404, or 409 for an invalid transition.` |
| POST | `/api/v1/orders/{order_id}/cancel` | `Cancels an eligible order. Customers may cancel their own placed orders; restaurant owners/admins may cancel orders through ready_for_delivery and must include a reason. A pending or assigned delivery is cancelled too. Returns 200, 401, 403, 404, or 409 if cancellation is not allowed, including after pickup.` |
| POST | `/api/v1/checkout` | `Checks out the signed-in customer's cart: checks availability and prices again, saves the order, then closes the cart. Returns 201 with the order, 401 if not signed in or the account is deactivated, 403 if the account is not a customer, or 409 if checkout validation fails (for example, an empty cart, unavailable item, or missing delivery address).` |
| GET | `/api/v1/drivers` | `Lists the drivers that can be assigned. Owner or admin only. Returns 200, 401, 403.` |
| GET | `/api/v1/drivers/{driver_id}` | `Returns a driver's ID, name, and telephone number. Owners and admins can view any driver; customers can view drivers assigned to their orders. Returns 200, 401 if not signed in, 403 if not authorized, or 404 if the driver is not found.` |
| POST | `/api/v1/deliveries` | `Creates a delivery for a ready_for_delivery order, optionally with a driver. Restaurant owner or admin. Returns 201, 401, 403, 404 for an unknown order or driver, 409 if the order isn't ready for delivery or already has an active delivery.` |
| GET | `/api/v1/deliveries/{delivery_id}` | `Returns a delivery. The order's customer, the restaurant owner or an admin. Returns 200, 401, 403, 404.` |
| GET | `/api/v1/orders/{order_id}/delivery` | `Returns the delivery of an order, so a customer can follow it. Returns 200, 401, 403, 404 if there's no delivery yet.` |
| PATCH | `/api/v1/deliveries/{delivery_id}/driver` | `Assigns a driver. Returns 200, 401, 403, 404, 409 after pickup.` |
| PATCH | `/api/v1/deliveries/{delivery_id}/status` | `Moves the delivery forward: picked_up (needs a driver, order becomes out_for_delivery) then delivered (order becomes delivered). A pending or assigned delivery is marked cancelled when its order is cancelled. Returns 200, 401, 403, 404, 409 for a skipped step or missing driver.` |
| GET | `/api/v1/reports/revenue` | `Returns delivered-order revenue grouped by restaurant and currency.` |
| GET | `/api/v1/reports/top-items` | `Returns menu items ranked by total delivered quantity.` |
| GET | `/api/v1/reports/order-counts` | `Returns the number of orders in each supported lifecycle status.` |


## API Documentation

API documentation is available at:

```text
http://127.0.0.1:8000/api/v1/docs
```

## Running Tests

Run the test suite from the appropriate project directory:

```bash
python -m pytest backend/tests -q -s --tb=short
```

## Known Limitations

- Data is stored in JSON files. Each file has a lock, so requests can't overwrite each other's saves, but the locks only work inside one server process. Running several backend processes on the same files would need a real database.
- A delivery step saves the order first and then the delivery. If the second save fails, the request returns an error and the order is already updated; retrying the same step finishes the delivery instead of leaving them out of step.
- Drivers don't have accounts. The restaurant owner or an admin assigns them and updates the delivery.

## Repository Structure

```text
OpenEats/
├── backend/
│   ├── app/
│   │   ├── api/            # API route definitions
│   │   ├── core/           # Functionality code
│   │   ├── repositories/   # Data-access logic
│   │   ├── schemas/        # Pydantic models/schemas
│   │   ├── services/       # Business logic
│   │   └── main.py         # Application entry point
│   ├── data/               # Application data
│   ├── sample-data/        # Sample application data
│   ├── scrum/              # Project documents
│   ├── tests/              # Automated tests
│   │   └── test-data/      # Test data
│   └── requirements.txt    # Python dependencies
├── docs/
│   └── PROVENANCE.md       # AI Usage information
├── scrum/
├── frontend/               # React and Vite Web UI
│   ├── src/
│   │   ├── api/            # Backend request functions
│   │   ├── components/     # Reusable UI components
│   │   ├── pages/          # Application screens
│   │   ├── schemas/        # Frontend data types
│   │   ├── main.tsx        # App entry point and routes
│   │   └── index.css       # Shared styles
│   ├── index.html          # HTML entry point
│   ├── package.json        # Dependencies and npm scripts
│   └── vite.config.ts      # Vite configuration
├── README.md
└── .gitignore 
```
