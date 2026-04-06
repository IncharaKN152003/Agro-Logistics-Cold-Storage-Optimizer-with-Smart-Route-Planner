from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, current_app
from flask_login import login_user, logout_user, login_required, current_user
from models.user import User
import re
import os
import pickle
import csv
import numpy as np
from bson import ObjectId
from datetime import datetime

user_bp = Blueprint('user', __name__)

@user_bp.route('/register', methods=['GET', 'POST'])
def register():
    """User registration"""
    if current_user.is_authenticated and not getattr(current_user, 'is_admin', False):
        return redirect(url_for('user.search'))
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        phone = request.form.get('phone', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        # Validation
        if not all([name, email, phone, password, confirm_password]):
            flash('All fields are required!', 'danger')
            return render_template('user/register.html')
        
        # Email validation
        email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_regex, email):
            flash('Invalid email format!', 'danger')
            return render_template('user/register.html')
        
        # Phone validation
        phone_regex = r'^\+?[1-9]\d{9,14}$'
        if not re.match(phone_regex, phone):
            flash('Invalid phone number! Use format: +1234567890', 'danger')
            return render_template('user/register.html')
        
        # Password validation
        if len(password) < 6:
            flash('Password must be at least 6 characters long!', 'danger')
            return render_template('user/register.html')
        
        if password != confirm_password:
            flash('Passwords do not match!', 'danger')
            return render_template('user/register.html')
        
        # Check if user exists
        existing_user = User.get_by_email(current_app.mongo, email)
        if existing_user:
            flash('Email already registered!', 'danger')
            return render_template('user/register.html')
        
        # Create user
        try:
            user = User.create_user(current_app.mongo, name, email, phone, password)
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('user.login'))
        except Exception as e:
            flash(f'Registration failed: {str(e)}', 'danger')
            return render_template('user/register.html')
    
    return render_template('user/register.html')

@user_bp.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if current_user.is_authenticated and not getattr(current_user, 'is_admin', False):
        return redirect(url_for('user.search'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        remember = request.form.get('remember', False)
        
        if not email or not password:
            flash('Email and password are required!', 'danger')
            return render_template('user/login.html')
        
        user = User.get_by_email(current_app.mongo, email)
        
        if user and user.check_password(password):
            login_user(user, remember=bool(remember))
            flash(f'Welcome back, {user.name}!', 'success')
            
            # Redirect to next page or search
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('user.search'))
        else:
            flash('Invalid email or password!', 'danger')
    
    return render_template('user/login.html')

@user_bp.route('/logout')
@login_required
def logout():
    """User logout"""
    logout_user()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('main.home'))

@user_bp.route('/search', methods=['GET', 'POST'])
@login_required
def search():
    """Search page for finding storage and transport options"""
    if getattr(current_user, 'is_admin', False):
        flash('Admin cannot access user features!', 'warning')
        return redirect(url_for('admin.dashboard'))
    
    if request.method == 'POST':
        # Get form data
        crop_type = request.form.get('crop_type', '').strip()
        quantity = request.form.get('quantity', '').strip()
        origin = request.form.get('origin', '').strip()
        destination = request.form.get('destination', '').strip()
        origin_lat = request.form.get('origin_lat')
        origin_lng = request.form.get('origin_lng')
        dest_lat = request.form.get('dest_lat')
        dest_lng = request.form.get('dest_lng')
        
        # Validation
        if not all([crop_type, quantity, origin, destination]):
            flash('All fields are required!', 'danger')
            return render_template('user/search.html')
        
        try:
            quantity = float(quantity)
            if quantity <= 0:
                raise ValueError
        except ValueError:
            flash('Invalid quantity! Please enter a valid number.', 'danger')
            return render_template('user/search.html')
        
        # Determine required storage type from crop selection (simple mapping)
        crop_to_storage = {
            'Tomato': 'Cold', 'Apple': 'Cold', 'Banana': 'Ambient', 'Mango': 'Cold',
            'Potato': 'Dry', 'Onion': 'Dry', 'Wheat': 'Dry', 'Rice': 'Dry',
            'Cabbage': 'Cold', 'Carrot': 'Cold'
        }
        required_storage = crop_to_storage.get(crop_type, 'All')

        # Find nearby transport providers at origin and storages at destination
        transports = []
        storages = []
        # Resolve human-readable names from coordinates when available
        origin_name = origin
        destination_name = destination
        if origin_lat and origin_lng:
            try:
                from utils.geocode import reverse_geocode
                resolved = reverse_geocode(float(origin_lat), float(origin_lng))
                if resolved:
                    origin_name = resolved
            except Exception:
                pass
        if dest_lat and dest_lng:
            try:
                from utils.geocode import reverse_geocode
                resolved = reverse_geocode(float(dest_lat), float(dest_lng))
                if resolved:
                    destination_name = resolved
            except Exception:
                pass
        if origin_lat and origin_lng:
            from models.transport import Transport
            transports = Transport.find_nearby(current_app.mongo, float(origin_lat), float(origin_lng), radius_km=10)
        if dest_lat and dest_lng:
            from models.storage import Storage
            storages = Storage.find_nearby(current_app.mongo, float(dest_lat), float(dest_lng), radius_km=10)

        # Filter storages by required_storage when not 'All'
        if required_storage != 'All':
            storages = [s for s in storages if s.get('storage_type') in (required_storage, 'All')]

        # If no transports or no storages found, inform the user and return early
        if not transports:
            flash('No transport providers found within 10 km of the origin. Please try a different origin or add providers (admin).', 'warning')
        if not storages:
            flash('No storage providers found within 10 km of the destination. Please try a different destination or add storages (admin).', 'warning')

        # Choose best combination: for each transport and storage compute route distance/time using OSRM
        from utils.osrm import route_distance_time
        best_plan = None
        plans = []
        for t in transports:
            for s in storages:
                t_lat = t['location']['lat']
                t_lng = t['location']['lng']
                s_lat = s['location']['lat']
                s_lng = s['location']['lng']
                dist_km, dur_hr = route_distance_time(t_lat, t_lng, s_lat, s_lng)
                if dist_km is None:
                    # fallback to straight-line distance
                    from models.transport import Transport as Tmodel
                    dist_km = Tmodel.haversine(t_lat, t_lng, s_lat, s_lng)
                    dur_hr = None
                transport_cost = dist_km * t.get('fare_per_km', 0)
                storage_cost = s.get('fare_per_day', 0)  # simplistic
                total_cost = round(transport_cost + storage_cost, 2)
                plan = {
                    'transport': t,
                    'storage': s,
                    'distance_km': dist_km,
                    'duration_hr': dur_hr,
                    'transport_cost': round(transport_cost,2),
                    'storage_cost': storage_cost,
                    'total_cost': total_cost
                }
                plans.append(plan)

        # sort plans by proximity (transport distance) then total_cost
        plans.sort(key=lambda x: (x.get('distance_km', 9999), x.get('total_cost', 999999)))
        if plans:
            best_plan = plans[0]

        # Build a normalized history entry compatible with existing templates
        from datetime import datetime
        # Prepare history entry, convert coords to floats when present
        origin_coords = None
        destination_coords = None
        if origin_lat and origin_lng:
            try:
                origin_coords = {'lat': float(origin_lat), 'lng': float(origin_lng)}
            except Exception:
                origin_coords = None
        if dest_lat and dest_lng:
            try:
                destination_coords = {'lat': float(dest_lat), 'lng': float(dest_lng)}
            except Exception:
                destination_coords = None

        hist = {
            'crop_type': crop_type,
            'quantity': float(quantity) if quantity else None,
            'origin': origin_name,
            'destination': destination_name,
            'origin_coords': origin_coords,
            'destination_coords': destination_coords,
            'plans': plans,
            'best_plan': best_plan,
            'search_date': datetime.utcnow()
        }

        # If we have a best plan, expose top-level fields used by history template
        if best_plan:
            hist['storage_name'] = best_plan['storage'].get('name')
            hist['transporter_name'] = best_plan['transport'].get('name')
            hist['distance_km'] = best_plan.get('distance_km')
            hist['estimated_cost'] = best_plan.get('total_cost')
            hist['eta_hours'] = best_plan.get('duration_hr')
            # also expose provider contact/type for template
            hist['storage_type'] = best_plan['storage'].get('storage_type')
            hist['storage_phone'] = best_plan['storage'].get('phone')
            hist['vehicle_type'] = best_plan['transport'].get('vehicle_type')
            hist['transport_phone'] = best_plan['transport'].get('phone')
        else:
            hist['storage_name'] = None
            hist['transporter_name'] = None
            hist['distance_km'] = None
            hist['estimated_cost'] = None
            hist['eta_hours'] = None
            hist['storage_type'] = None
            hist['storage_phone'] = None
            hist['vehicle_type'] = None
            hist['transport_phone'] = None

        # Avoid duplicate entries: if an entry with same crop, quantity and coords exists today, skip
        try:
            from datetime import timedelta
            from bson import ObjectId
            start_day = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            end_day = start_day + timedelta(days=1)
            query = {
                'user_id': ObjectId(current_user.id),
                'crop_type': hist.get('crop_type'),
                'quantity': hist.get('quantity'),
                'search_date': {'$gte': start_day, '$lt': end_day}
            }
            # prefer coordinate-based matching when coords are available
            if origin_coords:
                query['origin_coords'] = origin_coords
            else:
                query['origin'] = hist.get('origin')
            if destination_coords:
                query['destination_coords'] = destination_coords
            else:
                query['destination'] = hist.get('destination')

            existing = current_app.mongo.db.search_history.find_one(query)
            if not existing:
                current_user.add_search_history(current_app.mongo, hist)
            else:
                # skip adding duplicate
                pass
        except Exception:
            try:
                current_user.add_search_history(current_app.mongo, hist)
            except Exception:
                pass

        flash('Search completed successfully!', 'success')
        # Build a simplified results object used by the template
        results = None
        if best_plan:
            # Build lists of nearby transports and storages for display (limit to top 8)
            transports_list = []
            storages_list = []
            for t in transports:
                transports_list.append({
                    'id': str(t.get('_id')),
                    'name': t.get('name'),
                    'vehicle_type': t.get('vehicle_type'),
                    'fare_per_km': t.get('fare_per_km'),
                    'phone': t.get('phone'),
                    'distance_km': t.get('distance_km')
                })
            for s in storages:
                storages_list.append({
                    'id': str(s.get('_id')),
                    'name': s.get('name'),
                    'storage_type': s.get('storage_type'),
                    'fare_per_day': s.get('fare_per_day'),
                    'phone': s.get('phone'),
                    'distance_km': s.get('distance_km')
                })

            # limit to nearest 8
            transports_list = transports_list[:8]
            storages_list = storages_list[:8]

            results = {
                'crop_type': crop_type,
                'quantity': float(quantity) if quantity else None,
                'origin': origin,
                'destination': destination,
                'storage_name': hist.get('storage_name'),
                'transporter_name': hist.get('transporter_name'),
                'distance_km': hist.get('distance_km'),
                'estimated_cost': hist.get('estimated_cost'),
                'eta_hours': hist.get('eta_hours'),
                'origin_coords': hist.get('origin_coords'),
                'destination_coords': hist.get('destination_coords'),
                'storage_type': hist.get('storage_type'),
                'storage_phone': hist.get('storage_phone'),
                'vehicle_type': hist.get('vehicle_type'),
                'transport_phone': hist.get('transport_phone'),
                'transports_list': transports_list,
                'storages_list': storages_list,
                'plans': plans
            }

        return render_template('user/search.html', results=results)
    
    return render_template('user/search.html')

@user_bp.route('/history')
@login_required
def history():
    """View transportation history"""
    if getattr(current_user, 'is_admin', False):
        flash('Admin cannot access user features!', 'warning')
        return redirect(url_for('admin.dashboard'))
    
    history_records = current_user.get_search_history(current_app.mongo)
    # Also fetch predicted yields for this user (separate section)
    try:
        predicted_cursor = current_app.mongo.db.predicted_yields.find({'user_id': ObjectId(current_user.id)}).sort('created_at', -1)
        predicted_history = list(predicted_cursor)
    except Exception:
        predicted_history = []

    return render_template('user/history.html', history=history_records, predicted_history=predicted_history)


@user_bp.route('/predict_yield', methods=['GET', 'POST'])
@login_required
def predict_yield():
    """Predict crop yield using pretrained model in training/models"""
    model_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'training', 'models')
    # Fallback to workspace training path if not found
    if not os.path.isdir(model_dir):
        model_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'training', 'models')

    model_path = os.path.join(model_dir, 'best_model_xgboost.pkl')
    enc_path = os.path.join(model_dir, 'label_encoders.pkl')
    scaler_path = os.path.join(model_dir, 'scaler.pkl')

    # Prepare dropdown options for categorical fields (use encoders if available, fallback to CSV)
    crop_types = []
    soil_types = []
    fertilizer_types = []
    irrigation_types = []
    # try load encoders
    try:
        if os.path.exists(enc_path):
            with open(enc_path, 'rb') as f:
                encs = pickle.load(f)
            # encs expected to be a dict mapping column name -> LabelEncoder-like object
            crop_types = list(getattr(encs.get('crop_type', []), 'classes_', []))
            soil_types = list(getattr(encs.get('soil_type', []), 'classes_', []))
            fertilizer_types = list(getattr(encs.get('fertilizer_type', []), 'classes_', []))
            irrigation_types = list(getattr(encs.get('irrigation_type', []), 'classes_', []))
    except Exception:
        crop_types = soil_types = fertilizer_types = irrigation_types = []

    # fallback: read unique values from CSV
    if not any([crop_types, soil_types, fertilizer_types, irrigation_types]):
        try:
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            csv_path = os.path.join(project_root, 'training', 'indian_crop_data.csv')
            if os.path.exists(csv_path):
                with open(csv_path, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    crop_set = set()
                    soil_set = set()
                    fert_set = set()
                    irr_set = set()
                    for r in reader:
                        # strip whitespace
                        crop_set.add(r.get('crop_type','').strip())
                        soil_set.add(r.get('soil_type','').strip())
                        fert_set.add(r.get('fertilizer_type','').strip())
                        irr_set.add(r.get('irrigation_type','').strip())
                crop_types = sorted([v for v in crop_set if v])
                soil_types = sorted([v for v in soil_set if v])
                fertilizer_types = sorted([v for v in fert_set if v])
                irrigation_types = sorted([v for v in irr_set if v])
        except Exception:
            crop_types = soil_types = fertilizer_types = irrigation_types = []

    if request.method == 'POST':
        # Collect inputs
        crop_type = request.form.get('crop_type', '').strip()
        soil_type = request.form.get('soil_type', '').strip()
        try:
            soil_ph = float(request.form.get('soil_ph', ''))
        except Exception:
            soil_ph = None
        try:
            rainfall_mm = float(request.form.get('rainfall_mm', ''))
        except Exception:
            rainfall_mm = None
        try:
            temperature_C = float(request.form.get('temperature_C', ''))
        except Exception:
            temperature_C = None
        try:
            humidity_percent = float(request.form.get('humidity_percent', ''))
        except Exception:
            humidity_percent = None
        fertilizer_type = request.form.get('fertilizer_type', '').strip()
        try:
            fertilizer_amount_kg = float(request.form.get('fertilizer_amount_kg', ''))
        except Exception:
            fertilizer_amount_kg = None
        irrigation_type = request.form.get('irrigation_type', '').strip()
        try:
            pest_infestation_level = float(request.form.get('pest_infestation_level', ''))
        except Exception:
            pest_infestation_level = None

        # Basic validation
        required = [crop_type, soil_type, soil_ph, rainfall_mm, temperature_C, humidity_percent, fertilizer_type, fertilizer_amount_kg, irrigation_type, pest_infestation_level]
        if any(v in (None, '') for v in required):
            flash('Please provide all fields correctly for prediction.', 'danger')
            return render_template('user/predict_yield.html', crop_types=crop_types, soil_types=soil_types, fertilizer_types=fertilizer_types, irrigation_types=irrigation_types)

        # Load model, encoders, scaler
        try:
            with open(model_path, 'rb') as f:
                model = pickle.load(f)
        except Exception as e:
            flash(f'Failed to load prediction model: {e}', 'danger')
            return render_template('user/predict_yield.html', crop_types=crop_types, soil_types=soil_types, fertilizer_types=fertilizer_types, irrigation_types=irrigation_types)

        try:
            with open(enc_path, 'rb') as f:
                encoders = pickle.load(f)
        except Exception:
            encoders = {}

        try:
            with open(scaler_path, 'rb') as f:
                scaler = pickle.load(f)
        except Exception:
            scaler = None

        # Build feature vector in expected order used during training
        # Order: crop_type, soil_type, soil_ph, rainfall_mm, temperature_C, humidity_percent,
        # fertilizer_type, fertilizer_amount_kg, irrigation_type, pest_infestation_level
        feature_names = ['crop_type','soil_type','soil_ph','rainfall_mm','temperature_C','humidity_percent','fertilizer_type','fertilizer_amount_kg','irrigation_type','pest_infestation_level']
        vals = [crop_type, soil_type, soil_ph, rainfall_mm, temperature_C, humidity_percent, fertilizer_type, fertilizer_amount_kg, irrigation_type, pest_infestation_level]

        # Apply label encoding for categorical features
        cat_cols = ['crop_type','soil_type','fertilizer_type','irrigation_type']
        X = []
        for name, val in zip(feature_names, vals):
            if name in cat_cols:
                le = encoders.get(name)
                if le is not None:
                    try:
                        # if unseen label, map to 0
                        if val in list(getattr(le, 'classes_', [])):
                            X.append(int(le.transform([val])[0]))
                        else:
                            X.append(0)
                    except Exception:
                        X.append(0)
                else:
                    X.append(0)
            else:
                # numeric
                X.append(float(val))

        arr = np.array(X, dtype=float).reshape(1, -1)
        if scaler is not None:
            try:
                arr = scaler.transform(arr)
            except Exception:
                # if scaler can't transform due to shape mismatch, ignore
                pass

        try:
            pred = model.predict(arr)
            # model may return array
            predicted_yield = float(pred[0]) if hasattr(pred, '__iter__') else float(pred)
        except Exception as e:
            flash(f'Prediction failed: {e}', 'danger')
            return render_template('user/predict_yield.html', crop_types=crop_types, soil_types=soil_types, fertilizer_types=fertilizer_types, irrigation_types=irrigation_types)

        # Save prediction record
        try:
            rec = {
                'user_id': ObjectId(current_user.id),
                'inputs': {
                    'crop_type': crop_type,
                    'soil_type': soil_type,
                    'soil_ph': soil_ph,
                    'rainfall_mm': rainfall_mm,
                    'temperature_C': temperature_C,
                    'humidity_percent': humidity_percent,
                    'fertilizer_type': fertilizer_type,
                    'fertilizer_amount_kg': fertilizer_amount_kg,
                    'irrigation_type': irrigation_type,
                    'pest_infestation_level': pest_infestation_level
                },
                'predicted_yield_ton_per_acre': predicted_yield,
                'created_at': datetime.utcnow()
            }
            current_app.mongo.db.predicted_yields.insert_one(rec)
        except Exception:
            # don't block user if DB save fails
            pass
        return render_template('user/predict_yield.html', prediction=predicted_yield, inputs=rec['inputs'], crop_types=crop_types, soil_types=soil_types, fertilizer_types=fertilizer_types, irrigation_types=irrigation_types)

    return render_template('user/predict_yield.html', crop_types=crop_types, soil_types=soil_types, fertilizer_types=fertilizer_types, irrigation_types=irrigation_types)


@user_bp.route('/payment', methods=['GET', 'POST'])
@login_required
def payment():
    """Payment selection and processing (dummy)"""
    if getattr(current_user, 'is_admin', False):
        flash('Admin cannot access user features!', 'warning')
        return redirect(url_for('admin.dashboard'))

    from bson import ObjectId

    # Collect selected provider IDs and summary from query or form
    transport_id = request.values.get('transport_id')
    storage_id = request.values.get('storage_id')
    crop_type = request.values.get('crop_type')
    quantity = request.values.get('quantity')
    amount = request.values.get('amount')

    # Try to resolve provider details if IDs provided
    transport = None
    storage = None
    try:
        if transport_id:
            tcol = current_app.mongo.db.transports
            transport = tcol.find_one({'_id': ObjectId(transport_id)})
        if storage_id:
            scol = current_app.mongo.db.storages
            storage = scol.find_one({'_id': ObjectId(storage_id)})
    except Exception:
        transport = transport or None
        storage = storage or None

    # On POST simulate payment and create invoice
    if request.method == 'POST':
        method = request.form.get('method') or request.values.get('method')
        payer_name = current_user.name if hasattr(current_user, 'name') else current_user.email
        invoice = {
            'user_id': ObjectId(current_user.id),
            'user_name': payer_name,
            'crop_type': request.form.get('crop_type') or crop_type,
            'quantity': float(request.form.get('quantity') or (quantity or 0)),
            'transport': {
                'id': transport_id,
                'name': transport.get('name') if transport else None,
                'phone': transport.get('phone') if transport else None
            },
            'storage': {
                'id': storage_id,
                'name': storage.get('name') if storage else None,
                'phone': storage.get('phone') if storage else None
            },
            'amount': float(request.form.get('amount') or (amount or 0)),
            'method': method,
            'status': 'Paid',
            'created_at': datetime.utcnow()
        }
        try:
            res = current_app.mongo.db.invoices.insert_one(invoice)
            inv_id = str(res.inserted_id)
            flash('Payment successful. Invoice generated.', 'success')
            return redirect(url_for('user.invoice_view', invoice_id=inv_id))
        except Exception:
            flash('Failed to create invoice. Please try again.', 'danger')

    return render_template('user/payment.html', transport=transport, storage=storage, crop_type=crop_type, quantity=quantity, amount=amount)


@user_bp.route('/invoice/<invoice_id>')
@login_required
def invoice_view(invoice_id):
    """Display a single invoice"""
    if getattr(current_user, 'is_admin', False):
        flash('Admin cannot access user features!', 'warning')
        return redirect(url_for('admin.dashboard'))
    try:
        from bson import ObjectId
        inv = current_app.mongo.db.invoices.find_one({'_id': ObjectId(invoice_id), 'user_id': ObjectId(current_user.id)})
    except Exception:
        inv = None
    if not inv:
        flash('Invoice not found.', 'danger')
        return redirect(url_for('user.search'))
    return render_template('user/invoice.html', invoice=inv)


@user_bp.route('/invoices')
@login_required
def invoices():
    """List invoices for current user"""
    if getattr(current_user, 'is_admin', False):
        flash('Admin cannot access user features!', 'warning')
        return redirect(url_for('admin.dashboard'))
    try:
        from bson import ObjectId
        cursor = current_app.mongo.db.invoices.find({'user_id': ObjectId(current_user.id)}).sort('created_at', -1)
        invoices = list(cursor)
    except Exception:
        invoices = []
    return render_template('user/invoices.html', invoices=invoices)