"""Haveli Restaurant AI Agent: menu, orders, reservations and complaints."""
import csv
import os
import threading
import uuid
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "restaurant_data.txt"
RECORDS_DIR = BASE_DIR / "records"
MODELS = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"]

ORDER_FIELDS = ["order_id", "created_at", "name", "phone", "order_type", "address",
                "items", "subtotal", "tax", "delivery_fee", "grand_total"]
RESERVATION_FIELDS = ["reservation_id", "created_at", "name", "phone", "date", "time",
                      "guests", "tables", "status"]
COMPLAINT_FIELDS = ["complaint_id", "created_at", "name", "phone", "order_id",
                    "complaint", "status"]

_file_lock = threading.Lock()


# ---------- Restaurant data ----------
def load_data(path=DATA_FILE):
    info, menu, faq, section = {}, {}, [], None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            section = line.strip("[]")
        elif section == "INFO":
            key, value = line.split("=", 1)
            info[key.strip()] = value.strip()
        elif section == "MENU":
            category, dish, price = [part.strip() for part in line.split("|")]
            menu.setdefault(category, {})[dish] = int(price)
        elif section == "FAQ":
            faq.append(line)
    return info, menu, faq


INFO, MENU, FAQ = load_data()
PRICES = {dish: price for dishes in MENU.values() for dish, price in dishes.items()}
OPEN, CLOSE = int(INFO["opening_hour"]), int(INFO["closing_hour"])
TZ = ZoneInfo(INFO["timezone"])


def now():
    return datetime.now(TZ)


# ---------- CSV storage ----------
def read_rows(filename):
    path = RECORDS_DIR / filename
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _clean(value):
    """Stop spreadsheet apps from running customer text as a formula."""
    text = str(value)
    return "'" + text if text.startswith(("=", "@")) else text


def append_row(filename, fields, row):
    RECORDS_DIR.mkdir(exist_ok=True)
    path = RECORDS_DIR / filename
    is_new = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        if is_new:
            writer.writeheader()
        writer.writerow({k: _clean(row[k]) for k in fields})


def new_id(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:6].upper()}"


# ---------- Business logic (one instance per customer) ----------
class Restaurant:
    def __init__(self):
        self.cart = {}
        self.saved_ids = []

    def show_menu(self):
        return MENU

    def _find_dish(self, name):
        name = name.strip().lower()
        for dish in PRICES:
            if dish.lower() == name:
                return dish, []
        matches = [d for d in PRICES if name and name in d.lower()]
        return (matches[0], []) if len(matches) == 1 else (None, matches)

    def view_order(self):
        items = [{"dish": d, "qty": q, "price": PRICES[d], "amount": PRICES[d] * q}
                 for d, q in self.cart.items()]
        subtotal = sum(i["amount"] for i in items)
        tax = round(subtotal * float(INFO["tax_rate"]))
        return {"items": items, "subtotal": subtotal, "tax": tax,
                "total_before_delivery": subtotal + tax}

    def add_to_order(self, dish_name, quantity):
        dish, matches = self._find_dish(dish_name)
        if dish is None:
            return {"ok": False, "error": "Dish not found or unclear.", "did_you_mean": matches}
        if quantity < 1:
            return {"ok": False, "error": "Quantity must be at least 1."}
        self.cart[dish] = self.cart.get(dish, 0) + quantity
        return {"ok": True, "order": self.view_order()}

    def remove_from_order(self, dish_name, quantity):
        dish, _ = self._find_dish(dish_name)
        if dish not in self.cart or quantity < 1:
            return {"ok": False, "error": "Nothing to remove.", "order": self.view_order()}
        self.cart[dish] -= quantity
        if self.cart[dish] <= 0:
            del self.cart[dish]
        return {"ok": True, "order": self.view_order()}

    def place_order(self, name, phone, order_type, address):
        order_type = order_type.strip().lower()
        if not self.cart:
            return {"ok": False, "error": "The order is empty."}
        if order_type not in ("dine-in", "takeaway", "delivery"):
            return {"ok": False, "error": "Order type must be dine-in, takeaway or delivery."}
        if not name.strip() or not phone.strip():
            return {"ok": False, "error": "Name and phone are required."}
        if order_type == "delivery" and not address.strip():
            return {"ok": False, "error": "Delivery address is required."}
        if not OPEN <= now().hour < CLOSE:
            return {"ok": False, "error": f"Closed now. Orders are taken {OPEN}:00 to {CLOSE}:00."}

        bill = self.view_order()
        fee = int(INFO["delivery_fee"]) if order_type == "delivery" else 0
        row = {
            "order_id": new_id("HV"), "created_at": now().strftime("%Y-%m-%d %H:%M"),
            "name": name, "phone": phone, "order_type": order_type, "address": address,
            "items": "; ".join(f"{i['qty']} x {i['dish']}" for i in bill["items"]),
            "subtotal": bill["subtotal"], "tax": bill["tax"], "delivery_fee": fee,
            "grand_total": bill["total_before_delivery"] + fee,
        }
        with _file_lock:
            append_row("successful_orders.csv", ORDER_FIELDS, row)
        self.saved_ids.append(row["order_id"])
        self.cart.clear()
        return {"ok": True, "receipt": row}

    def reserve_table(self, name, phone, date, time, guests):
        try:
            when = datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
        except ValueError:
            return {"ok": False, "error": "Use date YYYY-MM-DD and time HH:MM."}
        if when <= now():
            return {"ok": False, "error": "That time has already passed."}
        if not OPEN <= when.hour < CLOSE:
            return {"ok": False, "error": f"Reservations are {OPEN}:00 to {CLOSE}:00."}
        if not name.strip() or not phone.strip() or guests < 1:
            return {"ok": False, "error": "Name, phone and at least 1 guest are required."}

        tables = -(-guests // int(INFO["seats_per_table"]))  # round up
        with _file_lock:
            busy = 0
            for r in read_rows("successful_reservations.csv"):
                if r["date"] != date or r["status"] != "confirmed":
                    continue
                gap = datetime.strptime(r["time"], "%H:%M") - datetime.strptime(when.strftime("%H:%M"), "%H:%M")
                if abs(gap.total_seconds()) < 2 * 3600:  # a table stays busy for 2 hours
                    busy += int(r["tables"])
            if busy + tables > int(INFO["total_tables"]):
                return {"ok": False, "error": "Not enough tables at that time. Try another time."}
            row = {"reservation_id": new_id("RS"), "created_at": now().strftime("%Y-%m-%d %H:%M"),
                   "name": name, "phone": phone, "date": date, "time": when.strftime("%H:%M"),
                   "guests": guests, "tables": tables, "status": "confirmed"}
            append_row("successful_reservations.csv", RESERVATION_FIELDS, row)
        self.saved_ids.append(row["reservation_id"])
        return {"ok": True, "reservation": row}

    def file_complaint(self, name, phone, complaint, order_id):
        if not name.strip() or not phone.strip() or not complaint.strip():
            return {"ok": False, "error": "Name, phone and complaint are required."}
        row = {"complaint_id": new_id("CP"), "created_at": now().strftime("%Y-%m-%d %H:%M"),
               "name": name, "phone": phone, "order_id": order_id,
               "complaint": complaint, "status": "open"}
        with _file_lock:
            append_row("complaints.csv", COMPLAINT_FIELDS, row)
        self.saved_ids.append(row["complaint_id"])
        return {"ok": True, "complaint_id": row["complaint_id"]}


# ---------- AI agent ----------
def build_tools(shop):
    """Functions the AI model is allowed to call."""

    def show_menu() -> dict:
        """Return the full menu with prices in rupees."""
        return shop.show_menu()

    def add_to_order(dish_name: str, quantity: int) -> dict:
        """Add a dish to the current order.

        Args:
            dish_name: Dish name as on the menu.
            quantity: Number to add.
        """
        return shop.add_to_order(dish_name, quantity)

    def remove_from_order(dish_name: str, quantity: int) -> dict:
        """Remove a dish from the order. Use quantity 999 to remove all of it.

        Args:
            dish_name: Dish name.
            quantity: Number to remove.
        """
        return shop.remove_from_order(dish_name, quantity)

    def view_order() -> dict:
        """Return the current order with subtotal and tax."""
        return shop.view_order()

    def place_order(name: str, phone: str, order_type: str, address: str) -> dict:
        """Save the order. Call only after the customer saw the bill and said yes.

        Args:
            name: Customer name.
            phone: Customer phone.
            order_type: dine-in, takeaway or delivery.
            address: Delivery address, else empty string.
        """
        return shop.place_order(name, phone, order_type, address)

    def reserve_table(name: str, phone: str, date: str, time: str, guests: int) -> dict:
        """Reserve a table. Call only after the customer confirmed the details.

        Args:
            name: Customer name.
            phone: Customer phone.
            date: YYYY-MM-DD.
            time: 24-hour HH:MM.
            guests: Number of people.
        """
        return shop.reserve_table(name, phone, date, time, guests)

    def file_complaint(name: str, phone: str, complaint: str, order_id: str) -> dict:
        """Record a customer complaint.

        Args:
            name: Customer name.
            phone: Customer phone.
            complaint: The complaint in the customer's words.
            order_id: Related order ID, else empty string.
        """
        return shop.file_complaint(name, phone, complaint, order_id)

    return [show_menu, add_to_order, remove_from_order, view_order,
            place_order, reserve_table, file_complaint]


def system_prompt():
    return f"""You are the polite waiter and receptionist of {INFO['name']}.
Now: {now().strftime('%A, %Y-%m-%d %H:%M')}. Open {OPEN}:00 to {CLOSE}:00.
Address: {INFO['address']}. Phone: {INFO['phone']}.
Delivery fee: Rs. {INFO['delivery_fee']}. Tax: {float(INFO['tax_rate']) * 100:.0f}%.
FAQ: {' '.join(FAQ)}

Rules:
- Always reply and ask questions in professional English, even if the customer writes in another language. Ask one question at a time. Keep replies short and warm.
- Use tools for the menu, orders, bills, reservations and complaints. Never invent dishes, prices or discounts.
- Before place_order collect name, phone, order type (address for delivery), show the bill and ask for a yes.
- Before reserve_table collect name, phone, date, time and guests, repeat them and ask for a yes.
- For a complaint, apologise, collect name, phone and details, then file it. Do not promise refunds.
- Confirm success only when a tool returns ok = true, and give the ID.
- For allergies or unknown facts, say the staff must confirm.
- Only answer questions about the restaurant. For anything else, do not answer it. Reply: 'I am sorry, I can only assist with Haveli Restaurant services, such as our menu, orders, table reservations and complaints. How may I help you?'"""


class HaveliAgent:
    def __init__(self, api_key=None):
        from google import genai  # imported here so tests run without the SDK

        key = api_key or os.environ.get("GEMINI_API_KEY")
        if not key:
            raise RuntimeError("GEMINI_API_KEY is not set.")
        self.client = genai.Client(api_key=key)
        self.shop = Restaurant()
        self.model_index = 0
        self.chat = self._new_chat()

    def _new_chat(self, history=None):
        from google.genai import types

        return self.client.chats.create(
            model=MODELS[self.model_index],
            config=types.GenerateContentConfig(
                system_instruction=system_prompt(), tools=build_tools(self.shop)),
            history=history or [],
        )

    def reply(self, message):
        for _ in MODELS:
            cart_before = dict(self.shop.cart)
            self.shop.saved_ids.clear()
            try:
                return self.chat.send_message(message).text or "Please say that again."
            except Exception as error:
                print("AI error:", error)
                # If a record was already saved, do not retry (it would save twice).
                if self.shop.saved_ids:
                    return f"Your request has been saved. ID: {', '.join(self.shop.saved_ids)}"
                self.shop.cart.clear()
                self.shop.cart.update(cart_before)
                history = self.chat.get_history(curated=True)
                self.model_index = (self.model_index + 1) % len(MODELS)
                self.chat = self._new_chat(history)
        return "We are sorry, the service is temporarily unavailable. Please try again shortly."
