import base64, json, os, tempfile, threading, time
from collections import Counter
from pathlib import Path
import cv2
import numpy as np
from django.conf import settings
from django.http import JsonResponse, HttpResponseBadRequest
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
from django.http import StreamingHttpResponse
from .ai import detect_frame as run_frame_detection, get_model
from .models import DetectionSession

def home(request):
    # Public landing page: visually introduces AI object detection.
    return render(request, 'visiontrack/landing.html')

@login_required
def dashboard(request):
    return render(request, 'visiontrack/index.html')

def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('dashboard')
        messages.error(request, 'Invalid username or password.')
    return render(request, 'visiontrack/login.html')

def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        confirm = request.POST.get('confirm_password', '')
        if not username or not password:
            messages.error(request, 'Username and password are required.')
        elif len(password) < 8:
            messages.error(request, 'Use a password with at least 8 characters.')
        elif password != confirm:
            messages.error(request, 'Passwords do not match.')
        elif User.objects.filter(username=username).exists():
            messages.error(request, 'That username is already taken.')
        else:
            user = User.objects.create_user(username=username, email=email, password=password)
            login(request, user)
            return redirect('dashboard')
    return render(request, 'visiontrack/register.html')

def logout_view(request):
    logout(request)
    return redirect('login')

@login_required
@csrf_exempt
def detect_frame(request):
    if request.method != 'POST': return HttpResponseBadRequest('POST required')
    try:
        payload=json.loads(request.body.decode('utf-8'))
        raw=payload.get('image','')
        if ',' in raw: raw=raw.split(',',1)[1]
        data=base64.b64decode(raw)
        arr=np.frombuffer(data,dtype=np.uint8)
        frame=cv2.imdecode(arr,cv2.IMREAD_COLOR)
        if frame is None: return JsonResponse({'error':'Could not decode image'},status=400)
        detections=run_frame_detection(frame)
        return JsonResponse({'detections':detections,'count':len(detections),'persons':sum(d['label']=='person' for d in detections),'vehicles':sum(d['label'] in {'car','bus','truck','motorcycle','bicycle','train','boat'} for d in detections)})
    except Exception as exc:
        return JsonResponse({'error':str(exc)},status=500)

@login_required
@csrf_exempt
def process_image_view(request):
    if request.method != 'POST' or not request.FILES.get('image'):
        return JsonResponse({'error': 'POST an image file using the image field.'}, status=400)
    uploaded = request.FILES['image']
    if uploaded.size > 20 * 1024 * 1024:
        return JsonResponse({'error': 'Maximum image upload size is 20 MB.'}, status=413)
    allowed = {'.jpg', '.jpeg', '.png', '.bmp', '.webp'}
    if Path(uploaded.name).suffix.lower() not in allowed:
        return JsonResponse({'error': 'Choose a JPG, PNG, BMP, or WEBP image.'}, status=400)
    data = uploaded.read()
    frame = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        return JsonResponse({'error': 'Could not read this image file.'}, status=400)
    try:
        model = get_model()
        result = model.predict(frame, conf=0.35, verbose=False)[0]
        annotated = result.plot()
        results_dir = Path(settings.MEDIA_ROOT) / 'results'
        results_dir.mkdir(parents=True, exist_ok=True)
        output_path = results_dir / ('image_' + str(int(time.time() * 1000)) + '.jpg')
        if not cv2.imwrite(str(output_path), annotated):
            return JsonResponse({'error': 'Could not save processed image.'}, status=500)
        counts = Counter()
        if result.boxes is not None:
            for cls in result.boxes.cls.int().cpu().tolist():
                counts[result.names.get(int(cls), str(cls))] += 1
        result_url = settings.MEDIA_URL + 'results/' + output_path.name
        DetectionSession.objects.create(user=request.user, source='Uploaded image: ' + Path(uploaded.name).name, total_objects=sum(counts.values()), summary=dict(counts), result_image=result_url)
        return JsonResponse({'result_image': result_url,
                             'counts': dict(counts), 'total_detections': sum(counts.values())})
    except Exception as exc:
        return JsonResponse({'error': f'Image processing failed: {exc}'}, status=500)

@login_required


def process_video_view(request):
    if request.method != 'POST' or not request.FILES.get('video'):
        return JsonResponse({'error': 'Please upload a video.'}, status=400)

    uploaded = request.FILES['video']

    if uploaded.size > 250 * 1024 * 1024:
        return JsonResponse({'error': 'Maximum upload size is 250 MB.'}, status=413)

    input_dir = Path(settings.MEDIA_ROOT) / 'uploads'
    output_dir = Path(settings.MEDIA_ROOT) / 'results'
    input_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    input_path = input_dir / Path(uploaded.name).name
    output_path = output_dir / ('processed_' + input_path.stem + '.mp4')

    with open(input_path, 'wb+') as destination:
        for chunk in uploaded.chunks():
            destination.write(chunk)

    cap = cv2.VideoCapture(str(input_path))

    if not cap.isOpened():
        return JsonResponse({'error': 'Could not open uploaded video.'}, status=400)

    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 640)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 480)

    writer = cv2.VideoWriter(
        str(output_path),
        cv2.VideoWriter_fourcc(*'mp4v'),
        fps,
        (width, height)
    )

    unique_objects = {}
    frame_count = 0

    try:
        model = get_model()

        while True:
            ok, frame = cap.read()
            if not ok:
                break

            result = model.track(
                frame,
                persist=True,
                tracker='bytetrack.yaml',
                conf=0.35,
                verbose=False
            )[0]

            writer.write(result.plot())
            frame_count += 1

            if result.boxes is not None and result.boxes.id is not None:
                track_ids = result.boxes.id.int().cpu().tolist()
                classes = result.boxes.cls.int().cpu().tolist()

                for track_id, cls in zip(track_ids, classes):
                    unique_objects[track_id] = result.names[int(cls)]

    except Exception as exc:
        return JsonResponse(
            {'error': f'Video processing failed: {exc}'},
            status=500
        )

    finally:
        cap.release()
        writer.release()

    counts = Counter(unique_objects.values())

    try:
        session = DetectionSession.objects.create(
            user=request.user,
            source='Uploaded video: ' + Path(uploaded.name).name,
            total_objects=sum(counts.values()),
            summary=dict(counts),
            result_video='/media/results/' + output_path.name
        )

        return JsonResponse({
            'session_id': session.pk,
            'frames_processed': frame_count,
            'counts': dict(counts),
            'total_detections': sum(counts.values()),
            'result_video': session.result_video
        })

    except Exception as exc:
        return JsonResponse({'error': str(exc)}, status=500)

@login_required
@csrf_exempt
def log_live_session(request):
    if request.method != 'POST':
        return HttpResponseBadRequest('POST required')
    DetectionSession.objects.create(user=request.user, source='Live camera session started', summary={'status': 'Started'})
    return JsonResponse({'ok': True})

@login_required
def history_view(request):
    sessions = DetectionSession.objects.filter(user=request.user).order_by('-started_at')[:100]
    total_sessions = DetectionSession.objects.filter(user=request.user).count()
    total_detections = sum(item.total_objects for item in sessions)
    return render(request, 'visiontrack/history.html', {
        'sessions': sessions, 'total_sessions': total_sessions,
        'total_detections': total_detections,
    })

# Single-source CCTV demo state. For production, use authenticated per-user camera sessions.
_cctv_lock = threading.Lock()
_cctv_state = {"url": None, "running": False, "jpeg": None, "counts": {"count": 0, "persons": 0, "vehicles": 0}, "error": ""}

def _cctv_worker(url):
    cap = cv2.VideoCapture(url)
    if not cap.isOpened():
        with _cctv_lock:
            _cctv_state.update(running=False, error='Could not open CCTV stream. Check URL/network/credentials.')
        return
    try:
        model = get_model()
        while True:
            with _cctv_lock:
                if not _cctv_state['running'] or _cctv_state['url'] != url: break
            ok, frame = cap.read()
            if not ok:
                time.sleep(0.2); continue
            result = model.track(frame, persist=True, tracker='bytetrack.yaml', conf=0.35, verbose=False)[0]
            annotated = result.plot()
            count = persons = vehicles = 0
            if result.boxes is not None:
                classes = result.boxes.cls.int().cpu().tolist()
                count = len(classes)
                persons = sum(result.names.get(int(c), '') == 'person' for c in classes)
                vehicles = sum(result.names.get(int(c), '') in {'car','bus','truck','motorcycle','bicycle','train','boat'} for c in classes)
            ok_jpg, jpg = cv2.imencode('.jpg', annotated)
            if ok_jpg:
                with _cctv_lock:
                    _cctv_state['jpeg'] = jpg.tobytes()
                    _cctv_state['counts'] = {'count': count, 'persons': persons, 'vehicles': vehicles}
            time.sleep(0.05)
    except Exception as exc:
        with _cctv_lock: _cctv_state['error'] = str(exc)
    finally:
        cap.release()
        with _cctv_lock: _cctv_state['running'] = False

@login_required
@csrf_exempt
def start_cctv(request):
    if request.method != 'POST': return HttpResponseBadRequest('POST required')
    try: url = json.loads(request.body.decode('utf-8')).get('url', '').strip()
    except Exception: url = ''
    if not url: return JsonResponse({'error':'CCTV URL is required.'}, status=400)
    with _cctv_lock:
        _cctv_state.update(url=url, running=True, jpeg=None, error='', counts={'count':0,'persons':0,'vehicles':0})
    DetectionSession.objects.create(user=request.user, source='CCTV session started', summary={'status': 'Started'})
    threading.Thread(target=_cctv_worker, args=(url,), daemon=True).start()
    return JsonResponse({'ok':True, 'message':'CCTV processing started. If the stream is inaccessible, check server network access and camera URL.'})

@login_required
def cctv_status(request):
    with _cctv_lock: return JsonResponse({'running':_cctv_state['running'], 'error':_cctv_state['error'], **_cctv_state['counts']})

@login_required
def cctv_stream(request):
    def frames():
        while True:
            with _cctv_lock:
                jpg = _cctv_state['jpeg']; running = _cctv_state['running']
            if jpg: yield b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + jpg + b'\r\n'
            elif not running: break
            time.sleep(0.08)
    return StreamingHttpResponse(frames(), content_type='multipart/x-mixed-replace; boundary=frame')

@login_required
@csrf_exempt
def stop_cctv(request):
    with _cctv_lock: _cctv_state['running'] = False
    return JsonResponse({'ok': True, 'message': 'CCTV processing stopped.'})
