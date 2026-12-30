#   _____ _____ _____ _____ _____ _____ _____
#  |   __|  _  | __  |__   |   __|     |  _  |
#  |__   |     | __ -|   __|   __| | | |     |
#  |_____|__|__|_____|_____|_____|_|_|_|__|__|
#

import time
import requests
import os
import csv
from faker import Faker
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# ---------------------------
# CONFIGURATION from environment (with defaults)
# ---------------------------
ODOO_URL = os.getenv("ODOO_URL")
DB = os.getenv("DB")
API_KEY = os.getenv("API_KEY")

TOTAL_RECORDS = int(os.getenv("TOTAL_RECORDS", "100000"))
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "1000"))
THREADS = int(os.getenv("THREADS", "30"))
CSV_FILE = os.getenv("CSV_FILE", "inserted_partners.csv")
ENABLE_CSV = os.getenv("ENABLE_CSV", "false").lower() in ("1", "true", "yes")

missing = [var for var in ["ODOO_URL", "DB", "API_KEY"] if not os.getenv(var)]
if missing:
    print(f"Error: Missing required environment variables: {', '.join(missing)}")
    print("Please set them in your environment or in a .env file.")
    exit(1)

fake = Faker("fa_IR")
lock = Lock()            # console + counters
csv_lock = Lock()        # csv writes

# ---------------------------
# PREPARE CSV (only if enabled)
# ---------------------------
if ENABLE_CSV and not os.path.exists(CSV_FILE):
    with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "name", "email", "phone"])

# ---------------------------
# JSON-2 API HELPERS
# ---------------------------
def new_session():
    session = requests.Session()
    session.headers.update({
        "Authorization": f"Bearer {API_KEY}",
        "X-Odoo-Database": DB,
    })
    return session

def json2_call(session, model, method, **params):
    """POST /json/2/<model>/<method> with named arguments as the JSON body."""
    resp = session.post(f"{ODOO_URL}/json/2/{model}/{method}", json=params)
    if not resp.ok:
        raise Exception(f"{model}.{method} failed: HTTP {resp.status_code}: {resp.text[:500]}")
    return resp.json()

# ---------------------------
# TIME FORMATTING FUNCTION
# ---------------------------
def format_time(seconds):
    minutes = int(seconds // 60)
    sec = int(seconds % 60)
    millis = int((seconds - int(seconds)) * 1000)
    return f"{minutes} min {sec} sec {millis} ms"

# ---------------------------
# CONTACT GENERATOR
# ---------------------------
def generate_contact(i=None):
    return {
        "name": fake.name(),
        "email": fake.email(),
        "phone": fake.phone_number(),
    }

# ---------------------------
# GLOBAL COUNTERS
# ---------------------------
total_inserted = 0
batch_count = 0

# ---------------------------
# CSV WRITER (only if enabled)
# ---------------------------
def append_to_csv(ids, batch):
    if not ENABLE_CSV:
        return

    rows = []
    for rec_id, data in zip(ids, batch):
        rows.append([
            rec_id,
            data.get("name"),
            data.get("email"),
            data.get("phone"),
        ])

    with csv_lock:
        with open(CSV_FILE, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerows(rows)

# ---------------------------
# FUNCTION TO INSERT A BATCH
# ---------------------------
def insert_batch(batch, batch_index):
    global total_inserted, batch_count
    start = time.perf_counter()

    session = new_session()
    try:
        created_ids = json2_call(
            session, "res.partner", "create",
            vals_list=batch,
            context={
                "tracking_disable": True,
                "mail_create_nolog": True,
                "mail_create_nosubscribe": True,
                "no_reset_password": True,
            },
        )

        append_to_csv(created_ids, batch)

    except Exception as e:
        with lock:
            print(f"\nBatch {batch_index} failed: {e}", flush=True)
        raise
    finally:
        session.close()

    end = time.perf_counter()
    elapsed = end - start

    with lock:
        batch_count += 1
        total_inserted += len(batch)
        print(
            f"\rBatch {batch_count}: Total inserted {total_inserted} / {TOTAL_RECORDS} "
            f"in {format_time(elapsed)}",
            end="",
            flush=True,
        )

# ---------------------------
# MAIN LOOP
# ---------------------------
start_time = time.perf_counter()

with ThreadPoolExecutor(max_workers=THREADS) as executor:
    futures = []
    current_batch = []

    for i in range(1, TOTAL_RECORDS + 1):
        current_batch.append(generate_contact(i))
        if len(current_batch) >= BATCH_SIZE:
            batch_to_submit = current_batch
            current_batch = []
            futures.append(executor.submit(insert_batch, batch_to_submit, batch_count))

    if current_batch:
        futures.append(executor.submit(insert_batch, current_batch, batch_count))

    for future in futures:
        future.result()

end_time = time.perf_counter()
total_time = end_time - start_time
print(f"\nTotal elapsed time: {format_time(total_time)}")

if total_time > 0:
    rate = total_inserted / total_time
    print(f"Insertion rate: {rate:.2f} records per second")
else:
    print("Insertion rate: N/A (time too short)")
