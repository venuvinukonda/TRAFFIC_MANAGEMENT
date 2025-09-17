"""
Launch script for Traffic Control Application
"""
import os
import sys

# Add the current directory to Python path
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(current_dir)

# Set working directory
os.chdir(current_dir)

# Import application and database
from backend.app import app, socketio
from backend.models import db

# Create database tables
print("Initializing database...")
db.init_app(app)
with app.app_context():
    print("Creating database tables...")
    db.create_all()
    print("Database tables created successfully!")

if __name__ == '__main__':
    print("Starting Traffic Control Application...")
    print("Visit http://localhost:5000 in your web browser")
    
    try:
        socketio.run(app, debug=True, host='0.0.0.0', port=5000)
    except Exception as e:
        print(f"Error starting server: {str(e)}")
        sys.exit(1)