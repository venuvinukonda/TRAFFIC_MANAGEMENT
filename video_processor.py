"""
Video processing utilities for traffic control system
"""
import cv2
import numpy as np
import threading
import queue
import time
import base64
from typing import Dict, List, Tuple
from .vehicle_detection import detect_vehicles

class VideoProcessor:
    def __init__(self, socket=None):
        self.socket = socket
        self.processing = False
        self.frame_queues: Dict[str, queue.Queue] = {}
        self.threads: Dict[str, threading.Thread] = {}
        self.vehicle_counts: Dict[str, int] = {}
        self.last_emit = 0
        self.emit_interval = 1.0  # Emit metrics every second

    def start_video_processing(self, video_paths: Dict[str, str]):
        """Start processing videos from multiple cameras"""
        self.processing = True
        self.frame_queues = {direction: queue.Queue(maxsize=30) for direction in video_paths.keys()}
        
        # Start a thread for each video
        for direction, path in video_paths.items():
            self.vehicle_counts[direction] = 0
            thread = threading.Thread(
                target=self._process_video,
                args=(direction, path),
                daemon=True
            )
            self.threads[direction] = thread
            thread.start()

    def stop_video_processing(self):
        """Stop all video processing"""
        self.processing = False
        # Wait for all threads to finish
        for thread in self.threads.values():
            if thread.is_alive():
                thread.join()
        self.threads.clear()
        self.frame_queues.clear()
        self.vehicle_counts.clear()

    def _process_video(self, direction: str, video_path: str):
        """Process video from a single camera"""
        cap = cv2.VideoCapture(video_path)
        
        try:
            while self.processing and cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break

                # Skip frames if queue is full
                if self.frame_queues[direction].full():
                    self.frame_queues[direction].get()

                # Detect vehicles in frame
                from backend.utils.vehicle_detection import detect_vehicles
                count = detect_vehicles(frame)
                self.vehicle_counts[direction] = count

                # Add frame to queue
                self.frame_queues[direction].put(frame)

                # Emit metrics at intervals
                current_time = time.time()
                if current_time - self.last_emit >= self.emit_interval and self.socket:
                    total_count = sum(self.vehicle_counts.values())
                    avg_wait_time = self._calculate_wait_time(total_count)
                    
                    self.socket.emit('metrics_update', {
                        'vehicleCount': total_count,
                        'waitTime': avg_wait_time,
                        'directionCounts': self.vehicle_counts
                    }, broadcast=True)
                    
                    self.last_emit = current_time

                # Add small delay to prevent CPU overload
                time.sleep(0.01)

        except Exception as e:
            if self.socket:
                self.socket.emit('processing_error', {
                    'direction': direction,
                    'message': str(e)
                })
        finally:
            cap.release()

    def process_camera_frame(self, frame_data: str) -> Tuple[int, float]:
        """Process a single frame from live camera"""
        try:
            # Decode base64 image
            import base64
            if ',' in frame_data:
                frame_data = frame_data.split(',')[1]
                
            nparr = np.frombuffer(base64.b64decode(frame_data), np.uint8)
            frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            
            if frame is None:
                raise ValueError("Failed to decode image")
            
            # Detect vehicles
            from backend.utils.vehicle_detection import detect_vehicles
            count = detect_vehicles(frame)
            wait_time = self._calculate_wait_time(count)
            
            return count, wait_time
            
        except Exception as e:
            raise RuntimeError(f"Error processing camera frame: {str(e)}")

    def _calculate_wait_time(self, vehicle_count: int) -> float:
        """Calculate average wait time based on vehicle count"""
        # Simple calculation - can be replaced with more sophisticated logic
        base_wait = 5.0  # Base wait time in seconds
        wait_per_vehicle = 2.0  # Additional seconds per vehicle
        return base_wait + (vehicle_count * wait_per_vehicle)