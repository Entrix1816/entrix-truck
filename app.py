# app.py - Complete corrected version
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import os
from datetime import timedelta
import shutil
from pathlib import Path
import requests
import json
from datetime import datetime, timedelta
import secrets
from werkzeug.utils import secure_filename
from functools import wraps
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv
import uuid
import random

load_dotenv()

app = Flask(__name__)

app.jinja_env.filters['float'] = float  # Add this line

# 🔴 CRITICAL: Session configuration for Paystack redirects
app.config.update(
    SESSION_COOKIE_SECURE=False,  # Set to True in production with HTTPS
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',  # Allows Paystack redirects
    PERMANENT_SESSION_LIFETIME=timedelta(hours=24),
    SECRET_KEY=os.getenv('SECRET_KEY', secrets.token_hex(32)),
    SQLALCHEMY_DATABASE_URI=os.getenv('DATABASE_URL'),
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    # Paystack config
    PAYSTACK_PUBLIC_KEY=os.getenv('PAYSTACK_PUBLIC_KEY'),
    PAYSTACK_SECRET_KEY=os.getenv('PAYSTACK_SECRET_KEY'),
    PAYSTACK_CALLBACK_URL=os.getenv('PAYSTACK_CALLBACK_URL', 'http://localhost:5000/payment/verify'),
    # Upload config
    UPLOAD_FOLDER='static/uploads/trucks',
    ALLOWED_EXTENSIONS={'png', 'jpg', 'jpeg', 'gif'},
    MAX_CONTENT_LENGTH=16 * 1024 * 1024
)

db = SQLAlchemy(app)

# Database Models
# Database Models - SIMPLER FIX: Use backref with unique names

class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_verified = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    verification_code = db.Column(db.String(6), nullable=True)
    code_expires = db.Column(db.DateTime)

    # Relationship - FIXED: Give unique backref names
    sell_requests = db.relationship('SellTruckRequest', backref='seller_user', lazy=True)
    orders = db.relationship('Order', backref='order_user', lazy=True)


class SellTruckRequest(db.Model):
    __tablename__ = 'sell_truck_requests'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    truck_title = db.Column(db.String(200), nullable=False)
    truck_type = db.Column(db.String(50), nullable=False)
    condition = db.Column(db.String(20), nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    description = db.Column(db.Text, nullable=False)
    image_urls = db.Column(db.Text)
    status = db.Column(db.String(20), default='PENDING')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class PasswordResetToken(db.Model):
    __tablename__ = 'password_reset_tokens'

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), nullable=False, index=True)
    token = db.Column(db.String(100), nullable=False, unique=True)
    verification_code = db.Column(db.String(6), nullable=False)
    is_verified = db.Column(db.Boolean, default=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def is_expired(self):
        return datetime.utcnow() > self.expires_at

class Order(db.Model):
    __tablename__ = 'orders'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)  # Optional for guest checkout
    truck_id = db.Column(db.Integer, db.ForeignKey('trucks.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    total_amount = db.Column(db.Numeric(12, 2), nullable=False)

    # Buyer information
    buyer_name = db.Column(db.String(100), nullable=False)
    buyer_email = db.Column(db.String(120), nullable=False)
    buyer_phone = db.Column(db.String(20), nullable=False)
    delivery_address = db.Column(db.Text, nullable=False)
    delivery_city = db.Column(db.String(50), nullable=False)
    delivery_state = db.Column(db.String(50), nullable=False)

    # Payment information
    payment_method = db.Column(db.String(20), nullable=False)  # 'pay_on_delivery', 'paystack'
    payment_status = db.Column(db.String(20), default='pending')  # 'pending', 'paid', 'failed'
    payment_reference = db.Column(db.String(100), nullable=True)  # For Paystack reference
    paystack_transaction_id = db.Column(db.String(100), nullable=True)

    # Order status
    order_status = db.Column(db.String(20), default='pending')  # 'pending', 'confirmed', 'shipped', 'delivered', 'cancelled'

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships - FIXED: Give unique backref names
    truck = db.relationship('Truck', backref='truck_orders')
    # No need to define user relationship here since it's defined in User model


class Truck(db.Model):
    __tablename__ = 'trucks'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    price = db.Column(db.Numeric(12, 2), nullable=False)
    condition = db.Column(db.String(50), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    location = db.Column(db.String(100), nullable=False)
    status = db.Column(db.String(20), default='AVAILABLE')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    images = db.relationship('TruckImage', backref='image_truck', lazy=True, cascade='all, delete-orphan')


class TruckImage(db.Model):
    __tablename__ = 'truck_images'

    id = db.Column(db.Integer, primary_key=True)
    truck_id = db.Column(db.Integer, db.ForeignKey('trucks.id'), nullable=False)
    image_url = db.Column(db.String(500), nullable=False)
    is_primary = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# Add this after the existing models, before helper functions

class RepairRequest(db.Model):
    __tablename__ = 'repair_requests'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)  # Optional
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    truck_brand = db.Column(db.String(50), nullable=False)
    truck_model = db.Column(db.String(50), nullable=False)
    truck_year = db.Column(db.String(4), nullable=False)
    issue_title = db.Column(db.String(200), nullable=False)
    issue_description = db.Column(db.Text, nullable=False)
    image_paths = db.Column(db.Text)  # Comma-separated image URLs
    status = db.Column(db.String(20), default='PENDING')  # PENDING, CONTACTED, CLOSED
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationship
    user = db.relationship('User', backref='repair_requests', lazy=True)

# Helper Functions
def allowed_file(filename):
    return '.' in filename and \
        filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


def create_order_from_session():
    """Create order from session data - WITH ENHANCED DEBUGGING"""
    print("=" * 50)
    print("🔍 CREATE_ORDER_FROM_SESSION CALLED")
    print("=" * 50)

    if 'checkout_data' not in session:
        print("❌ No checkout_data in session")
        return None, 'Session expired. Please start checkout again.'

    checkout_data = session['checkout_data']
    print(f"🔍 Checkout data keys: {checkout_data.keys()}")
    print(f"🔍 Truck ID: {checkout_data['truck_id']} (type: {type(checkout_data['truck_id'])})")
    print(f"🔍 Quantity: {checkout_data['quantity']} (type: {type(checkout_data['quantity'])})")
    print(f"🔍 Total Amount: {checkout_data['total_amount']} (type: {type(checkout_data['total_amount'])})")
    print(f"🔍 Payment Method: {checkout_data.get('payment_method')}")
    print(f"🔍 Payment Verified: {checkout_data.get('payment_verified')}")

    # 🔴 FIX: Convert data types if needed
    try:
        # Convert truck_id to int if it's a string
        truck_id = int(checkout_data['truck_id']) if isinstance(checkout_data['truck_id'], str) else checkout_data[
            'truck_id']

        # Convert quantity to int if it's a string
        quantity = int(checkout_data['quantity']) if isinstance(checkout_data['quantity'], str) else checkout_data[
            'quantity']

        # Convert total_amount to float if it's a string
        total_amount = float(checkout_data['total_amount']) if isinstance(checkout_data['total_amount'], str) else \
        checkout_data['total_amount']

        print(f"🔍 Converted truck_id: {truck_id} (type: {type(truck_id)})")
        print(f"🔍 Converted quantity: {quantity} (type: {type(quantity)})")
        print(f"🔍 Converted total_amount: {total_amount} (type: {type(total_amount)})")

    except (ValueError, TypeError) as e:
        print(f"❌ Data conversion error: {str(e)}")
        return None, 'Invalid data format. Please try again.'

    truck = Truck.query.get(truck_id)
    if not truck:
        print(f"❌ Truck not found with ID: {truck_id}")
        return None, 'Truck not found.'

    print(f"🔍 Truck found: {truck.name}")
    print(f"🔍 Current truck quantity: {truck.quantity} (type: {type(truck.quantity)})")

    # Check stock availability
    if quantity > truck.quantity:
        print(f"❌ Insufficient stock. Requested: {quantity}, Available: {truck.quantity}")
        return None, 'Sorry, the selected quantity is no longer available.'

    try:
        # Determine payment status
        payment_status = 'paid' if checkout_data.get('payment_method') == 'paystack' else 'pending'
        order_status = 'confirmed' if payment_status == 'paid' else 'pending'

        print(f"🔍 Setting payment_status: {payment_status}")
        print(f"🔍 Setting order_status: {order_status}")

        # 🔴 FIX: Get buyer info with defaults for missing fields
        buyer_info = checkout_data.get('buyer_info', {})
        buyer_name = buyer_info.get('name', 'Customer')
        buyer_email = buyer_info.get('email', '')
        buyer_phone = buyer_info.get('phone', '')
        delivery_address = buyer_info.get('address', '')
        delivery_city = buyer_info.get('city', '')
        delivery_state = buyer_info.get('state', '')

        # Create order
        order = Order(
            user_id=checkout_data.get('user_id'),
            truck_id=truck_id,
            quantity=quantity,
            total_amount=total_amount,
            buyer_name=buyer_name,
            buyer_email=buyer_email,
            buyer_phone=buyer_phone,
            delivery_address=delivery_address,
            delivery_city=delivery_city,
            delivery_state=delivery_state,
            payment_method=checkout_data.get('payment_method', 'pay_on_delivery'),
            payment_status=payment_status,
            order_status=order_status
        )

        # For Paystack, add reference if available
        if checkout_data.get('payment_method') == 'paystack':
            print(f"🔍 Adding Paystack details to order")
            if not checkout_data.get('payment_verified'):
                print(f"❌ Paystack payment not verified!")
                return None, "Paystack payment not verified"
            order.paystack_transaction_id = str(checkout_data.get('paystack_transaction_id', ''))
            order.payment_reference = str(checkout_data.get('paystack_reference', ''))
            print(f"🔍 Paystack transaction ID: {order.paystack_transaction_id}")
            print(f"🔍 Payment reference: {order.payment_reference}")

        # Reduce truck stock
        truck.quantity -= quantity
        if truck.quantity <= 0:
            truck.status = 'SOLD_OUT'

        print(f"🔍 Updated truck quantity: {truck.quantity}")

        db.session.add(order)
        db.session.commit()

        print(f"✅ Order #{order.id} saved to database")

        # Send email notifications
        print(f"📧 Attempting to send buyer confirmation email to: {order.buyer_email}")
        buyer_email_sent = send_order_confirmation_email_to_buyer(order, truck)

        print(f"📧 Attempting to send admin notification email")
        admin_email_sent = send_admin_order_notification(order, truck)

        if buyer_email_sent:
            print(f"✅ Buyer confirmation email sent successfully")
        else:
            print(f"❌ Buyer confirmation email FAILED")

        if admin_email_sent:
            print(f"✅ Admin notification email sent successfully")
        else:
            print(f"❌ Admin notification email FAILED")

        # Clear session data
        session.pop('checkout_data', None)
        if 'paystack_reference' in session:
            session.pop('paystack_reference', None)
        if 'paystack_data' in session:
            session.pop('paystack_data', None)

        print(f"✅ Session data cleared")
        print(f"✅ Returning order #{order.id}")

        return order, None

    except Exception as e:
        db.session.rollback()
        print(f"❌ Order creation error: {str(e)}")
        import traceback
        traceback.print_exc()
        return None, 'An error occurred while creating your order. Please try again.'

def send_verification_code_email(email, code):
    """Send verification code email using SMTP"""
    try:
        smtp_server = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
        smtp_port = int(os.getenv('SMTP_PORT', 587))
        smtp_username = os.getenv('SMTP_USERNAME')
        smtp_password = os.getenv('SMTP_PASSWORD')

        if not all([smtp_username, smtp_password]):
            print("SMTP credentials not configured in environment variables")
            return False

        msg = MIMEMultipart()
        msg['From'] = f"HeavyHaul Motors <{smtp_username}>"
        msg['To'] = email
        msg['Subject'] = "Your Verification Code - HeavyHaul Motors"

        body = f"""
        <html>
        <body style="font-family: Arial, sans-serif;">
            <h2>Welcome to HeavyHaul Motors!</h2>
            <p>Thank you for registering with us.</p>
            <p>Your verification code is:</p>
            <p style="margin: 30px 0; text-align: center;">
                <span style="font-size: 2.5rem; font-weight: bold; letter-spacing: 10px; 
                       background: #f5f7fa; padding: 20px 30px; border-radius: 10px; 
                       border: 2px dashed #0046aa;">
                    {code}
                </span>
            </p>
            <p>Enter this code on the verification page to complete your registration.</p>
            <p><strong>This code will expire in 15 minutes.</strong></p>
            <p>If you didn't request this code, please ignore this email.</p>
            <hr>
            <p style="color: #666; font-size: 12px;">
                HeavyHaul Motors | Nigeria's Premier Truck Dealership
            </p>
        </body>
        </html>
        """

        msg.attach(MIMEText(body, 'html'))

        try:
            with smtplib.SMTP(smtp_server, smtp_port, timeout=30) as server:
                server.starttls()
                server.login(smtp_username, smtp_password)
                server.send_message(msg)
                print(f"Verification code sent to {email}")
                return True
        except Exception as e:
            print(f"Error sending email: {str(e)}")
            return False

    except Exception as e:
        print(f"Failed to prepare verification email: {str(e)}")
        return False


def send_admin_sell_request_notification(sell_request):
    """Send email notification to admin about new sell request"""
    try:
        smtp_server = os.getenv('SMTP_SERVER')
        smtp_port = int(os.getenv('SMTP_PORT', 587))
        smtp_username = os.getenv('SMTP_USERNAME')
        smtp_password = os.getenv('SMTP_PASSWORD')
        admin_email = os.getenv('ADMIN_EMAIL', smtp_username)

        msg = MIMEMultipart()
        msg['From'] = f"HeavyHaul Motors <{smtp_username}>"
        msg['To'] = admin_email
        msg['Subject'] = f"🚚 New Truck Listing Request - {sell_request.truck_title}"

        user = User.query.get(sell_request.user_id)

        body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #0046aa;">🚚 NEW TRUCK LISTING REQUEST</h2>
                <div style="background: #fff3cd; padding: 20px; border-radius: 5px; margin: 20px 0;">
                    <h3 style="color: #856404;">Truck Details</h3>
                    <p><strong>Truck Title:</strong> {sell_request.truck_title}</p>
                    <p><strong>Type:</strong> {sell_request.truck_type}</p>
                    <p><strong>Condition:</strong> {sell_request.condition}</p>
                    <p><strong>Price:</strong> ₦{sell_request.price:,.2f}</p>
                    <p><strong>Seller Earnings (70%):</strong> ₦{(float(sell_request.price) * 0.7):,.2f}</p>
                    <p><strong>Commission (30%):</strong> ₦{(float(sell_request.price) * 0.3):,.2f}</p>
                </div>
                <div style="background: #f5f7fa; padding: 20px; border-radius: 5px; margin: 20px 0;">
                    <h3 style="color: #222;">Seller Information</h3>
                    <p><strong>Name:</strong> {user.name}</p>
                    <p><strong>Email:</strong> {user.email}</p>
                </div>
                <div style="margin-top: 20px; text-align: center;">
                    <a href="{request.host_url}admin/review-request/{sell_request.id}" 
                       style="background-color: #28a745; color: white; padding: 12px 24px; 
                              text-decoration: none; border-radius: 5px; font-weight: bold;">
                        Review This Request
                    </a>
                </div>
            </div>
        </body>
        </html>
        """

        msg.attach(MIMEText(body, 'html'))

        with smtplib.SMTP(smtp_server, smtp_port) as server:
            server.starttls()
            server.login(smtp_username, smtp_password)
            server.send_message(msg)

    except Exception as e:
        print(f"Failed to send admin notification: {e}")


def send_order_confirmation_email_to_buyer(order, truck):
    """Send order confirmation email to buyer"""
    print("=" * 40)
    print(f"📧 SEND_ORDER_CONFIRMATION_EMAIL_TO_BUYER CALLED")
    print(f"📧 Order ID: {order.id}")
    print(f"📧 Buyer: {order.buyer_name} <{order.buyer_email}>")
    print(f"📧 Truck: {truck.name}")
    print("=" * 40)
    try:
        smtp_server = os.getenv('SMTP_SERVER')
        smtp_port = int(os.getenv('SMTP_PORT', 587))
        smtp_username = os.getenv('SMTP_USERNAME')
        smtp_password = os.getenv('SMTP_PASSWORD')

        if not all([smtp_server, smtp_port, smtp_username, smtp_password]):
            print("SMTP credentials not configured")
            return False

        msg = MIMEMultipart()
        msg['From'] = f"HeavyHaul Motors <{smtp_username}>"
        msg['To'] = order.buyer_email
        msg['Subject'] = f"Order Confirmation - #{order.id} - HeavyHaul Motors"

        # Fix: Remove Jinja2 syntax from Python string
        payment_instructions = ""
        if order.payment_method == 'pay_on_delivery':
            payment_instructions = f"<p><strong>Important:</strong> Please have ₦{order.total_amount:,.2f} ready in cash for when our delivery team arrives.</p>"

        body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background: #0046aa; color: white; padding: 30px; text-align: center; }}
                .content {{ background: #f5f7fa; padding: 30px; }}
                .order-details {{ background: white; padding: 20px; border-radius: 5px; margin: 20px 0; }}
                .footer {{ text-align: center; padding: 20px; color: #666; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>Order Confirmed!</h1>
                    <p>Thank you for your purchase with HeavyHaul Motors</p>
                </div>

                <div class="content">
                    <h2>Order Details</h2>
                    <div class="order-details">
                        <p><strong>Order ID:</strong> #{order.id}</p>
                        <p><strong>Truck:</strong> {truck.name}</p>
                        <p><strong>Quantity:</strong> {order.quantity}</p>
                        <p><strong>Total Amount:</strong> ₦{order.total_amount:,.2f}</p>
                        <p><strong>Payment Method:</strong> {order.payment_method.replace('_', ' ').title()}</p>
                        <p><strong>Payment Status:</strong> {order.payment_status.upper()}</p>
                    </div>

                    <h2>Delivery Information</h2>
                    <div class="order-details">
                        <p><strong>Name:</strong> {order.buyer_name}</p>
                        <p><strong>Address:</strong> {order.delivery_address}</p>
                        <p><strong>City/State:</strong> {order.delivery_city}, {order.delivery_state}</p>
                        <p><strong>Phone:</strong> {order.buyer_phone}</p>
                    </div>

                    <h2>Next Steps</h2>
                    <p>Our delivery team will contact you within 24-48 hours to schedule delivery.</p>

                    {payment_instructions}

                    <p>If you have any questions, please contact us at 0800-HEAVY-HAUL or reply to this email.</p>
                </div>

                <div class="footer">
                    <p>HeavyHaul Motors | Nigeria's Premier Truck Dealership</p>
                    <p>📍 Lagos & Abuja Locations | 📞 0800-HEAVY-HAUL</p>
                </div>
            </div>
        </body>
        </html>
        """

        msg.attach(MIMEText(body, 'html'))

        with smtplib.SMTP(smtp_server, smtp_port) as server:
            server.starttls()
            server.login(smtp_username, smtp_password)
            server.send_message(msg)

        print(f"Order confirmation email sent to {order.buyer_email}")
        return True

    except Exception as e:
        print(f"Failed to send order confirmation email: {str(e)}")
        return False


def send_admin_order_notification(order, truck):
    """Send order notification to admin"""
    try:
        smtp_server = os.getenv('SMTP_SERVER')
        smtp_port = int(os.getenv('SMTP_PORT', 587))
        smtp_username = os.getenv('SMTP_USERNAME')
        smtp_password = os.getenv('SMTP_PASSWORD')
        admin_email = os.getenv('ADMIN_EMAIL', smtp_username)

        msg = MIMEMultipart()
        msg['From'] = f"HeavyHaul Motors <{smtp_username}>"
        msg['To'] = admin_email
        msg['Subject'] = f"📦 NEW ORDER #{order.id} - {truck.name}"

        # Fix: Remove Jinja2 syntax from Python string
        user_info = ""
        if order.user_id:
            user_info = f"<p><strong>Registered User ID:</strong> {order.user_id}</p>"
        else:
            user_info = "<p><strong>Guest Purchase</strong></p>"

        body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .alert {{ background: #ffc107; color: #856404; padding: 15px; border-radius: 5px; margin-bottom: 20px; }}
                .order-details {{ background: #f8f9fa; padding: 20px; border-radius: 5px; }}
                .footer {{ text-align: center; padding: 20px; color: #666; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="alert">
                    <h2>🚚 NEW ORDER ALERT</h2>
                </div>

                <div class="order-details">
                    <h3>Order Summary</h3>
                    <p><strong>Order ID:</strong> #{order.id}</p>
                    <p><strong>Truck:</strong> {truck.name}</p>
                    <p><strong>Quantity:</strong> {order.quantity}</p>
                    <p><strong>Total Amount:</strong> ₦{order.total_amount:,.2f}</p>
                    <p><strong>Payment Method:</strong> {order.payment_method.replace('_', ' ').title()}</p>
                    <p><strong>Payment Status:</strong> {order.payment_status.upper()}</p>
                    <p><strong>Remaining Stock:</strong> {truck.quantity} units</p>
                </div>

                <div class="order-details">
                    <h3>Buyer Information</h3>
                    <p><strong>Name:</strong> {order.buyer_name}</p>
                    <p><strong>Email:</strong> {order.buyer_email}</p>
                    <p><strong>Phone:</strong> {order.buyer_phone}</p>
                    <p><strong>Address:</strong> {order.delivery_address}</p>
                    <p><strong>City/State:</strong> {order.delivery_city}, {order.delivery_state}</p>
                    {user_info}
                </div>

                <p><a href="{request.host_url}admin/orders/{order.id}" style="background: #28a745; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px;">View Order in Admin Panel</a></p>

                <div class="footer">
                    <p>HeavyHaul Motors Admin Notification</p>
                </div>
            </div>
        </body>
        </html>
        """

        msg.attach(MIMEText(body, 'html'))

        with smtplib.SMTP(smtp_server, smtp_port) as server:
            server.starttls()
            server.login(smtp_username, smtp_password)
            server.send_message(msg)

        print(f"Admin notification email sent for order #{order.id}")
        return True

    except Exception as e:
        print(f"Failed to send admin notification email: {str(e)}")
        return False


def send_order_confirmation_email(order, truck):
    """Send order confirmation email to user - OLD VERSION (keep for compatibility)"""
    try:
        smtp_server = os.getenv('SMTP_SERVER')
        smtp_port = int(os.getenv('SMTP_PORT', 587))
        smtp_username = os.getenv('SMTP_USERNAME')
        smtp_password = os.getenv('SMTP_PASSWORD')

        msg = MIMEMultipart()
        msg['From'] = f"HeavyHaul Motors <{smtp_username}>"
        msg['To'] = order.email
        msg['Subject'] = f"Order Confirmation - {truck.name}"

        body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #0046aa;">Order Confirmation</h2>
                <p>Thank you for your order with HeavyHaul Motors!</p>
                <div style="background: #f5f7fa; padding: 20px; border-radius: 5px; margin: 20px 0;">
                    <h3 style="color: #222;">Order Details</h3>
                    <p><strong>Truck:</strong> {truck.name}</p>
                    <p><strong>Quantity:</strong> {order.quantity}</p>
                    <p><strong>Total Price:</strong> ₦{order.total_price:,.2f}</p>
                    <p><strong>Payment Method:</strong> {order.payment_method.replace('_', ' ').title()}</p>
                </div>
                <div style="background: #f5f7fa; padding: 20px; border-radius: 5px; margin: 20px 0;">
                    <h3 style="color: #222;">Delivery Information</h3>
                    <p><strong>Name:</strong> {order.full_name}</p>
                    <p><strong>Address:</strong> {order.address}</p>
                    <p><strong>City:</strong> {order.city}</p>
                    <p><strong>State:</strong> {order.state}</p>
                    <p><strong>Phone:</strong> {order.phone}</p>
                </div>
                <p>Our delivery team will contact you within 24 hours to schedule delivery.</p>
            </div>
        </body>
        </html>
        """

        msg.attach(MIMEText(body, 'html'))

        with smtplib.SMTP(smtp_server, smtp_port) as server:
            server.starttls()
            server.login(smtp_username, smtp_password)
            server.send_message(msg)

    except Exception as e:
        print(f"Failed to send confirmation email: {e}")


def send_admin_order_alert(order, truck):
    """Send order alert email to admin - OLD VERSION (keep for compatibility)"""
    try:
        smtp_server = os.getenv('SMTP_SERVER')
        smtp_port = int(os.getenv('SMTP_PORT', 587))
        smtp_username = os.getenv('SMTP_USERNAME')
        smtp_password = os.getenv('SMTP_PASSWORD')
        admin_email = os.getenv('ADMIN_EMAIL', smtp_username)

        msg = MIMEMultipart()
        msg['From'] = f"HeavyHaul Motors <{smtp_username}>"
        msg['To'] = admin_email
        msg['Subject'] = f"📦 New Order - {truck.name}"

        remaining_stock = truck.quantity

        body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #dc3545;">📦 NEW ORDER ALERT</h2>
                <div style="background: #fff3cd; padding: 20px; border-radius: 5px; margin: 20px 0;">
                    <h3 style="color: #856404;">Order Summary</h3>
                    <p><strong>Order ID:</strong> {order.id}</p>
                    <p><strong>Truck:</strong> {truck.name}</p>
                    <p><strong>Quantity:</strong> {order.quantity}</p>
                    <p><strong>Total:</strong> ₦{order.total_price:,.2f}</p>
                    <p><strong>Remaining Stock:</strong> {remaining_stock}</p>
                </div>
                <div style="background: #f5f7fa; padding: 20px; border-radius: 5px; margin: 20px 0;">
                    <h3 style="color: #222;">Buyer Information</h3>
                    <p><strong>Name:</strong> {order.full_name}</p>
                    <p><strong>Email:</strong> {order.email}</p>
                    <p><strong>Phone:</strong> {order.phone}</p>
                </div>
            </div>
        </body>
        </html>
        """

        msg.attach(MIMEText(body, 'html'))

        with smtplib.SMTP(smtp_server, smtp_port) as server:
            server.starttls()
            server.login(smtp_username, smtp_password)
            server.send_message(msg)

    except Exception as e:
        print(f"Failed to send admin alert email: {e}")


# Decorators
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)

    return decorated_function


def verified_required(f):
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        user = User.query.get(session['user_id'])
        if not user or not user.is_verified:
            flash('Please verify your email before selling a truck.', 'warning')
            return redirect(url_for('verify_code_page'))
        return f(*args, **kwargs)

    return decorated_function


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('is_admin'):
            flash('Admin access required. Please log in.', 'warning')
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)

    return decorated_function


def cleanup_expired_tokens():
    """Clean up expired password reset tokens"""
    try:
        expired_tokens = PasswordResetToken.query.filter(
            PasswordResetToken.expires_at < datetime.utcnow()
        ).all()

        for token in expired_tokens:
            db.session.delete(token)

        db.session.commit()
        print(f"Cleaned up {len(expired_tokens)} expired reset tokens")

    except Exception as e:
        print(f"Error cleaning up expired tokens: {str(e)}")
        db.session.rollback()


# Call this function periodically or before sensitive operations

# Routes
@app.route("/")
def index():
    return render_template("index.html")


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        if not all([name, email, password, confirm_password]):
            flash('All fields are required.', 'danger')
            return redirect(url_for('register'))

        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return redirect(url_for('register'))

        if len(password) < 8:
            flash('Password must be at least 8 characters long.', 'danger')
            return redirect(url_for('register'))

        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash('Email already registered. Please log in.', 'warning')
            return redirect(url_for('login'))

        hashed_password = generate_password_hash(password)
        verification_code = ''.join([str(random.randint(0, 9)) for _ in range(6)])

        new_user = User(
            name=name,
            email=email,
            password_hash=hashed_password,
            verification_code=verification_code,
            code_expires=datetime.utcnow() + timedelta(minutes=15),
            is_verified=False
        )

        db.session.add(new_user)
        db.session.commit()

        try:
            email_sent = send_verification_code_email(new_user.email, verification_code)

            if email_sent:
                session['pending_verification_user_id'] = new_user.id
                flash('Registration successful! Check your email for the verification code.', 'success')

                # Check if there's a guest purchase to complete after verification
                if 'guest_purchase' in session:
                    return redirect(url_for('verify_code_page'))
                return redirect(url_for('verify_code_page'))
            else:
                db.session.delete(new_user)
                db.session.commit()
                flash('Failed to send verification code. Please try again.', 'danger')
                return redirect(url_for('register'))

        except Exception as e:
            db.session.delete(new_user)
            db.session.commit()
            print(f"Registration error: {str(e)}")
            flash('Registration failed due to a system error. Please try again.', 'danger')
            return redirect(url_for('register'))

    # GET request - prefill with guest data if available
    guest_data = {}
    if 'guest_purchase' in session:
        guest_data = session['guest_purchase']['user_info']

    return render_template('register.html', guest_data=guest_data)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password_hash, password):
            if user.is_verified:
                session['user_id'] = user.id
                session['user_name'] = user.name
                session['user_email'] = user.email
                flash(f'Welcome back, {user.name}!', 'success')

                # Check for pending purchases
                if 'pending_purchase' in session:
                    return redirect(url_for('payment_selection'))

                return redirect(url_for('sell_truck'))
            else:
                # Generate new verification code
                new_code = ''.join([str(random.randint(0, 9)) for _ in range(6)])
                user.verification_code = new_code
                user.code_expires = datetime.utcnow() + timedelta(minutes=15)
                db.session.commit()

                email_sent = send_verification_code_email(user.email, new_code)

                if email_sent:
                    session['pending_verification_user_id'] = user.id
                    flash('Please verify your email. A new verification code has been sent.', 'warning')
                    return redirect(url_for('verify_code_page'))
                else:
                    flash('Failed to send verification code. Please contact support.', 'danger')
                    return render_template('login.html')
        else:
            flash('Invalid email or password.', 'danger')

    return render_template('login.html')


@app.route('/debug/test-paystack-flow')
@admin_required
def debug_test_paystack_flow():
    """Manually test the Paystack email flow"""
    try:
        # Create a test order
        truck = Truck.query.first()
        if not truck:
            return "No trucks available for testing", 400

        # Create a test order
        order = Order(
            user_id=session.get('user_id'),
            truck_id=truck.id,
            quantity=1,
            total_amount=truck.price,
            buyer_name="Test Buyer",
            buyer_email=os.getenv('ADMIN_EMAIL') or "test@example.com",
            buyer_phone="08012345678",
            delivery_address="123 Test Street",
            delivery_city="Lagos",
            delivery_state="Lagos",
            payment_method='paystack',
            payment_status='paid',
            order_status='confirmed'
        )

        db.session.add(order)
        db.session.commit()

        # Test email sending
        print("=" * 50)
        print("MANUAL EMAIL TEST STARTING")
        print("=" * 50)

        success = send_order_confirmation_email_to_buyer(order, truck)

        if success:
            flash(f'Test email sent successfully for order #{order.id}', 'success')
        else:
            flash('Test email failed. Check console for errors.', 'danger')

        return redirect(url_for('admin_dashboard'))

    except Exception as e:
        return f"Error: {str(e)}", 500

@app.route('/checkout/<int:truck_id>', methods=['GET', 'POST'])
def checkout_truck(truck_id):
    """Checkout information page - collects buyer details"""
    truck = Truck.query.get_or_404(truck_id)
    quantity = request.args.get('quantity', 1, type=int)

    # Validate quantity
    if quantity < 1 or quantity > truck.quantity:
        flash('Invalid quantity selected.', 'danger')
        return redirect(url_for('truck_details', truck_id=truck_id))

    if request.method == 'POST':
        # Collect buyer information
        buyer_name = request.form.get('buyer_name')
        buyer_email = request.form.get('buyer_email')
        buyer_phone = request.form.get('buyer_phone')
        delivery_address = request.form.get('delivery_address')
        delivery_city = request.form.get('delivery_city')
        delivery_state = request.form.get('delivery_state')

        # Validate required fields
        if not all([buyer_name, buyer_email, buyer_phone, delivery_address, delivery_city, delivery_state]):
            flash('All fields are required.', 'danger')
            return redirect(url_for('checkout_truck', truck_id=truck_id, quantity=quantity))

        # Validate email format
        if '@' not in buyer_email or '.' not in buyer_email:
            flash('Please enter a valid email address.', 'danger')
            return redirect(url_for('checkout_truck', truck_id=truck_id, quantity=quantity))

        # Store checkout data in session
        session['checkout_data'] = {
            'truck_id': truck_id,
            'quantity': quantity,
            'total_amount': float(truck.price * quantity),
            'buyer_info': {
                'name': buyer_name,
                'email': buyer_email,
                'phone': buyer_phone,
                'address': delivery_address,
                'city': delivery_city,
                'state': delivery_state
            }
        }

        # If user is logged in, associate with their account
        if 'user_id' in session:
            session['checkout_data']['user_id'] = session['user_id']

        return redirect(url_for('payment_selection'))

    # GET request - show checkout form
    # Pre-fill with user data if logged in
    user_data = {}
    if 'user_id' in session:
        user = User.query.get(session['user_id'])
        if user:
            user_data = {
                'name': user.name,
                'email': user.email
            }

    return render_template('checkout_info.html',
                           truck=truck,
                           quantity=quantity,
                           user_data=user_data,
                           total_price=truck.price * quantity)


@app.route('/test-paystack-email/<int:order_id>')
@admin_required
def test_paystack_email(order_id):
    """Test email sending for a specific Paystack order"""
    order = Order.query.get_or_404(order_id)
    truck = Truck.query.get(order.truck_id)

    print(f"🔍 Testing email for Paystack order #{order_id}")
    print(f"🔍 Order payment method: {order.payment_method}")
    print(f"🔍 Order payment status: {order.payment_status}")
    print(f"🔍 Buyer email: {order.buyer_email}")

    # Test buyer email
    print("=" * 30)
    print("Testing buyer confirmation email...")
    buyer_success = send_order_confirmation_email_to_buyer(order, truck)

    print("=" * 30)
    print("Testing admin notification email...")
    admin_success = send_admin_order_notification(order, truck)

    result = {
        'order_id': order_id,
        'buyer_email': order.buyer_email,
        'buyer_email_sent': buyer_success,
        'admin_email_sent': admin_success,
        'truck_name': truck.name,
        'payment_method': order.payment_method
    }

    return json.dumps(result, indent=2)





# Optional: Add a route to view all sell requests
@app.route('/admin/sell-requests')
@admin_required
def admin_sell_requests():
    """List all sell requests with pagination"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    status_filter = request.args.get('status', 'all')
    search_query = request.args.get('search', '')

    # Build query
    query = SellTruckRequest.query

    # Apply filters
    if status_filter != 'all':
        query = query.filter_by(status=status_filter.upper())

    if search_query:
        query = query.filter(
            db.or_(
                SellTruckRequest.truck_title.ilike(f'%{search_query}%'),
                SellTruckRequest.description.ilike(f'%{search_query}%')
            )
        )

    # Order by creation date (newest first)
    sell_requests = query.order_by(SellTruckRequest.created_at.desc()) \
        .paginate(page=page, per_page=per_page, error_out=False)

    # Get seller names for display
    for req in sell_requests.items:
        user = User.query.get(req.user_id)
        req.seller_name = user.name if user else "Unknown"
        req.seller_email = user.email if user else ""

    # Calculate counts for the stats
    pending_count = SellTruckRequest.query.filter_by(status='PENDING').count()
    approved_count = SellTruckRequest.query.filter_by(status='APPROVED').count()

    return render_template('admin_sell_requests_list.html',
                         sell_requests=sell_requests,
                         status_filter=status_filter,
                         search_query=search_query,
                         pending_count=pending_count,
                         approved_count=approved_count)



# Optional: Add email notification functions
def send_sell_request_approved_email(email, sell_request):
    """Send email notification when sell request is approved"""
    try:
        smtp_server = os.getenv('SMTP_SERVER')
        smtp_port = int(os.getenv('SMTP_PORT', 587))
        smtp_username = os.getenv('SMTP_USERNAME')
        smtp_password = os.getenv('SMTP_PASSWORD')

        msg = MIMEMultipart()
        msg['From'] = f"HeavyHaul Motors <{smtp_username}>"
        msg['To'] = email
        msg['Subject'] = f"✅ Your Truck Listing Approved - {sell_request.truck_title}"

        body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #28a745;">✅ Listing Approved!</h2>
                <p>Great news! Your truck listing has been approved and is now live on HeavyHaul Motors.</p>

                <div style="background: #f5f7fa; padding: 20px; border-radius: 5px; margin: 20px 0;">
                    <h3 style="color: #222;">Listing Details</h3>
                    <p><strong>Truck:</strong> {sell_request.truck_title}</p>
                    <p><strong>Type:</strong> {sell_request.truck_type}</p>
                    <p><strong>Price:</strong> ₦{sell_request.price:,.2f}</p>
                    <p><strong>Your Earnings (70%):</strong> ₦{(float(sell_request.price) * 0.7):,.2f}</p>
                </div>

                <p>Your truck is now visible to buyers on our platform. You'll receive payment when it sells.</p>

                <div style="text-align: center; margin: 30px 0;">
                    <a href="{request.host_url}truck/listing" 
                       style="background-color: #0046aa; color: white; padding: 12px 24px; 
                              text-decoration: none; border-radius: 5px; font-weight: bold;">
                        View Your Listing
                    </a>
                </div>

                <p>Thank you for choosing HeavyHaul Motors!</p>
            </div>
        </body>
        </html>
        """

        msg.attach(MIMEText(body, 'html'))

        with smtplib.SMTP(smtp_server, smtp_port) as server:
            server.starttls()
            server.login(smtp_username, smtp_password)
            server.send_message(msg)

    except Exception as e:
        print(f"Failed to send approval email: {e}")


def send_sell_request_rejected_email(email, sell_request):
    """Send email notification when sell request is rejected"""
    try:
        smtp_server = os.getenv('SMTP_SERVER')
        smtp_port = int(os.getenv('SMTP_PORT', 587))
        smtp_username = os.getenv('SMTP_USERNAME')
        smtp_password = os.getenv('SMTP_PASSWORD')

        msg = MIMEMultipart()
        msg['From'] = f"HeavyHaul Motors <{smtp_username}>"
        msg['To'] = email
        msg['Subject'] = f"❌ Your Truck Listing Needs Changes - {sell_request.truck_title}"

        body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #dc3545;">Listing Requires Changes</h2>
                <p>We've reviewed your truck listing and it requires some changes before it can be approved.</p>

                <div style="background: #fff3cd; padding: 20px; border-radius: 5px; margin: 20px 0;">
                    <h3 style="color: #856404;">Listing Details</h3>
                    <p><strong>Truck:</strong> {sell_request.truck_title}</p>
                    <p><strong>Status:</strong> Rejected - Requires Changes</p>
                </div>

                <p><strong>Next Steps:</strong></p>
                <ol>
                    <li>Review our listing guidelines</li>
                    <li>Update your listing with better photos or description</li>
                    <li>Resubmit for approval</li>
                </ol>

                <div style="text-align: center; margin: 30px 0;">
                    <a href="{request.host_url}sell-truck" 
                       style="background-color: #0046aa; color: white; padding: 12px 24px; 
                              text-decoration: none; border-radius: 5px; font-weight: bold;">
                        Edit Your Listing
                    </a>
                </div>

                <p>Need help? Contact our support team.</p>
            </div>
        </body>
        </html>
        """

        msg.attach(MIMEText(body, 'html'))

        with smtplib.SMTP(smtp_server, smtp_port) as server:
            server.starttls()
            server.login(smtp_username, smtp_password)
            server.send_message(msg)

    except Exception as e:
        print(f"Failed to send rejection email: {e}")

# Add this after send_sell_request_rejected_email function

def send_repair_request_notification(repair_request):
    """Send email notification to admin about new repair request"""
    try:
        smtp_server = os.getenv('SMTP_SERVER')
        smtp_port = int(os.getenv('SMTP_PORT', 587))
        smtp_username = os.getenv('SMTP_USERNAME')
        smtp_password = os.getenv('SMTP_PASSWORD')
        admin_email = os.getenv('ADMIN_EMAIL', smtp_username)

        msg = MIMEMultipart()
        msg['From'] = f"HeavyHaul Motors <{smtp_username}>"
        msg['To'] = admin_email
        msg['Subject'] = f"🔧 New Repair Request - {repair_request.issue_title}"

        body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #0046aa;">🔧 NEW REPAIR REQUEST</h2>
                <div style="background: #fff3cd; padding: 20px; border-radius: 5px; margin: 20px 0;">
                    <h3 style="color: #856404;">Issue Details</h3>
                    <p><strong>Title:</strong> {repair_request.issue_title}</p>
                    <p><strong>Truck:</strong> {repair_request.truck_brand} {repair_request.truck_model} ({repair_request.truck_year})</p>
                    <p><strong>Submitted:</strong> {repair_request.created_at.strftime('%Y-%m-%d %H:%M')}</p>
                </div>
                <div style="background: #f5f7fa; padding: 20px; border-radius: 5px; margin: 20px 0;">
                    <h3 style="color: #222;">Customer Information</h3>
                    <p><strong>Name:</strong> {repair_request.name}</p>
                    <p><strong>Email:</strong> {repair_request.email}</p>
                    <p><strong>Phone:</strong> {repair_request.phone}</p>
                </div>
                <div style="background: #f5f7fa; padding: 20px; border-radius: 5px; margin: 20px 0;">
                    <h3 style="color: #222;">Description</h3>
                    <p>{repair_request.issue_description}</p>
                </div>
                <div style="margin-top: 20px; text-align: center;">
                    <a href="{request.host_url}admin/repairs/{repair_request.id}" 
                       style="background-color: #28a745; color: white; padding: 12px 24px; 
                              text-decoration: none; border-radius: 5px; font-weight: bold;">
                        View Repair Request
                    </a>
                </div>
                <div style="margin-top: 30px; padding: 15px; background: #0046aa; color: white; border-radius: 5px;">
                    <p style="margin: 0; text-align: center;">
                        <strong>⚠️ URGENT:</strong> Please contact customer within 24 hours
                    </p>
                </div>
            </div>
        </body>
        </html>
        """

        msg.attach(MIMEText(body, 'html'))

        with smtplib.SMTP(smtp_server, smtp_port) as server:
            server.starttls()
            server.login(smtp_username, smtp_password)
            server.send_message(msg)

        print(f"Repair request notification sent for request #{repair_request.id}")

    except Exception as e:
        print(f"Failed to send repair notification: {str(e)}")

@app.route('/payment/selection', methods=['GET', 'POST'])
def payment_selection():
    """Payment method selection page - UPDATED"""
    # Check if checkout data exists in session
    if 'checkout_data' not in session:
        flash('Please select a truck first.', 'warning')
        return redirect(url_for('buy_truck'))

    checkout_data = session['checkout_data']
    truck = Truck.query.get(checkout_data['truck_id'])

    if request.method == 'POST':
        payment_method = request.form.get('payment_method')

        if not payment_method or payment_method not in ['pay_on_delivery', 'paystack']:
            flash('Please select a valid payment method.', 'danger')
            return redirect(url_for('payment_selection'))

        # Store payment method in session
        session['checkout_data']['payment_method'] = payment_method

        # Redirect based on payment method
        if payment_method == 'pay_on_delivery':
            # Directly create order for pay on delivery
            return redirect(url_for('create_order_direct'))
        elif payment_method == 'paystack':
            # Initialize Paystack payment
            return redirect(url_for('process_paystack_payment'))

    return render_template('payment_selection.html',
                           truck=truck,
                           checkout_data=checkout_data)


@app.route('/order/create/direct', methods=['GET'])
def create_order_direct():
    """Create order directly for pay on delivery"""
    if 'checkout_data' not in session:
        flash('Session expired. Please start checkout again.', 'danger')
        return redirect(url_for('buy_truck'))

    # Ensure payment method is set to pay_on_delivery
    session['checkout_data']['payment_method'] = 'pay_on_delivery'

    # Create order using our unified function
    order, error_message = create_order_from_session()

    if error_message:
        flash(error_message, 'danger')
        return redirect(url_for('payment_selection'))

    # Redirect to success page
    return redirect(url_for('order_success_page', order_id=order.id))


@app.route('/payment/paystack', methods=['GET'])
def process_paystack_payment():
    """Initialize Paystack payment - FIXED"""
    if 'checkout_data' not in session:
        flash('Session expired. Please start checkout again.', 'danger')
        return redirect(url_for('buy_truck'))

    checkout_data = session['checkout_data']
    truck = Truck.query.get(checkout_data['truck_id'])

    # Verify stock before payment
    if checkout_data['quantity'] > truck.quantity:
        flash('Sorry, the selected quantity is no longer available.', 'danger')
        return redirect(url_for('truck_details', truck_id=truck.id))

    # Generate unique reference
    reference = f"HH{secrets.token_hex(10).upper()}"

    # 🔴 CRITICAL: Store BOTH reference AND checkout_data_id in session
    session['paystack_reference'] = reference
    session['paystack_checkout_data'] = checkout_data.copy()  # Store copy
    session.modified = True  # Force session save

    print(f"✅ Paystack reference stored in session: {reference}")
    print(f"✅ Session data: {dict(session)}")

    # Prepare Paystack payload
    paystack_data = {
        'email': checkout_data['buyer_info']['email'],
        'amount': int(checkout_data['total_amount'] * 100),  # Convert to kobo
        'reference': reference,
        'callback_url': app.config['PAYSTACK_CALLBACK_URL'],
        'metadata': {
            'truck_id': checkout_data['truck_id'],
            'quantity': checkout_data['quantity'],
            'buyer_name': checkout_data['buyer_info']['name'],
            'user_id': checkout_data.get('user_id'),
            'reference': reference  # Include reference in metadata too
        }
    }

    # Initialize Paystack transaction
    headers = {
        'Authorization': f'Bearer {app.config["PAYSTACK_SECRET_KEY"]}',
        'Content-Type': 'application/json'
    }

    try:
        response = requests.post(
            'https://api.paystack.co/transaction/initialize',
            headers=headers,
            data=json.dumps(paystack_data),
            timeout=30
        )

        if response.status_code == 200:
            result = response.json()
            if result['status']:
                # Store the authorization URL in session for debugging
                session['paystack_auth_url'] = result['data']['authorization_url']
                session.modified = True

                print(f"✅ Paystack initialized. Redirecting to: {result['data']['authorization_url']}")

                # Redirect to Paystack payment page
                return redirect(result['data']['authorization_url'])
            else:
                flash('Failed to initialize payment. Please try again.', 'danger')
                return redirect(url_for('payment_selection'))
        else:
            flash('Payment service is currently unavailable. Please try pay on delivery.', 'danger')
            return redirect(url_for('payment_selection'))

    except Exception as e:
        print(f"Paystack initialization error: {str(e)}")
        flash('Payment service error. Please try pay on delivery.', 'danger')
        return redirect(url_for('payment_selection'))


@app.route('/payment/verify', methods=['GET'])
def verify_paystack_payment():
    """Verify Paystack payment callback - FIXED"""
    print("=" * 50)
    print("🔍 PAYSTACK VERIFICATION STARTED")
    print("=" * 50)

    reference = request.args.get('reference')
    trxref = request.args.get('trxref')

    if not reference:
        flash('Invalid payment reference.', 'danger')
        return redirect(url_for('payment_selection'))

    print(f"🔍 Verifying Paystack reference: {reference}")
    print(f"🔍 Session exists: {'_id' in session}")
    print(f"🔍 Session keys: {list(session.keys())}")
    print(f"🔍 Paystack reference in session: {session.get('paystack_reference')}")

    # 🔴 NEW: Try multiple ways to recover session data
    checkout_data = None

    # Method 1: Check if we have the reference in session
    if session.get('paystack_reference') == reference:
        print("✅ Reference matches session!")
        if 'checkout_data' in session:
            checkout_data = session['checkout_data']
        elif 'paystack_checkout_data' in session:
            checkout_data = session['paystack_checkout_data']

    # Method 2: Check if we have checkout_data directly
    elif 'checkout_data' in session:
        print("✅ Found checkout_data in session (reference mismatch)")
        checkout_data = session['checkout_data']

    # Method 3: Try to recover from Paystack metadata
    else:
        print("⚠️ No session data found. Trying to verify payment anyway...")
        # We'll verify the payment first, then try to recover data

    # Verify payment with Paystack
    headers = {
        'Authorization': f'Bearer {app.config["PAYSTACK_SECRET_KEY"]}',
        'Content-Type': 'application/json'
    }

    try:
        response = requests.get(
            f'https://api.paystack.co/transaction/verify/{reference}',
            headers=headers,
            timeout=15
        )

        print(f"🔍 Paystack API Response Status: {response.status_code}")

        if response.status_code != 200:
            print(f"❌ Paystack verification failed with status: {response.status_code}")
            flash('Payment verification failed. Please try again.', 'danger')
            return redirect(url_for('payment_selection'))

        result = response.json()
        print(f"🔍 Paystack API Status: {result.get('status')}")
        print(f"🔍 Paystack Data Status: {result.get('data', {}).get('status')}")

        # Check if payment was successful
        if not result.get('status') or result['data']['status'] != 'success':
            print(f"❌ Paystack payment not successful. Status: {result.get('data', {}).get('status')}")
            flash('Payment was not successful or was cancelled.', 'danger')
            return redirect(url_for('payment_selection'))

        # ---- PAYMENT VERIFIED SUCCESSFULLY ----
        print(f"✅ Paystack payment verified successfully!")

        # Extract metadata from Paystack response
        metadata = result['data'].get('metadata', {})
        print(f"🔍 Paystack metadata: {metadata}")

        # 🔴 RECONSTRUCT checkout_data if session was lost
        # In verify_paystack_payment function, update the reconstruction part:
        if not checkout_data:
            print("⚠️ Reconstructing checkout_data from Paystack metadata...")

            # Get the truck ID from metadata and convert to int
            truck_id_str = metadata.get('truck_id')
            truck_id = int(truck_id_str) if truck_id_str and truck_id_str.isdigit() else None

            if not truck_id:
                print("❌ No valid truck_id in metadata. Using fallback...")
                # Try to find the last truck or use a default
                truck = Truck.query.first()  # Get first available truck as fallback
                if truck:
                    truck_id = truck.id
                    print(f"⚠️ Using fallback truck_id: {truck_id}")
                else:
                    flash('Could not determine truck. Please contact support.', 'danger')
                    return redirect(url_for('payment_selection'))

            # Get quantity and convert to int
            quantity_str = metadata.get('quantity', '1')
            quantity = int(quantity_str) if quantity_str and quantity_str.isdigit() else 1

            # Get amount and convert to float
            amount = result['data']['amount'] / 100  # Convert from kobo to naira

            # Get user_id and convert to int if present
            user_id_str = metadata.get('user_id')
            user_id = int(user_id_str) if user_id_str and user_id_str.isdigit() else None

            checkout_data = {
                'truck_id': truck_id,
                'quantity': quantity,
                'total_amount': amount,
                'buyer_info': {
                    'name': metadata.get('buyer_name', 'Customer'),
                    'email': result['data']['customer']['email'],
                    'phone': '',  # Not in metadata
                    'address': '',  # Not in metadata
                    'city': '',  # Not in metadata
                    'state': ''  # Not in metadata
                },
                'user_id': user_id,
                'payment_method': 'paystack',
                'payment_verified': True,
                'paystack_reference': reference,
                'paystack_transaction_id': str(result['data']['id'])  # Convert to string
            }

            print(f"🔍 Reconstructed checkout_data: {checkout_data}")

        # Update checkout_data with payment info
        checkout_data['payment_method'] = 'paystack'
        checkout_data['payment_verified'] = True
        checkout_data['payment_status'] = 'paid'
        checkout_data['paystack_reference'] = reference
        checkout_data['paystack_transaction_id'] = result['data']['id']

        # Store in session for order creation
        session['checkout_data'] = checkout_data
        session.modified = True

        print(f"✅ Updated session with payment verification")
        print(f"✅ Final checkout_data: {checkout_data}")

        # Validate amount matches
        paid_amount = result['data']['amount'] / 100  # kobo → naira
        if paid_amount != checkout_data['total_amount']:
            print(f"❌ Amount mismatch. Paid: {paid_amount}, Expected: {checkout_data['total_amount']}")
            flash('Payment amount mismatch. Please contact support.', 'danger')
            return redirect(url_for('payment_selection'))

        print(f"✅ Amount verified: ₦{paid_amount}")

        # NOW create the order
        print(f"🔍 Creating order from session data...")
        order, error_message = create_order_from_session()

        if error_message:
            print(f"❌ Order creation failed: {error_message}")
            flash(error_message, 'danger')
            return redirect(url_for('payment_selection'))

        print(f"✅ Order #{order.id} created successfully!")

        # Clear payment session data
        session.pop('paystack_reference', None)
        session.pop('paystack_checkout_data', None)
        session.pop('paystack_auth_url', None)

        print(f"✅ Session cleaned up")
        print(f"✅ Redirecting to success page for order #{order.id}")

        return redirect(url_for('order_success_page', order_id=order.id))

    except Exception as e:
        print(f"❌ Paystack verification error: {str(e)}")
        import traceback
        traceback.print_exc()
        flash('Payment verification error. Please contact support.', 'danger')
        return redirect(url_for('payment_selection'))

@app.route('/debug/session')
def debug_session():
    """Debug session data"""
    return {
        'session_exists': '_id' in session,
        'session_data': dict(session),
        'checkout_data': session.get('checkout_data'),
        'paystack_reference': session.get('paystack_reference')
    }

# Remove the old duplicate /order/create route
# Keep only this one for POST requests from the payment page
@app.route('/order/create', methods=['POST'])
def create_order():
    """Create order endpoint - kept for backward compatibility"""
    # This route should not be used directly anymore
    flash('Please use the payment selection page.', 'warning')
    return redirect(url_for('payment_selection'))



# Fix: Renamed this route to avoid conflict
@app.route('/order/success/<int:order_id>')
def order_success_page(order_id):
    """Order success page"""
    order = Order.query.get_or_404(order_id)

    # Verify ownership (if logged in)
    if 'user_id' in session and order.user_id != session['user_id']:
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))

    return render_template('order_success.html', order=order)



# Add these routes after the existing routes (around line 1400-1500)



@app.route('/admin/sell-request/<int:request_id>')
@admin_required
def view_sell_request(request_id):
    """View detailed sell request"""
    sell_request = SellTruckRequest.query.get_or_404(request_id)
    seller = User.query.get(sell_request.user_id)

    if not seller:
        flash('Seller not found.', 'danger')
        return redirect(url_for('admin_sell_requests'))

    # Parse image URLs
    image_urls = []
    if sell_request.image_urls:
        image_urls = [url.strip() for url in sell_request.image_urls.split(',') if url.strip()]

    return render_template('admin_sell_requests.html',
                           sell_request=sell_request,
                           seller=seller,
                           image_urls=image_urls)


@app.route('/admin/sell-request/<int:request_id>/approve', methods=['POST'])
@admin_required
def approve_sell_request(request_id):
    """Approve sell request and create truck listing"""
    sell_request = SellTruckRequest.query.get_or_404(request_id)

    if sell_request.status != 'PENDING':
        flash(f'Request #{request_id} has already been processed.', 'warning')
        return redirect(url_for('view_sell_request', request_id=request_id))

    try:
        # Create new Truck from sell request
        new_truck = Truck(
            name=sell_request.truck_title,
            description=sell_request.description,
            price=sell_request.price,
            condition=sell_request.condition,
            quantity=1,  # Default to 1 unit
            location="Lagos, Nigeria",  # Default location
            status='AVAILABLE',
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )

        db.session.add(new_truck)
        db.session.flush()  # Get the truck ID before committing

        # Handle images if they exist
        if sell_request.image_urls:
            image_urls = sell_request.image_urls.split(',')

            for i, image_url in enumerate(image_urls):
                if image_url.strip():  # Skip empty strings
                    # Copy image from sell request to truck images directory
                    source_path = Path('static') / image_url.strip()
                    if source_path.exists():
                        # Generate unique filename for the truck image
                        unique_id = uuid.uuid4().hex
                        filename = source_path.name
                        new_filename = f"{unique_id}_{filename}"

                        # Create destination path in truck images folder
                        dest_folder = Path('static/uploads/trucks')
                        dest_folder.mkdir(parents=True, exist_ok=True)
                        dest_path = dest_folder / new_filename

                        # Copy the file
                        try:
                            shutil.copy2(source_path, dest_path)

                            # Create truck image record
                            truck_image = TruckImage(
                                truck_id=new_truck.id,
                                image_url=f"uploads/trucks/{new_filename}",
                                is_primary=(i == 0)  # First image is primary
                            )
                            db.session.add(truck_image)

                        except Exception as e:
                            print(f"Error copying image: {str(e)}")
                            # Continue with other images even if one fails
                    else:
                        print(f"Source image not found: {source_path}")

        # Update sell request status
        sell_request.status = 'APPROVED'
        sell_request.updated_at = datetime.utcnow()

        # Get seller info for notification
        seller = User.query.get(sell_request.user_id)

        # Send approval email to seller
        if seller and seller.email:
            try:
                send_sell_request_approved_email(seller.email, sell_request)
            except Exception as e:
                print(f"Failed to send approval email: {str(e)}")

        db.session.commit()

        flash(
            f'Truck "{sell_request.truck_title}" approved and listed in inventory! '
            f'Inventory now has {Truck.query.count()} trucks.',
            'success'
        )

        # Redirect to the new truck listing
        return redirect(url_for('truck_details', truck_id=new_truck.id))

    except Exception as e:
        db.session.rollback()
        print(f"Error approving sell request: {str(e)}")
        import traceback
        traceback.print_exc()
        flash('Error approving sell request. Please try again.', 'danger')
        return redirect(url_for('view_sell_request', request_id=request_id))


@app.route('/admin/sell-request/<int:request_id>/reject', methods=['POST'])
@admin_required
def reject_sell_request(request_id):
    """Reject a sell request"""
    sell_request = SellTruckRequest.query.get_or_404(request_id)

    if sell_request.status != 'PENDING':
        flash(f'Request #{request_id} has already been processed.', 'warning')
        return redirect(url_for('view_sell_request', request_id=request_id))

    try:
        # Update sell request status
        sell_request.status = 'REJECTED'
        sell_request.updated_at = datetime.utcnow()

        # Get seller info for notification
        seller = User.query.get(sell_request.user_id)

        # Send rejection email to seller
        if seller and seller.email:
            try:
                send_sell_request_rejected_email(seller.email, sell_request)
            except Exception as e:
                print(f"Failed to send rejection email: {str(e)}")

        db.session.commit()

        flash(f'Sell request "{sell_request.truck_title}" has been rejected.', 'info')

    except Exception as e:
        db.session.rollback()
        print(f"Error rejecting sell request: {str(e)}")
        flash('Error rejecting sell request. Please try again.', 'danger')

    return redirect(url_for('view_sell_request', request_id=request_id))


# Helper function to send approval email
def send_sell_request_approved_email(email, sell_request):
    """Send email notification when sell request is approved"""
    try:
        smtp_server = os.getenv('SMTP_SERVER')
        smtp_port = int(os.getenv('SMTP_PORT', 587))
        smtp_username = os.getenv('SMTP_USERNAME')
        smtp_password = os.getenv('SMTP_PASSWORD')

        msg = MIMEMultipart()
        msg['From'] = f"HeavyHaul Motors <{smtp_username}>"
        msg['To'] = email
        msg['Subject'] = f"✅ Your Truck Listing Approved - {sell_request.truck_title}"

        body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #28a745;">✅ Listing Approved!</h2>
                <p>Great news! Your truck listing has been approved and is now live on HeavyHaul Motors.</p>

                <div style="background: #f5f7fa; padding: 20px; border-radius: 5px; margin: 20px 0;">
                    <h3 style="color: #222;">Listing Details</h3>
                    <p><strong>Truck:</strong> {sell_request.truck_title}</p>
                    <p><strong>Type:</strong> {sell_request.truck_type}</p>
                    <p><strong>Price:</strong> ₦{sell_request.price:,.2f}</p>
                    <p><strong>Your Earnings (70%):</strong> ₦{(float(sell_request.price) * 0.7):,.2f}</p>
                </div>

                <p>Your truck is now visible to buyers on our platform. You'll receive payment when it sells.</p>

                <div style="text-align: center; margin: 30px 0;">
                    <a href="{request.host_url}truck/{sell_request.id}" 
                       style="background-color: #0046aa; color: white; padding: 12px 24px; 
                              text-decoration: none; border-radius: 5px; font-weight: bold;">
                        View Your Listing
                    </a>
                </div>

                <p>Thank you for choosing HeavyHaul Motors!</p>
            </div>
        </body>
        </html>
        """

        msg.attach(MIMEText(body, 'html'))

        with smtplib.SMTP(smtp_server, smtp_port) as server:
            server.starttls()
            server.login(smtp_username, smtp_password)
            server.send_message(msg)

        print(f"Approval email sent to {email}")

    except Exception as e:
        print(f"Failed to send approval email: {e}")


# Helper function to send rejection email
def send_sell_request_rejected_email(email, sell_request):
    """Send email notification when sell request is rejected"""
    try:
        smtp_server = os.getenv('SMTP_SERVER')
        smtp_port = int(os.getenv('SMTP_PORT', 587))
        smtp_username = os.getenv('SMTP_USERNAME')
        smtp_password = os.getenv('SMTP_PASSWORD')

        msg = MIMEMultipart()
        msg['From'] = f"HeavyHaul Motors <{smtp_username}>"
        msg['To'] = email
        msg['Subject'] = f"❌ Your Truck Listing Needs Changes - {sell_request.truck_title}"

        body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #dc3545;">Listing Requires Changes</h2>
                <p>We've reviewed your truck listing and it requires some changes before it can be approved.</p>

                <div style="background: #fff3cd; padding: 20px; border-radius: 5px; margin: 20px 0;">
                    <h3 style="color: #856404;">Listing Details</h3>
                    <p><strong>Truck:</strong> {sell_request.truck_title}</p>
                    <p><strong>Status:</strong> Rejected - Requires Changes</p>
                </div>

                <p><strong>Possible Reasons for Rejection:</strong></p>
                <ul>
                    <li>Insufficient or blurry images</li>
                    <li>Incomplete description</li>
                    <li>Unrealistic pricing</li>
                    <li>Missing important details</li>
                </ul>

                <p><strong>Next Steps:</strong></p>
                <ol>
                    <li>Review our listing guidelines</li>
                    <li>Update your listing with better photos or description</li>
                    <li>Resubmit for approval</li>
                </ol>

                <div style="text-align: center; margin: 30px 0;">
                    <a href="{request.host_url}sell-truck" 
                       style="background-color: #0046aa; color: white; padding: 12px 24px; 
                              text-decoration: none; border-radius: 5px; font-weight: bold;">
                        Edit Your Listing
                    </a>
                </div>

                <p>Need help? Contact our support team at support@heavyhaul.com</p>
            </div>
        </body>
        </html>
        """

        msg.attach(MIMEText(body, 'html'))

        with smtplib.SMTP(smtp_server, smtp_port) as server:
            server.starttls()
            server.login(smtp_username, smtp_password)
            server.send_message(msg)

        print(f"Rejection email sent to {email}")

    except Exception as e:
        print(f"Failed to send rejection email: {e}")


@app.route('/confirm-order', methods=['GET', 'POST'])
@login_required
def confirm_order():
    """Order confirmation - OLD VERSION (keep for compatibility)"""
    if 'checkout_data' not in session:
        flash('Please select a truck first.', 'warning')
        return redirect(url_for('buy_truck'))

    checkout_data = session['checkout_data']
    truck = Truck.query.get(checkout_data['truck_id'])
    user = User.query.get(session['user_id'])

    # Verify email matches
    if checkout_data['user_info']['email'] != user.email:
        flash('Email mismatch. Please start checkout again.', 'danger')
        session.pop('checkout_data', None)
        return redirect(url_for('truck_details', truck_id=truck.id))

    if request.method == 'POST':
        if checkout_data['quantity'] > truck.quantity:
            flash('Quantity no longer available. Please select a lower quantity.', 'danger')
            return redirect(url_for('truck_details', truck_id=truck.id))

        try:
            # Deduct inventory
            truck.quantity -= checkout_data['quantity']
            db.session.commit()

            # Create order using the old model structure
            from datetime import datetime
            order = Order(
                user_id=user.id,
                truck_id=truck.id,
                quantity=checkout_data['quantity'],
                total_amount=checkout_data['total_price'],
                buyer_name=checkout_data['user_info']['full_name'],
                buyer_email=checkout_data['user_info']['email'],
                buyer_phone=checkout_data['user_info']['phone'],
                delivery_address=checkout_data['user_info']['address'],
                delivery_city=checkout_data['user_info']['city'],
                delivery_state=checkout_data['user_info']['state'],
                payment_method=checkout_data['payment_method'],
                payment_status='pending',
                order_status='pending'
            )

            db.session.add(order)
            db.session.commit()

            # Send emails using old function
            send_order_confirmation_email(order, truck)
            send_admin_order_alert(order, truck)

            # Clear session data
            session.pop('checkout_data', None)
            session.pop('guest_purchase', None)

            return redirect(url_for('order_success_page', order_id=order.id))

        except Exception as e:
            db.session.rollback()
            print(f"Order error: {str(e)}")
            flash('An error occurred. Please try again.', 'danger')
            return redirect(url_for('confirm_order'))

    return render_template('confirm_order.html',
                           truck=truck,
                           checkout_data=checkout_data,
                           user=user)


@app.route('/verify-code', methods=['GET', 'POST'])
def verify_code_page():
    if request.method == 'POST':
        code_parts = [
            request.form.get('digit1'),
            request.form.get('digit2'),
            request.form.get('digit3'),
            request.form.get('digit4'),
            request.form.get('digit5'),
            request.form.get('digit6')
        ]

        if not all(code_parts):
            flash('Please enter the full 6-digit code.', 'danger')
            return render_template('verify_code.html')

        code = ''.join(code_parts)
        user_id = session.get('pending_verification_user_id')

        if not user_id:
            flash('Invalid verification request.', 'danger')
            return redirect(url_for('register'))

        user = User.query.get(user_id)

        if not user:
            flash('User not found.', 'danger')
            return redirect(url_for('register'))

        if user.verification_code and user.code_expires:
            if user.verification_code == code:
                if user.code_expires > datetime.utcnow():
                    user.is_verified = True
                    user.verification_code = None
                    user.code_expires = None
                    db.session.commit()

                    session['user_id'] = user.id
                    session['user_name'] = user.name
                    session['user_email'] = user.email
                    session.pop('pending_verification_user_id', None)

                    flash('Email verified successfully! Welcome to HeavyHaul Motors.', 'success')

                    # Check if there's a guest purchase to complete
                    if 'guest_purchase' in session:
                        # Complete the purchase automatically
                        checkout_data = session.pop('guest_purchase')
                        truck = Truck.query.get(checkout_data['truck_id'])

                        if checkout_data['quantity'] > truck.quantity:
                            flash('Quantity no longer available. Please select a lower quantity.', 'danger')
                            return redirect(url_for('truck_details', truck_id=truck.id))

                        try:
                            truck.quantity -= checkout_data['quantity']
                            db.session.commit()

                            order = Order(
                                user_id=user.id,
                                truck_id=truck.id,
                                quantity=checkout_data['quantity'],
                                total_amount=checkout_data['total_price'],
                                buyer_name=checkout_data['user_info']['full_name'],
                                buyer_email=user.email,
                                buyer_phone=checkout_data['user_info']['phone'],
                                delivery_address=checkout_data['user_info']['address'],
                                delivery_city=checkout_data['user_info']['city'],
                                delivery_state=checkout_data['user_info']['state'],
                                payment_method=checkout_data.get('payment_method', 'pay_on_delivery'),
                                payment_status='pending',
                                order_status='pending'
                            )

                            db.session.add(order)
                            db.session.commit()

                            send_order_confirmation_email_to_buyer(order, truck)
                            send_admin_order_notification(order, truck)

                            return redirect(url_for('order_success_page', order_id=order.id))

                        except Exception as e:
                            db.session.rollback()
                            print(f"Guest order error: {str(e)}")
                            flash('Failed to complete your order. Please try again.', 'danger')
                            return redirect(url_for('truck_details', truck_id=truck.id))

                    return redirect(url_for('sell_truck'))
                else:
                    flash('Verification code has expired. Please request a new one.', 'danger')
                    return redirect(url_for('resend_verification_code'))
            else:
                flash('Invalid verification code. Please try again.', 'danger')
                return render_template('verify_code.html')
        else:
            flash('No verification code found. Please request a new one.', 'danger')
            return redirect(url_for('resend_verification_code'))

    if 'pending_verification_user_id' not in session:
        if 'user_id' in session:
            user = User.query.get(session['user_id'])
            if user and not user.is_verified:
                new_code = ''.join([str(random.randint(0, 9)) for _ in range(6)])
                user.verification_code = new_code
                user.code_expires = datetime.utcnow() + timedelta(minutes=15)
                db.session.commit()

                email_sent = send_verification_code_email(user.email, new_code)

                if email_sent:
                    session['pending_verification_user_id'] = user.id
                    flash('A verification code has been sent to your email.', 'info')
                else:
                    flash('Failed to send verification code. Please contact support.', 'danger')
                    return redirect(url_for('index'))
            elif user and user.is_verified:
                return redirect(url_for('sell_truck'))

        flash('Please register or login first.', 'warning')
        return redirect(url_for('register'))

    return render_template('verify_code.html')


@app.route('/resend-verification-code', methods=['GET', 'POST'])
def resend_verification_code():
    user_id = session.get('pending_verification_user_id')

    if not user_id:
        flash('Please register first.', 'warning')
        return redirect(url_for('register'))

    user = User.query.get(user_id)

    if not user:
        flash('User not found.', 'danger')
        return redirect(url_for('register'))

    if user.is_verified:
        flash('Email already verified.', 'info')
        return redirect(url_for('sell_truck'))

    new_code = ''.join([str(random.randint(0, 9)) for _ in range(6)])
    user.verification_code = new_code
    user.code_expires = datetime.utcnow() + timedelta(minutes=15)
    db.session.commit()

    try:
        email_sent = send_verification_code_email(user.email, new_code)

        if email_sent:
            flash('New verification code has been sent. Check your email.', 'success')
        else:
            flash('Failed to send verification code. Please contact support.', 'danger')
    except Exception as e:
        print(f"Error resending verification code: {str(e)}")
        flash('Failed to resend verification code. Please contact support.', 'danger')

    return redirect(url_for('verify_code_page'))


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))


@app.route('/sell-truck', methods=['GET', 'POST'])
@verified_required
def sell_truck():
    user_id = session['user_id']
    user = User.query.get(user_id)

    # Fetch user's sell requests
    user_sell_requests = (
        SellTruckRequest.query
        .filter_by(user_id=user_id)
        .order_by(SellTruckRequest.created_at.desc())
        .all()
    )

    # Calculate earnings stats
    approved_requests = sum(1 for r in user_sell_requests if r.status == 'APPROVED')
    pending_requests = sum(1 for r in user_sell_requests if r.status == 'PENDING')

    # Calculate total earnings from approved requests (70% of price)
    total_earnings = sum(
        float(r.price) * 0.7
        for r in user_sell_requests
        if r.status == 'APPROVED'
    )

    # Calculate pending payouts (from SOLD status requests)
    pending_payouts = sum(
        float(r.price) * 0.7
        for r in user_sell_requests
        if r.status == 'SOLD'
    )

    # Calculate total paid (already received) - from requests marked as PAID
    total_paid = sum(
        float(r.price) * 0.7
        for r in user_sell_requests
        if r.status == 'PAID'  # Assuming you have a PAID status
    )

    # If you don't have a PAID status, use this instead:
    # total_paid = total_earnings  # All approved earnings count as paid

    # Handle form submission
    if request.method == 'POST':
        truck_title = request.form.get('truck_title')
        truck_type = request.form.get('truck_type')
        condition = request.form.get('condition')
        price = request.form.get('price')
        description = request.form.get('description')

        if not all([truck_title, truck_type, condition, price, description]):
            flash('Please fill in all required fields.', 'danger')
            return redirect(url_for('sell_truck'))

        try:
            price = float(price)
            if price <= 0:
                flash('Price must be greater than 0.', 'danger')
                return redirect(url_for('sell_truck'))
        except ValueError:
            flash('Please enter a valid price.', 'danger')
            return redirect(url_for('sell_truck'))

        image_urls = []
        uploaded_files = request.files.getlist('images[]')

        for file in uploaded_files:
            if file and file.filename != '' and allowed_file(file.filename):
                os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
                unique_id = uuid.uuid4().hex
                filename = secure_filename(f"{unique_id}_{file.filename}")
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)

                try:
                    file.save(filepath)
                    image_urls.append(f"uploads/trucks/{filename}")
                except Exception as e:
                    print(f"Error saving file: {e}")

        sell_request = SellTruckRequest(
            user_id=user_id,
            truck_title=truck_title,
            truck_type=truck_type,
            condition=condition,
            price=price,
            description=description,
            image_urls=','.join(image_urls) if image_urls else None,
            status='PENDING'
        )

        db.session.add(sell_request)
        db.session.commit()

        send_admin_sell_request_notification(sell_request)

        flash(
            'Your truck listing has been submitted successfully! '
            'Our team will review it within 24–48 hours.',
            'success'
        )
        return redirect(url_for('sell_truck'))

    # Render page with ALL required variables
    return render_template(
        'sell_truck.html',
        user=user,
        user_sell_requests=user_sell_requests,
        total_earnings=total_earnings,
        pending_payouts=pending_payouts,
        total_paid=total_paid,  # <-- ADD THIS LINE
        approved_requests=approved_requests,
        pending_requests=pending_requests
    )


@app.route('/sell')
def sell_redirect():
    if 'user_id' in session:
        user = User.query.get(session['user_id'])
        if user and user.is_verified:
            return redirect(url_for('sell_truck'))
        else:
            new_code = ''.join([str(random.randint(0, 9)) for _ in range(6)])
            user.verification_code = new_code
            user.code_expires = datetime.utcnow() + timedelta(minutes=15)
            db.session.commit()

            email_sent = send_verification_code_email(user.email, new_code)

            if email_sent:
                session['pending_verification_user_id'] = user.id
                flash('Please verify your email before selling. A verification code has been sent.', 'warning')
            else:
                flash('Failed to send verification code. Please contact support.', 'danger')

            return redirect(url_for('verify_code_page'))
    else:
        return redirect(url_for('login'))


@app.route('/buy-truck')
def buy_truck():
    trucks = Truck.query.filter_by(status='AVAILABLE').order_by(Truck.created_at.desc()).all()

    truck_data = []
    for truck in trucks:
        primary_image = TruckImage.query.filter_by(truck_id=truck.id, is_primary=True).first()
        if not primary_image:
            primary_image = TruckImage.query.filter_by(truck_id=truck.id).first()

        truck_data.append({
            'truck': truck,
            'primary_image': primary_image
        })

    return render_template('buy_truck.html', truck_data=truck_data)


@app.route('/truck/<int:truck_id>')
def truck_details(truck_id):
    truck = Truck.query.get_or_404(truck_id)
    images = TruckImage.query.filter_by(truck_id=truck_id).order_by(TruckImage.is_primary.desc()).all()

    related_trucks = Truck.query.filter(
        Truck.id != truck_id,
        Truck.status == 'AVAILABLE',
        db.or_(
            Truck.condition == truck.condition,
            Truck.location.ilike(f'%{truck.location}%')
        )
    ).limit(4).all()

    related_data = []
    for rt in related_trucks:
        primary_img = TruckImage.query.filter_by(truck_id=rt.id, is_primary=True).first()
        if not primary_img:
            primary_img = TruckImage.query.filter_by(truck_id=rt.id).first()
        related_data.append({
            'truck': rt,
            'primary_image': primary_img
        })

    return render_template('truck_details.html',
                           truck=truck,
                           images=images,
                           related_trucks=related_data)


@app.route('/orders')
@login_required
def user_orders():
    orders = Order.query.filter_by(user_id=session['user_id']).order_by(Order.created_at.desc()).all()
    return render_template('user_orders.html', orders=orders)


@app.route('/admin-login', methods=['GET', 'POST'])
def admin_login():
    if session.get('is_admin'):
        return redirect(url_for('admin_add_truck'))

    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        admin_email = os.getenv('ADMIN_EMAIL')
        admin_password_hash = os.getenv('ADMIN_PASSWORD_HASH')

        if email == admin_email and check_password_hash(admin_password_hash, password):
            session['is_admin'] = True
            session['admin_email'] = email
            flash('Admin login successful!', 'success')
            return redirect(url_for('admin_add_truck'))
        else:
            flash('Invalid admin credentials.', 'danger')

    return render_template('admin_login.html')


@app.route('/admin-logout')
def admin_logout():
    session.pop('is_admin', None)
    session.pop('admin_email', None)
    flash('Admin logged out successfully.', 'info')
    return redirect(url_for('admin_login'))


@app.route('/admin/add-truck', methods=['GET', 'POST'])
@admin_required
def admin_add_truck():
    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description')
        price = request.form.get('price')
        condition = request.form.get('condition')
        quantity = request.form.get('quantity')
        location = request.form.get('location')

        if not all([name, description, price, condition, quantity, location]):
            flash('All fields are required.', 'danger')
            return redirect(url_for('admin_add_truck'))

        try:
            price = float(price)
            quantity = int(quantity)
            if price <= 0 or quantity < 0:
                flash('Price must be positive and quantity must be non-negative.', 'danger')
                return redirect(url_for('admin_add_truck'))
        except ValueError:
            flash('Invalid price or quantity format.', 'danger')
            return redirect(url_for('admin_add_truck'))

        new_truck = Truck(
            name=name,
            description=description,
            price=price,
            condition=condition,
            quantity=quantity,
            location=location
        )

        db.session.add(new_truck)
        db.session.commit()

        uploaded_files = request.files.getlist('images[]')
        image_saved = False

        for i, file in enumerate(uploaded_files):
            if file and file.filename != '' and allowed_file(file.filename):
                os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
                unique_id = uuid.uuid4().hex
                filename = secure_filename(f"{unique_id}_{file.filename}")
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)

                try:
                    file.save(filepath)
                except Exception as e:
                    print(f"Error saving file: {e}")
                    continue

                image_url = f"uploads/trucks/{filename}"
                truck_image = TruckImage(
                    truck_id=new_truck.id,
                    image_url=image_url,
                    is_primary=(i == 0)
                )
                db.session.add(truck_image)
                image_saved = True

        if image_saved:
            db.session.commit()
            flash('Truck added successfully with images!', 'success')
        else:
            flash('Truck added successfully, but no valid images were uploaded.', 'warning')

        return redirect(url_for('admin_add_truck'))

    return render_template('admin_add_truck.html')


@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    # Database queries go HERE in the Flask route
    total_trucks = Truck.query.count()
    available_trucks = Truck.query.filter_by(status='AVAILABLE').count()
    total_users = User.query.count()
    verified_users = User.query.filter_by(is_verified=True).count()
    pending_requests = SellTruckRequest.query.filter_by(status='PENDING').count()
    total_orders = Order.query.count()
    repair_requests_count = RepairRequest.query.count()
    pending_repairs = RepairRequest.query.filter_by(status='PENDING').count()

    # Calculate total revenue
    total_revenue = db.session.query(db.func.sum(Order.total_amount)).scalar() or 0

    # Calculate inventory value (sum of price * quantity for all available trucks)
    inventory_value_result = db.session.query(
        db.func.sum(Truck.price * Truck.quantity)
    ).filter_by(status='AVAILABLE').scalar()
    inventory_value = float(inventory_value_result) if inventory_value_result else 0.0

    # Query recent trucks
    recent_trucks = Truck.query.order_by(Truck.created_at.desc()).limit(5).all()

    # Query recent sell requests
    recent_requests = SellTruckRequest.query.order_by(SellTruckRequest.created_at.desc()).limit(5).all()

    # ✅ Query recent orders HERE, not in the template
    # Include truck relationship for template access
    recent_orders = Order.query.options(db.joinedload(Order.truck)).order_by(Order.created_at.desc()).limit(5).all()

    now = datetime.now()

    recent_repairs = RepairRequest.query.order_by(RepairRequest.created_at.desc()).limit(5).all()

    # Pass all data to the template
    return render_template('admin_dashboard.html',
                           total_trucks=total_trucks,
                           available_trucks=available_trucks,
                           total_users=total_users,
                           verified_users=verified_users,
                           pending_requests=pending_requests,
                           total_orders=total_orders,
                           total_revenue=total_revenue,
                           inventory_value=inventory_value,  # ✅ Pass calculated inventory value
                           recent_trucks=recent_trucks,
                           recent_requests=recent_requests,
                           recent_orders=recent_orders,  # ✅ Pass orders to template (now includes truck data)
                           repair_requests_count=repair_requests_count,
                           pending_repairs=pending_repairs,
                           recent_repairs=recent_repairs,
                           now=now)


@app.route('/forgot-password', methods=['POST'])
def forgot_password():
    """Send password reset verification code"""
    data = request.json
    email = data.get('email')

    if not email:
        return jsonify({'error': 'Email is required'}), 400

    user = User.query.filter_by(email=email).first()
    if not user:
        # For security, don't reveal if user exists
        return jsonify({'message': 'If an account exists with this email, a reset code has been sent.'}), 200

    # Generate 6-digit code
    reset_code = ''.join([str(random.randint(0, 9)) for _ in range(6)])

    # Generate unique token
    reset_token = secrets.token_urlsafe(32)

    # Remove any existing tokens for this email
    PasswordResetToken.query.filter_by(email=email).delete()

    # Create new reset token
    reset_record = PasswordResetToken(
        email=email,
        token=reset_token,
        verification_code=reset_code,
        is_verified=False,
        expires_at=datetime.utcnow() + timedelta(minutes=15)
    )

    db.session.add(reset_record)
    db.session.commit()

    # Send email with code
    email_sent = send_password_reset_email(email, reset_code)

    if email_sent:
        return jsonify({'message': 'Verification code sent'}), 200
    else:
        # Rollback if email fails
        db.session.rollback()
        return jsonify({'error': 'Failed to send email'}), 500


@app.route('/verify-reset-code', methods=['POST'])
def verify_reset_code():
    """Verify password reset code"""
    data = request.json
    email = data.get('email')
    code = data.get('code')

    if not email or not code:
        return jsonify({'error': 'Email and code are required'}), 400

    # Find the most recent reset token for this email
    reset_record = PasswordResetToken.query.filter_by(
        email=email,
        is_verified=False
    ).order_by(PasswordResetToken.created_at.desc()).first()

    if not reset_record:
        return jsonify({'error': 'No reset request found'}), 400

    # Check expiration
    if reset_record.is_expired():
        db.session.delete(reset_record)
        db.session.commit()
        return jsonify({'error': 'Code has expired'}), 400

    # Verify code
    if reset_record.verification_code != code:
        return jsonify({'error': 'Invalid code'}), 400

    # Mark as verified
    reset_record.is_verified = True
    db.session.commit()

    return jsonify({'token': reset_record.token}), 200


@app.route('/reset-password', methods=['POST'])
def reset_password():
    """Reset password with verified token"""
    data = request.json
    email = data.get('email')
    token = data.get('token')
    new_password = data.get('new_password')

    if not email or not token or not new_password:
        return jsonify({'error': 'All fields are required'}), 400

    if len(new_password) < 8:
        return jsonify({'error': 'Password must be at least 8 characters'}), 400

    # Find verified reset token
    reset_record = PasswordResetToken.query.filter_by(
        email=email,
        token=token,
        is_verified=True
    ).first()

    if not reset_record:
        return jsonify({'error': 'Invalid or expired token'}), 400

    if reset_record.is_expired():
        db.session.delete(reset_record)
        db.session.commit()
        return jsonify({'error': 'Token has expired'}), 400

    # Find user and update password
    user = User.query.filter_by(email=email).first()
    if not user:
        db.session.delete(reset_record)
        db.session.commit()
        return jsonify({'error': 'User not found'}), 404

    # Hash new password
    user.password_hash = generate_password_hash(new_password)

    # Delete the reset token (one-time use)
    db.session.delete(reset_record)
    db.session.commit()

    return jsonify({'message': 'Password reset successful'}), 200


def send_password_reset_email(email, code):
    """Send password reset email"""
    try:
        smtp_server = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
        smtp_port = int(os.getenv('SMTP_PORT', 587))
        smtp_username = os.getenv('SMTP_USERNAME')
        smtp_password = os.getenv('SMTP_PASSWORD')

        if not all([smtp_username, smtp_password]):
            print("SMTP credentials not configured")
            return False

        msg = MIMEMultipart()
        msg['From'] = f"HeavyHaul Motors <{smtp_username}>"
        msg['To'] = email
        msg['Subject'] = "Password Reset Code - HeavyHaul Motors"

        body = f"""
        <html>
        <body style="font-family: Arial, sans-serif;">
            <h2>Password Reset Request</h2>
            <p>You requested to reset your password for HeavyHaul Motors.</p>
            <p>Your verification code is:</p>
            <p style="margin: 30px 0; text-align: center;">
                <span style="font-size: 2.5rem; font-weight: bold; letter-spacing: 10px; 
                       background: #f5f7fa; padding: 20px 30px; border-radius: 10px; 
                       border: 2px dashed #0046aa;">
                    {code}
                </span>
            </p>
            <p>Enter this code on the password reset page to continue.</p>
            <p><strong>This code will expire in 15 minutes.</strong></p>
            <p>If you didn't request this, please ignore this email.</p>
            <hr>
            <p style="color: #666; font-size: 12px;">
                HeavyHaul Motors | Nigeria's Premier Truck Dealership
            </p>
        </body>
        </html>
        """

        msg.attach(MIMEText(body, 'html'))

        with smtplib.SMTP(smtp_server, smtp_port, timeout=30) as server:
            server.starttls()
            server.login(smtp_username, smtp_password)
            server.send_message(msg)

        print(f"Password reset code sent to {email}")
        return True

    except Exception as e:
        print(f"Failed to send password reset email: {str(e)}")
        return False


# Engineering Services Routes

@app.route('/engineering-services')
def engineering_services():
    """Engineering services landing page"""
    return render_template('engineering_services.html')


@app.route('/submit-repair', methods=['GET', 'POST'])
def submit_repair():
    """Submit a repair/engineering request"""
    if request.method == 'POST':
        # Get form data
        name = request.form.get('name')
        email = request.form.get('email')
        phone = request.form.get('phone')
        truck_brand = request.form.get('truck_brand')
        truck_model = request.form.get('truck_model')
        truck_year = request.form.get('truck_year')
        issue_title = request.form.get('issue_title')
        issue_description = request.form.get('issue_description')

        # Validate required fields
        if not all([name, email, phone, truck_brand, truck_model, truck_year, issue_title, issue_description]):
            flash('Please fill in all required fields.', 'danger')
            return redirect(url_for('submit_repair'))

        # Validate email format
        if '@' not in email or '.' not in email:
            flash('Please enter a valid email address.', 'danger')
            return redirect(url_for('submit_repair'))

        # Validate phone number (basic validation)
        if len(phone) < 10:
            flash('Please enter a valid phone number.', 'danger')
            return redirect(url_for('submit_repair'))

        # Handle image uploads
        image_urls = []
        uploaded_files = request.files.getlist('images[]')

        for file in uploaded_files:
            if file and file.filename != '' and allowed_file(file.filename):
                os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
                unique_id = uuid.uuid4().hex
                filename = secure_filename(f"{unique_id}_{file.filename}")
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)

                try:
                    file.save(filepath)
                    image_urls.append(f"uploads/trucks/{filename}")
                except Exception as e:
                    print(f"Error saving repair image: {e}")
                    # Continue even if one image fails

        # Get user_id if logged in
        user_id = session.get('user_id') if 'user_id' in session else None

        # Create repair request
        repair_request = RepairRequest(
            user_id=user_id,
            name=name,
            email=email,
            phone=phone,
            truck_brand=truck_brand,
            truck_model=truck_model,
            truck_year=truck_year,
            issue_title=issue_title,
            issue_description=issue_description,
            image_paths=','.join(image_urls) if image_urls else None,
            status='PENDING'
        )

        try:
            db.session.add(repair_request)
            db.session.commit()

            # Send notification email to admin
            send_repair_request_notification(repair_request)

            flash('Your repair request has been submitted. Our engineering team will contact you shortly.', 'success')
            return redirect(url_for('engineering_services'))

        except Exception as e:
            db.session.rollback()
            print(f"Error submitting repair request: {str(e)}")
            flash('An error occurred while submitting your request. Please try again.', 'danger')
            return redirect(url_for('submit_repair'))

    # GET request - prefill with user data if logged in
    user_data = {}
    if 'user_id' in session:
        user = User.query.get(session['user_id'])
        if user:
            user_data = {
                'name': user.name,
                'email': user.email
            }

    return render_template('submit_repair.html', user_data=user_data)


# Admin Repair Routes

@app.route('/admin/repairs')
@admin_required
def admin_repairs():
    """List all repair requests"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    status_filter = request.args.get('status', 'all')
    search_query = request.args.get('search', '')

    # Build query
    query = RepairRequest.query

    # Apply filters
    if status_filter != 'all':
        query = query.filter_by(status=status_filter.upper())

    if search_query:
        query = query.filter(
            db.or_(
                RepairRequest.name.ilike(f'%{search_query}%'),
                RepairRequest.issue_title.ilike(f'%{search_query}%'),
                RepairRequest.truck_brand.ilike(f'%{search_query}%'),
                RepairRequest.email.ilike(f'%{search_query}%')
            )
        )

    # Order by creation date (newest first)
    repair_requests = query.order_by(RepairRequest.created_at.desc()) \
        .paginate(page=page, per_page=per_page, error_out=False)

    # Calculate counts for the stats
    pending_count = RepairRequest.query.filter_by(status='PENDING').count()
    contacted_count = RepairRequest.query.filter_by(status='CONTACTED').count()
    closed_count = RepairRequest.query.filter_by(status='CLOSED').count()

    return render_template('admin_repair_requests.html',
                           repair_requests=repair_requests,
                           status_filter=status_filter,
                           search_query=search_query,
                           pending_count=pending_count,
                           contacted_count=contacted_count,
                           closed_count=closed_count)


@app.route('/admin/repairs/<int:repair_id>')
@admin_required
def view_repair_request(repair_id):
    """View detailed repair request"""
    repair_request = RepairRequest.query.get_or_404(repair_id)

    # Parse image URLs
    image_urls = []
    if repair_request.image_paths:
        image_urls = [url.strip() for url in repair_request.image_paths.split(',') if url.strip()]

    # Add current time for age calculation
    now = datetime.utcnow()

    return render_template('admin_repair_detail.html',
                           repair_request=repair_request,
                           image_urls=image_urls,
                           now=now)  # ADD THIS LINE


@app.route('/admin/repairs/<int:repair_id>/update-status', methods=['POST'])
@admin_required
def update_repair_status(repair_id):
    """Update repair request status"""
    repair_request = RepairRequest.query.get_or_404(repair_id)
    new_status = request.form.get('status')

    if new_status not in ['PENDING', 'CONTACTED', 'CLOSED']:
        flash('Invalid status.', 'danger')
        return redirect(url_for('view_repair_request', repair_id=repair_id))

    try:
        repair_request.status = new_status
        repair_request.updated_at = datetime.utcnow()
        db.session.commit()

        flash(f'Repair request status updated to {new_status}.', 'success')

    except Exception as e:
        db.session.rollback()
        print(f"Error updating repair status: {str(e)}")
        flash('Error updating status. Please try again.', 'danger')

    return redirect(url_for('view_repair_request', repair_id=repair_id))



# Database initialization
@app.before_request
def create_tables():
    db.create_all()
    cleanup_expired_tokens()


if __name__ == '__main__':
    app.run(debug=True)