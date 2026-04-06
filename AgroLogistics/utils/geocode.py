import requests

NOMINATIM_URL = 'https://nominatim.openstreetmap.org/reverse'


def reverse_geocode(lat, lng):
    """Return a human-readable address for the given lat/lng using Nominatim.
    Returns display_name string or None on failure."""
    try:
        params = {
            'format': 'jsonv2',
            'lat': str(lat),
            'lon': str(lng),
            'addressdetails': 0
        }
        headers = {'User-Agent': 'AgroLogistics/1.0 (contact@example.com)'}
        resp = requests.get(NOMINATIM_URL, params=params, headers=headers, timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            return data.get('display_name')
    except Exception:
        pass
    return None
