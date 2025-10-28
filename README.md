License Plate Detection System

An end-to-end web application for an entry-exit system using real-time license plate detection from uploaded videos.

This application uses Flask, SocketIO, OpenCV, and Tesseract.

Features

Modern UI: Clean and responsive video upload and processing interface built with Tailwind CSS.

Video Upload: Users can upload video files (MP4, AVI, etc.).

Real-time Processing: The processing page shows a live progress bar and status updates (e.g., "Processing frame 500 / 3000").

Real-time Detection Log: Detected license plates and their video timestamps appear in a log instantly, without waiting for the whole video to finish.

Plate Detection: Uses OpenCV's Haar cascades to find plates.

Text Recognition (OCR): Uses Tesseract to extract text from the detected plates.

Database Storage: Stores all detected plates, detection time, and video timestamp in a MongoDB database.

Robust Configuration: Uses environment variables (.env file) for configuration (MongoDB URI, Secret Key), so no hardcoded paths.

Prerequisites

Python 3.10+

MongoDB: A running MongoDB instance (local or on Atlas).

Tesseract OCR: This is the most important dependency.

You must install Tesseract on your system.

You MUST add Tesseract to your system's PATH environment variable so pytesseract can find it.

Windows: Use the official installer (ensure you check "Add to PATH" during installation).

macOS: brew install tesseract

Ubuntu/Debian: sudo apt-get update && sudo apt-get install tesseract-ocr

Installation

Clone the repository:

git clone <your-repo-url>
cd <your-repo-name>


Create a virtual environment:

python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate


Install dependencies:

pip install -r requirements.txt


Create your environment file:

Rename .env.example to .env.

Edit the .env file with your settings:

# Your MongoDB connection string
MONGODB_URI="mongodb://localhost:27017/"

# A random string for Flask/SocketIO sessions
SECRET_KEY="change-this-to-a-random-secret-key"


Running the Application

Ensure prerequisites are running:

Make sure your mongod service is active.

Verify Tesseract is in your PATH by opening a new terminal and typing tesseract --version. If it shows the version, you are good to go.

Run the Flask app:

python app.py


Open the application in your browser:
Go to http://127.0.0.1:5000/

Upload a video file, you will be redirected to the processing page. Click "Start Processing" to begin the detection.

Database

Detected plates are stored in the MongoDB database specified in your MONGODB_URI.

Database: license_plates

Collection: detections

Each document has the following structure:

{
  "_id": "...",
  "plate": "MH12AB1234",
  "detection_timestamp": "2025-10-28T17:30:00.123Z",
  "video_timestamp_msec": 12345.67,
  "video_filename": "test_video.mp4"
}


Notes

The Haar cascade used is haarcascade_russian_plate_number.xml. This is optimized for Russian plates. For other regions (e.g., US, Europe), you may get better results with a different cascade or a more advanced model (like YOLO + Tesseract, or an end-to-end model like EasyOCR).

Processing skips frames for efficiency. You can adjust PROCESS_EVERY_N_FRAMES in app.py to trade speed for accuracy.