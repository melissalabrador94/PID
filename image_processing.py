import cv2
import numpy as np

def preprocess_frame(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 1)
    edges = cv2.Canny(blur, 50, 150)
    return edges


def detect_lines(edges):
    # Probabilistic Hough transform
    lines = cv2.HoughLines(edges, 1, np.pi / 180, threshold=120)
    return lines


def draw_lines(frame, lines):
    if lines is None:
        return frame

    frame_copy = frame.copy()
    for line in lines:
        rho, theta = line[0]

        # Convertir coordenadas polares a cartesianas
        a = np.cos(theta)
        b = np.sin(theta)
        x0 = a * rho
        y0 = b * rho

        x1 = int(x0 + 1000 * (-b))
        y1 = int(y0 + 1000 * (a))
        x2 = int(x0 - 1000 * (-b))
        y2 = int(y0 - 1000 * (a))

        cv2.line(frame_copy, (x1, y1), (x2, y2), (0, 255, 0), 2)

    return frame_copy
