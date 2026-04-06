from flask import Flask, render_template
from flask_login import LoginManager
from flask_pymongo import PyMongo
from config import Config
from models.user import User
from models.admin import Admin

# Initialize Flask app
app = Flask(__name__)
app.config.from_object(Config)

# Initialize MongoDB
mongo = PyMongo(app)
# Make mongo available on the Flask app so blueprints can access it
# via current_app.mongo (avoids circular import of app -> routes -> app)
app.mongo = mongo

# Initialize Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'user.login'

@login_manager.user_loader
def load_user(user_id):
    """Load user for Flask-Login"""
    # Try to load as regular user first
    user = User.get_by_id(mongo, user_id)
    if user:
        return user
    
    # Try to load as admin
    admin = Admin.get_by_id(mongo, user_id)
    if admin:
        return admin
    
    return None

# Initialize admin user
with app.app_context():
    Admin.initialize_admin(mongo, Config.ADMIN_USERNAME, Config.ADMIN_PASSWORD)

# Register blueprints
from routes.main import main_bp
from routes.user import user_bp
from routes.admin import admin_bp

app.register_blueprint(main_bp)
app.register_blueprint(user_bp, url_prefix='/user')
app.register_blueprint(admin_bp, url_prefix='/admin')

# Error handlers
@app.errorhandler(404)
def not_found_error(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    return render_template('500.html'), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)