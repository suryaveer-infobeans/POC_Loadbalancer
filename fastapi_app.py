from fastapi import FastAPI, Query
from threading import Thread, Semaphore
import time, uuid
from datetime import datetime
from config import get_connection, MAX_CONCURRENCY, WORKER_COUNT
from fastapi.middleware.cors import CORSMiddleware

# -------------------------
# Init DB
# -------------------------
def init_db():
    conn = get_connection()
    cur = conn.cursor()

    # Create table if not exists
    cur.execute("""
    CREATE TABLE IF NOT EXISTS task_queue (
        task_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        qid VARCHAR(36) UNIQUE,
        queue_key VARCHAR(50),
        status VARCHAR(20) DEFAULT 'pending',
        duration_ms FLOAT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        started_at DATETIME,
        completed_at DATETIME
    )
    """)

    # Check if "retries" column exists
    cur.execute("SHOW COLUMNS FROM task_queue LIKE 'retries'")
    column_exists = cur.fetchone()

    if not column_exists:
        cur.execute("ALTER TABLE task_queue ADD COLUMN retries INT DEFAULT 0")
        print("Added 'retries' column to task_queue")

    conn.commit()
    cur.close()
    conn.close()


# -------------------------
# Recovery Functions
# -------------------------
def recover_stuck_tasks():
    """Reset any in_progress tasks back to pending on startup"""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        UPDATE task_queue
        SET status='pending', started_at=NULL, retries=retries+1
        WHERE status='in_progress'
    """)
    conn.commit()
    cur.close()
    conn.close()
    print("Recovered stuck tasks at startup")

def recover_timed_out_tasks(max_seconds=60):
    """Reset tasks that are stuck too long"""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        UPDATE task_queue
        SET status='pending', started_at=NULL, retries=retries+1
        WHERE status='in_progress'
        AND TIMESTAMPDIFF(SECOND, started_at, NOW()) > %s
    """, (max_seconds,))
    conn.commit()
    cur.close()
    conn.close()

def watchdog():
    """Background watchdog to recover timed-out tasks"""
    while True:
        recover_timed_out_tasks(max_seconds=60)
        time.sleep(30)  # run every 30s

# -------------------------
# FastAPI App
# -------------------------
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict this
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

processing_gate = Semaphore(MAX_CONCURRENCY)

# -------------------------
# Worker Helpers
# -------------------------
def fetch_pending_task(queue_key=None):
    conn = get_connection()
    conn.start_transaction()
    cur = conn.cursor(dictionary=True)
    if queue_key:
        cur.execute(
            """
            SELECT * FROM task_queue 
            WHERE status='pending' AND queue_key=%s 
            ORDER BY created_at ASC 
            LIMIT 1 
            FOR UPDATE SKIP LOCKED
            """,
            (queue_key,)
        )
    else:
        cur.execute(
            """
            SELECT * FROM task_queue 
            WHERE status='pending' 
            ORDER BY created_at ASC 
            LIMIT 1 
            FOR UPDATE SKIP LOCKED
            """
        )
    task = cur.fetchone()
    if task:
        # mark as in_progress inside same transaction
        cur.execute(
            "UPDATE task_queue SET status=%s, started_at=%s WHERE qid=%s",
            ("in_progress", datetime.utcnow(), task["qid"])
        )
        conn.commit()
    else:
        conn.rollback()
    cur.close()
    conn.close()
    return task

def update_task_status(task_id, status, duration_ms=None):
    conn = get_connection()
    cur = conn.cursor()
    if status == "in_progress":
        cur.execute("UPDATE task_queue SET status=%s, started_at=%s WHERE qid=%s",
                    (status, datetime.utcnow(), task_id))
    elif status == "completed":
        cur.execute("UPDATE task_queue SET status=%s, completed_at=%s, duration_ms=%s WHERE qid=%s",
                    (status, datetime.utcnow(), duration_ms, task_id))
    conn.commit()
    cur.close()
    conn.close()

def worker(queue_key=None):
    while True:
        processing_gate.acquire()
        try:
            task = fetch_pending_task(queue_key)
            if not task:
                time.sleep(1)
                continue
            print(f"Worker picked: {task['task_id'] if task else 'None'}")
            start_time = time.time()
            time.sleep(10)  # simulate work
            end_time = time.time()
            duration_ms = (end_time - start_time) * 1000.0
            update_task_status(task["qid"], "completed", round(duration_ms, 2))
            print(f"✅ Worker completed task: {task['task_id']}")
        finally:
            processing_gate.release()

# -------------------------
# API Endpoints
# -------------------------
@app.get("/")
def submit(queue: str = Query("default")):
    req_id = str(uuid.uuid4())
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("INSERT INTO task_queue (qid, queue_key, status) VALUES (%s, %s, %s)",
                (req_id, queue, "pending"))
    conn.commit()
    cur.close()
    conn.close()
    return {"message": "Queued", "request_id": req_id, "queue": queue}

@app.get("/report/{req_id}")
def get_report(req_id: str):
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM task_queue WHERE qid=%s", (req_id,))
    result = cur.fetchone()
    cur.close()
    conn.close()
    return result or {"status": "Not found"}

@app.get("/reports")
def get_all_reports(queue: str = None):
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    if queue:
        cur.execute("SELECT * FROM task_queue WHERE queue_key=%s ORDER BY task_id ASC", (queue,))
    else:
        cur.execute("SELECT * FROM task_queue ORDER BY task_id ASC")
    result = cur.fetchall()
    cur.close()
    conn.close()
    return result

# -------------------------
# Startup
# -------------------------
init_db()
recover_stuck_tasks()  # reset in_progress tasks
Thread(target=watchdog, daemon=True).start()  # monitor stuck tasks

for _ in range(WORKER_COUNT):
    Thread(target=worker, daemon=True).start()
