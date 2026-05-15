from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
import json
import io
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.lib.units import inch
from werkzeug.security import generate_password_hash, check_password_hash
from database import init_db

app = Flask(__name__)
app.secret_key = "smartbilling2024"

init_db()

def get_db():
    conn = sqlite3.connect("billing.db")
    conn.row_factory = sqlite3.Row
    return conn

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/catalog")
def catalog():
    return render_template("visual_catalog_new.html")

@app.route("/product-list")
def product_list():
    return render_template("catalog.html")

# ---------------- OWNER ---------------- #

@app.route("/owner-register", methods=["GET", "POST"])
def owner_register():
    if request.method == "POST":
        shop_name = request.form["shop_name"]
        shop_code = request.form["shop_code"]
        password  = generate_password_hash(request.form["password"])
        shop_address = request.form.get("shop_address", "").strip()
        gst_number = request.form.get("gst_number", "").strip()

        db = get_db()
        try:
            db.execute("INSERT INTO shops (shop_name, shop_code, password, shop_address, gst_number) VALUES (?, ?, ?, ?, ?)",
                (shop_name, shop_code, password, shop_address, gst_number))
            db.commit()
            flash("Shop registered!", "success")
            return redirect(url_for("owner_login"))
        except sqlite3.IntegrityError:
            flash("Shop code already exists!", "error")
        finally:
            db.close()

    return render_template("owner_register.html")

@app.route("/owner-login", methods=["GET", "POST"])
def owner_login():
    if request.method == "POST":
        shop_code = request.form["shop_code"]
        password  = request.form["password"]

        db = get_db()
        shop = db.execute("SELECT * FROM shops WHERE shop_code=?",
                          (shop_code,)).fetchone()
        db.close()

        if shop and (check_password_hash(shop["password"], password) or shop["password"] == password):
            session["shop_code"] = shop["shop_code"]
            session["shop_name"] = shop["shop_name"]
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid login!", "error")

    return render_template("owner_login.html")

@app.route("/dashboard")
def dashboard():
    if "shop_code" not in session:
        return redirect(url_for("owner_login"))

    db = get_db()
    products = db.execute("SELECT * FROM products WHERE shop_code=?",
                          (session["shop_code"],)).fetchall()

    categories = db.execute("SELECT DISTINCT category FROM products WHERE shop_code=?",
                            (session["shop_code"],)).fetchall()

    bills_count = db.execute("SELECT COUNT(*) AS count FROM bills WHERE shop_code=?",
                             (session["shop_code"],)).fetchone()["count"]

    recent_bills = db.execute(
        "SELECT bill_number, customer_name, final_amount, created_at FROM bills WHERE shop_code=? ORDER BY created_at DESC LIMIT 5",
        (session["shop_code"],)
    ).fetchall()

    shop = db.execute("SELECT shop_address, gst_number FROM shops WHERE shop_code=?",
                      (session["shop_code"],)).fetchone()

    db.close()

    return render_template("dashboard.html", products=products, categories=categories,
                           bills_count=bills_count, recent_bills=recent_bills,
                           shop_address=shop["shop_address"] if shop else "",
                           gst_number=shop["gst_number"] if shop else "")

@app.route("/update-product/<int:id>", methods=["POST"])
def update_product(id):
    if "shop_code" not in session:
        return redirect(url_for("owner_login"))

    price = request.form.get("price")
    if not price:
        flash("Price is required.", "error")
        return redirect(url_for("dashboard"))

    try:
        price_value = float(price)
    except ValueError:
        flash("Invalid price value.", "error")
        return redirect(url_for("dashboard"))

    db = get_db()
    db.execute("UPDATE products SET price=? WHERE id=? AND shop_code=?",
               (price_value, id, session["shop_code"]))
    db.commit()
    db.close()

    flash("Product price updated successfully.", "success")
    return redirect(url_for("dashboard"))

@app.route("/add-product", methods=["POST"])
def add_product():
    if "shop_code" not in session:
        return redirect(url_for("owner_login"))

    categories = request.form.getlist("category")
    brands = request.form.getlist("brand")
    sizes = request.form.getlist("size")
    prices = request.form.getlist("price")
    product_names = request.form.getlist("product_name")

    db = get_db()
    added_count = 0
    for i in range(len(categories)):
        if categories[i] and brands[i] and sizes[i] and prices[i] and product_names[i]:
            try:
                db.execute("""INSERT INTO products 
                    (shop_code, category, brand, size, product_name, price)
                    VALUES (?, ?, ?, ?, ?, ?)""",
                    (session["shop_code"], categories[i], brands[i], sizes[i], product_names[i], float(prices[i])))
                added_count += 1
            except (ValueError, sqlite3.Error):
                pass
    
    db.commit()
    db.close()

    if added_count > 0:
        flash(f"{added_count} product(s) added!", "success")
    else:
        flash("No products added. Please check your inputs.", "error")
    
    return redirect(url_for("dashboard"))

@app.route("/delete-product/<int:id>", methods=["POST"])
def delete_product(id):
    if "shop_code" not in session:
        return redirect(url_for("owner_login"))

    db = get_db()
    db.execute("DELETE FROM products WHERE id=? AND shop_code=?", (id, session["shop_code"]))
    db.commit()
    db.close()
    return redirect(url_for("dashboard"))

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.", "success")
    return redirect(url_for("owner_login"))

@app.route("/search-bill", methods=["GET", "POST"])
def search_bill():
    bill = None
    error = None
    success = None
    bill_number = request.values.get("bill_number", "").strip().upper()

    if bill_number:
        db = get_db()
        row = db.execute("SELECT * FROM bills WHERE bill_number=?", (bill_number,)).fetchone()
        db.close()
        if row:
            bill = dict(row)
            bill["items"] = json.loads(bill.get("items") or "[]")
            # Ensure all numeric fields have defaults
            bill["original_total"] = bill.get("original_total") or 0
            bill["discount_percent"] = bill.get("discount_percent") or 0
            bill["discount_amount"] = bill.get("discount_amount") or 0
            bill["final_amount"] = bill.get("final_amount") or 0
        else:
            error = "Bill not found. Please check the bill number."

    return render_template("search_bill.html", bill=bill, error=error, success=success, bill_number=bill_number)

@app.route("/apply-discount", methods=["POST"])
def apply_discount():
    bill_number = request.form.get("bill_number", "").strip().upper()
    try:
        discount_percent = float(request.form.get("discount_percent", 0))
    except ValueError:
        discount_percent = 0.0
    discount_percent = max(0.0, min(discount_percent, 100.0))

    db = get_db()
    bill = db.execute("SELECT * FROM bills WHERE bill_number=?", (bill_number,)).fetchone()
    success = None
    if bill:
        original_total = bill["original_total"] or 0
        discount_amount = round(original_total * discount_percent / 100, 2)
        final_amount = round(original_total - discount_amount, 2)
        db.execute(
            "UPDATE bills SET discount_percent=?, discount_amount=?, final_amount=? WHERE bill_number=?",
            (discount_percent, discount_amount, final_amount, bill_number)
        )
        db.commit()
        db.close()
        return redirect(url_for("view_bill", bill_number=bill_number))
    else:
        db.close()
        return render_template("search_bill.html", bill=None, success=None, bill_number=bill_number, error="Bill not found. Please check the bill number.")

@app.route("/bill/<bill_number>")
def view_bill(bill_number):
    db = get_db()
    bill = db.execute("SELECT * FROM bills WHERE bill_number=?", (bill_number.strip().upper(),)).fetchone()
    if not bill:
        db.close()
        flash("Bill not found.", "error")
        return redirect(url_for("dashboard"))

    shop = db.execute("SELECT shop_name, shop_address, gst_number FROM shops WHERE shop_code=?", (bill["shop_code"],)).fetchone()
    db.close()

    bill = dict(bill)
    bill["items"] = json.loads(bill.get("items") or "[]")
    bill["original_total"] = bill.get("original_total") or 0
    bill["discount_percent"] = bill.get("discount_percent") or 0
    bill["discount_amount"] = bill.get("discount_amount") or 0
    bill["final_amount"] = bill.get("final_amount") or 0

    return render_template("bill.html",
                           shop_name=shop["shop_name"] if shop else bill.get("shop_code"),
                           shop_address=shop["shop_address"] if shop else "",
                           gst_number=shop["gst_number"] if shop else "",
                           customer_name=bill.get("customer_name"),
                           bill_number=bill.get("bill_number"),
                           bill_items=bill["items"],
                           total=bill["original_total"],
                           discount_percent=bill["discount_percent"],
                           discount_amount=bill["discount_amount"],
                           final_amount=bill["final_amount"])

@app.route("/download-bill/<bill_number>")
def download_bill(bill_number):
    db = get_db()
    bill = db.execute("SELECT * FROM bills WHERE bill_number=?", (bill_number.strip().upper(),)).fetchone()
    if not bill:
        db.close()
        flash("Bill not found.", "error")
        return redirect(url_for("dashboard"))

    shop = db.execute("SELECT shop_name, shop_address, gst_number FROM shops WHERE shop_code=?", (bill["shop_code"],)).fetchone()
    db.close()

    bill = dict(bill)
    bill["items"] = json.loads(bill.get("items") or "[]")
    bill["original_total"] = bill.get("original_total") or 0
    bill["discount_percent"] = bill.get("discount_percent") or 0
    bill["discount_amount"] = bill.get("discount_amount") or 0
    bill["final_amount"] = bill.get("final_amount") or 0

    buffer = io.BytesIO()
    width, height = letter
    c = canvas.Canvas(buffer, pagesize=letter)
    margin = 50
    y = height - margin

    c.setFont("Helvetica-Bold", 20)
    c.drawCentredString(width / 2, y, "ESTIMATE")
    y -= 32

    c.setFont("Helvetica-Bold", 14)
    c.drawCentredString(width / 2, y, shop["shop_name"] if shop else bill.get("shop_code"))
    y -= 20

    c.setFont("Helvetica", 10)
    if shop and shop["shop_address"]:
        c.drawCentredString(width / 2, y, shop["shop_address"])
        y -= 16
    if shop and shop["gst_number"]:
        c.drawCentredString(width / 2, y, f"GST: {shop['gst_number']}")
        y -= 16

    c.drawCentredString(width / 2, y, "Electrical & Hardware Shop")
    y -= 24
    c.setStrokeColor(colors.HexColor("#444444"))
    c.setLineWidth(1)
    c.line(margin, y, width - margin, y)
    y -= 24

    c.setFont("Helvetica-Bold", 10)
    c.drawString(margin, y, f"Bill Number: {bill.get('bill_number')}")
    c.drawString(margin + 260, y, f"Customer: {bill.get('customer_name')}")
    c.drawRightString(width - margin, y, f"Discount: {bill.get('discount_percent')}%")
    y -= 18

    c.line(margin, y, width - margin, y)
    y -= 20

    c.setStrokeColor(colors.HexColor("#e94560"))
    c.setFillColor(colors.HexColor("#e94560"))
    c.rect(margin, y - 4, width - 2 * margin, 18, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(margin + 4, y, "#")
    c.drawString(margin + 39, y, "Product")
    c.drawRightString(width - margin - 220, y, "Price")
    c.drawRightString(width - margin - 130, y, "Qty")
    c.drawRightString(width - margin, y, "Subtotal")
    y -= 24

    c.setFont("Helvetica", 10)
    c.setFillColor(colors.black)
    for index, item in enumerate(bill["items"], start=1):
        if y < margin + 80:
            c.showPage()
            y = height - margin
        c.drawString(margin, y, str(index))
        c.drawString(margin + 35, y, item.get("name", ""))
        c.drawRightString(width - margin - 220, y, f"Rs.{item.get('price', 0):.2f}")
        c.drawRightString(width - margin - 130, y, str(item.get("qty", 0)))
        c.drawRightString(width - margin, y, f"Rs.{item.get('subtotal', 0):.2f}")
        y -= 16

    y -= 12
    c.line(margin, y, width - margin, y)
    y -= 18

    c.setFont("Helvetica-Bold", 11)
    c.drawRightString(width - margin, y, f"Subtotal: Rs.{bill.get('original_total', 0):.2f}")
    y -= 16
    c.drawRightString(width - margin, y, f"Discount ({bill.get('discount_percent', 0)}%): - Rs.{bill.get('discount_amount', 0):.2f}")
    y -= 18
    c.drawRightString(width - margin, y, f"Total: Rs.{bill.get('final_amount', 0):.2f}")
    y -= 26

    c.setFont("Helvetica", 10)
    c.drawCentredString(width / 2, y, "Thank you for your business!")
    c.showPage()
    c.save()
    buffer.seek(0)

    response = app.make_response(buffer.getvalue())
    response.headers["Content-Type"] = "application/pdf"
    response.headers["Content-Disposition"] = f'attachment; filename="{bill_number}.pdf"'
    return response

# ---------------- CUSTOMER ---------------- #

@app.route("/customer", methods=["GET", "POST"])
def customer():
    products = []
    shop_name = ""
    shop_code = ""

    if request.method == "POST":
        shop_code = request.form["shop_code"].strip()

        db = get_db()
        shop = db.execute("SELECT * FROM shops WHERE shop_code=?", (shop_code,)).fetchone()

        if shop:
            shop_name = shop["shop_name"]
            products = [dict(row) for row in db.execute("SELECT * FROM products WHERE shop_code=?", (shop_code,)).fetchall()]
        else:
            flash("Invalid shop code!", "error")

        db.close()

    return render_template("customer.html", products=products, shop_name=shop_name, shop_code=shop_code)

@app.route("/generate-bill", methods=["POST"])
def generate_bill():
    shop_name = request.form.get("shop_name", "Smart Billing")
    customer_name = request.form.get("customer_name", "Walk-in Customer").strip()
    shop_code = request.form.get("shop_code")

    if not customer_name:
        customer_name = "Walk-in Customer"

    total = 0
    bill_items = []

    db = get_db()
    products = db.execute("SELECT * FROM products WHERE shop_code=?",
                          (shop_code,)).fetchall()

    for p in products:
        qty = int(request.form.get(f"qty_{p['id']}", 0))
        if qty > 0:
            subtotal = qty * p["price"]
            total += subtotal
            bill_items.append({
                "name": p["product_name"],
                "qty": qty,
                "price": p["price"],
                "subtotal": subtotal
            })

    if not bill_items:
        db.close()
        flash("Please select at least one product quantity to generate the bill.", "error")
        return redirect(url_for("customer"))

    bill_json = json.dumps(bill_items)
    original_total = round(total, 2)
    discount_percent = 0.0
    discount_amount = 0.0
    final_amount = original_total

    cursor = db.execute(
        "INSERT INTO bills (shop_code, customer_name, items, original_total, discount_percent, discount_amount, final_amount) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (shop_code, customer_name, bill_json, original_total, discount_percent, discount_amount, final_amount)
    )
    bill_id = cursor.lastrowid
    bill_number = f"BILL-{bill_id:06d}"
    db.execute("UPDATE bills SET bill_number=? WHERE id=?", (bill_number, bill_id))
    db.commit()
    db.close()

    return render_template("bill.html",
                           shop_name=shop_name,
                           customer_name=customer_name,
                           bill_number=bill_number,
                           bill_items=bill_items,
                           total=original_total,
                           discount_percent=discount_percent,
                           discount_amount=discount_amount,
                           final_amount=final_amount)

if __name__ == "__main__":
    app.run(debug=True)