from flask import Flask, request, jsonify, send_from_directory, session, redirect
from flask_cors import CORS
import os
import json
from datetime import timedelta
from werkzeug.utils import secure_filename

# Initialize Flask app
app = Flask(__name__, static_folder='.')
app.secret_key = 'your-secret-key-here'  # غيرها في production
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(minutes=30)
app.config['SESSION_COOKIE_SECURE'] = False  # خليه True لو شغال على HTTPS
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg', 'gif'}

# Enable CORS مع دعم الكوكيز
CORS(app, supports_credentials=True)

# Helper functions
def load_packages():
    try:
        with open('package.json', 'r') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []

def save_packages(packages):
    with open('package.json', 'w') as f:
        json.dump(packages, f, indent=2)

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def save_uploaded_file(file):
    if not os.path.exists(app.config['UPLOAD_FOLDER']):
        os.makedirs(app.config['UPLOAD_FOLDER'])
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        return f"/{app.config['UPLOAD_FOLDER']}/{filename}"
    return None

# Middleware للتحقق من الـ session
@app.before_request
def check_authentication():
    # Routes متاحة بدون login
    allowed_routes = [
        '/login',
        '/styles.css',
        '/favicon.ico',
        '/packages',
        '/uploads'
    ]
    if request.path in allowed_routes or request.path.startswith('/api/'):
        return None
    
    if not session.get('authenticated'):
        return jsonify({'error': 'Unauthorized'}), 401

# Auth APIs
@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    if data.get('email') == 'admin@example.com' and data.get('password') == 'admin123':
        session.permanent = True
        session['authenticated'] = True
        return jsonify({'success': True})
    return jsonify({'success': False}), 401

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'success': True})

@app.route('/api/check-auth', methods=['GET'])
def check_auth():
    return jsonify({'authenticated': session.get('authenticated', False)})

# Public API للزوار
@app.route('/packages', methods=['GET'])
def get_public_packages():
    packages = load_packages()
    return jsonify(packages)

# Serve uploaded files
@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# Admin API
@app.route('/api/packages', methods=['GET'])
def get_all_packages():
    packages = load_packages()
    return jsonify(packages)

@app.route('/api/packages', methods=['POST'])
def create_package():
    packages = load_packages()
    
    # Handle file upload
    image_url = None
    if 'image' in request.files:
        file = request.files['image']
        image_url = save_uploaded_file(file)
    
    # Get form data
    title = request.form.get('title')
    description = request.form.get('description', '')
    duration = request.form.get('duration')
    price = request.form.get('price')

    if not title or not duration or not price:
        return jsonify({'error': 'Missing required fields'}), 400

    new_id = max([pkg.get('id', 0) for pkg in packages] + [0]) + 1
    new_package = {
        'id': new_id,
        'title': title,
        'image': image_url or '',
        'description': description,
        'duration': duration,
        'price': price
    }
    packages.append(new_package)
    save_packages(packages)
    return jsonify(new_package), 201

@app.route('/api/packages/<int:package_id>', methods=['GET'])
def get_package(package_id):
    packages = load_packages()
    package = next((p for p in packages if p['id'] == package_id), None)
    if package:
        return jsonify(package)
    return jsonify({'error': 'Package not found'}), 404

@app.route('/api/packages/<int:package_id>', methods=['PUT'])
def update_package(package_id):
    packages = load_packages()
    package = next((p for p in packages if p['id'] == package_id), None)
    
    if not package:
        return jsonify({'error': 'Package not found'}), 404

    # Handle file upload if exists
    image_url = package['image']
    if 'image' in request.files:
        file = request.files['image']
        new_image_url = save_uploaded_file(file)
        if new_image_url:
            image_url = new_image_url

    # Get form data
    title = request.form.get('title', package['title'])
    description = request.form.get('description', package['description'])
    duration = request.form.get('duration', package['duration'])
    price = request.form.get('price', package['price'])

    # Update package
    package.update({
        'title': title,
        'image': image_url,
        'description': description,
        'duration': duration,
        'price': price
    })
    
    save_packages(packages)
    return jsonify(package)

@app.route('/api/packages/<int:package_id>', methods=['DELETE'])
def delete_package(package_id):
    packages = load_packages()
    updated_packages = [p for p in packages if p['id'] != package_id]

    if len(updated_packages) < len(packages):
        save_packages(updated_packages)
        return '', 204
    return jsonify({'error': 'Package not found'}), 404

# Static file serving
@app.route('/')
def index():
    return redirect('/login')

@app.route('/login')
def serve_login_page():
    return send_from_directory('.', 'login.html')

@app.route('/admin.html')
def serve_admin_dashboard():
    if not session.get('authenticated'):
        return redirect('/login')
    return send_from_directory('.', 'admin.html')

@app.route('/styles.css')
def serve_css():
    return send_from_directory('.', 'styles.css')

@app.route('/favicon.ico')
def serve_favicon():
    return send_from_directory('.', 'favicon.ico')

# Initialize package.json and uploads folder if not exists
if __name__ == '__main__':
    if not os.path.exists('package.json'):
        with open('package.json', 'w') as f:
            json.dump([], f)
    if not os.path.exists(app.config['UPLOAD_FOLDER']):
        os.makedirs(app.config['UPLOAD_FOLDER'])
    app.run(debug=True, host='0.0.0.0', port=5000)