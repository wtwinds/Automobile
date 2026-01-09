import os
from werkzeug.utils import secure_filename

from flask import Flask, render_template, request, redirect, session
from flask_mysqldb import MySQL
import config


app = Flask(__name__)
app.secret_key="auto_secret"
app.config.from_object(config)
mysql = MySQL(app)


UPLOAD_FOLDER = "static/uploads"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def log_activity(action, details):
    if "admin" in session:
        cur = mysql.connection.cursor()
        cur.execute("""
            INSERT INTO activity_history (admin, action, details)
            VALUES (%s, %s, %s)
        """, (session["admin"], action, details))
        mysql.connection.commit()


# ---------------- LOGIN ----------------
@app.route("/", methods=["GET","POST"])
def login():
    if request.method=="POST":
        u=request.form["username"]
        p=request.form["password"]
        cur=mysql.connection.cursor()
        cur.execute("SELECT * FROM users WHERE username=%s AND password=%s",(u,p))
        if cur.fetchone():
            session["admin"]=u
            log_activity("Login", "Admin logged in")
            return redirect("/dashboard")
    return render_template("login.html")


# ---------------- DASHBOARD ----------------
@app.route("/dashboard")
def dashboard():
    if "admin" not in session:
        return redirect("/")
    cur=mysql.connection.cursor()

    cur.execute("SELECT COUNT(*) FROM vehicles")
    total=cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM vehicles WHERE stock<3 AND stock>0")
    low=cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM vehicles WHERE stock=0")
    out_stock=cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM orders WHERE status='Pending'")
    pending=cur.fetchone()[0]

    cur.execute("SELECT id,customer_name,status,total FROM orders ORDER BY id DESC LIMIT 5")
    orders=cur.fetchall()

    cur.execute("""
        SELECT 
        SUM(CASE WHEN stock>3 THEN 1 ELSE 0 END),
        SUM(CASE WHEN stock BETWEEN 1 AND 3 THEN 1 ELSE 0 END),
        SUM(CASE WHEN stock=0 THEN 1 ELSE 0 END)
        FROM vehicles
    """)
    chart=cur.fetchone()

    return render_template("dashboard.html",
        total=total,low=low,out_stock=out_stock,pending=pending,
        orders=orders,chart=chart
    )

# ---------------- VEHICLES LIST ----------------
@app.route("/vehicles")
def vehicles():
    cur=mysql.connection.cursor()
    cur.execute("SELECT * FROM vehicles")
    data=cur.fetchall()
    return render_template("vehicles.html",vehicles=data)

# ---------------- ADD VEHICLE ----------------
@app.route("/vehicle/add",methods=["GET","POST"])
def add_vehicle():
    if "admin" not in session:
        return redirect("/")
    if request.method=="POST":
        sku = request.form["sku"]
        name = request.form["name"]
        stock = request.form["stock"]
        price = request.form["price"]

        image_file = request.files["image"]
        image_name = None

        if image_file and allowed_file(image_file.filename):
            filename = secure_filename(image_file.filename)
            image_file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
            image_name = filename

        cur=mysql.connection.cursor()
        cur.execute("INSERT INTO vehicles(sku,name,stock,price,image) VALUES(%s,%s,%s,%s,%s)",
                    (sku,name,stock,price,image_name))
        mysql.connection.commit()

        log_activity("Add Vehicle", f"Added {sku} - {name}")
        return redirect("/vehicles")

    return render_template("vehicle_form.html",action="Add")


# ---------------- EDIT VEHICLE ----------------
@app.route("/vehicle/edit/<int:id>",methods=["GET","POST"])
def edit_vehicle(id):
    if "admin" not in session:
        return redirect("/")
    cur=mysql.connection.cursor()

    if request.method=="POST":
        sku = request.form["sku"]
        name = request.form["name"]
        stock = request.form["stock"]
        price = request.form["price"]

        cur.execute("""
            UPDATE vehicles SET sku=%s,name=%s,stock=%s,price=%s WHERE id=%s
        """,(sku,name,stock,price,id))
        mysql.connection.commit()

        log_activity("Edit Vehicle", f"Updated {sku} - {name}")
        return redirect("/vehicles")

    cur.execute("SELECT * FROM vehicles WHERE id=%s",(id,))
    v=cur.fetchone()
    return render_template("vehicle_form.html",vehicle=v,action="Edit")


# ---------------- DELETE VEHICLE ----------------
@app.route("/vehicle/delete/<int:id>")
def delete_vehicle(id):
    if "admin" not in session:
        return redirect("/")
    cur=mysql.connection.cursor()
    cur.execute("SELECT sku,name FROM vehicles WHERE id=%s",(id,))
    v = cur.fetchone()

    cur.execute("DELETE FROM vehicles WHERE id=%s",(id,))
    mysql.connection.commit()

    log_activity("Delete Vehicle", f"Deleted {v[0]} - {v[1]}")
    return redirect("/vehicles")

#history
@app.route("/history")
def history():
    if "admin" not in session:
        return redirect("/")
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT admin, action, details, created_at
        FROM activity_history
        ORDER BY id DESC
    """)
    data = cur.fetchall()
    return render_template("history.html", history=data)


#Logout
@app.route("/logout")
def logout():
    if "admin" in session:
        log_activity("Logout", "Admin logged out")
    session.clear()
    return redirect("/")


app.run(debug=True)
