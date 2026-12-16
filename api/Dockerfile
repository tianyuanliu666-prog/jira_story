FROM python:3.12-slim
WORKDIR /api
RUN apt-get update && \ 
    apt-get install -y --no-install-recommends curl && \
    rm -rf /var/lib/apt/lists/*
COPY api.py .
EXPOSE 5000
CMD ["python","-u","api.py"]

