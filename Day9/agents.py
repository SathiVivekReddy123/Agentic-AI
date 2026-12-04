
import logging
import os
import re
import uuid
from typing import Literal, Optional

from pydantic import (
    BaseModel,
    Field,
    field_validator,
    model_validator,
)

from langchain.agents import create_agent
from langgraph.types import interrupt

from tools import (
    llm,
    MENU,
    get_price,
    is_open,
    search_faq,
    save_order,
    send_email,
)

log = logging.getLogger("team")


# ============================================================
# 1. ORDER MODEL
# ============================================================

class Order(BaseModel):
    """Structured order extracted from a customer message."""

    name: str = Field(min_length=1)
    items: list[str] = Field(min_length=1)
    quantities: list[int] = Field(min_length=1)

    order_type: Literal["dine-in", "takeaway"]

    date: Optional[str] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()

        if not cleaned:
            raise ValueError("Customer name is required.")

        return cleaned

    @field_validator("items")
    @classmethod
    def validate_items(cls, value: list[str]) -> list[str]:

        normalized = [
            item.strip().lower()
            for item in value
        ]

        for item in normalized:

            if item not in MENU:
                raise ValueError(
                    f"{item} is not available in the menu."
                )

        return normalized

    @field_validator("quantities")
    @classmethod
    def validate_quantities(cls, value: list[int]) -> list[int]:

        for qty in value:

            if qty < 1:
                raise ValueError(
                    "Quantity must be at least 1."
                )

        return value

    @model_validator(mode="after")
    def validate_order_details(self):

        if len(self.items) != len(self.quantities):
            raise ValueError(
                "Each item must have a matching quantity."
            )

        self.date = (
            self.date.strip()
            if self.date and self.date.strip()
            else None
        )

        return self


class OrderCheck(BaseModel):
    """Checks whether a complete order is available."""

    complete: bool
    order: Optional[Order] = None


# ============================================================
# 2. MENU HELPERS
# ============================================================

def format_menu() -> str:

    lines = [
        "🌶️ SPICY HUB RESTAURANT MENU",
        "",
    ]

    for item, price in MENU.items():
        lines.append(
            f"🍽️ {item.title()} - Rs {price}"
        )

    lines.extend([
        "",
        "We offer Dine-in and Takeaway.",
        "Home delivery is currently unavailable.",
    ])

    return "\n".join(lines)


def find_menu_item(message: str) -> list[str]:

    message = message.lower()

    return [
        item
        for item in MENU
        if re.search(
            r"(?<!\w)" + re.escape(item.lower()) + r"(?!\w)",
            message,
        )
    ]


# ============================================================
# 3. INTENT DETECTION
# ============================================================

def is_menu_question(message: str) -> bool:

    message = message.lower().strip()

    cleaned = re.sub(r"[?!.,]+", "", message)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    patterns = [
        r"\bmenu\b",
        r"\bshow me (your |the )?menu\b",
        r"\bshow (me )?(your |the )?menu\b",
        r"\bcan i (see|have|get) (your |the )?menu\b",
        r"\bcould i (see|have|get) (your |the )?menu\b",
        r"\bmay i (see|have) (your |the )?menu\b",
        r"\bwhat('?s| is) on (your |the )?menu\b",
        r"\bwhat do you serve\b",
        r"\bwhat food do you have\b",
        r"\bwhat items do you have\b",
        r"\blist (your |the )?menu\b",
        r"\bdisplay (your |the )?menu\b",
        r"\bfood menu\b",
    ]

    return any(
        re.search(pattern, cleaned)
        for pattern in patterns
    )


def is_price_question(message: str) -> bool:

    message = message.lower()

    price_words = [
        "price",
        "prices",
        "cost",
        "how much",
        "rate",
        "rates",
    ]

    return any(
        word in message
        for word in price_words
    )


def wants_to_order(message: str) -> bool:
    """Detect explicit customer ordering intentions."""

    message = message.lower().strip()

    patterns = [
        r"\bplace an order\b",
        r"\bwant to order\b",
        r"\bi wanna order\b",
        r"\bi would like to order\b",
        r"\bi'd like to order\b",
        r"\bi want\b",
        r"\bi need\b",
        r"\bi would like\b",
        r"\bi'd like\b",
        r"\bi'll have\b",
        r"\bi will have\b",
        r"\bcan i get\b",
        r"\bcould i get\b",
        r"\bcan i have\b",
        r"\bcould i have\b",
        r"\bgive me\b",
        r"\bplease prepare\b",
        r"\bplease make\b",
        r"\bi want to buy\b",
        r"\bwant to buy\b",
        r"\badd to my order\b",
        r"\bbook an order\b",
        r"\bordering\b",
        r"\border\b",
    ]

    return any(
        re.search(pattern, message)
        for pattern in patterns
    )


def calculate_total(
    items: list[str],
    quantities: list[int],
) -> int:

    return sum(
        MENU[item] * qty
        for item, qty in zip(items, quantities)
    )


# ============================================================
# 4. SALES AGENT
# ============================================================

MENU_TEXT = format_menu()

SALES_PROMPT = f"""
You are the Sales and Customer Support Agent for Spicy Hub Restaurant.

OFFICIAL MENU:
{MENU_TEXT}

IMPORTANT RULES:

1. Use only the official menu and prices.
2. Never invent dishes, prices, discounts or offers.
3. All prices are in Indian Rupees (Rs).
4. Use get_price, is_open and search_faq when relevant.
5. We offer dine-in and takeaway only.
6. Home delivery is unavailable.
7. For orders, collect customer name, valid menu items,
   quantities and order type.
8. Requested date is optional.
9. Ask for missing order information.
10. Never claim an order is confirmed before owner approval.

Keep answers friendly, simple and under 60 words.
"""

sales_agent = create_agent(
    model=llm,
    tools=[
        get_price,
        is_open,
        search_faq,
    ],
    system_prompt=SALES_PROMPT,
)


checker = llm.with_structured_output(OrderCheck)


CHECKER_PROMPT = f"""
You extract customer orders for Spicy Hub Restaurant.

OFFICIAL MENU:
{MENU_TEXT}

A complete order requires:

1. Customer name.
2. One or more exact menu items.
3. Quantity for every item.
4. Order type: dine-in or takeaway.

RULES:

- Extract an order only when the customer explicitly intends to order.
- General questions are not orders.
- Menu enquiries are not orders.
- Price enquiries are not orders.
- Opening-hours enquiries are not orders.
- Home delivery is unavailable.
- Never invent menu items.
- Never invent customer details.
- Date is optional.
- If required information is missing, return complete=false
  and order=null.

IMPORTANT:
Extract all items and quantities mentioned by the customer.
Use the exact official menu item names.
"""


def sales(state: dict) -> dict:
    """Handle restaurant enquiries and customer orders."""

    message = state.get("message", "").strip()
    lower_message = message.lower()

    update = {
        "done": list(state.get("done", [])),
    }

    if "sales" not in update["done"]:
        update["done"].append("sales")

    # --------------------------------------------------------
    # A. MENU REQUEST
    # --------------------------------------------------------

    if is_menu_question(lower_message):

        update["reply"] = format_menu()

        log.info("sales: returned official menu")

        return update

    # --------------------------------------------------------
    # B. PRICE REQUEST
    # --------------------------------------------------------

    if is_price_question(lower_message):

        matched_items = find_menu_item(lower_message)

        if matched_items:

            price_lines = [
                f"{item.title()} - Rs {MENU[item]}"
                for item in matched_items
            ]

            update["reply"] = "\n".join(price_lines)

            log.info("sales: returned official prices")

            return update

    # --------------------------------------------------------
    # C. DELIVERY REQUEST
    # --------------------------------------------------------

    if "delivery" in lower_message and (
        wants_to_order(lower_message)
        or "home delivery" in lower_message
    ):

        update["reply"] = (
            "Sorry, Spicy Hub currently offers only dine-in "
            "and takeaway. Home delivery is unavailable."
        )

        log.info("sales: delivery request rejected")

        return update

    # --------------------------------------------------------
    # D. NORMAL ENQUIRY OR ORDER INTENT
    # --------------------------------------------------------

    order_intent = wants_to_order(lower_message)

    if not order_intent:

        try:

            result = sales_agent.invoke({
                "messages": [
                    {
                        "role": "user",
                        "content": message,
                    }
                ]
            })

            response = result["messages"][-1].content

            if isinstance(response, list):

                response = "\n".join(
                    str(part.get("text", ""))
                    if isinstance(part, dict)
                    else str(part)
                    for part in response
                )

            update["reply"] = str(response)

        except Exception:

            log.exception(
                "sales: normal enquiry failed"
            )

            update["reply"] = (
                "Sorry, I couldn't process your enquiry right now. "
                "Please try again."
            )

        log.info("sales: normal enquiry completed")

        return update

    # --------------------------------------------------------
    # E. STRUCTURED ORDER EXTRACTION
    # --------------------------------------------------------

    log.info("sales: order intent detected")

    try:

        check = checker.invoke([
            ("system", CHECKER_PROMPT),
            ("human", message),
        ])

    except Exception as exc:

        log.exception(
            "sales: order extraction failed"
        )

        update["reply"] = (
            "I can help you place an order! Please provide your "
            "name, food items, quantities and whether it is "
            "dine-in or takeaway."
        )

        return update

    if not check.complete or not check.order:

        update["reply"] = (
            "I'd be happy to take your order! Please provide your "
            "name, food items, quantities and whether you prefer "
            "dine-in or takeaway."
        )

        log.info("sales: order details incomplete")

        return update

    # --------------------------------------------------------
    # F. VALIDATE ORDER
    # --------------------------------------------------------

    order = check.order.model_dump()

    if (
        order["order_type"] not in ("dine-in", "takeaway")
        or len(order["items"]) != len(order["quantities"])
        or any(item not in MENU for item in order["items"])
        or any(qty < 1 for qty in order["quantities"])
    ):

        update["reply"] = (
            "Please check your order details and provide "
            "valid menu items and quantities."
        )

        return update

    # --------------------------------------------------------
    # G. CALCULATE TOTAL
    # --------------------------------------------------------

    order["total"] = calculate_total(
        order["items"],
        order["quantities"],
    )

    order["order_id"] = (
        state.get("order_id") or str(uuid.uuid4())
    )

    order["telegram_id"] = state.get(
        "telegram_id",
        "",
    )

    order["customer_email"] = state.get(
        "customer_email",
        "",
    )

    order["order_status"] = "Pending Approval"

    update["order"] = order

    # --------------------------------------------------------
    # H. CUSTOMER RESPONSE
    # --------------------------------------------------------

    items_text = ", ".join(
        f"{qty} x {item.title()}"
        for item, qty in zip(
            order["items"],
            order["quantities"],
        )
    )

    update["reply"] = (
        f"Your order details:\n"
        f"Name: {order['name']}\n"
        f"Items: {items_text}\n"
        f"Order type: {order['order_type']}\n"
        f"Total: Rs {order['total']}\n\n"
        f"Your order is waiting for owner approval."
    )

    log.info(
        "sales: complete_order=True, total=Rs %s",
        order["total"],
    )

    return update


# ============================================================
# 5. MARKETING AGENT
# ============================================================

def marketing(state: dict) -> dict:

    post = llm.invoke([
        (
            "system",
            "You write short, friendly Instagram and WhatsApp "
            "promotional posts for Spicy Hub Restaurant. "
            "Keep posts under 45 words. Never invent prices, "
            "discounts or delivery offers."
        ),
        ("human", state["message"]),
    ]).content

    done = list(state.get("done", []))

    if "marketing" not in done:
        done.append("marketing")

    return {
        "post": post,
        "reply": "Draft post for you to review:\n" + post,
        "done": done,
    }


# ============================================================
# 6. OWNER APPROVAL
# ============================================================

def owner_approval(state: dict) -> dict:
    """Pause graph execution until owner approves or declines."""

    order = state.get("order")

    # Safety check: never interrupt without an order.
    if not order:
        log.error(
            "owner_approval: no order found in graph state"
        )

        return {
            "approved": False,
        }

    decision = interrupt({
        "question": "Approve this Spicy Hub order?",
        "order": order,
    })

    approved = (
        str(decision).strip().lower()
        in ("yes", "y", "approve", "approved")
    )

    log.info(
        "owner_approval: approved=%s",
        approved,
    )

    return {
        "approved": approved,
    }


# ============================================================
# 7. OPERATIONS AGENT
# ============================================================

def operations(state: dict) -> dict:
    """Save approved orders and generate invoices."""

    order = state.get("order")

    if not order:
        log.error(
            "operations: no order found"
        )

        return {
            "reply": "Sorry, the order could not be processed.",
        }

    order["order_status"] = "Approved"

    # Save order to Google Sheets / CSV fallback.
    save_order(order)

    items_text = ", ".join(
        f"{qty} x {item.title()}"
        for item, qty in zip(
            order["items"],
            order["quantities"],
        )
    )

    requested_date = order.get("date") or "Not specified"

    invoice = (
        "INVOICE - Spicy Hub Restaurant\n"
        f"Order ID: {order.get('order_id', 'N/A')}\n"
        f"Customer: {order['name']}\n"
        f"Items: {items_text}\n"
        f"Order type: {order['order_type']}\n"
        f"Requested date: {requested_date}\n"
        f"Total: Rs {order['total']}"
    )

    # --------------------------------------------------------
    # OWNER EMAIL NOTIFICATION
    # --------------------------------------------------------

    owner_email = os.getenv(
        "OWNER_EMAIL",
        "",
    ).strip()

    if owner_email:

        try:

            send_email(
                owner_email,
                f"Spicy Hub order approved - Rs {order['total']}",
                invoice,
            )

            log.info(
                "operations: owner email notification sent"
            )

        except Exception:

            log.exception(
                "operations: owner email notification failed"
            )

    else:

        log.warning(
            "OWNER_EMAIL is missing; skipping email notification."
        )

    # --------------------------------------------------------
    # FINISH
    # --------------------------------------------------------

    done = list(state.get("done", []))

    if "operations" not in done:
        done.append("operations")

    log.info(
        "operations: saved and invoiced Rs %s",
        order["total"],
    )

    return {
        "order": order,
        "invoice": invoice,
        "reply": (
            f"Confirmed, {order['name']}!\n\n{invoice}"
        ),
        "done": done,
    }


# ============================================================
# 8. DECLINE AGENT
# ============================================================

def decline(state: dict) -> dict:

    log.info(
        "decline: owner declined the order"
    )

    done = list(state.get("done", []))

    if "decline" not in done:
        done.append("decline")

    return {
        "reply": (
            "Sorry, we can't confirm this order right now. "
            "The owner will contact you shortly."
        ),
        "done": done,
    }
