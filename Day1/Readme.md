### [DAY 1] Fundamentals & First API Call

- **Notebook:** [`agenticAI_Day1.ipynb`](https://github.com/SathiVivekReddy123/Agentic-AI/blob/main/agenticAI_Day1.ipynb)
- **Domain:** Sweet Crumbs Home Bakery
- **Concepts & Implementation:**
  - **Secure API Key Handling:** Multi-source credential loading across environment variables, Google Colab Secrets, local `.env` (`python-dotenv`), and hidden `getpass` input.
  - **First API Call to Groq:** Building a bakery assistant with LangChain's `ChatGroq` (`llama-3.3-70b-versatile`, `temperature=0`).
  - **Constrained System Prompting:** Enforcing bakery facts, ordering rules (24-hour notice, eggless options, no guaranteed delivery times), and concise responses (under 60 words).