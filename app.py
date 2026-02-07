from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db_connection
from camera import capture_faces
from train import train_model
from recognize import recognize_face
import pandas as pd
import os

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY","dev_key")

def has_face_samples(employee_id):
    """Check if employee has captured face samples"""
    dataset_path = f"dataset/employee_{employee_id}"
    if os.path.exists(dataset_path):
        samples = [f for f in os.listdir(dataset_path) if f.endswith('.jpg')]
        return len(samples) > 0
    return False


@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM admin WHERE username=%s", (username,))
        admin = cursor.fetchone()
        conn.close()

        if admin and check_password_hash(admin["password"], password):
            session["admin"] = username
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid username or password!", "error")
            return redirect(url_for("login"))

    return render_template("login.html")


@app.route("/dashboard")
def dashboard():
    if "admin" not in session:
        flash("Please login first!", "warning")
        return redirect(url_for("login"))
    return render_template("dashboard.html")


@app.route("/employees", methods=["GET", "POST"])
def employees():
    if "admin" not in session:
        flash("Unauthorized access!", "error")
        return redirect(url_for("login"))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == "POST":
        name = request.form["name"]
        department = request.form["department"]
        role = request.form["role"]
        email = request.form["email"]

        cursor.execute(
            "INSERT INTO employee (name, department, role, email) VALUES (%s, %s, %s, %s)",
            (name, department, role, email)
        )
        conn.commit()
        flash("Employee added successfully!", "success")

    cursor.execute("SELECT * FROM employee")
    employees = cursor.fetchall()
    
    # Add face sample status to each employee
    for emp in employees:
        emp['has_samples'] = has_face_samples(emp['employee_id'])
    
    conn.close()

    return render_template("employees.html", employees=employees)


@app.route("/delete_employee/<int:id>")
def delete_employee(id):
    if "admin" not in session:
        flash("Unauthorized action!", "error")
        return redirect(url_for("login"))

    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Delete related attendance records first (cascading delete)
        cursor.execute("DELETE FROM attendance WHERE employee_id=%s", (id,))
        # Then delete the employee
        cursor.execute("DELETE FROM employee WHERE employee_id=%s", (id,))
        conn.commit()
        flash("Employee deleted successfully!", "success")
    except Exception as e:
        conn.rollback()
        flash(f"Error deleting employee: {str(e)}", "error")
    finally:
        conn.close()

    return redirect(url_for("employees"))


@app.route("/logout")
def logout():
    session.pop("admin", None)
    flash("Logged out successfully!", "info")
    return redirect(url_for("login"))

@app.route("/forgot_password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        username = request.form["username"]
        new_password = request.form["new_password"]
        confirm_password = request.form["confirm_password"]

        if new_password != confirm_password:
            flash("Passwords do not match!", "error")
            return redirect(url_for("forgot_password"))

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM admin WHERE username=%s", (username,))
        admin = cursor.fetchone()

        if admin:
            hashed_password = generate_password_hash(new_password)
            cursor.execute("UPDATE admin SET password=%s WHERE username=%s",
                         (hashed_password, username))
            conn.commit()
            conn.close()
            flash("Password reset successful! Please login.", "success")
            return redirect(url_for("login"))
        else:
            conn.close()
            flash("Username not found!", "error")
            return redirect(url_for("forgot_password"))

    return render_template("forgot_password.html")

@app.route("/change_password", methods=["GET", "POST"])
def change_password():
    if "admin" not in session:
        flash("Please login first!", "warning")
        return redirect(url_for("login"))

    if request.method == "POST":
        current_password = request.form["current_password"]
        new_password = request.form["new_password"]
        confirm_password = request.form["confirm_password"]

        if new_password != confirm_password:
            flash("New passwords do not match!", "error")
            return redirect(url_for("change_password"))

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM admin WHERE username=%s", (session["admin"],))
        admin = cursor.fetchone()
        conn.close()

        if admin and check_password_hash(admin["password"], current_password):
            hashed_password = generate_password_hash(new_password)
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("UPDATE admin SET password=%s WHERE username=%s",
                         (hashed_password, session["admin"]))
            conn.commit()
            conn.close()
            flash("Password changed successfully!", "success")
            return redirect(url_for("dashboard"))
        else:
            conn.close()
            flash("Current password incorrect!", "error")
            return redirect(url_for("change_password"))

    return render_template("change_password.html")

@app.route("/capture_popup/<int:employee_id>")
def capture_popup(employee_id):
    if "admin" not in session:
        flash("Unauthorized access!", "error")
        return redirect(url_for("login"))
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT name FROM employee WHERE employee_id=%s", (employee_id,))
        employee = cursor.fetchone()
        conn.close()
        
        if not employee:
            flash("Employee not found!", "error")
            return redirect(url_for("employees"))
        
        capture_faces(employee_id)
        flash(f"Face samples captured successfully for {employee['name']}!", "success")
    except Exception as e:
        flash(f"Error during face capture: {str(e)}", "error")
    
    return redirect(url_for("employees"))

@app.route("/capture/<int:employee_id>")
def capture(employee_id):
    if "admin" not in session:
        flash("Unauthorized!", "error")
        return redirect(url_for("login"))
    
    capture_faces(employee_id)
    flash("Face data captured successfully!", "success")
    return redirect(url_for("employees"))

@app.route("/train")
def train():
    if "admin" not in session:
        flash("Unauthorized!", "error")
        return redirect(url_for("login"))

    success = train_model()
    if success:
        flash("Training completed successfully!", "success")
    else:
        flash("No face data found! Please capture faces first.", "error")
    return redirect(url_for("dashboard"))


@app.route("/attendance")
def attendance():
    if "admin" not in session:
        flash("Unauthorized!", "error")
        return redirect(url_for("login"))

    recognize_face()
    flash("Attendance marked successfully!", "success")
    return redirect(url_for("dashboard"))

@app.route("/reports")
def reports():
    if "admin" not in session:
        flash("Unauthorized!", "error")
        return redirect(url_for("login"))

    conn = get_db_connection()
    query = """
        SELECT e.employee_id, e.name, a.date, a.in_time, a.out_time,
               a.work_hours, a.status
        FROM attendance a
        JOIN employee e ON a.employee_id = e.employee_id
        ORDER BY a.date DESC
    """
    df = pd.read_sql(query, conn)
    conn.close()

    # Replace NaN values with None and convert time columns to strings
    df = df.where(pd.notna(df), None)
    
    # Convert timedelta to time string format
    def timedelta_to_string(td):
        if td is None or pd.isna(td):
            return "N/A"
        try:
            total_seconds = int(td.total_seconds())
            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60
            seconds = total_seconds % 60
            return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        except:
            return "N/A"
    
    # Apply conversion to time columns
    if 'in_time' in df.columns:
        df['in_time'] = df['in_time'].apply(timedelta_to_string)
    if 'out_time' in df.columns:
        df['out_time'] = df['out_time'].apply(timedelta_to_string)
    if 'work_hours' in df.columns:
        df['work_hours'] = df['work_hours'].fillna(0)
    
    records = df.to_dict(orient="records")
    return render_template("reports.html", records=records)


@app.route("/export_csv")
def export_csv():
    conn = get_db_connection()
    df = pd.read_sql("SELECT * FROM attendance", conn)
    conn.close()

    df.to_csv("reports/attendance.csv", index=False)
    flash("CSV Exported Successfully!", "success")
    return redirect(url_for("reports"))

@app.route("/export_excel")
def export_excel():
    conn = get_db_connection()
    df = pd.read_sql("SELECT * FROM attendance", conn)
    conn.close()

    df.to_excel("reports/attendance.xlsx", index=False)
    flash("Excel Exported Successfully!", "success")
    return redirect(url_for("reports"))


@app.route("/chart")
def chart():
    if "admin" not in session:
        flash("Unauthorized!", "error")
        return redirect(url_for("login"))

    conn = get_db_connection()
    query = """
        SELECT e.name,
        SUM(TIME_TO_SEC(a.out_time) - TIME_TO_SEC(a.in_time))/3600 AS hours
        FROM attendance a
        JOIN employee e ON a.employee_id = e.employee_id
        WHERE a.out_time IS NOT NULL
        GROUP BY e.name
    """
    df = pd.read_sql(query, conn)
    conn.close()

    names = df["name"].tolist()
    hours = df["hours"].fillna(0).tolist()

    return render_template("chart.html", names=names, hours=hours)


@app.route("/face_detect")
def face_detect():
    """Display face detection page"""
    if "admin" not in session:
        flash("Please login first!", "warning")
        return redirect(url_for("login"))
    return render_template("face_detect.html")


@app.route("/api/get_employees")
def api_get_employees():
    """API endpoint to get all employees for face detection"""
    if "admin" not in session:
        return {"employees": []}, 401
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT employee_id, name, department FROM employee")
        employees = cursor.fetchall()
        conn.close()
        return {"employees": employees}
    except Exception as e:
        return {"error": str(e), "employees": []}, 500


@app.route("/api/detect_face_frame", methods=["POST"])
def api_detect_face_frame():
    """API endpoint for detecting faces in video frames"""
    if "admin" not in session:
        return {"detected": []}, 401
    
    try:
        # This would integrate with OpenCV for real detection
        # For now, return simulated detected employees
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT employee_id, name, department FROM employee LIMIT 3")
        employees = cursor.fetchall()
        conn.close()
        
        # Return empty for now (would process actual video frame data)
        return {"detected": []}
    except Exception as e:
        return {"error": str(e), "detected": []}, 500


@app.route("/train_popup")
def train_popup():
    """Show training in popup modal"""
    if "admin" not in session:
        flash("Unauthorized!", "error")
        return redirect(url_for("login"))
    
    try:
        success = train_model()
        if success:
            flash("Training completed successfully!", "success")
        else:
            flash("No face data found. Please capture faces first.", "error")
    except Exception as e:
        flash(f"Error during training: {str(e)}", "error")
    
    return redirect(url_for("dashboard"))


@app.route("/attendance_popup")
def attendance_popup():
    """Show attendance in popup modal"""
    if "admin" not in session:
        flash("Unauthorized!", "error")
        return redirect(url_for("login"))
    
    try:
        recognize_face()
        flash("Attendance marked successfully!", "success")
    except Exception as e:
        flash(f"Error during attendance: {str(e)}", "error")
    
    return redirect(url_for("dashboard"))


if __name__ == "__main__":
    app.run(debug=True)
