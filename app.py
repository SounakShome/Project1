from flask import Flask, request, render_template, redirect, url_for, send_from_directory
import cv2
import pytesseract
import pymongo
from datetime import datetime
import os
from flask_socketio import SocketIO, emit
import threading

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'static/uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

socketio = SocketIO(app)

# MongoDB
client = pymongo.MongoClient("mongodb://localhost:27017/")
db = client['license_plates']
collection = db['detections']

# Tesseract path (adjust if needed)
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

# Load Haar cascade for plates
plate_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_russian_plate_number.xml')

# Function to detect plates in frame
def detect_plate(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    plates = plate_cascade.detectMultiScale(gray, 1.1, 4)
    detected_texts = []
    for (x, y, w, h) in plates:
        plate_img = frame[y:y+h, x:x+w]
        text = pytesseract.image_to_string(plate_img, config='--psm 8')
        text = ''.join(e for e in text if e.isalnum())
        if text:
            detected_texts.append(text)
    return detected_texts

# Route for home
@app.route('/')
def home():
    return render_template('index.html')

# Route for upload
@app.route('/upload', methods=['POST'])
def upload():
    if 'video' not in request.files:
        return redirect(request.url)
    file = request.files['video']
    if file.filename == '':
        return redirect(request.url)
    if file:
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
        file.save(filepath)
        return redirect(url_for('process', video=file.filename))

# Route for processing page
@app.route('/process')
def process():
    video = request.args.get('video')
    return render_template('process.html', video=video)

# Route to serve uploaded videos
@app.route('/video/<filename>')
def video(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@socketio.on('start_processing')
def handle_start_processing(data):
    video = data['video']
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], video)
    threading.Thread(target=process_video, args=(filepath,)).start()

# Function to process video
def process_video(filepath):
    cap = cv2.VideoCapture(filepath)
    frame_count = 0
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break
        frame_count += 1
        if frame_count % 30 == 0:  # every 30 frames
            plates = detect_plate(frame)
            for plate in plates:
                # Emit to client
                socketio.emit('plate_detected', {'plate': plate, 'timestamp': str(datetime.now())})
                # Save to DB
                collection.insert_one({
                    'plate': plate,
                    'timestamp': datetime.now(),
                    'video': filepath
                })
    cap.release()
    socketio.emit('processing_complete')

if __name__ == '__main__':
    socketio.run(app, debug=True)