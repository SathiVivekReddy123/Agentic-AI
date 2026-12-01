[DAY 4] Tool-Calling Agent, Pydantic Validation & Google Sheets Persistence
Notebook: Day4/agentic_AI_day4.ipynb
Test Dataset: Day4/tests.csv
Domain: Spice Hub Restaurant (End-to-End Ordering Agent)
Concepts & Implementation:
LangChain Agent & Groq Setup: Initializing ChatGroq (openai/gpt-oss-20b, temperature=0.2, max_retries=3) with create_agent and a chat() wrapper maintaining message history.
Pydantic Schemas & Structured Output: Defining Order (strict Literal menu items, quantity >= 1, dine-in/takeaway) and OrderExtraction (optional fields) models, and testing llm.with_structured_output(OrderExtraction) on complete, partial, and invalid customer messages.
Custom Tools & Google Sheets Logging: Implementing @tool functions get_price, check_availability (backed by MENU and AVAILABILITY), and log_order (validating confirmed orders via Order and appending rows to a "Spice Hub Orders" Google Sheet via gspread and Colab auth).
Automated Testing & Execution Tracing: Running 8 test scenarios from Day4/tests.csv and saving outputs to test_results.csv, inspecting agent execution traces (pretty_print(), AI message and tool call counts), and running a tool-renaming experiment (tool1 vs get_price).
Knowledge Base Output: Generating restaurant_facts.txt with 20 structured restaurant facts covering hours, pricing, payment methods (cash/UPI), and ordering policies.