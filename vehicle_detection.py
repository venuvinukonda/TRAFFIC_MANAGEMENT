"""
Vehicle detection and counting using OpenCV
"""
import cv2
import numpy as np

def detect_vehicles(frame):
    """
    Detect vehicles in frame using background subtraction and contour detection.
    More advanced methods like YOLO could be integrated here.
    """
    # Convert to grayscale
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    
    # Apply Gaussian blur to reduce noise
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    
    # Adaptive thresholding for better object detection
    thresh = cv2.adaptiveThreshold(
        blurred, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV, 11, 2
    )
    
    # Morphological operations to remove noise and fill holes
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3,3))
    thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
    thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)
    
    # Find contours
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    # Filter contours by area and shape to identify vehicles
    min_area = 500  # Minimum contour area to be considered a vehicle
    max_area = 5000  # Maximum contour area
    vehicle_count = 0
    
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if min_area < area < max_area:
            # Check if the contour has a reasonable aspect ratio for a vehicle
            x,y,w,h = cv2.boundingRect(cnt)
            aspect_ratio = float(w)/h
            if 0.5 < aspect_ratio < 2.0:  # Most vehicles are roughly this shape
                vehicle_count += 1
                
    return vehicle_count

# Example usage
if __name__ == "__main__":
    cap = cv2.VideoCapture(0)
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        count = detect_vehicles(frame)
        cv2.putText(frame, f'Vehicles: {count}', (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0,255,0), 2)
        cv2.imshow('Vehicle Detection', frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    cap.release()
    cv2.destroyAllWindows()
