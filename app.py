from flask import Flask, request, jsonify, render_template, redirect, url_for, session
from flask_cors import CORS
from tensorflow.keras.models import load_model
from tensorflow.keras.preprocessing import image
import numpy as np
import os
import time
import subprocess
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

# -------------------- Flask Config --------------------
app = Flask(__name__)
CORS(app)
app.secret_key = "your_secret_key_here"

UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 1024 * 1024 * 1024  # 1GB
ALLOWED_EXTENSIONS = {'jpg', 'jpeg', 'png'}

MODEL_PATH = "mobilenetv2_best_model(new).h5"
model = load_model(MODEL_PATH)

classes = [
    'Bacterial Leaf Blight',
    'Brown Spot',
    'Leaf Scald',
    'Rice Blast',
    'Sheath Blight'
]

default_remedies = {
    "Bacterial Leaf Blight": [
        "Use disease-free seeds",
        "Apply balanced fertilizers",
        "Avoid excessive nitrogen",
        "Use resistant varieties",
        "Improve field drainage"
    ],
    "Brown Spot": [
        "Apply potassium fertilizer",
        "Ensure proper irrigation",
        "Avoid overcrowding of plants",
        "Use fungicide sprays if needed",
        "Remove infected plant debris"
    ],
    "Leaf Scald": [
        "Use resistant rice varieties",
        "Apply recommended fungicides",
        "Avoid excessive nitrogen",
        "Improve air circulation",
        "Rotate crops regularly"
    ],
    "Rice Blast": [
        "Use resistant varieties",
        "Avoid late sowing",
        "Apply balanced fertilizers",
        "Spray fungicides during early infection",
        "Avoid water stress"
    ],
    "Sheath Blight": [
        "Maintain proper spacing",
        "Avoid high nitrogen fertilizers",
        "Improve drainage",
        "Use fungicides if severe",
        "Remove infected plant residues"
    ]
}

# -------------------- Database --------------------
def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",      # change if needed
        password="",      # set your MySQL password
        database="leafguard"
    )

# -------------------- Routes --------------------
@app.route("/")
def home():
    return "Welcome to LeafGuard"

# -------------------- Auth --------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        email = request.form.get("email")
        password = request.form.get("password")
        role = request.form.get("role")

        if not username or not email or not password or not role:
            return "All fields are required", 400

        hashed_pw = generate_password_hash(password)
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO users (username, email, password, role) VALUES (%s, %s, %s, %s)",
                (username, email, hashed_pw, role)
            )
            conn.commit()
            cursor.close()
            conn.close()
            return redirect(url_for("login"))
        except Exception as e:
            return f"Error: {e}", 500

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM users WHERE username=%s", (username,))
            user = cursor.fetchone()
            cursor.close()
            conn.close()

            if user and check_password_hash(user['password'], password):
                # Save session
                session['user_id'] = user['id']
                session['username'] = user['username']
                session['role'] = user['role']

                # Redirect based on role stored in DB
                if user['role'] == "farmer":
                    return redirect(url_for("leaf_farmer"))  # farmer page
                elif user['role'] == "researcher":
                    return redirect(url_for("leaf_researcher"))  # researcher page
                elif user['role'] == "admin":
                    return redirect(url_for("leaf_admin"))  # admin page
                else:
                    return "Unknown role", 403
            else:
                return "Invalid username or password", 401

        except Exception as e:
            return f"Error: {e}", 500

    return render_template("login.html")

@app.route("/leaf_farmer")
def leaf_farmer():
    return render_template("leaf_farmer.html")

@app.route("/leaf_admin")
def leaf_admin():
    return render_template("leaf_admin.html")

@app.route("/leaf_researcher")
def leaf_researcher():
    return render_template("leaf_researcher_dashboard.html")

@app.route("/new")
def new():
    return render_template("new.html")

@app.route("/detect")
def detect():
    return render_template("detect.html")

@app.route("/statistics")
def statistics():
    return render_template("statistics.html")

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/contact")
def contact():
    return render_template("contact.html")

@app.route("/researcher_dashboard")
def researcher_dashboard():
    return render_template("researcher_dashboard.html")

@app.route("/report")
def report():
    return render_template("report.html")

@app.route("/admin")
def admin():
    return render_template("admin.html")

# -------------------- Feedback --------------------
@app.route("/feedback")
def feedback():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        # Only show uploads sent to researchers
        cursor.execute("SELECT * FROM uploads WHERE status='Sent' ORDER BY uploaded_at DESC")
        uploads = cursor.fetchall()
        cursor.close()
        conn.close()
    except Exception as e:
        print("DB fetch error:", e)
        uploads = []

    return render_template("feedback.html", uploads=uploads)

    # -------------------- Logs Page --------------------
@app.route("/logs")
def logs():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM uploads ORDER BY uploaded_at DESC")
        uploads = cursor.fetchall()
        cursor.close()
        conn.close()
    except Exception as e:
        print("DB fetch error:", e)
        uploads = []

    return render_template("logs.html", uploads=uploads)


# -------------------- Update Upload Status --------------------
@app.route("/update_status", methods=["POST"])
def update_upload_status():
    data = request.get_json()
    upload_id = data.get("id")
    new_status = data.get("status")

    allowed_status = ["Pending", "Reviewed", "Sent", "Approved", "Rejected"]
    if new_status not in allowed_status:
        return jsonify({"success": False, "message": "Invalid status"}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE uploads SET status=%s WHERE id=%s", (new_status, upload_id))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)})


# -------------------- Delete Upload --------------------
@app.route("/delete_feedback", methods=["POST"])
def delete_feedback():
    data = request.get_json()
    upload_id = data.get("id")

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM uploads WHERE id=%s", (upload_id,))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)})


# -------------------- Knowledge Base --------------------
@app.route("/knowledgebase")
def knowledgebase():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT disease, remedies FROM remedies")
        rows = cursor.fetchall()
        cursor.close()
        conn.close()

        db_remedies = {}
        for disease in classes:
            row = next((r for r in rows if r['disease'] == disease), None)
            if row and row['remedies']:
                db_remedies[disease] = row['remedies']
            else:
                db_remedies[disease] = "\n".join(default_remedies.get(disease, []))
    except Exception as e:
        print("DB fetch error:", e)
        db_remedies = {d: "\n".join(default_remedies.get(d, [])) for d in classes}

    return render_template("knowledgebase.html", db_remedies=db_remedies)


# -------------------- Admin: User Management --------------------
@app.route("/admin/users")
def manage_users():
    if session.get("role") != "admin":
        return "Unauthorized", 403

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id, username, email, role, created_at FROM users ORDER BY created_at DESC")
        users = cursor.fetchall()
        cursor.close()
        conn.close()
    except Exception as e:
        print("DB fetch error:", e)
        users = []

    return render_template("users.html", users=users)


@app.route("/admin/update_role", methods=["POST"])
def update_role():
    if session.get("role") != "admin":
        return jsonify({"success": False, "message": "Unauthorized"}), 403

    data = request.get_json()
    user_id = data.get("id")
    new_role = data.get("role")

    if new_role not in ["admin", "researcher", "farmer"]:
        return jsonify({"success": False, "message": "Invalid role"}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET role=%s WHERE id=%s", (new_role, user_id))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)})


@app.route("/admin/delete_user", methods=["POST"])
def delete_user():
    if session.get("role") != "admin":
        return jsonify({"success": False, "message": "Unauthorized"}), 403

    data = request.get_json()
    user_id = data.get("id")

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM users WHERE id=%s", (user_id,))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)})



# -------------------- Helpers --------------------
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def reload_model():
    global model
    model = load_model(MODEL_PATH)

# -------------------- Prediction --------------------
@app.route("/predict", methods=["POST"])
def predict():
    if "image" not in request.files:
        return jsonify({"error": "No image uploaded"}), 400

    img_file = request.files["image"]
    filename = f"{int(time.time())}_{secure_filename(img_file.filename)}"
    img_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    img_file.save(img_path)

    img = image.load_img(img_path, target_size=(224, 224))
    x = image.img_to_array(img)
    x = np.expand_dims(x, axis=0) / 255.0

    pred = model.predict(x)[0]
    idx = int(np.argmax(pred))
    confidence = float(pred[idx]) * 100
    disease = classes[idx]

    # Fetch remedies from DB
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT remedies FROM remedies WHERE disease=%s", (disease,))
        row = cursor.fetchone()
        cursor.close()
        conn.close()
        if row:
            remedy_list = row['remedies'].split("\n")
        else:
            remedy_list = default_remedies.get(disease, ["No remedies available"])
    except Exception as e:
        print("DB fetch error:", e)
        remedy_list = default_remedies.get(disease, ["No remedies available"])

    # Save prediction to DB
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO uploads (username, disease, confidence, image_path, status) VALUES (%s, %s, %s, %s, %s)",
            (session.get('username', 'guest'), disease, confidence, img_path, "Pending")
        )
        conn.commit()
        cursor.close()
        conn.close()
    except Exception as e:
        print("DB Insert Error:", e)

    return jsonify({
        "disease": disease,
        "confidence": round(confidence, 2),
        "description": f"Detected: {disease}",
        "tips": remedy_list
    })



# -------------------- Update Remedy --------------------
@app.route("/update_remedy", methods=["POST"])
def update_remedy():
    data = request.get_json()
    disease = data.get("disease")
    remedies_list = data.get("remedies", [])

    if not disease or not remedies_list:
        return jsonify({"message": "Invalid data"}), 400

    remedies_text = "\n".join(remedies_list)
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM remedies WHERE disease=%s", (disease,))
        result = cursor.fetchone()
        if result:
            cursor.execute("UPDATE remedies SET remedies=%s WHERE disease=%s", (remedies_text, disease))
        else:
            cursor.execute("INSERT INTO remedies (disease, remedies) VALUES (%s, %s)", (disease, remedies_text))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": f"Remedies for '{disease}' saved successfully!"})
    except Exception as e:
        return jsonify({"message": f"Database error: {e}"}), 500

# -------------------- Retraining --------------------
@app.route('/retrain', methods=['GET'])
def retrain_page():
    return render_template('retrain.html')

@app.route('/retrain', methods=['POST'])
def retrain():
    try:
        venv_python = os.path.join("venv", "Scripts", "python.exe") if os.name == "nt" else os.path.join("venv", "bin", "python")
        result = subprocess.run([venv_python, "retrain.py"], capture_output=True, text=True)
        if result.returncode == 0:
            return jsonify({"status": "success", "message": result.stdout})
        else:
            return jsonify({"status": "error", "message": result.stderr})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})

# -------------------- Reload Model --------------------
@app.route("/reload_model", methods=["POST"])
def reload():
    reload_model()
    return jsonify({"status": "Model reloaded successfully"})

#update status---------------------------------------
@app.route("/update_status/<int:upload_id>", methods=["POST"])
def update_status(upload_id):
    data = request.get_json()
    new_status = data.get("status")
    if new_status not in ["Approved", "Rejected"]:
        return jsonify({"success": False, "message": "Invalid status"}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE uploads SET status=%s WHERE id=%s", (new_status, upload_id))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)})

# -------------------- Main --------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
