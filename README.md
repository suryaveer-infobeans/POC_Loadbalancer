# POC Load Balancer: FastAPI + Flask + MySQL (FIFO Queue + Semaphore + Reporting)

## 📌 Overview

This project demonstrates a **Python-based system** using **FastAPI** and **Flask** to handle large numbers of incoming requests while ensuring:
- **FIFO order processing**
- **Throttling via Semaphore**
- **Multithreading with worker threads**
- **Reliable request handling (no drops)**
- **Persistent reporting and metrics storage in MySQL**

## 🛠️ Tech Stack

- **FastAPI**: API framework for task queue management
- **Flask**: Web framework for dashboard and task submission
- **SQLAlchemy**: Database toolkit
- **MySQL**: Data storage
- **Bootstrap**: Frontend styling

## ⚙️ Features

- Incoming requests are placed in a **FIFO queue**.
- Processing is handled by worker threads with a **Semaphore** to control maximum concurrency.
- Each request is logged into the **task_queue** table in MySQL.
- Metrics and statuses are managed directly within the **task_queue** table.
- Flask-based dashboard for task monitoring.
- Flask-based Task Detail page to view the progress of individual process.

## 🚀 Setup Instructions

### 1. Clone and Install Requirements

```bash
pip install -r requirements.txt
```

### 2. Configure Environment Variables

Update the `.env` file with your MySQL credentials and other configurations:

```properties
DB_USER=root
DB_PASS=Admin@2023
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=fastapi_poc

MAX_CONCURRENCY=1
WORKER_COUNT=1
```

### 3. Configure MySQL

Create a database and tables:

```sql
CREATE DATABASE fastapi_poc;
USE fastapi_poc;

CREATE TABLE task_queue (
    task_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    qid VARCHAR(36) UNIQUE,
    queue_key VARCHAR(50),
    status VARCHAR(20) DEFAULT 'pending',
    duration_ms FLOAT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    started_at DATETIME,
    completed_at DATETIME,
    retries INT DEFAULT 0
);
```

### 4. Run the FastAPI Server

Start the FastAPI server:

```bash
uvicorn fastapi_app:app --host 0.0.0.0 --port 8000 --reload
```

### 5. Run the Flask App

Start the Flask app:

```bash
python flask_app.py
```

### 6. Access the Dashboard

Visit the Flask dashboard to monitor tasks:

- **Dashboard**: [http://127.0.0.1:5000/dashboard](http://127.0.0.1:5000/dashboard)  
  The dashboard provides an overview of all tasks in the queue, including their statuses.

- **Task Details**:  
  To view the details of a specific task, click on the view button in the dashboard. This will redirect you to the task detail page, where you can monitor the progress and status of the selected task.

## 📡 API Endpoints (FastAPI)

### `GET /`
Enqueue a new request. Returns a unique `request_id`.

### `GET /report/{request_id}`
Fetch a single request report.

### `GET /reports`
Fetch all request reports.

## 📊 Load Testing with Apache Benchmark

Install Apache Benchmark:

```bash
sudo apt update && sudo apt install -y apache2-utils
```

Run a benchmark test:

```bash
ab -n 50 -c 10 http://127.0.0.1:8000/
```

