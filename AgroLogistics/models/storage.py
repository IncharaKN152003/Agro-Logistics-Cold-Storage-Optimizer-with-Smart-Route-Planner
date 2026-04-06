from math import radians, cos, sin, asin, sqrt
from datetime import datetime
from bson import ObjectId

class Storage:
    @staticmethod
    def create(mongo, name, lat, lng, phone, storage_type, capacity, fare_per_day):
        doc = {
            'name': name,
            'location': {'lat': float(lat), 'lng': float(lng)},
            'phone': phone,
            'storage_type': storage_type,
            'capacity': float(capacity),
            'fare_per_day': float(fare_per_day),
            'created_at': datetime.utcnow()
        }
        result = mongo.db.storages.insert_one(doc)
        doc['_id'] = result.inserted_id
        return doc

    @staticmethod
    def update(mongo, storage_id, **kwargs):
        mongo.db.storages.update_one({'_id': ObjectId(storage_id)}, {'$set': kwargs})
        return mongo.db.storages.find_one({'_id': ObjectId(storage_id)})

    @staticmethod
    def delete(mongo, storage_id):
        mongo.db.storages.delete_one({'_id': ObjectId(storage_id)})

    @staticmethod
    def get_by_id(mongo, storage_id):
        try:
            return mongo.db.storages.find_one({'_id': ObjectId(storage_id)})
        except Exception:
            return None

    @staticmethod
    def list_all(mongo):
        return list(mongo.db.storages.find())

    @staticmethod
    def haversine(lat1, lon1, lat2, lon2):
        # convert decimal degrees to radians
        lon1, lat1, lon2, lat2 = map(radians, [lon1, lat1, lon2, lat2])
        # haversine formula
        dlon = lon2 - lon1
        dlat = lat2 - lat1
        a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
        c = 2 * asin(sqrt(a))
        km = 6367 * c
        return km

    @staticmethod
    def find_nearby(mongo, lat, lng, radius_km=10):
        results = []
        for s in mongo.db.storages.find():
            s_lat = s.get('location', {}).get('lat')
            s_lng = s.get('location', {}).get('lng')
            if s_lat is None or s_lng is None:
                continue
            dist = Storage.haversine(float(lat), float(lng), float(s_lat), float(s_lng))
            if dist <= radius_km:
                s['distance_km'] = round(dist, 3)
                results.append(s)
        # sort by proximity, then fare_per_day
        results.sort(key=lambda x: (x.get('distance_km', 9999), x.get('fare_per_day', 0)))
        return results
