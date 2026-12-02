import logging
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator, model_validator
from langchain.agents import create_agent
from langgraph.types import interrupt
from tools import llm, MENU, get_price, is_open, search_faq, save_order

log = logging.getLogger("team")


# ---------------------------------------------------------------------------
# Pydantic models – structured hand-off between Sales & Support and Operations
# ---------------------------------------------------------------------------
class Order(BaseModel):
    """A structured order extracted from a Spicy Hub customer's message."""
    name: str = Field(min_length=1, description="Customer's name")
    items: list[str] = Field(
        min_length=1,
        description="Exact lowercase menu items from the Spicy Hub menu",
    )
    quantities: list[int] = Field(
        min_length=1,
        description="Quantity for each ordered item (must be >= 1)",
    )
    order_type: Literal["dine-in", "takeaway"] = Field(
        description="Whether the customer wants dine-in or takeaway (delivery is unavailable)"
    )
    date: Optional[str] = Field(
        default=None,
        description="Optional requested order or pickup date as the customer said it, or null",
    )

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
        normalized = [item.strip().lower() for item in value]
        for item in normalized:
            if item not in MENU:
                raise ValueError(f"'{item}' is not on the Spicy Hub menu.")
        return normalized

    @field_validator("quantities")
    @classmethod
    def validate_quantities(cls, value: list[int]) -> list[int]:
        for qty in value:
            if qty < 1:
                raise ValueError(f"Quantity must be at least 1, got {qty}.")
        return value

    @model_validator(mode="after")
    def validate_order_details(self) -> "Order":
        if len(self.items) != len(self.quantities):
            raise ValueError("Each ordered item must have a matching quantity.")
        self.date = self.date.strip() if self.date and self.date.strip() else None
        return self


class OrderCheck(BaseModel):
    """Checks whether a customer message contains a complete Spicy Hub order."""
    complete: bool = Field(
        description=(
            "True ONLY if customer is placing a dine-in or takeaway order and name, "
            "valid menu items, quantities (>= 1), and order_type are ALL given. "
            "False for questions, incomplete orders, or delivery requests."
        )
    )
    order: Optional[Order] = Field(
        default=None,
        description="Fill ONLY when complete is true",
    )


# ---------------------------------------------------------------------------
# Role 1: Sales & Support
# ---------------------------------------------------------------------------
SALES_PROMPT = """You are Sales & Support for Spicy Hub Restaurant.
Use get_price, is_open, and search_faq; never guess prices, hours, or policies.
We only offer dine-in and takeaway; home delivery is currently unavailable.
If the customer wants to order, make sure you have: customer name, menu item(s),
quantity (>= 1), and order_type (dine-in or takeaway); date is optional. Ask for anything missing.
When an order is complete, state the total and say the owner will confirm it.
Keep replies friendly and under 60 words."""

sales_agent = create_agent(
    model=llm,
    tools=[get_price, is_open, search_faq],
    system_prompt=SALES_PROMPT,
)
checker = llm.with_structured_output(OrderCheck)


def sales(state: dict) -> dict:
    """Sales & Support: answer questions or collect and validate a complete order."""
    result = sales_agent.invoke({"messages": [{"role": "user", "content": state["message"]}]})
    update = {
        "reply": result["messages"][-1].content,
        "done": state.get("done", []) + ["sales"],
    }
    try:
        check = checker.invoke(state["message"])
    except Exception:
        check = None
    if check and check.complete and check.order:
        o = check.order.model_dump()
        if o["order_type"] in ("dine-in", "takeaway") and "delivery" not in state["message"].lower():
            o["total"] = sum(MENU[item] * qty for item, qty in zip(o["items"], o["quantities"]))
            update["order"] = o
    log.info("sales: order=%s", update.get("order"))
    return update


# ---------------------------------------------------------------------------
# Role 2: Marketing
# ---------------------------------------------------------------------------
def marketing(state: dict) -> dict:
    """Marketing: draft short promotional posts for Spicy Hub (owner reviews before posting)."""
    post = llm.invoke([
        (
            "system",
            "You write short, warm Instagram/WhatsApp posts for Spicy Hub Restaurant. "
            "Under 45 words. Never invent prices, discounts, or delivery offers the owner didn't give.",
        ),
        ("human", state["message"]),
    ]).content
    log.info("marketing: draft post written")
    return {
        "post": post,
        "reply": "Draft post for you to review:\n" + post,
        "done": state.get("done", []) + ["marketing"],
    }


# ---------------------------------------------------------------------------
# Human-in-the-loop: Owner Approval
# ---------------------------------------------------------------------------
def owner_approval(state: dict) -> dict:
    """Pause the graph and wait for the restaurant owner's yes / no."""
    decision = interrupt({"question": "Approve this Spicy Hub order?", "order": state["order"]})
    approved = str(decision).strip().lower() in ("yes", "y")
    log.info("owner_approval: approved=%s", approved)
    return {"approved": approved}


# ---------------------------------------------------------------------------
# Role 3: Operations (and Decline)
# ---------------------------------------------------------------------------
def operations(state: dict) -> dict:
    """Operations: save approved order to data/orders.csv and generate an invoice."""
    o = state["order"]
    save_order(o)
    items_str = ", ".join(f"{qty} × {item}" for item, qty in zip(o["items"], o["quantities"]))
    date_str = o.get("date") or "today"
    invoice = (
        f"INVOICE · Spicy Hub Restaurant\n"
        f"{o['name']} · {items_str} ({o['order_type']}) · {date_str}\n"
        f"Total: Rs {o['total']}"
    )
    log.info("operations: saved and invoiced Rs %s", o["total"])
    return {
        "invoice": invoice,
        "reply": f"Confirmed, {o['name']}!\n{invoice}",
        "done": state.get("done", []) + ["operations"],
    }


def decline(state: dict) -> dict:
    """Politely inform the customer that the order could not be confirmed."""
    log.info("decline: owner said no")
    return {
        "reply": "Sorry, we can't confirm this order right now. The owner will contact you shortly."
    }
