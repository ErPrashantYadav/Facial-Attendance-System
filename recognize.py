import cv2
import datetime
import ctypes
import os
from database import get_db_connection

# ================= CONFIG =================
CONFIDENCE_THRESHOLD = 70
MAX_LBPH_DISTANCE = 50  # LOWERED: stricter threshold for unknown faces

REQUIRED_STABILITY = 15        # frames (~0.5 sec)
MIN_GAP_SECONDS = 300          # 5 minutes gap between IN & OUT

FACE_SIZE = (200, 200)
# =========================================


def get_employee_name(employee_id):
    """Fetch employee name from database"""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT name FROM employee WHERE employee_id=%s", (employee_id,))
    result = cursor.fetchone()
    conn.close()
    return result["name"] if result else "Unknown"


def get_today_attendance_status(employee_id):
    """
    Check today's attendance status for an employee.
    Returns: (status_string, can_check_in, can_check_out, already_checked_in, already_checked_out)
    """
    today = datetime.date.today()
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
        SELECT in_time, out_time, status 
        FROM attendance 
        WHERE employee_id=%s AND date=%s
    """, (employee_id, today))
    
    record = cursor.fetchone()
    conn.close()
    
    if record is None:
        # No attendance record today - can check in
        return ("Ready to Check IN", True, False, False, False)
    
    if record["out_time"] is None:
        # Has IN but no OUT
        now_time = datetime.datetime.now().time()
        in_time = record["in_time"]
        
        # Convert timedelta to time if needed
        if isinstance(in_time, datetime.timedelta):
            # timedelta from database - convert to time
            total_seconds = int(in_time.total_seconds())
            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60
            seconds = total_seconds % 60
            in_time = datetime.time(hours, minutes, seconds)
        elif not isinstance(in_time, datetime.time):
            # Try to parse as time
            if isinstance(in_time, str):
                in_time = datetime.datetime.strptime(in_time, "%H:%M:%S").time()
        
        # Calculate gap in seconds
        now_dt = datetime.datetime.combine(today, now_time)
        in_dt = datetime.datetime.combine(today, in_time)
        gap_seconds = (now_dt - in_dt).total_seconds()
        
        if gap_seconds >= MIN_GAP_SECONDS:
            # Can check out
            return (f"Ready to Check OUT", False, True, True, False)
        else:
            # Need to wait 5 mins
            remaining = int(MIN_GAP_SECONDS - gap_seconds)
            return (f"Wait {remaining}s for OUT", False, False, True, False)
    else:
        # Already checked IN and OUT - done for today
        return ("Already Checked OUT", False, False, True, True)


def mark_attendance(employee_id, action):
    today = datetime.date.today()
    now = datetime.datetime.now().time()

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # ===== VALIDATION: Check if employee exists =====
    cursor.execute("SELECT employee_id FROM employee WHERE employee_id=%s", (employee_id,))
    if not cursor.fetchone():
        print(f"ERROR: Employee ID {employee_id} not found in database!")
        conn.close()
        return False
    # ================================================

    if action == "IN":
        # Check if already checked in today
        cursor.execute("""
            SELECT attendance_id FROM attendance 
            WHERE employee_id=%s AND date=%s AND in_time IS NOT NULL
        """, (employee_id, today))
        
        if cursor.fetchone():
            print(f"Employee {employee_id} already checked IN today!")
            conn.close()
            return False
        
        cursor.execute("""
            INSERT INTO attendance (employee_id, date, in_time, status)
            VALUES (%s, %s, %s, 'IN')
        """, (employee_id, today, now))

    elif action == "OUT":
        cursor.execute("""
            UPDATE attendance
            SET out_time=%s, status='OUT'
            WHERE employee_id=%s AND date=%s AND out_time IS NULL
        """, (now, employee_id, today))

    conn.commit()
    conn.close()
    return True


def recognize_face():

    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.read("model/face_trainer.yml")

    face_cascade = cv2.CascadeClassifier(
        "haarcascade/haarcascade_frontalface_default.xml"
    )

    cam = cv2.VideoCapture(0)
    cam.set(3, 640)
    cam.set(4, 480)

    stable_id = None
    stable_count = 0
    employee_names = {}  # Cache for employee names
    
    # Message persistence
    last_message = ""
    message_frames = 0
    MESSAGE_DISPLAY_FRAMES = 60  # Show message for ~2 seconds at 30fps

    window_name = "Office Attendance - Face Recognition (Press ESC to Exit)"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(window_name, 800, 600)
    
    # Set window to stay on top (Windows)
    try:
        hwnd = ctypes.windll.user32.FindWindowW(None, window_name)
        ctypes.windll.user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 3)
    except:
        pass

    attendance_marked = False

    while True:
        ret, frame = cam.read()
        if not ret:
            break

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.3, 5)

        for (x, y, w, h) in faces:
            face = gray[y:y+h, x:x+w]
            face = cv2.resize(face, FACE_SIZE)

            emp_id, distance = recognizer.predict(face)

            confidence = int(100 * (1 - distance / 300))
            confidence = max(0, min(100, confidence))

            # -------- STABILITY CHECK --------
            if confidence >= CONFIDENCE_THRESHOLD and distance <= MAX_LBPH_DISTANCE:

                if stable_id == emp_id:
                    stable_count += 1
                else:
                    stable_id = emp_id
                    stable_count = 1

                if stable_count >= REQUIRED_STABILITY:

                    # Check today's attendance status from database
                    status_msg, can_check_in, can_check_out, already_in, already_out = get_today_attendance_status(emp_id)
                    
                    if can_check_in:
                        success = mark_attendance(emp_id, "IN")
                        if success:
                            status = "✓ Check IN"
                        else:
                            status = "Failed"
                    
                    elif can_check_out:
                        success = mark_attendance(emp_id, "OUT")
                        if success:
                            status = "✓ Check OUT"
                        else:
                            status = "Failed"
                    
                    elif already_out:
                        # Already checked OUT
                        status = "Already Checked OUT"
                    
                    elif already_in:
                        # Already checked IN (waiting for 5 min gap)
                        status = "Already Checked IN"
                    
                    else:
                        status = ""

                    # Set message to persist for several frames
                    if status:
                        if emp_id not in employee_names:
                            employee_names[emp_id] = get_employee_name(emp_id)
                        emp_name = employee_names[emp_id]
                        last_message = f"{emp_name} (ID:{emp_id}) - {status}"
                        message_frames = MESSAGE_DISPLAY_FRAMES

                    stable_count = 0

                else:
                    label = ""

                # Get employee name if not cached
                if emp_id not in employee_names:
                    employee_names[emp_id] = get_employee_name(emp_id)
                emp_name = employee_names[emp_id]

                # Show label with just name and ID
                label = f"{emp_name} (ID:{emp_id})"
                color = (0, 255, 0)

            else:
                stable_id = None
                stable_count = 0
                label = "Unknown Face"
                color = (0, 0, 255)

            cv2.rectangle(frame, (x, y), (x+w, y+h), color, 2)
            cv2.putText(frame, label, (x, y-10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

        cv2.putText(frame,
                    "ESC = Exit | Keep face steady",
                    (20, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, (255,255,255), 2)

        # Display persistent message at center-bottom
        if message_frames > 0:
            text_size = cv2.getTextSize(last_message, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 1)[0]
            text_x = (frame.shape[1] - text_size[0]) // 2  # Center horizontally
            text_y = frame.shape[0] - 40  # Position from bottom with padding
            
            # Add black background for text readability
            cv2.rectangle(frame, 
                         (text_x - 10, text_y - text_size[1] - 10),
                         (text_x + text_size[0] + 10, text_y + 10),
                         (0, 0, 0), -1)
            
            cv2.putText(frame,
                        last_message,
                        (text_x, text_y),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7, (0, 255, 0), 1)
            message_frames -= 1

        cv2.imshow(window_name, frame)

        if cv2.waitKey(1) == 27:
            break

    cam.release()
    cv2.destroyAllWindows()
    return True
