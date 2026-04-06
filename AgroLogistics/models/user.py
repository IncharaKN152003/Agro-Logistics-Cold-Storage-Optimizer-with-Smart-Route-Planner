from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from bson import ObjectId

class User(UserMixin):
    def __init__(self, user_data):
        self.user_data = user_data
        # Ensure non-admin users expose is_admin attribute for checks
        # Store in a private attribute to avoid clashing with the property
        try:
            self._is_admin = bool(self.user_data.get('is_admin', False))
        except Exception:
            self._is_admin = False
        
    def get_id(self):
        return str(self.user_data['_id'])
    
    @property
    def id(self):
        return str(self.user_data['_id'])
    
    @property
    def name(self):
        return self.user_data.get('name', '')
    
    @property
    def email(self):
        return self.user_data.get('email', '')
    
    @property
    def phone(self):
        return self.user_data.get('phone', '')
    
    @staticmethod
    def create_user(mongo, name, email, phone, password):
        """Create a new user"""
        password_hash = generate_password_hash(password)
        
        user_doc = {
            'name': name,
            'email': email,
            'phone': phone,
            'password': password_hash,
            'created_at': datetime.utcnow(),
            'is_active': True
        }
        
        result = mongo.db.users.insert_one(user_doc)
        user_doc['_id'] = result.inserted_id
        return User(user_doc)
    
    @staticmethod
    def get_by_email(mongo, email):
        """Get user by email"""
        user_data = mongo.db.users.find_one({'email': email})
        if user_data:
            return User(user_data)
        return None
    
    @staticmethod
    def get_by_id(mongo, user_id):
        """Get user by ID"""
        try:
            user_data = mongo.db.users.find_one({'_id': ObjectId(user_id)})
            if user_data:
                return User(user_data)
        except:
            pass
        return None
    
    def check_password(self, password):
        """Check if password is correct"""
        return check_password_hash(self.user_data['password'], password)
    
    def add_search_history(self, mongo, search_data):
        """Add search to user's history"""
        history_doc = {
            'user_id': ObjectId(self.id),
            'crop_type': search_data.get('crop_type'),
            'quantity': search_data.get('quantity'),
            'origin': search_data.get('origin'),
            'destination': search_data.get('destination'),
            # optional coordinates (if provided by search)
            'origin_coords': search_data.get('origin_coords'),
            'destination_coords': search_data.get('destination_coords'),
            # provider info
            'storage_name': search_data.get('storage_name'),
            'storage_type': search_data.get('storage_type'),
            'storage_phone': search_data.get('storage_phone'),
            'transporter_name': search_data.get('transporter_name'),
            'vehicle_type': search_data.get('vehicle_type'),
            'transport_phone': search_data.get('transport_phone'),
            'distance_km': search_data.get('distance_km'),
            'estimated_cost': search_data.get('estimated_cost'),
            'eta_hours': search_data.get('eta_hours'),
            'search_date': datetime.utcnow()
        }
        mongo.db.search_history.insert_one(history_doc)
    
    def get_search_history(self, mongo):
        """Get user's search history"""
        history = list(mongo.db.search_history.find(
            {'user_id': ObjectId(self.id)}
        ).sort('search_date', -1))
        return history

    @property
    def is_admin(self):
        # Regular users are not admins; expose as property for uniform checks
        return getattr(self, '_is_admin', bool(self.user_data.get('is_admin', False)))