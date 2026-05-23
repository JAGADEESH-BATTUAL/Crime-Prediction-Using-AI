from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = 'crime_prediction_secret_key_123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
db = SQLAlchemy(app)

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(50), default='user') # 'admin' or 'user'
    location = db.Column(db.String(150), default='Downtown') # User's preferred city/location
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class CrimeRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(100), nullable=False)
    location = db.Column(db.String(200), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    severity = db.Column(db.Integer) # 1-5
    predicted_risk = db.Column(db.Float)
    is_actual = db.Column(db.Boolean, default=True)

class PredictionModel(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    accuracy = db.Column(db.Float)
    precision = db.Column(db.Float)
    recall = db.Column(db.Float)
    f1_score = db.Column(db.Float)
    auc_roc = db.Column(db.Float)
    training_loss = db.Column(db.String(500)) # Stored as comma-separated string
    validation_loss = db.Column(db.String(500))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        # Create admin if not exists
        admin = User.query.filter_by(username='admin').first()
        if not admin:
            from werkzeug.security import generate_password_hash
            new_admin = User(
                username='admin',
                email='admin@crimepred.com',
                password=generate_password_hash('admin123'),
                role='admin'
            )
            db.session.add(new_admin)
            db.session.commit()
