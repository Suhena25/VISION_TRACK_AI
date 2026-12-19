VISIONTRACK AI — INSTALLATION AND TROUBLESHOOTING
================================================
Features: Django login/register, dashboard, image upload, video upload,
YOLO bounding boxes and confidence labels, live camera detection, CCTV/IP
stream detection, and detection history.

RECOMMENDED WINDOWS SETUP
1. Install Python 3.11 (64-bit) from https://www.python.org/downloads/release/python-3119/
   During setup, enable “Add python.exe to PATH”.
2. Extract this ZIP to a normal folder, e.g. C:\VisionTrackAI.
3. Open that folder in VS Code. Choose Terminal > New Terminal.
   Confirm the terminal is inside the folder containing manage.py and requirements.txt.
4. Create and activate an environment:
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   If PowerShell blocks activation, use: .\.venv\Scripts\python.exe -m pip ...
5. Install packages using Python's pip module (avoids “pip not recognized”):
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
6. Create the database and start the server:
   python manage.py migrate
   python manage.py runserver
7. Open http://127.0.0.1:8000/ and register an account.
.\venv\Scripts\python.exe manage.py runserver

venv = environment, Scripts = tools, python.exe = runs Python code, . refers current directory.

FIRST AI RUN
The first detection downloads the small YOLO11n model file (yolo11n.pt).
Keep the internet connection active until the download finishes. The first
prediction can take longer than later predictions. If the model download
fails, check internet access and rerun the same detection.

QUICK CHECKS (run in the same activated terminal)
  python --version
  python -m pip show Django ultralytics opencv-python torch
  python -c "import torch, cv2, ultralytics; print('torch',torch.__version__); print('opencv',cv2.__version__); print('ultralytics',ultralytics.__version__)"
  python manage.py check

IMPORTANT NOTES
- Use Python 3.11 for the best compatibility with the listed AI packages.
- Live camera access requires browser permission. If it fails, check Windows
  camera privacy settings and close other apps that may be using the camera.
- CCTV requires a supported RTSP/HTTP stream URL reachable from this computer.
  Use only cameras you are authorized to access. Some cameras require FFmpeg
  or vendor-specific stream settings; not every URL is an actual video stream.
- This is a local academic prototype. DEBUG is enabled for development; do not
  expose the Django development server to the public internet.
- AI accuracy depends on image quality, lighting, model classes and confidence.
- If any operation fails, keep the server terminal open and copy the final
  error lines. The website may show the same error in its status message.



“I use this command to start my Django development server and run my VisionTrack AI website locally. It uses Python from my virtual environment to execute the project. I can then open the website in my browser at http://127.0.0.1:8000/.”
Meaning of Each Part
1. .\venv\Scripts\python.exe — Runs Python from the project's virtual environment.
2. manage.py — Manages Django project commands.
3. runserver — Starts the Django development server.