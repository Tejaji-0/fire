"""
Run the wildfire prediction API server.

Usage:
    python src/run.py
    
Or with uvicorn directly:
    uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
"""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def main():
    print("Starting Wildfire Prediction API...")
    print("Paper metrics: AP=0.623, P@85%R=73.3%, R=85%, threshold=0.00785")
    subprocess.run([
        sys.executable, "-m", "uvicorn", "api.main:app",
        "--host", "0.0.0.0", "--port", "8000"
    ], cwd=ROOT)

if __name__ == "__main__":
    main()
