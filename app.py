import os
import cv2
import pytesseract
import pymongo
from datetime import datetime
from flask import Flask, request, render_template, redirect, url_for, send_from_directory
from flask_socketio import SocketIO, emit
from dotenv import load_dotenv
import mimetypes # <--- IMPORT THIS

# Load environment variables from .env file
load_dotenv()

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'static/uploads'
# Use environment variable for secret key, or a default for development
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'a_very_secret_key_fallback')

# Ensure the upload folder exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

socketio = SocketIO(app)

# --- Database Setup ---
# Get MongoDB URI from environment variable, with a fallback
MONGO_URI = os.environ.get("MONGODB_URI", "mongodb://localhost:27017/")
try:
    client = pymongo.MongoClient(MONGO_URI)
    db = client['license_plates']
    collection = db['detections']
    # Test connection
    client.server_info()
    print(f"Successfully connected to MongoDB at {MONGO_URI.split('@')[-1]}")
except pymongo.errors.ConnectionFailure as e:
    print(f"Error: Could not connect to MongoDB at {MONGO_URI}")
    print("Please ensure MongoDB is running and the MONGODB_URI environment variable is set correctly.")
    print(f"Details: {e}")
    # In a real app, you might exit or handle this more gracefully
    db = None
    collection = None

# --- Tesseract & OpenCV Setup ---
# IMPORTANT: Tesseract-OCR must be installed on the system and added to the system's PATH.
# We no longer use a hardcoded path in the code.
# On Ubuntu: sudo apt-get install tesseract-ocr
# On macOS: brew install tesseract
# On Windows: Install from the official installer and ensure you check "Add to PATH".

# --- NEW: HARDCODED FALLBACK FOR TESSERACT ---
# If the PATH is not being picked up by VS Code, this will force Python to find it.
# Make sure this path is correct for your system.
if os.name == 'nt': # Check if running on Windows
    tesseract_path = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
    if os.path.exists(tesseract_path):
        pytesseract.pytesseract.tesseract_cmd = tesseract_path
    else:
        print(f"Warning: Tesseract path not found at {tesseract_path}")
        print("Please ensure Tesseract is installed at that location or update the path in app.py")
# --- END NEW FALLBACK ---


# Load Haar cascade for plates
try:
    plate_cascade_path = os.path.join(cv2.data.haarcascades, 'haarcascade_russian_plate_number.xml')
    if not os.path.exists(plate_cascade_path):
        raise FileNotFoundError(f"Haar cascade file not found at {plate_cascade_path}")
    plate_cascade = cv2.CascadeClassifier(plate_cascade_path)
except Exception as e:
    print(f"Error loading Haar cascade: {e}")
    print("Please ensure OpenCV is installed correctly.")
    plate_cascade = None

# --- Helper Function ---
def detect_plate(frame):
    """Detects license plates in a single frame."""
    if plate_cascade is None:
        return []
        
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    plates = plate_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4)
    detected_texts = []
    
    for (x, y, w, h) in plates:
        # Add some padding
        y_pad = int(h * 0.1)
        x_pad = int(w * 0.1)
        
        plate_img = frame[max(0, y - y_pad):min(frame.shape[0], y + h + y_pad), 
                          max(0, x - x_pad):min(frame.shape[1], x + w + x_pad)]
        
        try:
            # Use Tesseract to find text
            text = pytesseract.image_to_string(plate_img, config='--psm 8 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789')
            text = ''.join(e for e in text if e.isalnum()) # Clean text
            if text and len(text) > 3: # Basic filter for noise
                detected_texts.append(text)
        # REMOVED the TesseractNotFoundError from here to stop spam. We will check once.
        except Exception as e:
            print(f"Error during OCR: {e}")
            
    return detected_texts

# --- Background Video Processing ---
def process_video(filepath, sid):
    """
    Processes the video in a background thread and emits updates via SocketIO.
    'sid' is the session ID of the client that started the process.
    """
    # --- NEW: Check for Tesseract at the start ---
    try:
        pytesseract.get_tesseract_version()
        print("Tesseract executable found.")
    except pytesseract.TesseractNotFoundError:
        print("CRITICAL: 'tesseract' command not found in system PATH. Stopping processing.")
        # Send error to the client's web browser
        socketio.emit('processing_error', {
            'error': "Tesseract OCR not found. Please install it and add to your system's PATH."
        }, to=sid)
        return # Stop the function immediately
    # --- END NEW CHECK ---

    try:
        cap = cv2.VideoCapture(filepath)
        if not cap.isOpened():
            raise IOError(f"Cannot open video file {filepath}")

        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        frame_count = 0
        detected_plates_cache = set() # To avoid spamming duplicates

        # Process every 15 frames to balance speed and accuracy
        PROCESS_EVERY_N_FRAMES = 15 

        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
            
            frame_count += 1
            
            if frame_count % PROCESS_EVERY_N_FRAMES == 0:
                plates = detect_plate(frame)
                timestamp_msec = cap.get(cv2.CAP_PROP_POS_MSEC)
                
                for plate in plates:
                    if plate not in detected_plates_cache:
                        detected_plates_cache.add(plate)
                        detection_time = datetime.now()
                        
                        # 1. Emit to client
                        socketio.emit('plate_detected', {
                            'plate': plate, 
                            'timestamp_msec': timestamp_msec
                        }, to=sid)
                        
                        # 2. Save to DB (if db is connected)
                        if collection is not None:
                            collection.insert_one({
                                'plate': plate,
                                'detection_timestamp': detection_time,
                                'video_timestamp_msec': timestamp_msec,
                                'video_filename': os.path.basename(filepath)
                            })
                
                # Emit status update
                socketio.emit('processing_status', {
                    'frame': frame_count, 
                    'total_frames': total_frames
                }, to=sid)
        
        cap.release()
        socketio.emit('processing_complete', to=sid)

    except Exception as e:
        print(f"Error during video processing: {e}")
        socketio.emit('processing_error', {'error': str(e)}, to=sid)


# --- Flask Routes ---
@app.route('/')
def home():
    """Serves the main upload page."""
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload():
    """Handles video file uploads."""
    if 'video' not in request.files:
        return redirect(request.url)
    
    file = request.files['video']
    if file.filename == '':
        return redirect(request.url)
    
    if file:
        try:
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
            file.save(filepath)
            # Redirect to the processing page, passing the filename
            return redirect(url_for('process', video=file.filename))
        except Exception as e:
            print(f"Error saving file: {e}")
            return "Error saving file.", 500

@app.route('/process')
def process():
    """Serves the page that shows processing progress."""
    video = request.args.get('video')
    if not video:
        return redirect(url_for('home'))
    return render_template('process.html', video=video)

@app.route('/video/<filename>')
def video(filename):
    """Serves the uploaded video file to the <video> tag."""
    # --- UPDATED: Dynamically guess MIME type ---
    # This is more robust than hardcoding 'video/mp4'
    mimetype, _ = mimetypes.guess_type(filename)
    if not mimetype:
        mimetype = 'application/octet-stream' # Fallback
        
    return send_from_directory(app.config['UPLOAD_FOLDER'], 
                             filename, 
                             mimetype=mimetype,
                             as_attachment=False)

# --- SocketIO Events ---
@socketio.on('connect')
def handle_connect():
    print(f"Client connected: {request.sid}")

@socketio.on('disconnect')
def handle_disconnect():
    print(f"Client disconnected: {request.sid}")

@socketio.on('start_processing')
def handle_start_processing(data):
    """Client clicked 'Start' button."""
    video_filename = data.get('video')
    if not video_filename:
        return

    filepath = os.path.join(app.config['UPLOAD_FOLDER'], video_filename)
    
    if not os.path.exists(filepath):
        emit('processing_error', {'error': 'Video file not found on server.'})
        return

    print(f"Starting processing for {video_filename} for client {request.sid}")
    # Start the processing in a background task managed by SocketIO
    socketio.start_background_task(target=process_video, filepath=filepath, sid=request.sid)


if __name__ == '__main__':
    print("Starting Flask-SocketIO server...")
    # --- TYPO FIX HERE ---
    print("Access at http://127.0.0.1:5000") # Typo was 120.0.0.1
    # --- END TYPO FIX ---
    # Using eventlet is recommended for production
    # 'pip install eventlet'
    # For development, this is fine:
    socketio.run(app, debug=True, allow_unsafe_werkzeug=True)




