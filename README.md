# License Plate Detection System

An end-to-end web application for entry-exit system using license plate detection from uploaded videos.

## Features

- Upload video files
- Automatic license plate detection using OpenCV and Tesseract OCR
- Store detected plates in MongoDB with timestamps

## Prerequisites

- Python 3.11+
- MongoDB (running on localhost:27017)
- Tesseract OCR installed (https://github.com/UB-Mannheim/tesseract/wiki)

## Installation

1. Clone or download the project.
2. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
3. Ensure MongoDB is running.
4. Install Tesseract OCR and update the path in `app.py` if necessary.

## Running the Application

Run the Flask app:
```
python app.py
```

Open http://127.0.0.1:5000/ in your browser.

Upload a video file, and the system will process it for license plates.

## Database

Detected plates are stored in MongoDB database 'license_plates', collection 'detections'.

Each document contains:
- plate: detected license plate text
- timestamp: detection time
- video: path to the uploaded video

## Notes

- The Haar cascade used is for Russian plates; for other regions, you may need different cascades or models.
- Processing every 30th frame for efficiency; adjust as needed.
- For production, consider using a more robust plate detection model.