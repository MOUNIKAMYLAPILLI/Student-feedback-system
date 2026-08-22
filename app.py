from flask import Flask, render_template, request, jsonify, send_file, redirect, url_for
from flask_socketio import SocketIO, emit
import joblib
import datetime
import uuid
import sqlite3
import json
import os
import io
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

app = Flask(__name__)
app.config['SECRET_KEY'] = 'student-feedback-secret-2026'
socketio = SocketIO(app, cors_allowed_origins="*")

# Load trained model
model = joblib.load("model.pkl")

# Existing faculty members dataset with department metadata
FACULTY_DEPARTMENTS = {
    "Mr. G. Chinnaya": "Computer Science & Engg",
    "Mrs. P. Lavanya": "Information Technology",
    "Mrs. P. Sobha Rani": "Data Science & AI",
    "Mrs. C. Renuka": "Software Engineering",
    "Mr. D. Kiran Kumar": "Computer Systems"
}

faculties = list(FACULTY_DEPARTMENTS.keys())

# Permanent SQLite Database Storage Configuration
DB_PATH = "feedback.db"


def get_db_connection():
    """Establishes and returns a SQLite database connection with Row factory."""
    conn = sqlite3.connect(DB_PATH, timeout=15.0)
    conn.row_factory = sqlite3.Row
    return conn



def init_db():
    """
    Initializes the SQLite database and creates the 'feedback' table if it does not exist.
    Preserves all existing feedback data across server/application restarts.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS feedback (
                id TEXT PRIMARY KEY,
                faculty TEXT NOT NULL,
                rating REAL NOT NULL,
                feedback TEXT NOT NULL,
                sentiment TEXT NOT NULL,
                confidence REAL NOT NULL,
                timestamp TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        conn.commit()

        # Migrate existing data from feedback_data.json if database table is brand new and empty
        cursor.execute("SELECT COUNT(*) FROM feedback;")
        count = cursor.fetchone()[0]
        if count == 0 and os.path.exists("feedback_data.json"):
            try:
                with open("feedback_data.json", "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list) and len(data) > 0:
                        for item in data:
                            cursor.execute("""
                                INSERT INTO feedback (id, faculty, rating, feedback, sentiment, confidence, timestamp)
                                VALUES (?, ?, ?, ?, ?, ?, ?);
                            """, (
                                item.get("id", str(uuid.uuid4())),
                                item.get("faculty", ""),
                                float(item.get("rating", 4.0)),
                                item.get("feedback", ""),
                                item.get("sentiment", "positive"),
                                float(item.get("confidence", 95.0)),
                                item.get("timestamp", datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
                            ))
                        conn.commit()
            except Exception as e:
                print(f"Error migrating existing json feedback data: {e}")

        conn.close()
    except Exception as e:
        print(f"Database initialization error: {e}")


# Initialize SQLite database schema on application start
init_db()


def save_feedback_to_db(submission):
    """
    Saves a feedback submission permanently into the SQLite database using parameterized SQL queries.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO feedback (id, faculty, rating, feedback, sentiment, confidence, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?);
        """, (
            submission["id"],
            submission["faculty"],
            submission["rating"],
            submission["feedback"],
            submission["sentiment"],
            submission["confidence"],
            submission["timestamp"]
        ))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Error saving feedback to SQLite database: {e}")
        return False


def get_all_feedbacks_from_db():
    """
    Retrieves all feedback records stored in SQLite database.
    Returns list of dict items ordered by newest submission first.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, faculty, rating, feedback, sentiment, confidence, timestamp 
            FROM feedback 
            ORDER BY rowid DESC;
        """)
        rows = cursor.fetchall()
        conn.close()
        
        feedbacks = []
        for row in rows:
            feedbacks.append({
                "id": row["id"],
                "faculty": row["faculty"],
                "rating": float(row["rating"]),
                "feedback": row["feedback"],
                "sentiment": row["sentiment"],
                "confidence": float(row["confidence"]),
                "timestamp": row["timestamp"]
            })
        return feedbacks
    except Exception as e:
        print(f"Error retrieving feedback history from SQLite database: {e}")
        return []


def generate_ai_rating(feedback_text, prediction, confidence):
    """
    Automatically calculates a granular 1.0 to 5.0 rating based on feedback sentiment
    and model confidence score.
    """
    if not feedback_text.strip():
        return 3.0
        
    conf_factor = float(confidence) / 100.0
    
    if prediction.lower() == "positive":
        rating = 3.5 + (1.5 * conf_factor)
    elif prediction.lower() == "negative":
        rating = 2.5 - (1.5 * conf_factor)
    else:
        rating = 3.0
        
    rating = max(1.0, min(5.0, rating))
    return round(rating, 1)


def get_stars_str(rating_val):
    if rating_val is None or rating_val == 0:
        return "☆☆☆☆☆"
    full_stars = int(rating_val)
    remainder = rating_val - full_stars
    has_half = remainder >= 0.3 and remainder <= 0.7
    if remainder > 0.7:
        full_stars += 1
        has_half = False
    
    stars = "★" * full_stars
    if has_half:
        stars += "½"
    empty_stars = 5 - len(stars.replace("½", "")) - (1 if has_half else 0)
    stars += "☆" * max(0, empty_stars)
    return stars


def compute_faculty_stats():
    data = get_all_feedbacks_from_db()
    stats = {}
    for fac in faculties:
        fac_submissions = [item for item in data if item.get("faculty") == fac]
        count = len(fac_submissions)
        if count > 0:
            total_score = sum(float(item.get("rating", 4.0)) for item in fac_submissions)
            avg_rating = round(total_score / count, 1)
            pos_count = sum(1 for item in fac_submissions if item.get("sentiment") == "positive")
            neg_count = sum(1 for item in fac_submissions if item.get("sentiment") == "negative")
            pos_pct = round((pos_count / count) * 100)
        else:
            avg_rating = 0.0
            pos_count = 0
            neg_count = 0
            pos_pct = 0

        stats[fac] = {
            "name": fac,
            "dept": FACULTY_DEPARTMENTS.get(fac, "Department"),
            "total_ratings": count,
            "average_rating": avg_rating,
            "stars_display": get_stars_str(avg_rating) if count > 0 else "No ratings yet",
            "rating_percentage": round((avg_rating / 5.0) * 100) if count > 0 else 0,
            "positive_count": pos_count,
            "negative_count": neg_count,
            "positive_pct": pos_pct
        }

    # Global KPI stats
    total_all = len(data)
    total_pos = sum(1 for item in data if item.get("sentiment") == "positive")
    total_neg = sum(1 for item in data if item.get("sentiment") == "negative")
    total_neu = sum(1 for item in data if item.get("sentiment") == "neutral")
    
    pos_pct_global = round((total_pos / total_all * 100), 1) if total_all > 0 else 0.0
    neu_pct_global = round((total_neu / total_all * 100), 1) if total_all > 0 else 0.0
    neg_pct_global = round((total_neg / total_all * 100), 1) if total_all > 0 else 0.0

    # 1 to 5 Star Distribution count across all entries in current session
    star_distribution = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    for item in data:
        r = round(float(item.get("rating", 3.0)))
        r = max(1, min(5, r))
        star_distribution[r] = star_distribution.get(r, 0) + 1

    global_stats = {
        "total_feedback": total_all,
        "pos_pct": pos_pct_global,
        "pos_count": total_pos,
        "neu_pct": neu_pct_global,
        "neu_count": total_neu,
        "neg_pct": neg_pct_global,
        "neg_count": total_neg,
        "faculty_count": len(faculties),
        "star_distribution": star_distribution
    }

    return stats, global_stats, data


def process_feedback_submission(feedback, faculty):
    """
    Performs sentiment classification, calculates rating, saves permanently to SQLite DB,
    and ONLY AFTER successful DB save emits real-time updates via WebSockets.
    """
    prediction = model.predict([feedback])[0]

    confidence = 95.0
    if hasattr(model, "predict_proba") and feedback:
        try:
            probs = model.predict_proba([feedback])[0]
            confidence = round(float(max(probs)) * 100, 1)
        except Exception:
            confidence = 95.0

    ai_rating = generate_ai_rating(feedback, prediction, confidence)
    stars_display = get_stars_str(ai_rating)

    submission = {
        "id": str(uuid.uuid4()),
        "faculty": faculty,
        "rating": ai_rating,
        "stars_display": stars_display,
        "feedback": feedback,
        "sentiment": prediction,
        "confidence": confidence,
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    }


    # Step 1: Save permanently to database
    save_success = save_feedback_to_db(submission)
    
    faculty_stats, global_stats, feedback_data = compute_faculty_stats()

    # Step 2: Confirm successful save before emitting real-time event
    if save_success:
        print(f"[FEEDBACK] saved: {submission['id']}")
        print(f"[SOCKET] emitting event: feedback_updated to ALL open webpages")
        socketio.emit("feedback_updated", {
            "new_submission": submission,
            "faculty_stats": faculty_stats,
            "global_stats": global_stats,
            "recent_feedbacks": feedback_data
        }, namespace="/")





    return save_success, submission, prediction, confidence, ai_rating, stars_display, faculty_stats, global_stats, feedback_data


@socketio.on("connect")
def handle_connect():
    print(f"[SOCKET CONNECTED] Client SID: {request.sid}")


@socketio.on("disconnect")
def handle_disconnect():
    print(f"[SOCKET DISCONNECTED] Client SID: {request.sid}")




@app.after_request
def add_no_cache_headers(response):
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


@app.route("/")

def home():
    faculty_stats, global_stats, feedback_data = compute_faculty_stats()
    return render_template(
        "index.html",
        faculties=faculties,
        faculty_stats=faculty_stats,
        global_stats=global_stats,
        recent_feedbacks=feedback_data
    )


@app.route("/dashboard")
def dashboard():
    return redirect(url_for("home"))

@app.route("/predict", methods=["POST"])
def predict():
    if request.is_json:
        data = request.get_json() or {}
        feedback = data.get("feedback", "").strip()
        faculty = data.get("faculty", "").strip()
    else:
        feedback = request.form.get("feedback", "").strip()
        faculty = request.form.get("faculty", "").strip()

    error_msg = None

    if not feedback:
        error_msg = "Please enter student feedback text before submitting."

    if not faculty or faculty not in faculties:
        error_msg = "Please select a valid faculty member."

    if error_msg:
        if request.is_json:
            return jsonify({"success": False, "error": error_msg}), 400
        faculty_stats, global_stats, feedback_data = compute_faculty_stats()
        return render_template(
            "index.html",
            faculties=faculties,
            faculty_stats=faculty_stats,
            global_stats=global_stats,
            recent_feedbacks=feedback_data,
            error_msg=error_msg,
            feedback=feedback,
            faculty=faculty
        )

    save_success, submission, prediction, confidence, ai_rating, stars_display, faculty_stats, global_stats, feedback_data = process_feedback_submission(feedback, faculty)

    if not save_success:
        if request.is_json:
            return jsonify({"success": False, "error": "Failed to save feedback to database."}), 500
        faculty_stats, global_stats, feedback_data = compute_faculty_stats()
        return render_template(
            "index.html",
            faculties=faculties,
            faculty_stats=faculty_stats,
            global_stats=global_stats,
            recent_feedbacks=feedback_data,
            error_msg="Failed to save feedback to database. Please try again.",
            feedback=feedback,
            faculty=faculty
        )

    if request.is_json:
        return jsonify({
            "success": True,
            "submission": submission,
            "prediction": prediction,
            "confidence": confidence,
            "ai_rating": ai_rating,
            "stars_display": stars_display,
            "faculty_stats": faculty_stats,
            "global_stats": global_stats,
            "recent_feedbacks": feedback_data,
            "faculty": faculty,
            "feedback": feedback
        })


    return render_template(
        "index.html",
        faculties=faculties,
        faculty_stats=faculty_stats,
        global_stats=global_stats,
        recent_feedbacks=feedback_data,
        prediction=prediction,
        confidence=confidence,
        feedback=feedback,
        faculty=faculty,
        ai_rating=ai_rating,
        stars_display=stars_display
    )


@socketio.on("submit_feedback")
def handle_socket_feedback(data):
    if not isinstance(data, dict):
        data = {}
    feedback = (data.get("feedback") or "").strip()
    faculty = (data.get("faculty") or "").strip()

    if not feedback or not faculty or faculty not in faculties:
        emit("feedback_error", {"error": "Please enter valid feedback text and select a faculty member."})
        return

    save_success, submission, prediction, confidence, ai_rating, stars_display, _, _, _ = process_feedback_submission(feedback, faculty)
    
    if save_success:
        emit("feedback_response", {
            "success": True,
            "submission": submission,
            "prediction": prediction,
            "confidence": confidence,
            "ai_rating": ai_rating,
            "stars_display": stars_display,
            "faculty": faculty,
            "feedback": feedback
        })
    else:
        emit("feedback_error", {"error": "Failed to save feedback to database. Please try again."})


def clear_all_feedback_db():
    """
    Clears all records from SQLite feedback database table.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM feedback;")
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Error clearing feedback table in database: {e}")
        return False


@socketio.on("clear_all_feedback")
def handle_clear_all_feedback():
    success = clear_all_feedback_db()
    if success:
        faculty_stats, global_stats, feedback_data = compute_faculty_stats()
        socketio.emit("feedback_updated", {
            "new_submission": None,
            "faculty_stats": faculty_stats,
            "global_stats": global_stats,
            "recent_feedbacks": feedback_data
        })


@app.route("/api/clear-feedback", methods=["POST"])
def api_clear_feedback():
    success = clear_all_feedback_db()
    if success:
        faculty_stats, global_stats, feedback_data = compute_faculty_stats()
        socketio.emit("feedback_updated", {
            "new_submission": None,
            "faculty_stats": faculty_stats,
            "global_stats": global_stats,
            "recent_feedbacks": feedback_data
        })
        return jsonify({"success": True, "message": "All feedback data cleared successfully."})
    return jsonify({"success": False, "error": "Failed to clear feedback database."}), 500


@app.route("/api/faculty-ratings", methods=["GET"])
def api_faculty_ratings():
    faculty_stats, global_stats, feedback_data = compute_faculty_stats()
    return jsonify({
        "success": True,
        "faculty_stats": faculty_stats,
        "global_stats": global_stats,
        "recent_feedbacks": feedback_data
    })




@app.route("/export-excel", methods=["GET"])
def export_excel():
    """
    Retrieves all feedback records stored in SQLite database 'feedback.db',
    generates a styled Excel (.xlsx) spreadsheet via openpyxl, and returns it
    as an attachment named 'student_feedback_history.xlsx'.
    """
    feedbacks = get_all_feedbacks_from_db()
    
    if not feedbacks or len(feedbacks) == 0:
        return "No feedback data available to export.", 404

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Feedback History"
    
    # Enable gridlines
    ws.views.sheetView[0].showGridLines = True

    # Styling Palette matching Baby Blue Theme
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="0284C7", end_color="0284C7", fill_type="solid")
    data_font = Font(name="Calibri", size=11, color="0C4A6E")
    
    pos_fill = PatternFill(start_color="ECFDF5", end_color="ECFDF5", fill_type="solid")
    pos_font = Font(name="Calibri", size=11, bold=True, color="059669")
    
    neg_fill = PatternFill(start_color="FFF1F2", end_color="FFF1F2", fill_type="solid")
    neg_font = Font(name="Calibri", size=11, bold=True, color="E11D48")
    
    align_left = Alignment(horizontal="left", vertical="center", wrap_text=True)
    align_center = Alignment(horizontal="center", vertical="center")

    thin_border = Border(
        left=Side(style='thin', color='BAE6FD'),
        right=Side(style='thin', color='BAE6FD'),
        top=Side(style='thin', color='BAE6FD'),
        bottom=Side(style='thin', color='BAE6FD')
    )

    headers = [
        "Feedback ID",
        "Faculty Name",
        "Faculty Rating",
        "Detected Sentiment",
        "Model Confidence (%)",
        "Student Feedback Text",
        "Submission Timestamp"
    ]
    
    ws.append(headers)

    # Apply Header Row Styles
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = align_center
        cell.border = thin_border

    # Insert Data Rows
    for row_idx, item in enumerate(feedbacks, start=2):
        sentiment_val = (item.get("sentiment") or "").capitalize()
        rating_val = float(item.get("rating", 4.0))
        confidence_val = float(item.get("confidence", 95.0))
        
        ws.append([
            item.get("id", ""),
            item.get("faculty", ""),
            f"⭐ {rating_val:.1f} / 5.0",
            sentiment_val,
            f"{confidence_val:.1f}%",
            item.get("feedback", ""),
            item.get("timestamp", "")
        ])

        # Cell Formatting
        c_id = ws.cell(row=row_idx, column=1)
        c_fac = ws.cell(row=row_idx, column=2)
        c_rat = ws.cell(row=row_idx, column=3)
        c_sen = ws.cell(row=row_idx, column=4)
        c_cnf = ws.cell(row=row_idx, column=5)
        c_txt = ws.cell(row=row_idx, column=6)
        c_tim = ws.cell(row=row_idx, column=7)

        c_id.font = Font(name="Calibri", size=9, color="64748B")
        c_id.alignment = align_center
        
        c_fac.font = data_font
        c_fac.alignment = align_left
        
        c_rat.font = Font(name="Calibri", size=11, bold=True, color="0284C7")
        c_rat.alignment = align_center

        if sentiment_val.lower() == "positive":
            c_sen.font = pos_font
            c_sen.fill = pos_fill
        elif sentiment_val.lower() == "negative":
            c_sen.font = neg_font
            c_sen.fill = neg_fill
        else:
            c_sen.font = data_font
        c_sen.alignment = align_center

        c_cnf.font = data_font
        c_cnf.alignment = align_center

        c_txt.font = data_font
        c_txt.alignment = align_left

        c_tim.font = Font(name="Calibri", size=10, color="64748B")
        c_tim.alignment = align_center

        for col_idx in range(1, 8):
            ws.cell(row=row_idx, column=col_idx).border = thin_border

    # Dynamic Column Widths
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            val_str = str(cell.value or "")
            if len(val_str) > max_len:
                max_len = len(val_str)
        ws.column_dimensions[col_letter].width = max(max_len + 4, 14)
    
    # Text column width
    ws.column_dimensions['F'].width = 50

    excel_stream = io.BytesIO()
    wb.save(excel_stream)
    excel_stream.seek(0)

    return send_file(
        excel_stream,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name="student_feedback_history.xlsx"
    )


if __name__ == "__main__":
    import sys
    if hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
        except Exception:
            pass
    print("=" * 65)
    print(" >>> Student Feedback Sentiment Dashboard is starting...")
    print(" >>> Access Dashboard in browser at: http://127.0.0.1:5000")
    print(" >>> Real-Time WebSockets Engine: Active")
    print("=" * 65)
    socketio.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False, use_reloader=False, allow_unsafe_werkzeug=True)












