FROM python:3.9-slim
WORKDIR /app
RUN pip install flask torch torchvision pillow --no-cache-dir
COPY app.py .
CMD ["python", "app.py"]
