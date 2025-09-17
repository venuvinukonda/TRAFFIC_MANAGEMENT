"""
Backend Application Entry Point for Traffic Control System
"""
import os
import sys

# Add the project root to Python path before any local imports
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.append(project_root)

# Import all required packages
import cv2
import numpy as np
import base64
import eventlet
from flask import Flask, request, jsonify, send_from_directory, session
from flask_cors import CORS
from flask_socketio import SocketIO, emit
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename

# Import local modules - these imports must come after adding project_root to sys.path
from backend.models import db, User
from backend.utils.video_processor import VideoProcessor

# Configure upload paths
UPLOAD_FOLDER = 'uploads/videos'
ALLOWED_EXTENSIONS = {'mp4', 'avi', 'mov'}

# Configure application paths
static_folder = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'frontend'))
upload_folder = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', UPLOAD_FOLDER))
os.makedirs(upload_folder, exist_ok=True)

# Initialize Flask and its extensions
app = Flask(__name__, static_folder=static_folder)
app.config['SECRET_KEY'] = 'your-secret-key-here'  # Change this in production
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///traffic_control.db'
app.config['UPLOAD_FOLDER'] = upload_folder

CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*")

# Initialize Flask extensions
db.init_app(app)

# Initialize video processor
video_processor = VideoProcessor(socketio)

# Initialize login manager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

app = Flask(__name__, static_folder=static_folder)
app.config['SECRET_KEY'] = 'your-secret-key-here'  # Change this in production
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///traffic_control.db'
app.config['UPLOAD_FOLDER'] = upload_folder

CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*")

# Initialize login manager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Global state
current_light = "red"
vehicle_count = 0
wait_time = 0

# Initialize video processor after socketio is created
video_processor = VideoProcessor(socketio)

# Authentication routes
@app.route('/auth/register', methods=['POST'])
def register():
    data = request.json
    if User.query.filter_by(email=data['email']).first():
        return jsonify({'message': 'Email already registered'}), 400
    
    user = User(name=data['name'], email=data['email'])
    user.set_password(data['password'])
    db.session.add(user)
    db.session.commit()
    return jsonify({'message': 'Registration successful'})

@app.route('/auth/login', methods=['POST'])
def login():
    data = request.json
    user = User.query.filter_by(email=data['email']).first()
    if user and user.check_password(data['password']):
        login_user(user)
        return jsonify({'user': {'id': user.id, 'name': user.name, 'email': user.email}})
    return jsonify({'message': 'Invalid credentials'}), 401

@app.route('/auth/logout', methods=['POST'])
@login_required
def logout():
    logout_user()
    return jsonify({'message': 'Logged out successfully'})

# Video upload handling
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/upload/video', methods=['POST'])
@login_required
def upload_video():
    uploaded_files = {}
    
    for direction in ['north', 'south', 'east', 'west']:
        if direction in request.files:
            file = request.files[direction]
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(f"{direction}_{file.filename}")
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                # Convert to absolute path
                abs_filepath = os.path.abspath(filepath)
                uploaded_files[direction] = abs_filepath
    
    if not uploaded_files:
        return jsonify({'error': 'No valid video files uploaded'}), 400
        
    # Log the paths for debugging
    print("Uploaded files:", uploaded_files)
    return jsonify({
        'message': 'Videos uploaded successfully',
        'files': uploaded_files
    })

# Serve frontend files
@app.route('/')
def serve_index():
    return send_from_directory(static_folder, 'login.html')

@app.route('/<path:path>')
def serve_static(path):
    try:
        return send_from_directory(static_folder, path)
    except Exception as e:
        return f"Error: {str(e)}", 404

# Manual traffic light control endpoint
@app.route('/manual/control', methods=['POST'])
def manual_control():
    try:
        data = request.json
        if not data or 'light' not in data:
            return jsonify({'error': 'Invalid request data'}), 400
        return jsonify({'status': 'success', 'light': data.get('light')})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# AI Automated vehicle detection endpoint
@app.route('/ai/detect', methods=['POST'])
def ai_detect():
    # TODO: Receive video frame, run vehicle detection
    return jsonify({'vehicleCount': 0, 'status': 'pending'})

# RL model training endpoint
@app.route('/ai/train', methods=['POST'])
def ai_train():
    # TODO: Train RL model with provided data
    return jsonify({'status': 'training_started'})

# Data metrics endpoint
@app.route('/data/metrics', methods=['GET'])
def data_metrics():
    # TODO: Return traffic metrics for visualization
    return jsonify({'vehicleCount': 0, 'avgWaitTime': 0})

# WebSocket event handlers
@socketio.on('connect')
def handle_connect():
    emit('status', {'light': current_light, 'vehicleCount': vehicle_count, 'waitTime': wait_time})

@socketio.on('change_light')
def handle_light_change(data):
    global current_light
    current_light = data['light']
    emit('light_changed', {'light': current_light}, broadcast=True)

@socketio.on('video_frame')
def handle_video_frame(data):
    global vehicle_count, wait_time
    try:
        if not data or 'frame' not in data:
            print("No frame data received")
            return
            
        encoded_data = data['frame']
        count, wait = video_processor.process_camera_frame(encoded_data)
        vehicle_count = count
        wait_time = wait
        
        # Emit updated metrics
        emit('metrics_update', {
            'vehicleCount': vehicle_count,
            'waitTime': wait_time
        }, broadcast=True)
    except Exception as e:
        print(f"Error processing video frame: {str(e)}")
        emit('processing_error', {'message': str(e)})

@socketio.on('start_video_processing')
def handle_start_video_processing(data):
    try:
        print("Received video processing request:", data)
        if not data or 'files' not in data:
            raise ValueError("No video files specified")
        
        video_paths = data.get('files', {})
        print("Video paths:", video_paths)
        if not video_paths:
            raise ValueError("No video files provided")
        
        # Verify file paths exist
        for direction, path in video_paths.items():
            if not os.path.exists(path):
                raise ValueError(f"Video file for {direction} does not exist: {path}")
        
        video_processor.stop_video_processing()  # Stop any existing processing
        video_processor.start_video_processing(video_paths)
        print("Video processing started successfully")
        emit('processing_started', {'message': 'Video processing started'})
    except Exception as e:
        print("Error in video processing:", str(e))
        emit('processing_error', {'message': str(e)})

if __name__ == '__main__':
    socketio.run(app, debug=True)
