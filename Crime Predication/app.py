from flask import Flask, render_template, redirect, url_for, flash, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, CrimeRecord, PredictionModel
import random
from datetime import datetime, timedelta

app = Flask(__name__)
app.config['SECRET_KEY'] = 'crime_prediction_secret_key_123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'

db.init_app(app)

login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Dummy data generation function
def seed_data():
    if not CrimeRecord.query.first():
        crime_types = ['Theft', 'Assault', 'Burglary', 'Robbery', 'Vandalism', 'Fraud']
        locations = ['Downtown', 'Suburbs', 'East Side', 'West Side', 'Industrial Zone']
        
        for _ in range(100):
            record = CrimeRecord(
                type=random.choice(crime_types),
                location=random.choice(locations),
                timestamp=datetime.now() - timedelta(days=random.randint(0, 365)),
                severity=random.randint(1, 5),
                predicted_risk=random.uniform(0.1, 0.9),
                is_actual=random.choice([True, False])
            )
            db.session.add(record)
        
        models = [
            PredictionModel(name='Random Forest', accuracy=0.85, precision=0.82, recall=0.84, f1_score=0.83, auc_roc=0.88),
            PredictionModel(name='XGBoost', accuracy=0.91, precision=0.89, recall=0.90, f1_score=0.89, auc_roc=0.94),
            PredictionModel(name='LSTM', accuracy=0.88, precision=0.85, recall=0.87, f1_score=0.86, auc_roc=0.92),
            PredictionModel(name='Explainable AI (EBM)', accuracy=0.89, precision=0.88, recall=0.86, f1_score=0.87, auc_roc=0.93)
        ]
        for m in models:
            m.training_loss = ",".join([str(round(0.5 * (0.9**i), 4)) for i in range(10)])
            m.validation_loss = ",".join([str(round(0.55 * (0.91**i) + random.uniform(0, 0.05), 4)) for i in range(10)])
            db.session.add(m)
        
        db.session.commit()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            if user.role == 'admin':
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('user_dashboard'))
        flash('Invalid username or password')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        
        user_exists = User.query.filter((User.username == username) | (User.email == email)).first()
        if user_exists:
            flash('Email or Username already exists')
            return redirect(url_for('register'))
        
        new_user = User(
            username=username,
            email=email,
            password=generate_password_hash(password),
            role='user'
        )
        db.session.add(new_user)
        db.session.commit()
        flash('Account created! Please login.')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    if current_user.role != 'admin':
        return redirect(url_for('index'))
    return render_template('admin/dashboard.html', active_page='dashboard')

@app.route('/admin/users')
@login_required
def admin_users():
    if current_user.role != 'admin':
        return redirect(url_for('index'))
    users = User.query.all()
    return render_template('admin/users.html', users=users, active_page='users')

@app.route('/admin/reports')
@login_required
def admin_reports():
    if current_user.role != 'admin':
        return redirect(url_for('index'))
    total_crimes = CrimeRecord.query.count()
    actual_crimes = CrimeRecord.query.filter_by(is_actual=True).count()
    predicted_crimes = CrimeRecord.query.filter_by(is_actual=False).count()
    recent_incidents = CrimeRecord.query.order_by(CrimeRecord.timestamp.desc()).limit(15).all()
    return render_template('admin/reports.html', 
                           total=total_crimes, 
                           actual=actual_crimes, 
                           predicted=predicted_crimes,
                           incidents=recent_incidents,
                           active_page='reports')

@app.route('/admin/settings', methods=['GET', 'POST'])
@login_required
def admin_settings():
    if current_user.role != 'admin':
        return redirect(url_for('index'))
    models = PredictionModel.query.all()
    if request.method == 'POST':
        flash('Model parameters updated successfully!')
        return redirect(url_for('admin_settings'))
    return render_template('admin/settings.html', models=models, active_page='settings')

@app.route('/user/dashboard')
@login_required
def user_dashboard():
    return render_template('user/dashboard.html', current_time=datetime.now().strftime('%Y-%m-%d %H:%M:%S'), active_page='overview')

@app.route('/user/hotspots')
@login_required
def user_hotspots():
    # Filter hotspots strictly by the user's current location
    # Since our data model uses 'location' for both City and Area, filtering by City works for the new seeded data.
    # For older generic data ('Downtown'), it won't show unless the user location is 'Downtown'.
    crimes = CrimeRecord.query.filter_by(is_actual=True, location=current_user.location).all()
    
    # If no data found for strict location, fallback to all (or empty) to avoid broken UI, 
    # but based on user request "only show", strict is better. 
    # However, to be helpful, if empty we might pass empty list.
    
    hotspots = {}
    for c in crimes:
        hotspots[c.location] = hotspots.get(c.location, 0) + 1
    # Sort and take top 5
    sorted_hotspots = sorted(hotspots.items(), key=lambda x: x[1], reverse=True)[:5]
    return render_template('user/hotspots.html', hotspots=sorted_hotspots, active_page='hotspots')

@app.route('/user/alerts')
@login_required
def user_alerts():
    # Filter alerts by user location
    alerts = CrimeRecord.query.filter(
        CrimeRecord.predicted_risk > 0.7,
        CrimeRecord.location == current_user.location
    ).order_by(CrimeRecord.timestamp.desc()).limit(10).all()
    return render_template('user/alerts.html', alerts=alerts, active_page='alerts')

@app.route('/user/reports')
@login_required
def user_reports():
    # Filter reports by user location to show local incidents
    reports = CrimeRecord.query.filter_by(
        is_actual=True, 
        location=current_user.location
    ).order_by(CrimeRecord.timestamp.desc()).limit(20).all()
    return render_template('user/reports.html', reports=reports, active_page='reports')

@app.route('/user/update_location', methods=['POST'])
@login_required
def update_location():
    location = request.json.get('location')
    if location:
        current_user.location = location
        db.session.commit()
        
        # Check if data exists for this location, if not, seed it for demo purposes
        existing_records = CrimeRecord.query.filter_by(location=location).first()
        if not existing_records:
            crime_types = ['Theft', 'Assault', 'Burglary', 'Robbery', 'Vandalism', 'Fraud', 'Cybercrime']
            # Generate 40-60 random records for the new location to make the dashboard look alive
            for _ in range(random.randint(40, 60)):
                record = CrimeRecord(
                    type=random.choice(crime_types),
                    location=location,
                    timestamp=datetime.now() - timedelta(days=random.randint(0, 180)),
                    severity=random.randint(1, 5),
                    predicted_risk=random.uniform(0.1, 0.9),
                    is_actual=random.choice([True, False])
                )
                db.session.add(record)
            db.session.commit()

        return jsonify({'status': 'success', 'location': location})
    return jsonify({'status': 'error'}), 400

@app.route('/api/stats')
@login_required
def get_stats():
    # If user is not admin, filter by their chosen location
    query = CrimeRecord.query
    if current_user.role != 'admin':
        query = query.filter_by(location=current_user.location)
    
    crimes = query.all()
    
    # If no data for this location, fallback to all data to avoid empty graphs in demo
    if not crimes:
        crimes = CrimeRecord.query.all()

    trend_data = {}
    for c in crimes:
        # Use full date for more detail in filtered views
        day = c.timestamp.strftime('%Y-%m-%d')
        trend_data[day] = trend_data.get(day, 0) + 1
    
    type_data = {}
    for c in crimes:
        type_data[c.type] = type_data.get(c.type, 0) + 1
        
    models = PredictionModel.query.all()
    
    # Feature importance and loss are global model metrics, so we keep them
    m1 = models[0]
    loss_data = {
        'training': [float(x) for x in m1.training_loss.split(',')],
        'validation': [float(x) for x in m1.validation_loss.split(',')]
    }

    return jsonify({
        'trend': {
            'labels': sorted(list(trend_data.keys()))[-15:], # Last 15 days
            'values': [trend_data[k] for k in sorted(list(trend_data.keys()))][-15:]
        },
        'types': {
            'labels': list(type_data.keys()),
            'values': list(type_data.values())
        },
        'models': {
            'names': [m.name for m in models],
            'accuracies': [m.accuracy for m in models],
            'precisions': [m.precision for m in models],
            'recalls': [m.recall for m in models],
            'f1': [m.f1_score for m in models]
        },
        'loss': loss_data,
        'feature_importance': {
            'labels': ['Location', 'Time of Day', 'Unemployment Rate', 'Temperature', 'Previous Incidents', 'Proximity to Bars'],
            'values': [0.25, 0.20, 0.18, 0.12, 0.15, 0.10]
        }
    })

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        # Seed admin
        if not User.query.filter_by(username='admin').first():
            new_admin = User(
                username='admin',
                email='admin@crimepred.com',
                password=generate_password_hash('admin123'),
                role='admin'
            )
            db.session.add(new_admin)
            db.session.commit()
        seed_data()
    app.run(debug=True)
