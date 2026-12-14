FROM python:3.12-slim
WORKDIR /app
COPY requirements-web.txt .
RUN pip install --no-cache-dir -r requirements-web.txt
COPY api/main.py api/workspace.py api/
COPY scripts/pilot/*.py scripts/pilot/
COPY frontend/quick.html frontend/desk.js frontend/desk.css frontend/index.html frontend/style.css frontend/app.js frontend/
USER 10001
CMD ["python","-m","uvicorn","api.main:app","--host","0.0.0.0","--no-access-log"]
