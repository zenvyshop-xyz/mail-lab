FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
RUN useradd -r -u 10001 app
EXPOSE 5000
CMD ["gunicorn","-w","1","--threads","4","-b","0.0.0.0:5000","app:app"]
