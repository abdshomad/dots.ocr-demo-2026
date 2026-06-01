import os
import subprocess
import socket
import json
import asyncio
import io
import base64
import tempfile
import shutil
import uuid
from PIL import Image
from fastapi import FastAPI, Depends, HTTPException, status, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from jinja2 import Template
import uvicorn
import aiohttp

app = FastAPI()

WORKSPACE_PATH = "/workspace"

def load_env():
    # Read workspace .env file
    env_paths = [os.path.join(WORKSPACE_PATH, ".env"), "./.env"]
    for path in env_paths:
        if os.path.exists(path):
            with open(path, "r") as f:
                for line in f:
                    line = line.strip()
                    if "=" in line and not line.startswith("#"):
                        k, v = line.split("=", 1)
                        os.environ[k.strip()] = v.strip()
            break

# Load env variables at startup
load_env()

def check_auth(request: Request) -> bool:
    auth_token = request.cookies.get("auth_token")
    return auth_token == "demo-token"

def run_cmd(cmd):
    try:
        res = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=5)
        return res.stdout.strip(), res.stderr.strip()
    except Exception as e:
        return "", str(e)

def get_process_name(pid: int) -> str:
    try:
        with open(f"/proc/{pid}/comm", "r") as f:
            return f.read().strip()
    except Exception:
        try:
            res = subprocess.run(f"ps -p {pid} -o comm=", shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=2)
            return res.stdout.strip()
        except Exception:
            return ""

def make_human_readable_name(proc_name: str) -> str:
    proc_name_lower = proc_name.lower()
    if "rustdesk" in proc_name_lower:
        return "RustDesk Remote Desktop"
    if "xorg" in proc_name_lower:
        return "Xorg Graphics Server"
    if "vllm" in proc_name_lower:
        return "vLLM Inference Server"
    if "python" in proc_name_lower:
        return "Python Backend Engine"
    
    try:
        base = os.path.basename(proc_name)
        if base:
            return base
    except Exception:
        pass
    return proc_name

# Async helper to talk to Docker socket
async def restart_docker_container(container_name: str):
    try:
        connector = aiohttp.UnixConnector(path="/var/run/docker.sock")
        async with aiohttp.ClientSession(connector=connector) as session:
            url = f"http://localhost/containers/{container_name}/restart"
            async with session.post(url) as resp:
                return resp.status
    except Exception as e:
        print(f"Error restarting container {container_name}: {e}")
        return 500

async def stop_docker_container(container_name: str):
    try:
        connector = aiohttp.UnixConnector(path="/var/run/docker.sock")
        async with aiohttp.ClientSession(connector=connector) as session:
            url = f"http://localhost/containers/{container_name}/stop"
            async with session.post(url) as resp:
                return resp.status
    except Exception as e:
        print(f"Error stopping container {container_name}: {e}")
        return 500

async def get_matching_containers(prefix: str):
    try:
        connector = aiohttp.UnixConnector(path="/var/run/docker.sock")
        async with aiohttp.ClientSession(connector=connector) as session:
            url = "http://localhost/containers/json?all=true"
            async with session.get(url) as resp:
                if resp.status == 200:
                    containers = await resp.json()
                    matching = []
                    for c in containers:
                        for name in c.get("Names", []):
                            clean_name = name.lstrip("/")
                            if prefix in clean_name:
                                matching.append(clean_name)
                    return matching
    except Exception as e:
        print(f"Error getting matching containers for {prefix}: {e}")
    return []

def get_gpu_info():
    # Query GPUs info
    stdout, _ = run_cmd("nvidia-smi --query-gpu=index,name,utilization.gpu,utilization.memory,memory.total,memory.used,memory.free,uuid --format=csv,noheader,nounits")
    gpus = []
    if stdout:
        for line in stdout.split("\n"):
            if not line:
                continue
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 8:
                gpus.append({
                    "index": parts[0],
                    "name": parts[1],
                    "gpu_util": parts[2],
                    "mem_util": parts[3],
                    "mem_total": parts[4],
                    "mem_used": parts[5],
                    "mem_free": parts[6],
                    "uuid": parts[7],
                    "processes": []
                })
                
    # Add a fallback GPU if none detected or nvidia-smi failed
    if not gpus:
        gpus.append({
            "index": "0",
            "name": "NVIDIA GPU 0 (Fallback)",
            "gpu_util": "0",
            "mem_util": "0",
            "mem_total": "16384",
            "mem_used": "0",
            "mem_free": "16384",
            "uuid": "GPU-fallback-uuid",
            "processes": []
        })
    else:
        # Query compute apps (processes) using GPUs
        stdout_apps, _ = run_cmd("nvidia-smi --query-compute-apps=gpu_uuid,pid,process_name,used_memory --format=csv,noheader,nounits")
        if stdout_apps:
            for line in stdout_apps.split("\n"):
                if not line:
                    continue
                parts = [p.strip() for p in line.split(",")]
                if len(parts) >= 4:
                    gpu_uuid, pid, proc_name, used_mem = parts[0], parts[1], parts[2], parts[3]
                    for gpu in gpus:
                        if gpu["uuid"] == gpu_uuid:
                            gpu["processes"].append({
                                "pid": pid,
                                "name": proc_name,
                                "readable_name": make_human_readable_name(proc_name),
                                "used_mem": used_mem
                            })
    return gpus

def get_current_settings():
    env_file = os.path.join(WORKSPACE_PATH, ".env")
    if not os.path.exists(env_file):
        env_file = "./.env"
    
    settings = {
        "cuda_devices": "all",
        "gpu_utilization": "0.9"
    }
    
    if os.path.exists(env_file):
        with open(env_file, "r") as f:
            for line in f:
                line = line.strip()
                if line.startswith("CUDA_VISIBLE_DEVICES="):
                    settings["cuda_devices"] = line.split("=")[1].strip()
                elif line.startswith("GPU_MEMORY_UTILIZATION="):
                    settings["gpu_utilization"] = line.split("=")[1].strip()
                    
    return settings

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>GPU Management Dashboard</title>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg-color: #0f172a;
            --card-bg: rgba(30, 41, 59, 0.75);
            --border-color: rgba(99, 102, 241, 0.2);
            --primary: #6366f1;
            --success: #10b981;
            --danger: #ef4444;
            --text-color: #f8fafc;
            --text-muted: #94a3b8;
        }

        body {
            background: radial-gradient(circle at top left, #1e1b4b, #0f172a);
            color: var(--text-color);
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            margin: 0;
            padding: 20px;
            display: flex;
            justify-content: center;
            align-items: center;
            min-height: 100vh;
        }

        .container {
            width: 100%;
            max-width: 1000px;
            background: var(--card-bg);
            backdrop-filter: blur(16px);
            border: 1px solid var(--border-color);
            border-radius: 16px;
            padding: 30px;
            box-shadow: 0 20px 40px rgba(0, 0, 0, 0.5), 0 0 30px rgba(99, 102, 241, 0.1);
        }

        header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid var(--border-color);
            padding-bottom: 20px;
            margin-bottom: 25px;
        }

        h1 {
            margin: 0;
            font-size: 28px;
            font-weight: 700;
            background: linear-gradient(135deg, #a5b4fc, #6366f1);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }

        h2 {
            font-size: 20px;
            margin-top: 0;
            margin-bottom: 15px;
            color: #a5b4fc;
        }

        .gpu-card {
            background: rgba(15, 23, 42, 0.6);
            border: 1px solid rgba(255, 255, 255, 0.05);
            border-radius: 12px;
            padding: 20px;
            margin-bottom: 20px;
        }

        .gpu-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 15px;
        }

        .gpu-name {
            font-size: 18px;
            font-weight: 600;
        }

        .gpu-metrics {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 15px;
            margin-bottom: 20px;
        }

        .metric-box {
            background: rgba(30, 41, 59, 0.5);
            border-radius: 8px;
            padding: 12px;
            text-align: center;
        }

        .metric-label {
            font-size: 12px;
            color: var(--text-muted);
            margin-bottom: 5px;
            text-transform: uppercase;
        }

        .metric-value {
            font-size: 18px;
            font-weight: 700;
        }

        .progress-bar-container {
            width: 100%;
            height: 8px;
            background: #334155;
            border-radius: 4px;
            overflow: hidden;
            margin-top: 5px;
        }

        .progress-bar {
            height: 100%;
            background: linear-gradient(90deg, var(--success), #34d399);
            border-radius: 4px;
        }

        .progress-bar.high {
            background: linear-gradient(90deg, #fbbf24, #f59e0b);
        }

        .progress-bar.critical {
            background: linear-gradient(90deg, var(--danger), #ef4444);
        }

        table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 10px;
        }

        th, td {
            padding: 10px 12px;
            text-align: left;
            border-bottom: 1px solid rgba(255, 255, 255, 0.05);
        }

        th {
            color: var(--text-muted);
            font-size: 13px;
            text-transform: uppercase;
        }

        td {
            font-size: 14px;
        }

        .btn {
            background: var(--primary);
            color: white;
            border: none;
            padding: 8px 16px;
            border-radius: 6px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.2s ease;
            text-decoration: none;
            display: inline-block;
        }

        .btn:hover {
            opacity: 0.9;
            transform: translateY(-1px);
        }

        .btn-danger {
            background: var(--danger);
        }

        .btn-success {
            background: var(--success);
        }

        .form-group {
            margin-bottom: 15px;
        }

        label {
            display: block;
            margin-bottom: 5px;
            font-size: 14px;
            color: var(--text-muted);
        }

        input[type="text"] {
            width: 100%;
            max-width: 300px;
            background: rgba(15, 23, 42, 0.6);
            border: 1px solid var(--border-color);
            color: white;
            padding: 8px 12px;
            border-radius: 6px;
            font-size: 14px;
        }

        .alert {
            padding: 12px;
            border-radius: 8px;
            margin-bottom: 20px;
            font-size: 14px;
        }

        .alert-success {
            background: rgba(16, 185, 129, 0.15);
            border: 1px solid var(--success);
            color: #34d399;
        }

        .alert-danger {
            background: rgba(239, 68, 68, 0.15);
            border: 1px solid var(--danger);
            color: #f87171;
        }
    </style>
    <script>
        function toggleCudaCheckboxes(allCheckbox) {
            const gpuCheckboxes = document.querySelectorAll('.cuda-gpu-chk');
            gpuCheckboxes.forEach(chk => {
                chk.checked = allCheckbox.checked;
            });
        }

        function onGpuCheckboxChange(gpuCheckbox) {
            const allCheckbox = document.getElementById('chk_all');
            const gpuCheckboxes = document.querySelectorAll('.cuda-gpu-chk');
            if (!gpuCheckbox.checked) {
                allCheckbox.checked = false;
            } else {
                const allChecked = Array.from(gpuCheckboxes).every(chk => chk.checked);
                if (allChecked) {
                    allCheckbox.checked = true;
                }
            }
        }
    </script>
</head>
<body>
    <div class="container">
        <header>
            <h1>dots.mocr GPU Management</h1>
            <div style="display: flex; gap: 10px;">
                <a href="/gpu" class="btn">Refresh</a>
                <a href="/logout" class="btn btn-danger">Logout</a>
            </div>
        </header>

        {% if msg %}
            <div class="alert alert-success">{{ msg }}</div>
        {% endif %}
        {% if err %}
            <div class="alert alert-danger">{{ err }}</div>
        {% endif %}

        <div class="gpu-card" style="margin-bottom: 35px; border-color: rgba(99, 102, 241, 0.4);">
            <h2>Optimization Settings</h2>
            <form action="/gpu/save-settings" method="post">
                <div class="form-group">
                    <label>CUDA Visible Devices</label>
                    <div class="checkbox-group" style="display: flex; gap: 15px; margin-top: 5px; margin-bottom: 15px;">
                        <label style="display: flex; align-items: center; gap: 5px; cursor: pointer; color: var(--text-color);">
                            <input type="checkbox" id="chk_all" name="cuda_devices_list" value="all" {% if is_all_checked %}checked{% endif %} onchange="toggleCudaCheckboxes(this)"> All
                        </label>
                        {% for gpu in gpus %}
                            <label style="display: flex; align-items: center; gap: 5px; cursor: pointer; color: var(--text-color);">
                                <input type="checkbox" class="cuda-gpu-chk" name="cuda_devices_list" value="{{ gpu.index }}" {% if gpu.index in checked_gpus %}checked{% endif %} onchange="onGpuCheckboxChange(this)"> GPU {{ gpu.index }}
                            </label>
                        {% endfor %}
                    </div>
                </div>
                <div class="form-group">
                    <label for="gpu_utilization">vLLM GPU Memory Utilization (Suggest: 0.90 for maximum performance)</label>
                    <input type="text" id="gpu_utilization" name="gpu_utilization" value="{{ settings.gpu_utilization }}" placeholder="e.g. 0.90">
                </div>
                <button type="submit" class="btn btn-success">Apply Settings & Restart Services</button>
            </form>
        </div>

        <h2>GPU Status and Usage</h2>
        {% if not gpus %}
            <p style="color: var(--text-muted);">No GPUs detected or nvidia-smi is unavailable.</p>
        {% else %}
            {% for gpu in gpus %}
                <div class="gpu-card">
                    <div class="gpu-header">
                        <div class="gpu-name">[{{ gpu.index }}] {{ gpu.name }}</div>
                        <div style="font-size: 12px; color: var(--text-muted)">UUID: {{ gpu.uuid }}</div>
                    </div>
                    
                    <div class="gpu-metrics">
                        <div class="metric-box">
                            <div class="metric-label">GPU Utilization</div>
                            <div class="metric-value">{{ gpu.gpu_util }}%</div>
                            <div class="progress-bar-container">
                                <div class="progress-bar {% if gpu.gpu_util|int > 85 %}critical{% elif gpu.gpu_util|int > 60 %}high{% endif %}" style="width: {{ gpu.gpu_util }}%"></div>
                            </div>
                        </div>
                        <div class="metric-box">
                            <div class="metric-label">VRAM Usage</div>
                            <div class="metric-value">{{ gpu.mem_used }} / {{ gpu.mem_total }} MiB</div>
                            <div class="progress-bar-container">
                                {% set usage_pct = (gpu.mem_used|float / gpu.mem_total|float * 100)|int %}
                                <div class="progress-bar {% if usage_pct > 85 %}critical{% elif usage_pct > 60 %}high{% endif %}" style="width: {{ usage_pct }}%"></div>
                            </div>
                        </div>
                        <div class="metric-box">
                            <div class="metric-label">Free VRAM</div>
                            <div class="metric-value" style="color: var(--success)">{{ gpu.mem_free }} MiB</div>
                        </div>
                    </div>

                    <h3>Active GPU Processes</h3>
                    {% if not gpu.processes %}
                        <p style="font-size: 13px; color: var(--text-muted); margin: 0;">No active VRAM processes found on this GPU.</p>
                    {% else %}
                        <table>
                            <thead>
                                <tr>
                                    <th>PID</th>
                                    <th>Process Name</th>
                                    <th>VRAM Used</th>
                                    <th>Action</th>
                                </tr>
                            </thead>
                            <tbody>
                                {% for proc in gpu.processes %}
                                    <tr>
                                        <td><code>{{ proc.pid }}</code></td>
                                        <td>
                                            <div style="font-weight: 600; color: #a5b4fc;">{{ proc.readable_name }}</div>
                                            <div style="font-size: 11px; color: var(--text-muted); font-family: monospace;">{{ proc.name }}</div>
                                        </td>
                                        <td>{{ proc.used_mem }} MiB</td>
                                        <td>
                                            <a href="/gpu/kill/{{ proc.pid }}" class="btn btn-danger" style="padding: 4px 10px; font-size: 12px;">Kill</a>
                                        </td>
                                    </tr>
                                {% endfor %}
                            </tbody>
                        </table>
                    {% endif %}
                </div>
            {% endfor %}
        {% endif %}
    </div>
</body>
</html>
"""

LOGIN_HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>GPU Dashboard Login</title>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg-color: #0b0f19;
            --card-bg: rgba(15, 23, 42, 0.45);
            --border-color: rgba(255, 255, 255, 0.08);
            --primary: #6366f1;
            --text-color: #f8fafc;
            --text-muted: #94a3b8;
        }

        body {
            background-color: var(--bg-color);
            color: var(--text-color);
            font-family: 'Inter', sans-serif;
            display: flex;
            justify-content: center;
            align-items: center;
            min-height: 100vh;
        }

        .login-card {
            width: 100%;
            max-width: 400px;
            background: var(--card-bg);
            backdrop-filter: blur(24px);
            border: 1px solid var(--border-color);
            border-radius: 20px;
            padding: 40px;
            box-shadow: 0 24px 60px rgba(0, 0, 0, 0.4);
            text-align: center;
        }

        h2 {
            margin-bottom: 20px;
            font-size: 24px;
        }

        .form-group {
            margin-bottom: 20px;
            text-align: left;
        }

        label {
            display: block;
            margin-bottom: 8px;
            font-size: 14px;
            color: var(--text-muted);
        }

        input {
            width: 100%;
            box-sizing: border-box;
            background: rgba(15, 23, 42, 0.6);
            border: 1px solid rgba(255, 255, 255, 0.08);
            color: white;
            padding: 12px;
            border-radius: 8px;
            font-size: 14px;
        }

        input:focus {
            outline: none;
            border-color: var(--primary);
        }

        .btn {
            width: 100%;
            background: var(--primary);
            color: white;
            border: none;
            padding: 12px;
            border-radius: 8px;
            font-size: 16px;
            font-weight: 600;
            cursor: pointer;
            margin-top: 10px;
        }

        .alert {
            background: rgba(239, 68, 68, 0.15);
            border: 1px solid #ef4444;
            color: #ef4444;
            padding: 10px;
            border-radius: 8px;
            margin-bottom: 20px;
            font-size: 14px;
        }
    </style>
</head>
<body>
    <div class="login-card">
        <h2>GPU Dashboard Login</h2>
        {% if err %}
            <div class="alert">{{ err }}</div>
        {% endif %}
        <form action="/login" method="post">
            <div class="form-group">
                <label for="username">Username</label>
                <input type="text" id="username" name="username" required>
            </div>
            <div class="form-group">
                <label for="password">Password</label>
                <input type="password" id="password" name="password" required>
            </div>
            <button type="submit" class="btn">Sign In</button>
        </form>
    </div>
</body>
</html>
"""

@app.get("/login", response_class=HTMLResponse)
async def login_get(request: Request, err: str = None):
    template = Template(LOGIN_HTML_TEMPLATE)
    return template.render(err=err)

@app.post("/login")
async def login_post(request: Request):
    form = await request.form()
    username = form.get("username", "")
    password = form.get("password", "")
    
    load_env()
    correct_username = os.environ.get("ADMIN_USER", "admin")
    correct_password = os.environ.get("ADMIN_PASS", "admin")
    
    if username == correct_username and password == correct_password:
        response = RedirectResponse("/gpu", status_code=303)
        response.set_cookie(key="auth_token", value="demo-token", httponly=True, max_age=86400)
        return response
    else:
        return RedirectResponse("/login?err=Invalid username or password", status_code=303)

@app.get("/logout")
async def logout():
    response = RedirectResponse("/login", status_code=303)
    response.delete_cookie(key="auth_token")
    return response

@app.get("/gpu", response_class=HTMLResponse)
async def admin_index(request: Request, msg: str = None, err: str = None):
    if not check_auth(request):
        return RedirectResponse("/login", status_code=303)
    gpus = get_gpu_info()
    settings = get_current_settings()
    
    all_gpu_indices = [gpu["index"] for gpu in gpus]
    cuda_devices_setting = settings.get("cuda_devices", "all").strip().lower()
    
    if cuda_devices_setting == "all":
        is_all_checked = True
        checked_gpus = set(all_gpu_indices)
    else:
        checked_gpus = {x.strip() for x in cuda_devices_setting.split(",") if x.strip()}
        is_all_checked = all(idx in checked_gpus for idx in all_gpu_indices) if all_gpu_indices else False
        
    template = Template(HTML_TEMPLATE)
    return template.render(gpus=gpus, settings=settings, is_all_checked=is_all_checked, checked_gpus=checked_gpus, msg=msg, err=err)

@app.get("/gpu/kill/{pid}")
async def kill_pid(pid: int, request: Request):
    if not check_auth(request):
        return RedirectResponse("/login", status_code=303)
    
    stdout, stderr = run_cmd(f"kill -9 {pid}")
    if stderr:
        return RedirectResponse(f"/gpu?err=Failed to kill process {pid}: {stderr}", status_code=303)
    return RedirectResponse(f"/gpu?msg=Successfully killed process {pid}", status_code=303)

@app.post("/gpu/save-settings")
async def save_settings(request: Request):
    if not check_auth(request):
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    devices_list = form.getlist("cuda_devices_list")
    
    gpus = get_gpu_info()
    all_indexes = [gpu["index"] for gpu in gpus]
    
    if "all" in devices_list:
        cuda_devices = ",".join(all_indexes)
    else:
        gpu_indices = [x for x in devices_list if x != "all"]
        if gpu_indices:
            cuda_devices = ",".join(gpu_indices)
        else:
            cuda_devices = "0"
            
    gpu_utilization = form.get("gpu_utilization", "").strip()
    
    env_file = os.path.join(WORKSPACE_PATH, ".env")
    if not os.path.exists(env_file):
        env_file = "./.env"
        
    errs = []
    
    # Save .env file config
    if os.path.exists(env_file):
        try:
            lines = []
            with open(env_file, "r") as f:
                lines = f.readlines()
            
            with open(env_file, "w") as f:
                found_cuda = False
                found_util = False
                for line in lines:
                    if line.strip().startswith("CUDA_VISIBLE_DEVICES="):
                        f.write(f"CUDA_VISIBLE_DEVICES={cuda_devices}\n")
                        found_cuda = True
                    elif line.strip().startswith("GPU_MEMORY_UTILIZATION="):
                        f.write(f"GPU_MEMORY_UTILIZATION={gpu_utilization}\n")
                        found_util = True
                    else:
                        f.write(line)
                if not found_cuda:
                    f.write(f"CUDA_VISIBLE_DEVICES={cuda_devices}\n")
                if not found_util:
                    f.write(f"GPU_MEMORY_UTILIZATION={gpu_utilization}\n")
        except Exception as e:
            errs.append(f"Failed to update .env: {e}")
            
    if errs:
        return RedirectResponse(f"/gpu?err=" + "; ".join(errs), status_code=303)
        
    # Trigger docker restarts
    try:
        vllm_containers = await get_matching_containers("dotsocr-vllm-server")
        demo_containers = await get_matching_containers("dots-ocr-demo")
        nextjs_containers = await get_matching_containers("dots-ocr-next-js-demo")
        nginx_containers = await get_matching_containers("dots-ocr-nginx")
        
        async def restart_tasks():
            tasks = []
            for name in vllm_containers:
                tasks.append(restart_docker_container(name))
            for name in demo_containers:
                tasks.append(restart_docker_container(name))
            for name in nextjs_containers:
                tasks.append(restart_docker_container(name))
            await asyncio.gather(*tasks, return_exceptions=True)
            
            for name in nginx_containers:
                await restart_docker_container(name)
                
        asyncio.create_task(restart_tasks())
        
        msg = "Settings saved. Containers are restarting in background."
        return RedirectResponse(f"/gpu?msg={msg}", status_code=303)
    except Exception as e:
        return RedirectResponse(f"/gpu?msg=Settings saved, but failed to restart containers: {e}", status_code=303)


# ==========================================
# Layout Parsing / Inference Endpoint
# ==========================================

import builtins
from dots_ocr.parser import DotsOCRParser as OrigDotsOCRParser
from dots_ocr.utils import dict_promptmode_to_prompt

builtins.DotsMOCRParser = OrigDotsOCRParser
orig_parse = OrigDotsOCRParser.parse_image

def patched_parse(self, input_path, filename, prompt_mode, save_dir, bbox=None, fitz_preprocess=False, custom_prompt=None, temperature=None):
    old_temp = self.temperature
    old_prompt = dict_promptmode_to_prompt.get(prompt_mode)
    if temperature is not None: 
        self.temperature = temperature
    if custom_prompt: 
        dict_promptmode_to_prompt[prompt_mode] = custom_prompt
    try: 
        return orig_parse(self, input_path, filename, prompt_mode, save_dir, bbox=bbox, fitz_preprocess=fitz_preprocess)
    finally:
        self.temperature = old_temp
        if old_prompt is not None: 
            dict_promptmode_to_prompt[prompt_mode] = old_prompt

OrigDotsOCRParser.parse_image = patched_parse

MIN_PIXELS = 100000
MAX_PIXELS = 1254400

@app.post("/layout-parsing")
async def layout_parsing(request: Request):
    try:
        body = await request.json()
        file_data = body.get("file")
        prompt_label = body.get("promptLabel", "")
        use_layout_detection = body.get("useLayoutDetection", False)
        
        if not file_data:
            return JSONResponse(status_code=400, content={"errorCode": 1, "errorMsg": "No file data provided", "result": {}})
            
        if file_data.startswith("data:"):
            header, base64_data = file_data.split(",", 1)
        else:
            base64_data = file_data
            
        img_bytes = base64.b64decode(base64_data)
        image = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        
        if use_layout_detection:
            prompt_mode = "prompt_layout_all_en"
        else:
            clean_label = prompt_label.strip().lower()
            if clean_label in ("prompt_layout_all_en", "prompt_web_parsing", "prompt_scene_spotting", 
                               "prompt_image_to_svg", "prompt_general", "prompt_layout_only_en", "prompt_ocr"):
                prompt_mode = clean_label
            elif "ocr" in clean_label or "text" in clean_label:
                prompt_mode = "prompt_ocr"
            elif "formula" in clean_label:
                prompt_mode = "prompt_layout_all_en"
            elif "table" in clean_label:
                prompt_mode = "prompt_layout_all_en"
            elif "chart" in clean_label:
                prompt_mode = "prompt_layout_all_en"
            elif "seal" in clean_label:
                prompt_mode = "prompt_layout_all_en"
            elif "spotting" in clean_label:
                prompt_mode = "prompt_scene_spotting"
            elif "webpage" in clean_label or "web_parsing" in clean_label:
                prompt_mode = "prompt_web_parsing"
            elif "svg" in clean_label or "image_to_svg" in clean_label:
                prompt_mode = "prompt_image_to_svg"
            elif "general" in clean_label:
                prompt_mode = "prompt_general"
            else:
                prompt_mode = "prompt_layout_all_en"
        
        parser = OrigDotsOCRParser(
            ip="dotsocr-vllm-server",
            port=8000,
            dpi=200,
            min_pixels=MIN_PIXELS,
            max_pixels=MAX_PIXELS
        )
        
        temp_dir = tempfile.mkdtemp()
        filename = f"api_{uuid.uuid4().hex[:8]}"
        
        fitz_preprocess = prompt_mode in ("prompt_layout_all_en", "prompt_layout_only_en")
        
        results = parser.parse_image(
            input_path=image,
            filename=filename,
            prompt_mode=prompt_mode,
            save_dir=temp_dir,
            fitz_preprocess=fitz_preprocess
        )
        
        layout_parsing_results = []
        for res in results:
            layout_img_b64 = ""
            if "layout_image_path" in res and os.path.exists(res["layout_image_path"]):
                with open(res["layout_image_path"], "rb") as f:
                    layout_img_b64 = f"data:image/jpeg;base64,{base64.b64encode(f.read()).decode('utf-8')}"
                    
            buffered = io.BytesIO()
            image.save(buffered, format="JPEG")
            orig_img_b64 = f"data:image/jpeg;base64,{base64.b64encode(buffered.getvalue()).decode('utf-8')}"
            
            md_text = ""
            if "md_content_path" in res and os.path.exists(res["md_content_path"]):
                with open(res["md_content_path"], "r", encoding="utf-8") as f:
                    md_text = f.read()
                    
            cells_data = []
            if "layout_info_path" in res and os.path.exists(res["layout_info_path"]):
                with open(res["layout_info_path"], "r", encoding="utf-8") as f:
                    cells_data = json.load(f)
                    
            output_images = {
                "original": orig_img_b64,
                "visualization": layout_img_b64 if layout_img_b64 else orig_img_b64
            }
            
            pruned_result = {}
            if prompt_mode == "prompt_scene_spotting":
                try:
                    spotting_json = json.loads(md_text)
                except Exception:
                    spotting_json = {"detected_text": md_text}
                pruned_result = {
                    "spotting_res": spotting_json
                }
                output_images["spotting_res_img"] = layout_img_b64 if layout_img_b64 else orig_img_b64
                
            page_res = {
                "markdown": {
                    "text": md_text,
                    "images": {}
                },
                "outputImages": output_images,
                "prunedResult": pruned_result,
                "cells": cells_data
            }
            layout_parsing_results.append(page_res)
            
        shutil.rmtree(temp_dir, ignore_errors=True)
        
        return JSONResponse(content={
            "errorCode": 0,
            "errorMsg": "",
            "result": {
                "layoutParsingResults": layout_parsing_results
            }
        })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"errorCode": 500, "errorMsg": f"Processing error: {str(e)}", "result": {}})

if __name__ == "__main__":
    host = os.environ.get("API_HOST", "0.0.0.0")
    port = int(os.environ.get("API_PORT", "7872"))
    uvicorn.run(app, host=host, port=port)
