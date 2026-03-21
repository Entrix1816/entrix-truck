# HeavyHaul Motors - Truck Dealership & Engineering Services Platform

A comprehensive web application for a Nigerian truck dealership that allows users to buy trucks, sell trucks, and request engineering/repair services.

## 📋 Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Technology Stack](#technology-stack)
- [Installation](#installation)
- [Configuration](#configuration)
- [Database Setup](#database-setup)
- [Running the Application](#running-the-application)
- [Project Structure](#project-structure)
- [User Roles](#user-roles)
- [Key Features Explained](#key-features-explained)
- [Payment Integration](#payment-integration)
- [Email Notifications](#email-notifications)
- [Troubleshooting](#troubleshooting)
- [License](#license)

---


<img width="1366" height="728" alt="Becca Treats - Premium Flavours Delivered and 1 more page - Personal - Microsoft​ Edge 21_03_2026 18_06_38" src="https://github.com/user-attachments/assets/487ffd19-c727-4398-a6cc-d36b72f0937e" />



## 🚀 Overview

HeavyHaul Motors is a full-featured e-commerce platform specializing in heavy-duty trucks. The platform enables users to:

- **Browse and purchase trucks** with flexible payment options
- **List trucks for sale** and earn 70% of the selling price
- **Request engineering/repair services** with image uploads
- **Track orders and sell requests** through a personalized dashboard

The system includes an **admin dashboard** for managing inventory, sell requests, repair requests, and orders.

---

## ✨ Features

### User Features
| Feature | Description |
|---------|-------------|
| **User Registration & Login** | Email verification with 6-digit code sent via SMTP |
| **Password Reset** | Forgot password functionality with email verification |
| **Buy Trucks** | Browse inventory with filters (condition, location, search) |
| **Truck Details** | Image gallery, quantity selector, related trucks |
| **Checkout** | Collect delivery information, guest checkout support |
| **Payment Methods** | Pay on Delivery or Paystack online payment |
| **Sell a Truck** | Submit truck details with up to 10 images |
| **Sell Dashboard** | View listed trucks, earnings (70% commission), pending payouts |
| **Repair Requests** | Submit engineering requests with images |
| **Order History** | Track purchase history |

### Admin Features
| Feature | Description |
|---------|-------------|
| **Admin Login** | Secure authentication with hashed password |
| **Dashboard** | Statistics: trucks, users, orders, revenue, inventory value |
| **Add Truck** | Upload multiple images, set price, condition, location |
| **Manage Sell Requests** | Approve/reject with email notifications |
| **Manage Repair Requests** | Update status (PENDING/CONTACTED/CLOSED) |
| **Order Management** | View recent orders with payment status |
| **Email Notifications** | Automatic emails for orders, approvals, repairs |

---

## 🛠 Technology Stack

### Backend
- **Python 3.9+**
- **Flask 3.1.2** - Web framework
- **Flask-SQLAlchemy** - ORM for database operations
- **Werkzeug** - Password hashing and security
- **Gunicorn** - Production WSGI server

### Frontend
- **HTML5/CSS3** with custom CSS (no frameworks)
- **JavaScript** - Dynamic UI, image previews, form validation

### Database
- **PostgreSQL** (recommended) or **SQLite** for development
- SQLAlchemy ORM with migration support

### External Services
- **Paystack** - Online payment gateway
- **SMTP** - Email notifications (Gmail, SendGrid, etc.)
- **File Upload** - Local storage with UUID filenames

### Dependencies
See `requirements.txt` for complete list.

---

## 📦 Installation

### Prerequisites
- Python 3.9 or higher
- PostgreSQL (optional, SQLite works for development)
- Git

### Step 1: Clone the Repository
```bash
git clone https://github.com/yourusername/heavyhaul-motors.git
cd heavyhaul-motors
```

### Step 2: Create Virtual Environment
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS/Linux
python3 -m venv venv
source venv/bin/activate
```

### Step 3: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables
Create a `.env` file in the root directory:

```env
# Flask Configuration
SECRET_KEY=your-secret-key-here
DATABASE_URL=postgresql://username:password@localhost/heavyhaul_db  # or sqlite:///heavyhaul.db

# Admin Credentials
ADMIN_EMAIL=admin@heavyhaul.com
ADMIN_PASSWORD_HASH=pbkdf2:sha256:260000$...  # Generate with werkzeug

# SMTP Configuration (for emails)
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your-email@gmail.com
SMTP_PASSWORD=your-app-password

# Paystack Configuration
PAYSTACK_PUBLIC_KEY=pk_live_xxxx
PAYSTACK_SECRET_KEY=sk_live_xxxx
PAYSTACK_CALLBACK_URL=http://localhost:5000/payment/verify
```

### Step 5: Generate Admin Password Hash
Run this Python code to generate a password hash:

```python
from werkzeug.security import generate_password_hash
print(generate_password_hash("your_admin_password"))
```

Copy the output to `ADMIN_PASSWORD_HASH` in your `.env` file.

---

## 🗄 Database Setup

### Option 1: PostgreSQL (Recommended for Production)
```bash
# Install PostgreSQL and create database
sudo -u postgres psql
CREATE DATABASE heavyhaul_db;
CREATE USER heavyhaul_user WITH PASSWORD 'your_password';
GRANT ALL PRIVILEGES ON DATABASE heavyhaul_db TO heavyhaul_user;
\q
```

Set `DATABASE_URL=postgresql://heavyhaul_user:your_password@localhost/heavyhaul_db`

### Option 2: SQLite (Development)
```env
DATABASE_URL=sqlite:///heavyhaul.db
```

### Initialize Database
The application will auto-create tables on first run. To manually initialize:

```bash
python
>>> from app import app, db
>>> with app.app_context():
...     db.create_all()
...     print("Database created successfully")
```

---

## 🚦 Running the Application

### Development Mode
```bash
python app.py
```
Access at: http://localhost:5000

### Production Mode (with Gunicorn)
```bash
gunicorn --bind 0.0.0.0:8000 app:app
```

### Verify Installation
1. Visit http://localhost:5000
2. Register a new user account
3. Check email for verification code (6-digit)
4. Verify email and log in
5. Access admin panel at `/admin-login`

---

## 📁 Project Structure

```
heavyhaul-motors/
├── app.py                      # Main application file
├── requirements.txt            # Python dependencies
├── .env                        # Environment variables (not in repo)
├── .gitignore                  # Git ignore file
│
├── static/                     # Static files
│   └── uploads/                # Uploaded images
│       └── trucks/             # Truck and repair images
│
├── templates/                  # HTML templates
│   ├── index.html              # Home page
│   ├── login.html              # User login
│   ├── register.html           # User registration
│   ├── verify_code.html        # Email verification
│   ├── buy_truck.html          # Browse trucks
│   ├── truck_details.html      # Single truck view
│   ├── checkout_info.html      # Delivery info form
│   ├── payment_selection.html  # Payment method selection
│   ├── order_success.html      # Order confirmation
│   ├── sell_truck.html         # Sell a truck form
│   ├── engineering_services.html # Repair services landing
│   ├── submit_repair.html      # Repair request form
│   ├── admin_login.html        # Admin login
│   ├── admin_dashboard.html    # Admin dashboard
│   ├── admin_add_truck.html    # Add truck form
│   ├── admin_sell_requests.html # Sell request detail
│   ├── admin_sell_requests_list.html # Sell requests list
│   ├── admin_repair_requests.html # Repair requests list
│   └── admin_repair_detail.html # Repair request detail
```

---

## 👥 User Roles

### Regular User
- **Unverified**: Can browse trucks but cannot sell
- **Verified**: Can list trucks for sale (email verification required)
- **Seller**: Earns 70% commission on sold trucks

### Admin
- Full access to admin dashboard
- Add/manage truck inventory
- Approve/reject sell requests
- Manage repair requests
- View all orders

---

## 🔑 Key Features Explained

### 1. Email Verification System
Users receive a 6-digit code via email after registration. The code expires in 15 minutes.

```python
# Code generation
verification_code = ''.join([str(random.randint(0, 9)) for _ in range(6)])
```

### 2. Truck Selling Commission Model
- Seller gets **70%** of the selling price
- HeavyHaul Motors takes **30%** commission
- Payouts processed monthly (configurable)

### 3. Payment Flow
1. User selects truck and quantity
2. Enters delivery information
3. Chooses payment method:
   - **Pay on Delivery**: Order created immediately
   - **Paystack**: Redirects to Paystack, verifies payment, then creates order

### 4. Image Upload System
- Supports multiple images (max 10)
- Validates file types (PNG, JPG, JPEG, GIF)
- Max file size: 5MB
- UUID filenames prevent collisions
- Primary image flag for thumbnails

### 5. Repair Request System
- Users submit issue details with optional images
- Admin receives email notification
- Status tracking: PENDING → CONTACTED → CLOSED

---

## 💳 Paystack Integration

### Configuration
```python
PAYSTACK_PUBLIC_KEY = os.getenv('PAYSTACK_PUBLIC_KEY')
PAYSTACK_SECRET_KEY = os.getenv('PAYSTACK_SECRET_KEY')
PAYSTACK_CALLBACK_URL = os.getenv('PAYSTACK_CALLBACK_URL')
```

### Payment Flow Diagram
```
User clicks "Buy Now"
    ↓
Collect delivery info
    ↓
Choose Paystack
    ↓
Initialize payment → Paystack redirect
    ↓
User completes payment
    ↓
Callback to /payment/verify
    ↓
Verify with Paystack API
    ↓
Create order
    ↓
Send confirmation emails
    ↓
Redirect to success page
```

### Important: Session Configuration
Paystack redirects require proper session settings:

```python
app.config.update(
    SESSION_COOKIE_SECURE=False,  # Set True for HTTPS
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',  # Critical for redirects
)
```

---

## 📧 Email Notifications

The system sends emails in the following scenarios:

| Event | Recipient | Purpose |
|-------|-----------|---------|
| User Registration | User | 6-digit verification code |
| Password Reset | User | 6-digit reset code |
| Order Confirmation | Buyer | Order details, delivery info |
| New Order | Admin | Order alert with buyer info |
| Sell Request | Admin | New listing alert |
| Sell Request Approved | Seller | Listing approved notification |
| Sell Request Rejected | Seller | Request changes |
| Repair Request | Admin | New repair request alert |

### SMTP Configuration
```env
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your-email@gmail.com
SMTP_PASSWORD=your-app-password
```

For Gmail, use an **App Password** (not your regular password):
1. Enable 2FA on your Google account
2. Generate an App Password at https://myaccount.google.com/apppasswords
3. Use that 16-character password in SMTP_PASSWORD

---

## 🐛 Troubleshooting

### Common Issues and Solutions

#### 1. "No module named 'psycopg2'"
```bash
pip install psycopg2-binary
```

#### 2. Paystack Redirect Not Working (Session Lost)
- Ensure `SESSION_COOKIE_SAMESITE='Lax'`
- Set `SESSION_COOKIE_SECURE=False` for local development
- Check that `SECRET_KEY` is set and consistent

#### 3. Emails Not Sending
- Verify SMTP credentials
- Check if sender email allows less secure apps (or use App Password)
- Review console for error messages
- Check spam folder

#### 4. Database Connection Error
```bash
# Verify database URL format
postgresql://username:password@localhost:5432/dbname
# or
sqlite:///heavyhaul.db
```

#### 5. File Upload Fails
- Ensure `static/uploads/trucks/` directory exists
- Check write permissions: `chmod 755 static/uploads/`
- Verify file size < 5MB

#### 6. Session Data Lost After Paystack Redirect
Add this debug endpoint to check session:
```python
@app.route('/debug/session')
def debug_session():
    return dict(session)
```

---

## 🔐 Security Considerations

- **Password Hashing**: All passwords stored with `generate_password_hash()`
- **SQL Injection**: SQLAlchemy ORM prevents injection
- **XSS Protection**: Flask's template auto-escaping
- **CSRF**: Not implemented (consider adding Flask-WTF)
- **File Upload**: Secure filename with `secure_filename()`, UUID prefixes
- **Session**: HTTPOnly cookies, secure in production

### Production Security Checklist
- [ ] Set `SESSION_COOKIE_SECURE=True` (HTTPS only)
- [ ] Use strong `SECRET_KEY` (environment variable)
- [ ] Disable debug mode (`debug=False`)
- [ ] Use PostgreSQL with strong password
- [ ] Set up SSL/TLS certificate
- [ ] Configure firewall rules
- [ ] Regular database backups

---

## 📝 Database Schema

### Users
| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| name | String(100) | Full name |
| email | String(120) | Unique, used for login |
| password_hash | String(255) | Hashed password |
| is_verified | Boolean | Email verification status |
| verification_code | String(6) | 6-digit code |
| code_expires | DateTime | Code expiration |

### Trucks
| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| name | String(200) | Truck name/model |
| description | Text | Detailed description |
| price | Numeric(12,2) | Selling price (₦) |
| condition | String(50) | New/Used/Fairly Used |
| quantity | Integer | Available units |
| location | String(100) | City/Region |
| status | String(20) | AVAILABLE/SOLD_OUT |

### Orders
| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| user_id | Integer | FK to users (nullable for guests) |
| truck_id | Integer | FK to trucks |
| quantity | Integer | Units purchased |
| total_amount | Numeric(12,2) | Total price |
| buyer_name | String(100) | Customer name |
| buyer_email | String(120) | Customer email |
| buyer_phone | String(20) | Contact number |
| delivery_address | Text | Full address |
| delivery_city | String(50) | City |
| delivery_state | String(50) | State |
| payment_method | String(20) | pay_on_delivery/paystack |
| payment_status | String(20) | pending/paid/failed |
| payment_reference | String(100) | Paystack reference |
| order_status | String(20) | pending/confirmed/shipped/delivered |

### SellTruckRequests
| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| user_id | Integer | FK to users |
| truck_title | String(200) | Listing title |
| truck_type | String(50) | Pickup/Box/Flatbed/etc. |
| condition | String(20) | NEW/USED/REFURBISHED |
| price | Numeric(10,2) | Asking price |
| description | Text | Truck details |
| image_urls | Text | Comma-separated URLs |
| status | String(20) | PENDING/APPROVED/REJECTED |

### RepairRequests
| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| user_id | Integer | FK to users (nullable) |
| name | String(100) | Customer name |
| email | String(120) | Contact email |
| phone | String(20) | Contact phone |
| truck_brand | String(50) | Mercedes/MAN/Volvo |
| truck_model | String(50) | Model name |
| truck_year | String(4) | Year of manufacture |
| issue_title | String(200) | Brief description |
| issue_description | Text | Detailed issue |
| image_paths | Text | Comma-separated URLs |
| status | String(20) | PENDING/CONTACTED/CLOSED |

---

## 🚀 Deployment

### Deploy to Render (Recommended)
1. Push code to GitHub
2. Create a new Web Service on Render
3. Connect your repository
4. Set build command: `pip install -r requirements.txt`
5. Set start command: `gunicorn app:app`
6. Add environment variables from `.env`
7. Add PostgreSQL database

### Deploy to Heroku
```bash
# Add Procfile
echo "web: gunicorn app:app" > Procfile

# Deploy
git push heroku main

# Set environment variables
heroku config:set SECRET_KEY=your-key
heroku config:set DATABASE_URL=your-postgres-url
# ... etc
```

---

## 📄 License

This uses MIT license
---

## 📞 Support

For issues or questions:
- **Email**: goodlucksubarashi@gmail.com

---

**HeavyHaul Motors** - Powering Nigeria's Trucking Industry Since 1998
