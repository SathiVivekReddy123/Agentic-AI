"""
Shared Spicy Hub configuration, menu/FAQ tools, CSV fallback,
Google Sheets persistence, and Gmail notification.
"""
import csv
import logging
import os
from pathlib import Path
from email.message import EmailMessage
import smtplib

import chromadb
import gspread
from dotenv import load_dotenv, find_dotenv
from langchain.tools import tool
from langchain_groq import ChatGroq

load_dotenv(find_dotenv(), override=True)

log = logging.getLogger("team")
llm = ChatGroq(model="openai/gpt-oss-20b", temperature=0.2, max_retries=3)

MENU = {
    "chicken biryani": 180,
    "veg biryani": 140,
    "chicken fried rice": 160,
    "veg fried rice": 120,
    "chicken 65": 150,
    "paneer butter masala": 180,
    "butter naan": 40,
    "chicken manchurian": 170,
}

HOURS = {
    "monday": "10 AM to 10 PM",
    "tuesday": "10 AM to 10 PM",
    "wednesday": "10 AM to 10 PM",
    "thursday": "10 AM to 10 PM",
    "friday": "10 AM to 10 PM",
    "saturday": "10 AM to 11 PM",
    "sunday": "10 AM to 11 PM",
}

FAQS = {
    "about": "Spicy Hub is a family-friendly restaurant.",
    "cuisine": "We serve vegetarian and non-vegetarian food.",
    "weekday_hours": "Our Monday to Friday timings are 10 AM to 10 PM.",
    "saturday_hours": "Our Saturday timings are 10 AM to 11 PM.",
    "sunday_hours": "Our Sunday timings are 10 AM to 11 PM.",
    "services": "We offer dine-in and takeaway services.",
    "delivery": "Home delivery is currently unavailable.",
    "payment": "We accept cash and UPI payments.",
    "availability": "All orders are subject to food availability.",
    "confirmation": "Orders are recorded only after owner confirmation.",
    "menu": (
        "Chicken Biryani (Rs 180), Veg Biryani (Rs 140), Chicken Fried Rice (Rs 160), "
        "Veg Fried Rice (Rs 120), Chicken 65 (Rs 150), Paneer Butter Masala (Rs 180), "
        "Butter Naan (Rs 40), and Chicken Manchurian (Rs 170)."
    ),
}

# Persistent FAQ vector store (same collection and data as Day 8).
client = chromadb.PersistentClient(path="data/chroma")
faq = client.get_or_create_collection(name="spicy_hub_faq")
faq.upsert(ids=list(FAQS.keys()), documents=list(FAQS.values()))

CSV_FIELDNAMES = [
    "order_id", "name", "telegram_id", "customer_email",
    "items", "quantities", "order_type", "address", "date", "total",
    "order_status",
]

def _csv_row(order: dict) -> dict:
    return {
        "order_id": order.get("order_id", ""),
        "name": order.get("name", ""),
        "telegram_id": order.get("telegram_id", ""),
        "customer_email": order.get("customer_email", ""),
        "items": ", ".join(order.get("items", [])),
        "quantities": ", ".join(str(q) for q in order.get("quantities", [])),
        "order_type": order.get("order_type", ""),
        "address": order.get("address") or "",
        "date": order.get("date") or "",
        "total": order.get("total", 0),
        "order_status": order.get("order_status", "Approved"),
    }

def save_order_csv(order: dict, path: str = "data/orders.csv") -> None:
    """Save an approved order locally if Google Sheets is unavailable."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    is_new = not Path(path).exists()
    with open(path, "a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_FIELDNAMES)
        if is_new:
            writer.writeheader()
        writer.writerow(_csv_row(order))

def save_order(order: dict) -> None:
    """
    Append an approved order to the configured Google worksheet.
    If Sheets cannot be reached, preserve the order in the CSV fallback.
    """
    try:
        credentials_file = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", "credentials.json")
        spreadsheet_id = os.environ["GOOGLE_SHEET_ID"]
        worksheet_name = os.getenv("GOOGLE_WORKSHEET_NAME", "Orders")

        gc = gspread.service_account(filename=credentials_file)
        worksheet = gc.open_by_key(spreadsheet_id).worksheet(worksheet_name)

        # These values match the nine headers created for Spicy Hub.
        row = [
            order.get("order_id", ""),
            order.get("name", ""),
            order.get("telegram_id", ""),
            order.get("customer_email", ""),
            ", ".join(order.get("items", [])),
            ", ".join(str(q) for q in order.get("quantities", [])),
            order.get("total", 0),
            order.get("order_status", "Approved"),
            order.get("date") or "",
        ]
        worksheet.append_row(row, value_input_option="USER_ENTERED")
        log.info("Google Sheets: saved order %s", order.get("order_id", ""))
    except Exception:
        log.exception("Google Sheets failed; saving order to CSV instead")
        save_order_csv(order)

def send_email(to: str, subject: str, body: str) -> None:
    """Send the invoice/notification using the configured Gmail App Password."""
    sender = os.getenv("GMAIL_SENDER_EMAIL")
    app_password = os.getenv("GMAIL_APP_PASSWORD")
    if not sender or not app_password:
        log.warning("Gmail settings are missing; skipping email notification.")
        return
    if not to:
        log.warning("OWNER_EMAIL is missing; skipping email notification.")
        return

    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(sender, app_password)
            server.send_message(msg)
        log.info("Gmail: sent invoice notification to %s", to)
    except Exception:
        # The order is already saved. Email failure should not undo confirmation.
        log.exception("Gmail notification failed.")

@tool
def get_price(item: str, qty: int = 1) -> str:
    """Get the total price in rupees for a quantity of one Spicy Hub menu item.

    Args:
        item: Menu item, e.g. "chicken biryani", "butter naan", or "chicken 65".
        qty: Quantity requested (must be at least 1).
    """
    cleaned = item.lower().strip()
    price = MENU.get(cleaned)
    if price is None:
        return f"'{item}' is not on the Spicy Hub menu. Available items: {', '.join(MENU)}."
    if qty < 1:
        return "Quantity must be at least 1."
    return f"{qty} x {cleaned} = Rs {price * qty}"

@tool
def is_open(day: str) -> str:
    """Check Spicy Hub opening hours for a weekday, e.g. 'sunday'."""
    cleaned = day.lower().strip()
    hours = HOURS.get(cleaned)
    return f"Open {hours} on {cleaned.capitalize()}." if hours else f"'{day}' is not a day of the week."

@tool
def search_faq(question: str) -> str:
    """Search Spicy Hub policies and FAQs, including dine-in, takeaway, delivery, payments and timings."""
    results = faq.query(query_texts=[question], n_results=3)
    docs = results.get("documents", [[]])[0]
    if not docs:
        return "The requested information is not available in the restaurant knowledge base."
    return "\n".join(docs)
