from math import radians, cos, sin, asin, sqrt
from datetime import datetime
from bson import ObjectId

class Transport:
    @staticmethod
    def create(mongo, name, lat, lng, phone, vehicle_type, fare_per_km):
        doc = {
            'name': name,
            'location': {'lat': float(lat), 'lng': float(lng)},
            'phone': phone,
            'vehicle_type': vehicle_type,
            'fare_per_km': float(fare_per_km),
            'created_at': datetime.utcnow()
        }
        result = mongo.db.transports.insert_one(doc)
        doc['_id'] = result.inserted_id
        return doc

    @staticmethod
    def update(mongo, transport_id, **kwargs):
        mongo.db.transports.update_one({'_id': ObjectId(transport_id)}, {'$set': kwargs})
        return mongo.db.transports.find_one({'_id': ObjectId(transport_id)})

    @staticmethod
    def delete(mongo, transport_id):
        mongo.db.transports.delete_one({'_id': ObjectId(transport_id)})

    @staticmethod
    def get_by_id(mongo, transport_id):
        try:
            return mongo.db.transports.find_one({'_id': ObjectId(transport_id)})
        except Exception:
            return None

    @staticmethod
    def list_all(mongo):
        return list(mongo.db.transports.find())

    @staticmethod
    def haversine(lat1, lon1, lat2, lon2):
        lon1, lat1, lon2, lat2 = map(radians, [lon1, lat1, lon2, lat2])
        dlon = lon2 - lon1
        dlat = lat2 - lat1
        a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
        c = 2 * asin(sqrt(a))
        km = 6367 * c
        return km

    @staticmethod
    def find_nearby(mongo, lat, lng, radius_km=10):
        results = []
        for t in mongo.db.transports.find():
            t_lat = t.get('location', {}).get('lat')
            t_lng = t.get('location', {}).get('lng')
            if t_lat is None or t_lng is None:
                continue
            dist = Transport.haversine(float(lat), float(lng), float(t_lat), float(t_lng))
            if dist <= radius_km:
                t['distance_km'] = round(dist, 3)
                results.append(t)
        # sort by proximity, then fare_per_km
        results.sort(key=lambda x: (x.get('distance_km', 9999), x.get('fare_per_km', 0)))
        return results
