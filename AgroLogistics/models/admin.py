from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

class Admin(UserMixin):
    def __init__(self, admin_data):
        self.admin_data = admin_data
        # Expose is_admin at the instance level for easy checks in decorators
        # Store in a private attribute to avoid clashing with the property
        try:
            self._is_admin = bool(self.admin_data.get('is_admin', True))
        except Exception:
            self._is_admin = True
    
    def get_id(self):
        return str(self.admin_data['_id'])
    
    @property
    def id(self):
        return str(self.admin_data['_id'])
    
    @property
    def username(self):
        return self.admin_data.get('username', '')

    @property
    def is_admin(self):
        # Prefer the instance attribute, fall back to stored admin_data
        return getattr(self, '_is_admin', bool(self.admin_data.get('is_admin', True)))
    
    @staticmethod
    def initialize_admin(mongo, username, password):
        """Initialize admin user if doesn't exist"""
        admin = mongo.db.admins.find_one({'username': username})
        
        if not admin:
            password_hash = generate_password_hash(password)
            admin_doc = {
                'username': username,
                'password': password_hash,
                'is_admin': True
            }
            result = mongo.db.admins.insert_one(admin_doc)
            admin_doc['_id'] = result.inserted_id
            return Admin(admin_doc)
        
        return Admin(admin)
    
    @staticmethod
    def get_by_username(mongo, username):
        """Get admin by username"""
        admin_data = mongo.db.admins.find_one({'username': username})
        if admin_data:
            return Admin(admin_data)
        return None
    
    @staticmethod
    def get_by_id(mongo, admin_id):
        """Get admin by ID"""
        from bson import ObjectId
        try:
            admin_data = mongo.db.admins.find_one({'_id': ObjectId(admin_id)})
            if admin_data:
                return Admin(admin_data)
        except:
            pass
        return None
    
    def check_password(self, password):
        """Check if password is correct"""
        return check_password_hash(self.admin_data['password'], password)