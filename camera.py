import cv2
import os
import ctypes
from database import get_db_connection

def capture_faces(employee_id):
    face_classifier = cv2.CascadeClassifier(
        "haarcascade/haarcascade_frontalface_default.xml"
    )

    cam = cv2.VideoCapture(0)
    cam.set(3, 640)
    cam.set(4, 480)

    dataset_path = f"dataset/employee_{employee_id}"
    os.makedirs(dataset_path, exist_ok=True)

    count = 0
    total_samples = 50
    start_capture = False   # <-- IMPORTANT

    window_name = "Face Sample Capture - Press SPACE to Start, ESC to Exit"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(window_name, 800, 600)
    
    # Set window to stay on top (Windows)
    try:
        hwnd = ctypes.windll.user32.FindWindowW(None, window_name)
        ctypes.windll.user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 3)
    except:
        pass

    while True:
        ret, frame = cam.read()
        if not ret:
            break

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_classifier.detectMultiScale(gray, 1.3, 5)

        for (x, y, w, h) in faces:
            cv2.rectangle(frame, (x,y), (x+w,y+h), (0,255,0), 2)

            if start_capture:
                count += 1
                face = gray[y:y+h, x:x+w]
                face = cv2.resize(face, (200, 200))
                cv2.imwrite(f"{dataset_path}/{count}.jpg", face)

        # -------- UI TEXT --------
        if not start_capture:
            cv2.putText(frame, "Press SPACE to start capture",
                        (20, 40),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.9, (0,255,255), 2)
        else:
            cv2.putText(frame, "Capturing Face Samples...",
                        (20, 40),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.9, (0,255,0), 2)

            cv2.putText(frame, f"Samples: {count}/{total_samples}",
                        (20, 80),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.9, (0,255,0), 2)

        cv2.putText(frame, "ESC = Exit",
                    (20, 120),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, (0,0,255), 2)

        cv2.imshow(window_name, frame)

        key = cv2.waitKey(1)

        if key == 32:   # SPACE key
            start_capture = True

        if key == 27 or count >= total_samples:  # ESC or done
            break

    cam.release()
    cv2.destroyAllWindows()

    # Update DB only if capture completed
    if count >= total_samples:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE employee SET photosample=TRUE WHERE employee_id=%s",
            (employee_id,)
        )
        conn.commit()
        conn.close()
        return True
    
    return False
