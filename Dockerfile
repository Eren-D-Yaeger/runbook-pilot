FROM python:3.12-slim

WORKDIR /app
COPY api/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY api/ ./api/
COPY runbooks/ ./runbooks/

ENV RUNBOOK_AUDIT_DB=/data/runbook_audit.db
VOLUME ["/data"]
EXPOSE 8020

CMD ["uvicorn", "app.main:app", "--app-dir", "api", "--host", "0.0.0.0", "--port", "8020"]
