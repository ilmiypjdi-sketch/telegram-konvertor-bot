FROM python:3.12-slim
# LibreOffice (Word -> PDF uchun) va lotin/kirill shriftlari
RUN apt-get update && apt-get install -y --no-install-recommends \
        libreoffice-writer fonts-dejavu fonts-liberation \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY bot.py converters.py ./
ENV PYTHONUNBUFFERED=1
# MODE=webhook bo'lsa PORT da tinglaydi (Render), aks holda polling
EXPOSE 8080
CMD ["python", "bot.py"]
