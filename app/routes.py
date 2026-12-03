import uuid, re, math, secrets, hashlib, hmac, smtplib
from datetime import datetime, timedelta
from email.message import EmailMessage
from functools import wraps
from sqlalchemy import update, case, or_
from pathlib import Path
from urllib.parse import urlparse
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, current_app, session
from flask_login import login_user, logout_user, login_required, current_user
from PIL import Image
from .extensions import db, limiter
from .models import User, Category, Listing, ListingImage, Favorite, Order, CartItem, LoginVerification

main = Blueprint("main", __name__)
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
CONDITIONS = ["Brand New", "Like New", "Gently Used", "Used", "Heavily Used"]
STATUSES = ["Available", "Reserved", "Sold"]
CATEGORIES = ["TUP Uniforms","PATHFIT Uniforms", "NSTP Uniforms", "Secondhand Wearables", "Food", "ACSO Merchandise", "Handcrafted Items", "School Supplies", "Electronics and Gadgets", "Books and Learning Materials", "Accessories", "Others"]


def is_safe_redirect_target(target):
    """Allow only redirects that resolve back to this application's host."""
    if not target:
        return False
    candidate = urlparse(target)
    # Accept only local absolute paths; this also avoids trusting the Host header.
    return (target.startswith("/") and not target.startswith("//")
            and not candidate.scheme and not candidate.netloc and "\\" not in target)


def seed_categories():
    for name in CATEGORIES:
        if not Category.query.filter_by(name=name).first():
            db.session.add(Category(name=name, is_active=True))
    db.session.commit()

def save_images(files, max_files=5):
    """Validate and save a small set of raster images; clean up on any failure."""
    selected = [file for file in files if file and file.filename]
    if len(selected) > max_files:
        raise ValueError(f"You can upload a maximum of {max_files} photo(s).")

    saved = []
    created_paths = []
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
    upload_dir.mkdir(parents=True, exist_ok=True)
    format_extensions = {"JPEG": {"jpg", "jpeg"}, "PNG": {"png"}, "WEBP": {"webp"}}
    try:
        for file in selected:
            ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
            if ext not in ALLOWED_EXTENSIONS:
                raise ValueError("Only JPG, PNG, and WEBP images are allowed.")
            filename = f"{uuid.uuid4().hex}.{ext}"
            path = upload_dir / filename
            file.save(path)
            created_paths.append(path)
            with Image.open(path) as img:
                image_format = img.format
                width, height = img.size
                img.verify()
            if image_format not in format_extensions or ext not in format_extensions[image_format]:
                path.unlink(missing_ok=True)
                raise ValueError("The image content must match its JPG, PNG, or WEBP file extension.")
            if width < 1 or height < 1 or width * height > 40_000_000:
                path.unlink(missing_ok=True)
                raise ValueError("Images must be no larger than 40 megapixels.")
            saved.append(filename)
    except Image.DecompressionBombError as exc:
        for path in created_paths:
            path.unlink(missing_ok=True)
        raise ValueError("One of the images is too large to process safely.") from exc
    except Exception as exc:
        for path in created_paths:
            path.unlink(missing_ok=True)
        if isinstance(exc, (OSError, Image.DecompressionBombWarning)):
            raise ValueError("One of the uploaded files could not be processed as an image.") from exc
        raise
    return saved

@main.route("/")
def home():
    featured = Listing.query.filter_by(status="Available", moderation_status="normal").order_by(Listing.created_at.desc()).limit(8).all()
    categories = Category.query.filter_by(is_active=True).order_by(Category.name).all()
    return render_template("home.html", featured=featured, categories=categories)

@main.route("/marketplace")
def marketplace():
    query = Listing.query.filter_by(moderation_status="normal")
    term = request.args.get("q", "").strip()
    category_id = request.args.get("category", type=int)
    condition = request.args.get("condition", "")
    status = request.args.get("status", "Available")
    min_price = request.args.get("min_price", type=float)
    max_price = request.args.get("max_price", type=float)
    sort = request.args.get("sort", "newest")

    if term:
        like = f"%{term}%"
        query = query.join(User).filter(
            or_(Listing.title.ilike(like), Listing.description.ilike(like),
                   User.username.ilike(like), User.full_name.ilike(like))
        )
    if category_id:
        query = query.filter(Listing.category_id == category_id)
    if condition:
        query = query.filter(Listing.condition == condition)
    if status in STATUSES:
        query = query.filter(Listing.status == status)
    else:
        query = query.filter(Listing.status != "Sold")
    if min_price is not None:
        query = query.filter(Listing.price >= min_price)
    if max_price is not None:
        query = query.filter(Listing.price <= max_price)

    if sort == "oldest":
        query = query.order_by(Listing.created_at.asc())
    elif sort == "price_low":
        query = query.order_by(Listing.price.asc())
    elif sort == "price_high":
        query = query.order_by(Listing.price.desc())
    else:
        query = query.order_by(Listing.created_at.desc())

    return render_template("marketplace.html", listings=query.all(),
        categories=Category.query.filter_by(is_active=True).order_by(Category.name).all(),
        conditions=CONDITIONS, filters=request.args)

@main.route("/listing/<int:listing_id>")
def listing_detail(listing_id):
    listing = db.get_or_404(Listing, listing_id)
    is_seller = current_user.is_authenticated and current_user.id == listing.seller_id
    is_buyer = current_user.is_authenticated and Order.query.filter_by(
        buyer_id=current_user.id, listing_id=listing.id
    ).first() is not None
    if listing.status == "Sold" and not (is_seller or is_buyer):
        abort(404)
    if listing.moderation_status != "normal":
        if not current_user.is_authenticated or current_user.id != listing.seller_id:
            abort(404)
    related = Listing.query.filter(Listing.category_id == listing.category_id,
        Listing.id != listing.id, Listing.status == "Available",
        Listing.moderation_status == "normal").limit(4).all()
    return render_template("listing_detail.html", listing=listing, related=related)

@main.route("/listing/<int:listing_id>/buy", methods=["POST"])
@login_required
def buy_listing(listing_id):
    order_quantity = request.form.get("quantity", type=int)
    if order_quantity is None or order_quantity < 1:
        flash("Please enter a valid quantity.", "error")
        return redirect(url_for("main.listing_detail", listing_id=listing_id))
    listing = db.get_or_404(Listing, listing_id)
    if listing.seller_id == current_user.id:
        flash("You cannot buy your own listing.", "error")
        return redirect(url_for("main.listing_detail", listing_id=listing_id))
    if listing.status != "Available" or listing.moderation_status != "normal":
        flash("This product is not currently available.", "error")
        return redirect(url_for("main.marketplace"))
    unit_price = listing.price
    result = db.session.execute(update(Listing).where(
        Listing.id == listing_id, Listing.status == "Available",
        Listing.moderation_status == "normal", Listing.quantity >= order_quantity
    ).values(quantity=Listing.quantity - order_quantity, status=case(
        (Listing.quantity == order_quantity, "Sold"), else_=Listing.status)))
    if result.rowcount != 1:
        db.session.rollback()
        flash("Not enough stock is available. Please refresh the page and try again.", "error")
        return redirect(url_for("main.listing_detail", listing_id=listing_id))
    db.session.add(Order(buyer_id=current_user.id, listing_id=listing_id, quantity=order_quantity, unit_price=unit_price, status="Pending"))
    db.session.commit()
    flash("Your order was placed. The available quantity has been updated.", "success")
    return redirect(url_for("main.my_orders"))

@main.route("/my-orders")
@login_required
def my_orders():
    orders = Order.query.filter_by(buyer_id=current_user.id).order_by(Order.created_at.desc()).all()
    return render_template("my_orders.html", orders=orders, page_title="My Orders")

@main.route("/my-sales")
@login_required
def my_sales():
    orders = Order.query.join(Listing).filter(Listing.seller_id == current_user.id).order_by(Order.created_at.desc()).all()
    return render_template("my_orders.html", orders=orders, page_title="Orders for My Products", seller_view=True)

@main.route("/order/<int:order_id>/status", methods=["POST"])
@login_required
def update_order_status(order_id):
    order = db.get_or_404(Order, order_id)
    if order.listing.seller_id != current_user.id:
        abort(403)
    new_status = request.form.get("status")
    allowed_transitions = {"Pending": {"Confirmed", "Cancelled"}, "Confirmed": {"Completed"}}
    if new_status not in allowed_transitions.get(order.status, set()):
        flash("This order can no longer be changed.", "error")
        return redirect(url_for("main.my_sales"))
    result = db.session.execute(update(Order).where(Order.id == order.id, Order.status == order.status).values(status=new_status))
    if result.rowcount != 1:
        db.session.rollback()
        flash("This order was already updated.", "error")
        return redirect(url_for("main.my_sales"))
    if new_status == "Cancelled":
        db.session.execute(update(Listing).where(Listing.id == order.listing_id).values(quantity=Listing.quantity + order.quantity, status=case((Listing.status == "Sold", "Available"), else_=Listing.status)))
    db.session.commit()
    flash("Order status updated.", "success")
    return redirect(url_for("main.my_sales"))

@main.route("/register", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))
    values = {"full_name": "", "username": "", "email": "", "student_id": "", "program": "", "year_level": ""}
    errors = {}
    if request.method == "POST":
        values = {
            "full_name": request.form.get("full_name", "").strip(),
            "username": request.form.get("username", "").strip(),
            "email": request.form.get("email", "").strip().lower(),
            "student_id": request.form.get("student_id", "").strip().upper(),
            "program": request.form.get("program", "").strip(),
            "year_level": request.form.get("year_level", "").strip(),
        }
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if not values["full_name"] or len(values["full_name"]) > 120:
            errors["full_name"] = "Enter a full name of 120 characters or fewer."
        if not values["username"] or len(values["username"]) > 40:
            errors["username"] = "Enter a username of 40 characters or fewer."
        elif User.query.filter_by(username=values["username"]).first():
            errors["username"] = "That username is already registered."
        email_match = re.fullmatch(r"[A-Za-z0-9._%+-]+@(tup\.edu\.ph|gmail\.com)", values["email"], re.IGNORECASE)
        if not email_match or ".." in values["email"] or len(values["email"]) > 120:
            errors["email"] = "Use an email ending in @tup.edu.ph or @gmail.com."
        elif User.query.filter_by(email=values["email"]).first():
            errors["email"] = "That email address is already registered."
        if not re.fullmatch(r"TUPM-\d{2}-\d{4}", values["student_id"]):
            errors["student_id"] = "Use TUPM-YY-NNNN (example: TUPM-26-1234)."
        elif values["student_id"] and User.query.filter(User.student_id == values["student_id"]).first():
            errors["student_id"] = "That student ID is already registered."
        if len(values["program"]) > 100:
            errors["program"] = "Program / department must be 100 characters or fewer."
        if values["year_level"] and values["year_level"] not in {"1st Year", "2nd Year", "3rd Year", "4th Year", "5th Year", "Other"}:
            errors["year_level"] = "Please choose a valid year level."
        if len(values["year_level"]) > 30:
            errors["year_level"] = "Please choose a valid year level."
        if len(password) < 8 or len(password) > 128:
            errors["password"] = "Password must be between 8 and 128 characters. Please retype it."
        if not confirm or confirm != password:
            errors["confirm_password"] = "Passwords do not match. Please retype both fields."
        for field in errors:
            if field in values:
                values[field] = ""
        if errors:
            return render_template("auth.html", mode="register", values=values, errors=errors)
        user = User(
            full_name=values["full_name"], username=values["username"],
            email=values["email"], student_id=values["student_id"],
            program=values["program"], year_level=values["year_level"],
            eligibility_status="pending", account_status="active",
            is_active=True, is_admin=False
        )
        user.set_password(password)
        try:
            db.session.add(user)
            db.session.commit()
        except Exception:
            db.session.rollback()
            current_app.logger.exception("Could not save new account")
            flash("We could not create your account. Please check your details and try again.", "error")
            return render_template("auth.html", mode="register", values=values, errors=errors)
        login_user(user, remember=False, fresh=True)
        flash("Your account has been created. Welcome to Sari-Sari Tech!", "success")
        return redirect(url_for("main.home"))
    return render_template("auth.html", mode="register", values=values, errors=errors)


def _login_code_digest(challenge_id, code):
    secret = str(current_app.config["SECRET_KEY"]).encode("utf-8")
    message = f"{challenge_id}:{code}".encode("utf-8")
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def _mask_email(address):
    local, _, domain = address.partition("@")
    if not domain:
        return address
    visible = local[:1] if local else ""
    return f"{visible}{'*' * max(2, len(local) - 1)}@{domain}"


def _send_login_code_email(recipient, code):
    server = current_app.config.get("MAIL_SERVER")
    username = current_app.config.get("MAIL_USERNAME")
    password = current_app.config.get("MAIL_PASSWORD")
    sender = current_app.config.get("MAIL_DEFAULT_SENDER") or username
    if not all((server, username, password, sender)):
        raise RuntimeError("Email delivery is not configured.")

    message = EmailMessage()
    message["Subject"] = "Your Sari-Sari Tech login code"
    message["From"] = sender
    message["To"] = recipient
    message.set_content(
        f"Your Sari-Sari Tech login code is {code}.\n\n"
        f"It expires in {current_app.config['LOGIN_CODE_EXPIRY_MINUTES']} minutes. "
        "Do not share this code with anyone. If you did not request it, you can ignore this email."
    )

    host = server
    port = current_app.config["MAIL_PORT"]
    timeout = current_app.config["MAIL_TIMEOUT"]
    if current_app.config["MAIL_USE_SSL"]:
        with smtplib.SMTP_SSL(host, port, timeout=timeout) as smtp:
            smtp.login(username, password)
            smtp.send_message(message)
    else:
        with smtplib.SMTP(host, port, timeout=timeout) as smtp:
            smtp.ehlo()
            if current_app.config["MAIL_USE_TLS"]:
                smtp.starttls()
                smtp.ehlo()
            smtp.login(username, password)
            smtp.send_message(message)


def _start_login_verification(user):
    now = datetime.utcnow()
    latest = LoginVerification.query.filter_by(user_id=user.id).order_by(
        LoginVerification.created_at.desc()
    ).first()
    cooldown = current_app.config["LOGIN_CODE_RESEND_SECONDS"]
    if latest and (now - latest.created_at).total_seconds() < cooldown:
        return latest, False, "A code was already sent recently. Check your inbox or wait before requesting another."

    code = f"{secrets.randbelow(1_000_000):06d}"
    challenge_id = secrets.token_urlsafe(32)
    LoginVerification.query.filter_by(user_id=user.id).delete(synchronize_session=False)
    challenge = LoginVerification(
        challenge_id=challenge_id,
        user_id=user.id,
        code_hash=_login_code_digest(challenge_id, code),
        expires_at=now + timedelta(minutes=current_app.config["LOGIN_CODE_EXPIRY_MINUTES"]),
        attempts=0,
    )
    db.session.add(challenge)
    db.session.commit()
    try:
        _send_login_code_email(user.email, code)
    except Exception:
        db.session.delete(challenge)
        db.session.commit()
        current_app.logger.exception("Could not send login verification email")
        return None, False, "We couldn't send the email. Please try again in a moment."
    return challenge, True, f"Verification code sent to {_mask_email(user.email)}."


@main.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))

    if request.method == "POST":
        action = request.form.get("action", "send_code")

        if action in {"send_code", "resend_code"}:
            if action == "send_code":
                identity = request.form.get("identity", "").strip()
                password = request.form.get("password", "")
                user = User.query.filter(
                    or_(User.username == identity, User.email == identity.lower())
                ).first()
                if not user or not user.check_password(password):
                    flash("Invalid login details.", "error")
                    return render_template("auth.html", mode="login", step="credentials", identity=identity)
                if user.account_status != "active" or not user.is_active:
                    flash("Your account has been disabled.", "error")
                    return redirect(url_for("main.login"))
                next_url = request.args.get("next", "")
                session.clear()
                session["login_next"] = next_url if is_safe_redirect_target(next_url) else ""
            else:
                challenge_id = session.get("login_challenge_id")
                existing = LoginVerification.query.filter_by(challenge_id=challenge_id).first() if challenge_id else None
                if not existing:
                    session.pop("login_challenge_id", None)
                    flash("Your verification session expired. Please enter your login details again.", "error")
                    return render_template("auth.html", mode="login", step="credentials")
                user = db.session.get(User, existing.user_id)
                if not user or not user.is_active or user.account_status != "active":
                    session.clear()
                    flash("Your account is unavailable. Please log in again.", "error")
                    return render_template("auth.html", mode="login", step="credentials")

            challenge, sent, message = _start_login_verification(user)
            if challenge:
                session["login_challenge_id"] = challenge.challenge_id
                session["login_email"] = _mask_email(user.email)
            if sent:
                flash(message, "success")
            else:
                flash(message, "error" if not challenge else "success")
            return render_template(
                "auth.html", mode="login", step="verify",
                masked_email=session.get("login_email", _mask_email(user.email))
            )

        if action == "verify_code":
            challenge_id = session.get("login_challenge_id")
            challenge = LoginVerification.query.filter_by(challenge_id=challenge_id).first() if challenge_id else None
            if not challenge:
                session.clear()
                flash("Your verification session expired. Please enter your login details again.", "error")
                return render_template("auth.html", mode="login", step="credentials")

            now = datetime.utcnow()
            if challenge.expires_at <= now:
                db.session.delete(challenge)
                db.session.commit()
                session.clear()
                flash("That code has expired. Please enter your login details and request a new one.", "error")
                return render_template("auth.html", mode="login", step="credentials")

            if challenge.attempts >= 5:
                db.session.delete(challenge)
                db.session.commit()
                session.clear()
                flash("Too many incorrect attempts. Please start the login process again.", "error")
                return render_template("auth.html", mode="login", step="credentials")

            code = request.form.get("code", "").strip()
            expected = challenge.code_hash
            supplied = _login_code_digest(challenge.challenge_id, code) if re.fullmatch(r"\d{6}", code) else ""
            if not supplied or not hmac.compare_digest(expected, supplied):
                challenge.attempts += 1
                if challenge.attempts >= 5:
                    db.session.delete(challenge)
                    db.session.commit()
                    session.clear()
                    flash("Too many incorrect attempts. Please start the login process again.", "error")
                    return render_template("auth.html", mode="login", step="credentials")
                db.session.commit()
                remaining = 5 - challenge.attempts
                flash(f"Incorrect code. {remaining} attempt(s) remaining.", "error")
                return render_template(
                    "auth.html", mode="login", step="verify",
                    masked_email=session.get("login_email", "")
                )

            user = db.session.get(User, challenge.user_id)
            if not user or not user.is_active or user.account_status != "active":
                db.session.delete(challenge)
                db.session.commit()
                session.clear()
                flash("Your account is unavailable. Please contact the administrator.", "error")
                return render_template("auth.html", mode="login", step="credentials")

            next_url = session.get("login_next", "")
            LoginVerification.query.filter_by(user_id=user.id).delete(synchronize_session=False)
            db.session.commit()
            session.clear()
            login_user(user, remember=False, fresh=True)
            flash("Email verified. Welcome back!", "success")
            return redirect(next_url if is_safe_redirect_target(next_url) else url_for("main.home"))

        flash("Invalid login action. Please try again.", "error")
        return render_template("auth.html", mode="login", step="credentials")

    if session.get("login_challenge_id"):
        challenge = LoginVerification.query.filter_by(
            challenge_id=session["login_challenge_id"]
        ).first()
        if challenge and challenge.expires_at > datetime.utcnow():
            return render_template(
                "auth.html", mode="login", step="verify",
                masked_email=session.get("login_email", "")
            )
        session.clear()
    return render_template("auth.html", mode="login", step="credentials")


@main.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("main.home"))



def normalize_facebook_url(value):
    """Accept only Facebook profile/page URLs, not arbitrary external URLs."""
    value = (value or "").strip()
    if not value:
        return None
    if not value.startswith(("https://", "http://")):
        value = "https://" + value
    parsed = urlparse(value)
    host = (parsed.hostname or "").lower()
    allowed_hosts = {"facebook.com", "www.facebook.com", "m.facebook.com", "fb.me", "www.fb.me"}
    if parsed.scheme != "https" or host not in allowed_hosts or not parsed.path.strip("/"):
        raise ValueError("Enter a valid Facebook profile or Page link (for example, https://www.facebook.com/yourname).")
    return value


@main.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        program = request.form.get("program", "").strip()
        year_level = request.form.get("year_level", "").strip()
        bio = request.form.get("bio", "").strip()
        try:
            facebook_url = normalize_facebook_url(request.form.get("facebook_url"))
            if not full_name:
                raise ValueError("Your name cannot be empty.")
            if len(full_name) > 120 or len(program) > 100 or len(year_level) > 30 or len(bio) > 500:
                raise ValueError("Please keep your name, program, year level, and bio within the indicated limits.")
            if year_level and year_level not in {"1st Year", "2nd Year", "3rd Year", "4th Year", "5th Year", "Graduate"}:
                raise ValueError("Please choose a valid year level.")

            old_photo = current_user.profile_photo
            photo = request.files.get("profile_photo")
            uploaded = save_images([photo]) if photo and photo.filename else []
            current_user.full_name = full_name
            current_user.program = program or None
            current_user.year_level = year_level or None
            current_user.bio = bio or None
            current_user.facebook_url = facebook_url
            if uploaded:
                current_user.profile_photo = uploaded[0]
            db.session.commit()

            if uploaded and old_photo:
                old_path = Path(current_app.config["UPLOAD_FOLDER"]) / old_photo
                old_path.unlink(missing_ok=True)
            flash("Your profile has been updated.", "success")
            return redirect(url_for("main.profile"))
        except ValueError as exc:
            db.session.rollback()
            for filename in locals().get("uploaded", []):
                (Path(current_app.config["UPLOAD_FOLDER"]) / filename).unlink(missing_ok=True)
            flash(str(exc), "error")
        except Exception:
            db.session.rollback()
            for filename in locals().get("uploaded", []):
                (Path(current_app.config["UPLOAD_FOLDER"]) / filename).unlink(missing_ok=True)
            current_app.logger.exception("Could not update profile")
            flash("We could not update your profile. Please try again.", "error")

    return render_template("profile.html", profile_user=current_user, editable=True)


@main.route("/user/<username>")
def public_profile(username):
    profile_user = User.query.filter_by(username=username).first_or_404()
    return render_template("profile.html", profile_user=profile_user, editable=False)


@main.route("/sell", methods=["GET", "POST"])
@login_required
def sell():
    if not current_user.is_active:
        flash("Your account must be active before posting listings.", "error")
        return redirect(url_for("main.home"))
    if request.method == "POST":
        try:
            title = request.form.get("title", "").strip()
            description = request.form.get("description", "").strip()
            category_id = request.form.get("category_id", type=int)
            price = request.form.get("price", type=float)
            quantity = request.form.get("quantity", type=int)
            condition = request.form.get("condition", "")
            category = db.session.get(Category, category_id) if category_id else None
            if (not title or len(title) > 120 or not description or len(description) > 3000
                    or not category or price is None or not math.isfinite(price) or price < 0
                    or price > 1_000_000_000 or quantity < 1 or quantity > 10000
                    or condition not in CONDITIONS):
                raise ValueError("Please complete the required fields with valid values. Keep the title within 120 characters, description within 3,000 characters, price within ₱1 billion, and quantity between 1 and 10,000.")
            extra_fields = {
                "size": (request.form.get("size", "").strip(), 10),
                "fit": (request.form.get("fit", "").strip(), 30),
                "program": (request.form.get("program", "").strip(), 100),
                "item_type": (request.form.get("item_type", "").strip(), 80),
                "meeting_location": (request.form.get("meeting_location", "").strip(), 120),
            }
            if any(len(value) > limit for value, limit in extra_fields.values()):
                raise ValueError("One or more additional product details exceed the allowed length.")
            uploaded = save_images(request.files.getlist("photos"), max_files=5)
            if not uploaded:
                raise ValueError("Please upload at least one product photo.")
            listing = Listing(seller_id=current_user.id, category_id=category.id,
                title=title, description=description, price=price, quantity=quantity,
                negotiable=bool(request.form.get("negotiable")), condition=condition,
                size=request.form.get("size", "").strip(), fit=request.form.get("fit", "").strip(),
                program=request.form.get("program", "").strip(), item_type=request.form.get("item_type", "").strip(),
                meeting_location=request.form.get("meeting_location", "").strip())
            db.session.add(listing)
            db.session.flush()
            for i, filename in enumerate(uploaded):
                db.session.add(ListingImage(listing_id=listing.id, filename=filename, position=i))
            db.session.commit()
            flash("Your listing has been published.", "success")
            return redirect(url_for("main.listing_detail", listing_id=listing.id))
        except ValueError as exc:
            db.session.rollback()
            for filename in locals().get("uploaded", []):
                (Path(current_app.config["UPLOAD_FOLDER"]) / filename).unlink(missing_ok=True)
            flash(str(exc), "error")
        except Exception:
            db.session.rollback()
            for filename in locals().get("uploaded", []):
                (Path(current_app.config["UPLOAD_FOLDER"]) / filename).unlink(missing_ok=True)
            current_app.logger.exception("Could not publish listing")
            flash("We could not publish your listing. Please try again.", "error")
    return render_template("sell.html", categories=Category.query.filter_by(is_active=True).order_by(Category.name).all(), conditions=CONDITIONS)

@main.route("/my-listings")
@login_required
def my_listings():
    listings = Listing.query.filter_by(seller_id=current_user.id).order_by(Listing.created_at.desc()).all()
    return render_template("my_listings.html", listings=listings)

@main.route("/listing/<int:listing_id>/status", methods=["POST"])
@login_required
def update_status(listing_id):
    listing = db.get_or_404(Listing, listing_id)
    if listing.seller_id != current_user.id:
        abort(403)
    status = request.form.get("status")
    if status not in STATUSES:
        abort(400)
    if status == "Available" and listing.quantity < 1:
        flash("Add available stock before marking this listing as Available.", "error")
        return redirect(url_for("main.my_listings"))
    listing.status = status
    db.session.commit()
    flash("Listing status updated.", "success")
    return redirect(url_for("main.my_listings"))

@main.route("/listing/<int:listing_id>/delete", methods=["POST"])
@login_required
def delete_listing(listing_id):
    listing = db.get_or_404(Listing, listing_id)
    if listing.seller_id != current_user.id:
        abort(403)
    if Order.query.filter_by(listing_id=listing.id).first():
        flash("This listing has order history and cannot be deleted. You can mark it as Sold instead.", "error")
        return redirect(url_for("main.my_listings"))
    CartItem.query.filter_by(listing_id=listing.id).delete(synchronize_session=False)
    image_names = [image.filename for image in listing.images]
    db.session.delete(listing)
    db.session.commit()
    for filename in image_names:
        (Path(current_app.config["UPLOAD_FOLDER"]) / filename).unlink(missing_ok=True)
    flash("Listing deleted.", "success")
    return redirect(url_for("main.my_listings"))

@main.route("/listing/<int:listing_id>/favorite", methods=["POST"])
@login_required
def toggle_favorite(listing_id):
    if not current_user.is_active:
        flash("Your account must be active before saving favorites.", "error")
        return redirect(url_for("main.login"))
    listing = db.get_or_404(Listing, listing_id)
    if listing.moderation_status != "normal" or listing.status == "Sold":
        abort(404)
    if listing.seller_id == current_user.id:
        flash("You cannot favorite your own listing.", "error")
    else:
        favorite = Favorite.query.filter_by(user_id=current_user.id, listing_id=listing.id).first()
        if favorite:
            db.session.delete(favorite)
            flash("Removed from favorites.", "success")
        else:
            db.session.add(Favorite(user_id=current_user.id, listing_id=listing.id))
            flash("Added to favorites.", "success")
        db.session.commit()
    return redirect(request.referrer or url_for("main.marketplace"))

@main.route("/favorites")
@login_required
def favorites():
    saved = [f.listing for f in current_user.favorites if f.listing.status != "Sold" and f.listing.moderation_status == "normal"]
    return render_template("favorites.html", listings=saved)


@main.route("/bag")
@login_required
def shopping_bag():
    items = CartItem.query.filter_by(user_id=current_user.id).order_by(CartItem.created_at.desc()).all()
    total = sum(item.listing.price * item.quantity for item in items if item.listing and item.listing.status == "Available")
    return render_template("shopping_bag.html", items=items, total=total)

@main.route("/listing/<int:listing_id>/bag", methods=["POST"])
@login_required
def add_to_bag(listing_id):
    listing = db.get_or_404(Listing, listing_id)
    quantity = request.form.get("quantity", type=int)
    if listing.seller_id == current_user.id:
        flash("You cannot add your own listing to your bag.", "error")
    elif listing.status != "Available" or listing.moderation_status != "normal" or listing.quantity < 1:
        flash("This product is no longer available.", "error")
    elif quantity is None or quantity < 1 or quantity > listing.quantity:
        flash("Please choose a quantity within the available stock.", "error")
    else:
        item = CartItem.query.filter_by(user_id=current_user.id, listing_id=listing.id).first()
        if item:
            if item.quantity + quantity > listing.quantity:
                flash("Your bag quantity would exceed the available stock.", "error")
                return redirect(url_for("main.listing_detail", listing_id=listing.id))
            item.quantity += quantity
        else:
            db.session.add(CartItem(user_id=current_user.id, listing_id=listing.id, quantity=quantity))
        db.session.commit()
        flash("Added to your bag. Stock will only change when you place the order.", "success")
    return redirect(url_for("main.shopping_bag"))

@main.route("/bag/item/<int:item_id>/update", methods=["POST"])
@login_required
def update_bag_item(item_id):
    item = CartItem.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    quantity = request.form.get("quantity", type=int)
    if quantity is None or quantity < 1 or quantity > item.listing.quantity:
        flash("Choose a quantity within the available stock.", "error")
    else:
        item.quantity = quantity
        db.session.commit()
        flash("Bag updated.", "success")
    return redirect(url_for("main.shopping_bag"))

@main.route("/bag/item/<int:item_id>/remove", methods=["POST"])
@login_required
def remove_bag_item(item_id):
    item = CartItem.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    db.session.delete(item)
    db.session.commit()
    flash("Item removed from your bag.", "success")
    return redirect(url_for("main.shopping_bag"))

@main.route("/bag/checkout", methods=["POST"])
@login_required
def checkout_bag():
    items = CartItem.query.filter_by(user_id=current_user.id).order_by(CartItem.id).all()
    if not items:
        flash("Your bag is empty.", "error")
        return redirect(url_for("main.shopping_bag"))
    try:
        for item in items:
            listing = db.session.execute(
                update(Listing).where(
                    Listing.id == item.listing_id,
                    Listing.seller_id != current_user.id,
                    Listing.status == "Available",
                    Listing.moderation_status == "normal",
                    Listing.quantity >= item.quantity
                ).values(
                    quantity=Listing.quantity - item.quantity,
                    status=case((Listing.quantity == item.quantity, "Sold"), else_=Listing.status)
                )
            )
            if listing.rowcount != 1:
                raise ValueError("One or more items no longer have enough stock. Your bag was not checked out.")
            db.session.add(Order(
                buyer_id=current_user.id,
                listing_id=item.listing_id,
                quantity=item.quantity,
                unit_price=item.listing.price,
                status="Pending"
            ))
        CartItem.query.filter_by(user_id=current_user.id).delete()
        db.session.commit()
        flash("Your orders have been placed successfully.", "success")
        return redirect(url_for("main.my_orders"))
    except ValueError as exc:
        db.session.rollback()
        flash(str(exc), "error")
        return redirect(url_for("main.shopping_bag"))


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


@main.route("/admin/users", methods=["GET"])
@login_required
@admin_required
def admin_users():
    search = request.args.get("q", "").strip()
    query = User.query
    if search:
        pattern = f"%{search}%"
        query = query.filter(or_(User.full_name.ilike(pattern), User.email.ilike(pattern), User.student_id.ilike(pattern)))
    users = query.order_by(User.created_at.desc()).all()
    return render_template("admin_users.html", users=users, search=search)


@main.route("/admin/users/<int:user_id>/toggle", methods=["POST"])
@login_required
@admin_required
def admin_toggle_user(user_id):
    user = db.get_or_404(User, user_id)
    action = request.form.get("action")
    if action not in {"enable", "disable"}:
        abort(400)
    if user.id == current_user.id and action == "disable":
        flash("You cannot disable your own admin account.", "error")
        return redirect(url_for("main.admin_users"))
    user.is_active = action == "enable"
    user.account_status = "active" if user.is_active else "disabled"
    db.session.commit()
    flash(f"Account for {user.full_name} has been {'enabled' if user.is_active else 'disabled'}.", "success")
    return redirect(url_for("main.admin_users"))
