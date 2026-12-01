### [DAY 5] RAG – Restaurant Chatbot

**Notebook:** [`agentic_AI_day5.ipynb`](./agentic_AI_day5.ipynb)

**Domain:** Spice Hub Restaurant

**Concepts & Implementation:**

- **RAG (Retrieval-Augmented Generation):** Implemented a chatbot that retrieves relevant restaurant information before generating responses.
- **LLM Integration:** Integrated a Groq LLM to generate customer-friendly responses.
- **FAQ Knowledge Base:** Created a restaurant FAQ collection containing information about the restaurant, menu, timings, and policies.
- **Vector Database:** Used ChromaDB to store and retrieve FAQ information.
- **Semantic Search:** Retrieved relevant FAQ information based on customer queries.
- **Tool Integration:** Integrated tools such as `get_price`, `check_availability`, `log_order`, and `search_faq`.
- **Restaurant Order Handling:** Enabled the chatbot to assist customers with food orders and check item availability.
- **Order Storage:** Integrated order logging to record customer orders.

**Key Learning:** Learned how to build a RAG-based chatbot by combining an LLM, a vector database, FAQ retrieval, and custom tools to provide context-aware restaurant assistance.