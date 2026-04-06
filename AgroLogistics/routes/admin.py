from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_user, logout_user, login_required, current_user
from models.admin import Admin
from bson import ObjectId
from models.storage import Storage
from models.transport import Transport
from datetime import datetime
from bson import ObjectId

admin_bp = Blueprint('admin', __name__)

def admin_required(f):
    """Decorator to require admin authentication"""
    from functools import wraps
    
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        # Ensure the current user is actually an admin (boolean check).
        if not getattr(current_user, 'is_admin', False):
            flash('Admin access required!', 'danger')
            return redirect(url_for('main.home'))
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Admin login"""
    if current_user.is_authenticated and getattr(current_user, 'is_admin', False):
        return redirect(url_for('admin.dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        
        if not username or not password:
            flash('Username and password are required!', 'danger')
            return render_template('admin/login.html')
        
        admin = Admin.get_by_username(current_app.mongo, username)
        
        if admin and admin.check_password(password):
            login_user(admin)
            flash(f'Welcome, {admin.username}!', 'success')
            return redirect(url_for('admin.dashboard'))
        else:
            flash('Invalid credentials!', 'danger')
    
    return render_template('admin/login.html')

@admin_bp.route('/logout')
@admin_required
def logout():
    """Admin logout"""
    logout_user()
    flash('Admin logged out successfully.', 'info')
    return redirect(url_for('admin.login'))

@admin_bp.route('/dashboard')
@admin_required
def dashboard():
    """Admin dashboard - View all users and their activities"""
    # Get all users
    users = list(current_app.mongo.db.users.find())
    
    # Get search history count for each user
    for user in users:
        user['search_count'] = current_app.mongo.db.search_history.count_documents(
            {'user_id': user['_id']}
        )
        # Get latest search
        latest_search = current_app.mongo.db.search_history.find_one(
            {'user_id': user['_id']},
            sort=[('search_date', -1)]
        )
        user['latest_search'] = latest_search
    
    # Get total statistics
    total_users = len(users)
    total_searches = current_app.mongo.db.search_history.count_documents({})
    total_predicted_yields = current_app.mongo.db.predicted_yields.count_documents({})
    
    return render_template('admin/dashboard.html', 
                         users=users, 
                         total_users=total_users,
                         total_searches=total_searches,
                         total_predicted_yields=total_predicted_yields)


# Storage management
@admin_bp.route('/storages')
@admin_required
def storages():
    storages = Storage.list_all(current_app.mongo)
    return render_template('admin/storage_list.html', storages=storages)


@admin_bp.route('/storages/add', methods=['GET', 'POST'])
@admin_required
def add_storage():
    if request.method == 'POST':
        name = (request.form.get('name') or '').strip()
        lat_s = (request.form.get('lat') or '').strip()
        lng_s = (request.form.get('lng') or '').strip()
        phone = (request.form.get('phone') or '').strip()
        storage_type = (request.form.get('storage_type') or '').strip()
        capacity_s = (request.form.get('capacity') or '').strip()
        fare_per_day_s = (request.form.get('fare_per_day') or '').strip()

        # Basic validation
        if not name:
            flash('Storage name is required.', 'danger')
            return render_template('admin/storage_form.html', storage=request.form)

        try:
            lat = float(lat_s)
            lng = float(lng_s)
        except Exception:
            flash('Please provide valid latitude and longitude values.', 'danger')
            return render_template('admin/storage_form.html', storage=request.form)

        try:
            capacity = float(capacity_s)
        except Exception:
            flash('Please provide a valid numeric capacity.', 'danger')
            return render_template('admin/storage_form.html', storage=request.form)

        try:
            fare_per_day = float(fare_per_day_s)
        except Exception:
            flash('Please provide a valid numeric fare per day.', 'danger')
            return render_template('admin/storage_form.html', storage=request.form)

        Storage.create(current_app.mongo, name, lat, lng, phone, storage_type, capacity, fare_per_day)
        flash('Storage added successfully.', 'success')
        return redirect(url_for('admin.storages'))

    return render_template('admin/storage_form.html', storage=None)


@admin_bp.route('/storages/edit/<storage_id>', methods=['GET', 'POST'])
@admin_required
def edit_storage(storage_id):
    storage = Storage.get_by_id(current_app.mongo, storage_id)
    if not storage:
        flash('Storage not found.', 'danger')
        return redirect(url_for('admin.storages'))
    if request.method == 'POST':
        updates = {
            'name': request.form.get('name'),
            'location': {'lat': float(request.form.get('lat')), 'lng': float(request.form.get('lng'))},
            'phone': request.form.get('phone'),
            'storage_type': request.form.get('storage_type'),
            'capacity': float(request.form.get('capacity')),
            'fare_per_day': float(request.form.get('fare_per_day'))
        }
        Storage.update(current_app.mongo, storage_id, **updates)
        flash('Storage updated.', 'success')
        return redirect(url_for('admin.storages'))
    return render_template('admin/storage_form.html', storage=storage)


@admin_bp.route('/storages/delete/<storage_id>', methods=['POST'])
@admin_required
def delete_storage(storage_id):
    Storage.delete(current_app.mongo, storage_id)
    flash('Storage deleted.', 'info')
    return redirect(url_for('admin.storages'))


# Transport management
@admin_bp.route('/transports')
@admin_required
def transports():
    transports = Transport.list_all(current_app.mongo)
    return render_template('admin/transport_list.html', transports=transports)


@admin_bp.route('/transports/add', methods=['GET', 'POST'])
@admin_required
def add_transport():
    if request.method == 'POST':
        name = request.form.get('name')
        lat = request.form.get('lat')
        lng = request.form.get('lng')
        phone = request.form.get('phone')
        vehicle_type = request.form.get('vehicle_type')
        fare_per_km = request.form.get('fare_per_km')
        Transport.create(current_app.mongo, name, lat, lng, phone, vehicle_type, fare_per_km)
        flash('Transport provider added successfully.', 'success')
        return redirect(url_for('admin.transports'))
    return render_template('admin/transport_form.html', transport=None)


@admin_bp.route('/transports/edit/<transport_id>', methods=['GET', 'POST'])
@admin_required
def edit_transport(transport_id):
    transport = Transport.get_by_id(current_app.mongo, transport_id)
    if not transport:
        flash('Transport provider not found.', 'danger')
        return redirect(url_for('admin.transports'))
    if request.method == 'POST':
        updates = {
            'name': request.form.get('name'),
            'location': {'lat': float(request.form.get('lat')), 'lng': float(request.form.get('lng'))},
            'phone': request.form.get('phone'),
            'vehicle_type': request.form.get('vehicle_type'),
            'fare_per_km': float(request.form.get('fare_per_km'))
        }
        Transport.update(current_app.mongo, transport_id, **updates)
        flash('Transport provider updated.', 'success')
        return redirect(url_for('admin.transports'))
    return render_template('admin/transport_form.html', transport=transport)


@admin_bp.route('/transports/delete/<transport_id>', methods=['POST'])
@admin_required
def delete_transport(transport_id):
    Transport.delete(current_app.mongo, transport_id)
    flash('Transport provider deleted.', 'info')
    return redirect(url_for('admin.transports'))

@admin_bp.route('/user/<user_id>')
@admin_required
def user_details(user_id):
    """View individual user's complete history"""
    try:
        user = current_app.mongo.db.users.find_one({'_id': ObjectId(user_id)})
        if not user:
            flash('User not found!', 'danger')
            return redirect(url_for('admin.dashboard'))
        
        # Get user's search history
        history = list(current_app.mongo.db.search_history.find(
            {'user_id': ObjectId(user_id)}
        ).sort('search_date', -1))
        
        # Get user's predicted yields
        predicted_history = list(current_app.mongo.db.predicted_yields.find(
            {'user_id': ObjectId(user_id)}
        ).sort('created_at', -1))
        
        # Get invoices for this user
        try:
            invoices = list(current_app.mongo.db.invoices.find({'user_id': ObjectId(user_id)}).sort('created_at', -1))
        except Exception:
            invoices = []
        return render_template('admin/user_details.html', user=user, history=history, predicted_history=predicted_history, invoices=invoices)
    
    except Exception as e:
        flash(f'Error loading user details: {str(e)}', 'danger')
        return redirect(url_for('admin.dashboard'))


@admin_bp.route('/storages/<storage_id>/invoices')
@admin_required
def storage_invoices(storage_id):
    """List invoices associated with a storage unit"""
    try:
        # invoices store storage.id as string in invoice['storage']['id']
        cursor = current_app.mongo.db.invoices.find({'storage.id': str(storage_id)}).sort('created_at', -1)
        invoices = list(cursor)
    except Exception:
        invoices = []
    return render_template('admin/invoices_list.html', invoices=invoices, title=f'Storage {storage_id} Invoices')


@admin_bp.route('/transports/<transport_id>/invoices')
@admin_required
def transport_invoices(transport_id):
    """List invoices associated with a transport provider"""
    try:
        cursor = current_app.mongo.db.invoices.find({'transport.id': str(transport_id)}).sort('created_at', -1)
        invoices = list(cursor)
    except Exception:
        invoices = []
    return render_template('admin/invoices_list.html', invoices=invoices, title=f'Transport {transport_id} Invoices')


@admin_bp.route('/invoice/<invoice_id>')
@admin_required
def admin_invoice_view(invoice_id):
    """Admin view for any invoice"""
    try:
        inv = current_app.mongo.db.invoices.find_one({'_id': ObjectId(invoice_id)})
    except Exception:
        inv = None
    if not inv:
        flash('Invoice not found.', 'danger')
        return redirect(url_for('admin.dashboard'))
    return render_template('admin/invoices_view.html', invoice=inv)

@admin_bp.route('/predicted_yields')
@admin_required
def predicted_yields():
    """View all predicted yields"""
    predicted_yields = list(current_app.mongo.db.predicted_yields.find().sort('created_at', -1))
    
    # Get user info for each prediction
    users = {}
    for yield_item in predicted_yields:
        user_id = yield_item.get('user_id')
        if user_id and str(user_id) not in users:
            user = current_app.mongo.db.users.find_one({'_id': user_id})
            if user:
                users[str(user_id)] = user
    
    return render_template('admin/predicted_yields.html', predicted_yields=predicted_yields, users=users)


@admin_bp.route('/predicted_yields/edit/<yield_id>', methods=['GET', 'POST'])
@admin_required
def edit_predicted_yield(yield_id):
    """Edit a predicted yield"""
    try:
        predicted_yield = current_app.mongo.db.predicted_yields.find_one({'_id': ObjectId(yield_id)})
        if not predicted_yield:
            flash('Predicted yield not found.', 'danger')
            return redirect(url_for('admin.predicted_yields'))
        
        if request.method == 'POST':
            updated_yield = float(request.form.get('predicted_yield_ton_per_acre'))
            current_app.mongo.db.predicted_yields.update_one(
                {'_id': ObjectId(yield_id)},
                {'$set': {'predicted_yield_ton_per_acre': updated_yield, 'updated_at': datetime.utcnow()}}
            )
            flash('Predicted yield updated successfully.', 'success')
            return redirect(url_for('admin.predicted_yields'))
        
        return render_template('admin/predicted_yield_form.html', predicted_yield=predicted_yield)
    
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
        return redirect(url_for('admin.predicted_yields'))