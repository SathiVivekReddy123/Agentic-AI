
from typing import TypedDict, List, Literal

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langchain_groq import ChatGroq
from pydantic import BaseModel, Field

from agents import (
    sales,
    marketing,
    owner_approval,
    operations,
    decline,
)


# ============================================================
# 1. STATE
# ============================================================

class RestaurantState(TypedDict, total=False):
    message: str
    reply: str
    customer_reply: str
    order: dict
    approved: bool
    done: List[str]
    next: str
    reason: str
    thread_id: str
    telegram_id: str
    customer_email: str
    order_id: str
    invoice: str
    post: str


# ============================================================
# 2. SUPERVISOR
# ============================================================

class Decision(BaseModel):
    next: Literal["sales", "marketing", "operations", "FINISH"]
    reason: str


llm = ChatGroq(
    model="openai/gpt-oss-20b",
    temperature=0,
)

supervisor_llm = llm.with_structured_output(Decision)


def supervisor(state: RestaurantState):

    done = state.get("done", [])
    message = state.get("message", "").strip().lower()
    order = state.get("order")

    # --------------------------------------------------------
    # A. ORDER ALREADY PROCESSED
    # --------------------------------------------------------

    if "operations" in done:
        return {
            "next": "FINISH",
            "reason": "Order has already been processed",
        }

    # --------------------------------------------------------
    # B. ORDER DECLINED
    # --------------------------------------------------------

    if "decline" in done:
        return {
            "next": "FINISH",
            "reason": "Order was declined",
        }

    # --------------------------------------------------------
    # C. MARKETING COMPLETED
    # --------------------------------------------------------

    if "marketing" in done:
        return {
            "next": "FINISH",
            "reason": "Marketing task completed",
        }

    # --------------------------------------------------------
    # D. SALES COMPLETED
    # --------------------------------------------------------

    if "sales" in done:

        if order:
            return {
                "next": "operations",
                "reason": "Complete order ready for owner approval",
            }

        return {
            "next": "FINISH",
            "reason": "Customer enquiry answered",
        }

    # --------------------------------------------------------
    # E. MARKETING REQUEST
    # --------------------------------------------------------

    marketing_keywords = [
        "social media",
        "instagram post",
        "facebook post",
        "advertisement",
        "marketing campaign",
        "promotional post",
        "caption",
        "promote",
    ]

    if any(word in message for word in marketing_keywords):
        return {
            "next": "marketing",
            "reason": "Marketing task requested",
        }

    # --------------------------------------------------------
    # F. SALES REQUEST
    # --------------------------------------------------------

    sales_keywords = [
        "menu",
        "price",
        "prices",
        "cost",
        "timing",
        "time",
        "open",
        "close",
        "biryani",
        "food",
        "order",
        "takeaway",
        "take away",
        "dine-in",
        "dine in",
        "restaurant",
        "available",
        "availability",
        "chicken",
        "veg",
        "naan",
        "rice",
        "dish",
        "items",
        "hours",
        "confirm",
        "yes",
    ]

    if any(word in message for word in sales_keywords):
        return {
            "next": "sales",
            "reason": "Restaurant enquiry or order",
        }

    # --------------------------------------------------------
    # G. LLM FALLBACK
    # --------------------------------------------------------

    try:

        decision = supervisor_llm.invoke(
            f"""
            You are the supervisor of Spicy Hub Restaurant.

            Choose the correct agent.

            - sales: menu, food, prices, timings, enquiries or orders.
            - marketing: promotional posts and advertisements.
            - operations: ONLY when a complete order exists.
            - FINISH: completed tasks.

            IMPORTANT:
            An order exists only when the state contains an order.

            Customer message: {message}

            Does an order exist? {"Yes" if order else "No"}

            Choose the correct next agent.
            """
        )

        # Never allow Operations without an actual order.
        if decision.next == "operations" and not order:
            return {
                "next": "sales",
                "reason": "No order exists; routing to Sales instead",
            }

        return {
            "next": decision.next,
            "reason": decision.reason,
        }

    except Exception as e:

        print(f"Supervisor error: {e}")

        return {
            "next": "sales",
            "reason": "Defaulting to Sales Agent",
        }


# ============================================================
# 3. ROUTING
# ============================================================

def route_supervisor(state: RestaurantState):

    next_agent = state.get("next", "FINISH")

    print(
        f"Supervisor -> {next_agent} "
        f"({state.get('reason', '')})"
    )

    return next_agent


def route_approval(state: RestaurantState):

    if state.get("approved") is True:
        return "operations"

    return "decline"


# ============================================================
# 4. GRAPH
# ============================================================

workflow = StateGraph(RestaurantState)

workflow.add_node("supervisor", supervisor)
workflow.add_node("sales", sales)
workflow.add_node("marketing", marketing)
workflow.add_node("owner_approval", owner_approval)
workflow.add_node("operations", operations)
workflow.add_node("decline", decline)

workflow.add_edge(START, "supervisor")

workflow.add_conditional_edges(
    "supervisor",
    route_supervisor,
    {
        "sales": "sales",
        "marketing": "marketing",
        "operations": "owner_approval",
        "FINISH": END,
    },
)

workflow.add_edge("sales", "supervisor")
workflow.add_edge("marketing", "supervisor")

workflow.add_conditional_edges(
    "owner_approval",
    route_approval,
    {
        "operations": "operations",
        "decline": "decline",
    },
)

workflow.add_edge("operations", "supervisor")
workflow.add_edge("decline", "supervisor")


# ============================================================
# 5. MEMORY AND COMPILE
# ============================================================

memory = InMemorySaver()

graph = workflow.compile(
    checkpointer=memory
)
