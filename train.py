import cv2
import os
import numpy as np
import ctypes

def train_model():
    dataset_path = "dataset"
    model_path = "model/face_trainer.yml"

    recognizer = cv2.face.LBPHFaceRecognizer_create()

    faces = []
    labels = []

    total_images = 0
    for folder in os.listdir(dataset_path):
        if folder.startswith("employee_"):
            total_images += len(os.listdir(os.path.join(dataset_path, folder)))

    if total_images == 0:
        return False

    trained_count = 0

    window_name = "Training Model"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    # Set window to stay on top (Windows)
    try:
        hwnd = ctypes.windll.user32.FindWindowW(None, window_name)
        ctypes.windll.user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 3)
    except:
        pass

    for folder in os.listdir(dataset_path):
        if folder.startswith("employee_"):
            label = int(folder.split("_")[1])
            folder_path = os.path.join(dataset_path, folder)

            for image_name in os.listdir(folder_path):
                image_path = os.path.join(folder_path, image_name)
                gray_img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)

                if gray_img is None:
                    continue

                faces.append(gray_img)
                labels.append(label)

                trained_count += 1

                # ---- TRAINING UI ----
                display = cv2.cvtColor(gray_img, cv2.COLOR_GRAY2BGR)

                cv2.putText(display,
                            "Training Face Recognition Model...",
                            (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.8, (0, 255, 0), 2)

                cv2.putText(display,
                            f"Employee ID: {label}",
                            (10, 65),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.7, (255, 255, 0), 2)

                cv2.putText(display,
                            f"Progress: {trained_count}/{total_images}",
                            (10, 100),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.7, (0, 255, 255), 2)

                cv2.imshow(window_name, display)
                cv2.waitKey(50)   # speed control

    recognizer.train(faces, np.array(labels))
    recognizer.save(model_path)

    # Final message
    final_screen = np.zeros((300, 500, 3), dtype=np.uint8)
    cv2.putText(final_screen,
                "Training Completed Successfully!",
                (20, 150),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.9, (0, 255, 0), 2)

    cv2.imshow(window_name, final_screen)
    cv2.waitKey(2000)

    cv2.destroyAllWindows()
    return True
