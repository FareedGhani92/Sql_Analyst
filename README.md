# 📊 AI Data Analyst: Talk to Your Database (Text-to-SQL Agent)

Ask business questions in plain English, like *"Top 10 customers by lifetime spend"* or *"Monthly revenue trend for Electronics"*. The agent **writes SQL, runs it safely in read-only mode, fixes its own mistakes, and explains the result** with a table and an automatic chart.

> **Business use cases:** self-service analytics for non-technical teams, sales/ops dashboards, Shopify/ERP reporting, replacing ad-hoc "can you pull this number?" requests.

## ✨ Features

| Feature | How |
|---|---|
| **Natural language → SQL** | Schema + sample rows go into the prompt, so the model learns real value formats |
| **Self-correction loop** | Failed queries go back to the LLM with the error message (up to `MAX_ATTEMPTS`) |
| **3 layers of safety** | Keyword/statement validator → single SELECT only → SQLite opened in **read-only mode** |
| **Business insights** | Structured output returns an answer, insights and a chart spec (bar/line, x, y) |
| **Auto charts** | Time series become line charts and categories become bar charts |
| **Row limits** | Results are capped so a bad query can't flood memory |
| **Realistic demo DB** | `seed_db.py` generates customers, products, orders and order items (2,000 orders) |
| **Offline tests** | SQL-injection blocking, read-only enforcement, and the self-correction loop |

## 🏗️ Graph

```
START ─► load_schema ─► generate_sql ─► execute ──ok──► analyze ─► END
                              ▲            │
                              └── error ───┘  (after MAX_ATTEMPTS ─► explain_failure ─► END)
```

## 🆓 Free open-source models (no OpenAI key needed)
| Part | Default | Cost |
|---|---|---|
| LLM | **GPT-OSS 120B** (open-weight, Apache 2.0) hosted on **Groq** | Free tier, no credit card: https://console.groq.com/keys |
| Alternatives | `groq:qwen/qwen3.6-27b`, `groq:openai/gpt-oss-20b` (faster) | Free tier |
| 100% offline | Install [Ollama](https://ollama.com), `ollama pull qwen3`, then set `CHAT_MODEL=ollama:qwen3` and `pip install langchain-ollama` | Free, runs on your PC |

Change models in `.env` without touching the code.

## 🚀 Quick start

```bash
pip install -r requirements.txt
cp .env.example .env          # add your free GROQ_API_KEY (console.groq.com/keys)
python -m app.seed_db         # creates ecommerce.db (the UI also does this automatically)
streamlit run streamlit_app.py
pytest -q                     # offline tests
```

## ☁️ Free live demo on Streamlit Community Cloud
1. Push this folder to its own GitHub repo (`.env` is git-ignored, so your key stays private).
2. Go to https://share.streamlit.io → **Create app** → choose the repo → main file `streamlit_app.py`.
3. **Advanced settings → Secrets:**
   ```toml
   GROQ_API_KEY = "gsk_..."
   ```
4. Click **Deploy**. You get a link like `https://your-app.streamlit.app` to put on Upwork, Freelancer and your CV.

### Example questions
- What is the total revenue by month in 2026?
- Top 10 customers by lifetime spend, with their country
- Which product category has the highest return rate?
- Average order value by country
- Which products were never ordered in the last 90 days?

## 🛣️ Extensions for clients
- **Postgres / MySQL / BigQuery / Snowflake:** swap `db.py` for SQLAlchemy and use a read-only DB user
- Table selection step for large schemas (100+ tables)
- Few-shot examples of the company's own "golden" queries
- Conversation memory for follow-ups ("now only for Pakistan")
- Slack bot or scheduled weekly KPI summaries
