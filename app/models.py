from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from .extensions import db, login_manager

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    username = db.Column(db.String(40), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    program = db.Column(db.String(100))
    year_level = db.Column(db.String(30))
    bio = db.Column(db.Text)
    facebook_url = db.Column(db.String(500))
    profile_photo = db.Column(db.String(255))
    role = db.Column(db.String(20), default="student", nullable=False)
    eligibility_status = db.Column(db.String(20), default="pending", nullable=False)
    account_status = db.Column(db.String(20), default="active", nullable=False)
    # Student IDs are private and displayed only in the admin user-management page.
    student_id = db.Column(db.String(20), unique=True, nullable=True, index=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    listings = db.relationship("Listing", backref="seller", lazy=True)
    favorites = db.relationship("Favorite", backref="user", lazy=True, cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

@login_manager.user_loader
def load_user(user_id):
    user = db.session.get(User, int(user_id))
    # Reject stale sessions immediately after an admin disables an account.
    if user and (not user.is_active or user.account_status != "active"):
        return None
    return user

class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

class Listing(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    seller_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("category.id"), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=False)
    price = db.Column(db.Float, nullable=False)
    negotiable = db.Column(db.Boolean, default=False)
    quantity = db.Column(db.Integer, default=1, nullable=False)
    condition = db.Column(db.String(30), nullable=False)
    size = db.Column(db.String(10))
    fit = db.Column(db.String(30))
    program = db.Column(db.String(100))
    item_type = db.Column(db.String(80))
    meeting_location = db.Column(db.String(120))
    status = db.Column(db.String(20), default="Available", nullable=False)
    moderation_status = db.Column(db.String(20), default="normal", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    category = db.relationship("Category")
    images = db.relationship("ListingImage", backref="listing", cascade="all, delete-orphan", order_by="ListingImage.position")
    favorites = db.relationship("Favorite", backref="listing", cascade="all, delete-orphan")

class ListingImage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    listing_id = db.Column(db.Integer, db.ForeignKey("listing.id"), nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    position = db.Column(db.Integer, default=0)

class Favorite(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    listing_id = db.Column(db.Integer, db.ForeignKey("listing.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    __table_args__ = (db.UniqueConstraint("user_id", "listing_id", name="unique_user_favorite"),)


class Order(db.Model):
    """A customer order that reserves stock from a marketplace listing."""
    id = db.Column(db.Integer, primary_key=True)
    buyer_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    listing_id = db.Column(db.Integer, db.ForeignKey("listing.id"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default="Pending", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    buyer = db.relationship(
        "User",
        foreign_keys=[buyer_id],
        backref=db.backref("orders", lazy=True)
    )
    listing = db.relationship(
        "Listing",
        foreign_keys=[listing_id],
        backref=db.backref("orders", lazy=True)
    )


class CartItem(db.Model):
    """A saved shopping-bag item; stock is not reduced until checkout."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    listing_id = db.Column(db.Integer, db.ForeignKey("listing.id"), nullable=False, index=True)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    user = db.relationship("User", backref=db.backref("cart_items", cascade="all, delete-orphan", lazy=True))
    listing = db.relationship("Listing")
    __table_args__ = (db.UniqueConstraint("user_id", "listing_id", name="unique_user_cart_listing"),)



class LoginVerification(db.Model):
    """Short-lived, single-use email code used to complete a login."""
    id = db.Column(db.Integer, primary_key=True)
    challenge_id = db.Column(db.String(64), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    code_hash = db.Column(db.String(64), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    attempts = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
