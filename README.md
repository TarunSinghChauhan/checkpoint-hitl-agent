# Checkpoint
An approval gate for AI agents. LangGraph pauses before risky actions; a person approves, edits or rejects.
All data is a fake sandbox.

## Run
    pip install -r requirements.txt
    uvicorn app.main:app --reload      # demo mode, no API key
    python -m pytest

## Local model
    ollama pull llama3.2
    PLANNER=ollama uvicorn app.main:app

## Risk rules
Deleting users, sending email, refunds over $100 and confidence below 0.75 need approval.

## Limits
No login: anyone with the link can approve. SQLite storage resets on hosts with temporary disks.
