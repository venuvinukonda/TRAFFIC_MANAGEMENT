import os
import sys

# Add the project root to Python path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.append(project_root)

print("Project root:", project_root)
print("Python path:", sys.path)

try:
    from backend.utils import VideoProcessor
    print("Successfully imported VideoProcessor")
except Exception as e:
    print("Error importing VideoProcessor:", str(e))