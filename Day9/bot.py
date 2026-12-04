
import asyncio
import logging
import os
import uuid

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

from langgraph.types import Command
from langgraph.errors import GraphRecursionError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    handlers=[
        logging.FileHandler("team.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)

logging.getLogger("httpx").setLevel(logging.WARNING)

from team import graph  # noqa: E402

log = logging.getLogger("team")

OWNER_CHAT_ID = int(os.environ["OWNER_TELEGRAM_CHAT_ID"])

# Pending approvals: thread_id -> customer Telegram chat ID
pending_orders: dict[str, int] = {}


# ============================================================
# GRAPH HELPERS
# ============================================================

def graph_config(thread_id: str) -> dict:
    return {
        "configurable": {
            "thread_id": thread_id
        },
        "recursion_limit": 15,
    }


def run_graph(payload, thread_id: str):
    return graph.invoke(
        payload,
        graph_config(thread_id)
    )


# ============================================================
# START COMMAND
# ============================================================

async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> None:

    await update.message.reply_text(
        "Hi! Welcome to Spicy Hub!\n\n"
        "You can ask me about:\n"
        "- Our menu and prices\n"
        "- Restaurant timings\n"
        "- Food availability and policies\n"
        "- Dine-in and takeaway orders\n\n"
        "How can I help you today?"
    )


# ============================================================
# TELEGRAM ID COMMAND
# ============================================================

async def myid(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> None:

    await update.message.reply_text(
        f"Your Telegram chat ID is: {update.effective_chat.id}"
    )


# ============================================================
# CUSTOMER MESSAGE HANDLER
# ============================================================

async def on_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> None:

    if not update.message or not update.message.text:
        return

    chat_id = update.effective_chat.id
    message_text = update.message.text.strip()

    if not message_text:
        return

    # Only the actual configured owner receives the Owner prefix.
    message_text = message_text.removeprefix("Owner:").strip()

    if chat_id == OWNER_CHAT_ID:
        message_text = "Owner: " + message_text

    thread_id = str(uuid.uuid4())

    log.info(
        "Telegram request received from %s",
        "owner" if chat_id == OWNER_CHAT_ID else "customer"
    )

    payload = {
        "message": message_text,
        "done": [],
        "telegram_id": str(chat_id),
        "customer_email": "",
        "order_id": str(uuid.uuid4()),
    }

    try:
        result = await asyncio.to_thread(
            run_graph,
            payload,
            thread_id,
        )

    except GraphRecursionError:
        log.exception("Graph recursion limit reached")

        await update.message.reply_text(
            "Sorry, that took longer than expected. "
            "Please try again."
        )
        return

    except Exception:
        log.exception("Error while running Spicy Hub team")

        await update.message.reply_text(
            "Sorry, something went wrong. Please try again in a minute."
        )
        return

    # --------------------------------------------------------
    # OWNER APPROVAL REQUIRED
    # --------------------------------------------------------

    if "__interrupt__" in result:

        interrupt_data = result["__interrupt__"][0].value
        order = interrupt_data["order"]

        # Remember which customer placed this order.
        pending_orders[thread_id] = chat_id

        items_text = ", ".join(
            f"{qty} x {item.title()}"
            for item, qty in zip(
                order["items"],
                order["quantities"],
            )
        )

        buttons = InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "Approve",
                    callback_data=f"yes|{thread_id}",
                ),
                InlineKeyboardButton(
                    "Decline",
                    callback_data=f"no|{thread_id}",
                ),
            ]
        ])

        try:
            await context.bot.send_message(
                chat_id=OWNER_CHAT_ID,
                text=(
                    "NEW SPICY HUB ORDER\n\n"
                    f"Order ID: {order.get('order_id', 'N/A')}\n"
                    f"Customer: {order['name']}\n"
                    f"Telegram ID: {order.get('telegram_id', '')}\n"
                    f"Items: {items_text}\n"
                    f"Order Type: {order['order_type']}\n"
                    f"Requested Date: {order.get('date') or 'Not specified'}\n"
                    f"Total: Rs {order['total']}\n\n"
                    "Please approve or decline this order."
                ),
                reply_markup=buttons,
            )

        except Exception:
            pending_orders.pop(thread_id, None)

            log.exception("Could not send approval request to owner")

            await update.message.reply_text(
                "Your order was received, but the owner could not "
                "be notified. Please try again later."
            )
            return

    # --------------------------------------------------------
    # SEND CUSTOMER RESPONSE
    # --------------------------------------------------------

    reply = result.get(
        "reply",
        "Thanks! Spicy Hub will get back to you."
    )

    await update.message.reply_text(str(reply))


# ============================================================
# OWNER APPROVAL BUTTON HANDLER
# ============================================================

async def on_button(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> None:

    query = update.callback_query

    # --------------------------------------------------------
    # CHECK OWNER AUTHORIZATION
    # --------------------------------------------------------

    if query.from_user.id != OWNER_CHAT_ID:

        await query.answer(
            "You are not authorized to approve this order.",
            show_alert=True,
        )
        return

    await query.answer()

    # --------------------------------------------------------
    # READ BUTTON DATA
    # --------------------------------------------------------

    try:
        answer, thread_id = query.data.split("|", 1)

        if answer not in ("yes", "no"):
            await query.answer(
                "Invalid decision.",
                show_alert=True,
            )
            return

    except (ValueError, AttributeError):

        await query.edit_message_text(
            "Invalid approval request."
        )
        return

    # --------------------------------------------------------
    # CHECK PENDING ORDER
    # --------------------------------------------------------

    customer_chat_id = pending_orders.get(thread_id)

    if customer_chat_id is None:

        # Avoid editing an already identical message.
        current_text = query.message.text or ""

        if "no longer pending" not in current_text.lower():

            try:
                await query.edit_message_text(
                    current_text + "\n\nThis request is no longer pending."
                )
            except Exception:
                log.warning(
                    "Could not update an already-handled approval message"
                )

        return

    # --------------------------------------------------------
    # RESUME LANGGRAPH WORKFLOW
    # --------------------------------------------------------

    try:

        result = await asyncio.to_thread(
            run_graph,
            Command(resume=answer),
            thread_id,
        )

    except Exception:

        log.exception(
            "Could not resume workflow after owner decision"
        )

        await query.edit_message_text(
            (query.message.text or "")
            + "\n\nCould not process the decision. Please check bot logs."
        )
        return

    # --------------------------------------------------------
    # REMOVE FROM PENDING LIST
    # --------------------------------------------------------

    pending_orders.pop(thread_id, None)

    decision_label = (
        "APPROVED" if answer == "yes" else "DECLINED"
    )

    # --------------------------------------------------------
    # UPDATE OWNER MESSAGE
    # --------------------------------------------------------

    try:
        await query.edit_message_text(
            (query.message.text or "")
            + f"\n\nStatus: {decision_label}"
        )

    except Exception:
        log.warning(
            "Could not edit owner approval message"
        )

    # --------------------------------------------------------
    # SEND RESULT TO CUSTOMER
    # --------------------------------------------------------

    customer_reply = result.get(
        "reply",
        "Your order status has been updated."
    )

    try:
        await context.bot.send_message(
            chat_id=customer_chat_id,
            text=str(customer_reply),
        )

    except Exception:
        log.exception(
            "Could not send order result to customer"
        )


# ============================================================
# MAIN
# ============================================================

def main() -> None:

    token = os.environ["TELEGRAM_BOT_TOKEN"]

    app = (
        Application.builder()
        .token(token)
        .build()
    )

    app.add_handler(
        CommandHandler("start", start)
    )

    app.add_handler(
        CommandHandler("myid", myid)
    )

    app.add_handler(
        CallbackQueryHandler(on_button)
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            on_message,
        )
    )

    log.info("Spicy Hub Telegram bot is starting...")

    app.run_polling(
        allowed_updates=Update.ALL_TYPES
    )


if __name__ == "__main__":
    main()
