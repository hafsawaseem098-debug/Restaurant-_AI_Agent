# 🏰 Haveli Restaurant AI Agent

An AI agent with a website that handles menu questions, orders, table reservations and complaints in English.

## Features
- Menu and FAQ from an editable text file
- Automatic bill with tax and delivery fee
- Table reservation with availability check
- Complaint registration
- CSV records and a separate session per visitor
- Takes orders 24 hours

## Tech stack
Python, Google Gemini API (function calling), Gradio, Google Colab

## Files
- `app.py` - website
- `agent.py` - AI agent and business logic
- `restaurant_data.txt` - info, menu, FAQ
- `records/` - orders, reservations, complaints (SAMPLE rows are examples)
- `tests/` - automated tests
- `trial_questions.txt` - manual test questions

## Run
Set `GEMINI_API_KEY`, then:

    pip install -r requirements.txt
    python app.py

## Tests

    python -m unittest discover tests

## Future work
Database, staff dashboard with login, WhatsApp integration.
