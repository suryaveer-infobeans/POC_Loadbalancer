from flask import Flask, render_template, request, redirect, url_for
import requests
import uuid

FASTAPI_URL = "http://127.0.0.1:8000"   # FastAPI running server

app = Flask(__name__)

# -------------------------
# Dashboard - Show All Tasks
# -------------------------
@app.route("/dashboard")
def dashboard():
    resp = requests.get(f"{FASTAPI_URL}/reports")
    tasks = resp.json()

    # Calculate avg task duration
    completed_tasks = [t for t in tasks if t["status"] == "completed" and t["duration_ms"]]
    if completed_tasks:
        avg_duration = sum(t["duration_ms"] for t in completed_tasks) / len(completed_tasks) / 1000
    else:
        avg_duration = 10  # fallback 10s

    # Estimate pending time
    for idx, task in enumerate(tasks):
        if task["status"] == "pending":
            tasks_ahead = sum(1 for t in tasks if t["task_id"] < task["task_id"] and t["status"] != "completed")
            estimated_wait = tasks_ahead * avg_duration
            task["pending_time"] = f"{round(estimated_wait/60, 2)} min"
        elif task["status"] == "in_progress":
            task["pending_time"] = "Processing"
        else:
            task["pending_time"] = "-"

        if task["duration_ms"]:
            task["duration_sec"] = f"{ round(task['duration_ms'] / 1000 , 2 )} sec"

    return render_template("dashboard.html", tasks=tasks)

# -------------------------
# Submit Task
# -------------------------
@app.route("/submit", methods=["POST"])
def submit_task():
    queue_key = request.form.get("queue_key", "default")
    resp = requests.get(f"{FASTAPI_URL}/", params={"queue": queue_key})
    return redirect(url_for("dashboard"))

# -------------------------
# Individual Task View
# -------------------------
@app.route("/task/<req_id>")
def task_detail(req_id):
    resp = requests.get(f"{FASTAPI_URL}/report/{req_id}")
    task = resp.json()

    if not task or "status" not in task:
        return "Task not found", 404

    # If pending, estimate wait time
    all_resp = requests.get(f"{FASTAPI_URL}/reports")
    all_tasks = all_resp.json()

    if task["status"] == "pending":
        completed_tasks = [t for t in all_tasks if t["status"] == "completed" and t["duration_ms"]]
        avg_duration = (
            sum(t["duration_ms"] for t in completed_tasks) / len(completed_tasks) / 1000
            if completed_tasks else 10
        )
        tasks_ahead = sum(1 for t in all_tasks if t["task_id"] < task["task_id"] and t["status"] != "completed")
        estimated_wait = tasks_ahead * avg_duration
        task["pending_time"] = f"{round(estimated_wait/60, 2)} min"
    elif task["status"] == "in_progress":
        task["pending_time"] = "Processing"
    else:
        task["pending_time"] = "-"

    if task.get("duration_ms"):
        task["duration_sec"] = f"{round(task['duration_ms'] / 1000 , 2 )} sec"

    return render_template("task_detail.html", task=task)

if __name__ == "__main__":
    app.run(port=5000, debug=True)
