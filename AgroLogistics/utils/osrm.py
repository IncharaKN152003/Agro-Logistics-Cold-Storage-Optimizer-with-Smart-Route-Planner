import requests

OSRM_ROUTER = 'https://router.project-osrm.org'

def route_distance_time(lat1, lon1, lat2, lon2):
    """Call OSRM public server to get distance (meters) and duration (seconds).
    Returns (distance_km, duration_hours) or (None, None) on failure."""
    try:
        coords = f"{lon1},{lat1};{lon2},{lat2}"
        url = f"{OSRM_ROUTER}/route/v1/driving/{coords}?overview=false"
        resp = requests.get(url, timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            routes = data.get('routes')
            if routes:
                dist_m = routes[0].get('distance', 0)
                dur_s = routes[0].get('duration', 0)
                return round(dist_m/1000.0, 3), round(dur_s/3600.0, 3)
    except Exception:
        pass
    return None, None
