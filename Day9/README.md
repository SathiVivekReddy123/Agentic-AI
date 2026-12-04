# Spicy Hub Restaurant - Day 9

Day 9 adapts the mentor's Telegram + Google Sheets + Gmail workflow to the existing Spicy Hub Day 8 LangGraph project.

## Files

- `tools.py` - Spicy Hub menu, hours, FAQ/ChromaDB, CSV fallback, Google Sheets and Gmail.
- `agents.py` - Sales, marketing, owner approval, operations and decline agents.
- `team.py` - LangGraph supervisor workflow and checkpointing.
- `bot.py` - Telegram customer chat and owner Approve/Decline buttons.
- `app.py` - Optional CLI testing.
- `.env.example` - Environment variable template.

## Setup

1. Keep all Python files in this project folder.
2. Create a virtual environment and install dependencies:
   ```bash
   py -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and fill in your own credentials.
4. Put your Google service account JSON file in this folder and name it `credentials.json` (or update `GOOGLE_SERVICE_ACCOUNT_FILE`).
5. Share the Google spreadsheet with the service account's `client_email` and give it Editor access.
6. Confirm the worksheet tab is named `Orders` and its nine headers are:
   `Order ID`, `Customer Name`, `Telegram ID`, `Customer Email`, `Items`, `Quantity`, `Total Amount`, `Order Status`, `Order Date`.
7. Run:
   ```bash
   python bot.py
   ```

## Important notes

- The Gmail notification is sent to `OWNER_EMAIL`, matching the mentor's owner-notification workflow. It is not sent to the customer.
- `Customer Email` is left blank because the existing Day 8 order model does not collect customer email addresses.
- If Google Sheets fails, the approved order is saved to `data/orders.csv`.
- The owner approval uses LangGraph `InMemorySaver`. Keep the bot process running while an order is waiting for approval. Pending approvals are lost if the bot is restarted.
- Never upload `.env` or `credentials.json` to GitHub or share their contents in chat.
- The mentor's duplicate `operations()` definition has been consolidated into one function.
