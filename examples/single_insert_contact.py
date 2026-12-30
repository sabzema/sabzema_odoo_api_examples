#   _____ _____ _____ _____ _____ _____ _____
#  |   __|  _  | __  |__   |   __|     |  _  |
#  |__   |     | __ -|   __|   __| | | |     |
#  |_____|__|__|_____|_____|_____|_|_|_|__|__|
#

import os
import requests
from dotenv import load_dotenv

# Load environment variables from .env file (optional)
load_dotenv()

# Required configuration – must be set in environment or .env
ODOO_URL = os.getenv("ODOO_URL")
DB = os.getenv("DB")
API_KEY = os.getenv("API_KEY")

# Check that all required variables are present
missing = [var for var in ["ODOO_URL", "DB", "API_KEY"] if not os.getenv(var)]
if missing:
    print(f"Error: Missing required environment variables: {', '.join(missing)}")
    print("Please set them in your environment or in a .env file.")
    exit(1)

def json2_call(session, model, method, **params):
    """POST /json/2/<model>/<method> with named arguments as the JSON body."""
    resp = session.post(f"{ODOO_URL}/json/2/{model}/{method}", json=params)
    if not resp.ok:
        raise Exception(f"HTTP {resp.status_code}: {resp.text[:500]}")
    return resp.json()

# The API key is sent with every request, so there is no login step
session = requests.Session()
session.headers.update({
    "Authorization": f"Bearer {API_KEY}",
    "X-Odoo-Database": DB,
})

# Create one contact
contact = {
    "name": "Test Contact",
    "email": "test@example.com",
    "phone": "+123456789",
}

try:
    # create() always returns a list of IDs in JSON-2
    [partner_id] = json2_call(
        session, "res.partner", "create",
        vals_list=[contact],
        context={"tracking_disable": True},
    )
    print(f"Contact created successfully! Partner ID: {partner_id}")
except Exception as e:
    print(f"Create failed: {e}")
    exit(1)
