import math
import os
from typing import Optional, Tuple

# Load ZIP centroids from TSV file
ZIP_CENTROIDS = {}

# Try to load from data file
_data_file_path = os.path.join(os.path.dirname(__file__), "..", "data", "us_zip_codes.tsv")
if os.path.exists(_data_file_path):
    try:
        with open(_data_file_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
            # Skip header
            for line in lines[1:]:
                parts = line.strip().split("\t")
                if len(parts) >= 3:
                    zip_code = parts[0]
                    try:
                        lat = float(parts[1])
                        lng = float(parts[2])
                        ZIP_CENTROIDS[zip_code] = (lat, lng)
                    except ValueError:
                        continue
    except Exception as e:
        print(f"Failed to load ZIP centroids from file: {e}")

# Fallback to sample data if file not loaded
if not ZIP_CENTROIDS:
    ZIP_CENTROIDS = {
        "60601": (41.8827, -87.6275),  # Chicago, IL
        "60602": (41.8827, -87.6275),
        "60603": (41.8827, -87.6275),
        "60604": (41.8827, -87.6275),
        "60605": (41.8827, -87.6275),
        "60606": (41.8827, -87.6275),
        "60607": (41.8827, -87.6275),
        "60608": (41.8827, -87.6275),
        "60610": (41.8827, -87.6275),
        "60611": (41.8827, -87.6275),
        "10001": (40.7505, -73.9934),  # New York, NY
        "10002": (40.7150, -73.9860),
        "10003": (40.7290, -73.9850),
        "90210": (34.0901, -118.4065),  # Beverly Hills, CA
        "90211": (34.0901, -118.4065),
        "33101": (25.7617, -80.1918),  # Miami, FL
        "33102": (25.7617, -80.1918),
        "77001": (29.7604, -95.3698),  # Houston, TX
        "77002": (29.7604, -95.3698),
        "90001": (33.9739, -118.2472),  # Los Angeles, CA
        "90002": (33.9739, -118.2472),
    }


def haversine_distance(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """
    Calculate the great circle distance between two points on Earth.
    
    Args:
        lat1, lng1: Latitude and longitude of first point in decimal degrees
        lat2, lng2: Latitude and longitude of second point in decimal degrees
    
    Returns:
        Distance in miles
    """
    # Convert decimal degrees to radians
    lat1, lng1, lat2, lng2 = map(math.radians, [lat1, lng1, lat2, lng2])
    
    # Haversine formula
    dlat = lat2 - lat1
    dlng = lng2 - lng1
    a = math.sin(dlat / 2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2)**2
    c = 2 * math.asin(math.sqrt(a))
    
    # Radius of Earth in miles
    r = 3956
    return c * r


def get_zip_centroid(zip_code: str) -> Optional[Tuple[float, float]]:
    """
    Get the latitude and longitude centroid for a ZIP code.
    
    Args:
        zip_code: 5-digit ZIP code string
    
    Returns:
        Tuple of (lat, lng) or None if not found
    """
    # Normalize ZIP code (remove dashes, spaces)
    zip_code = zip_code.replace("-", "").replace(" ", "").strip()
    
    # Validate format
    if len(zip_code) != 5 or not zip_code.isdigit():
        return None
    
    return ZIP_CENTROIDS.get(zip_code)


def calculate_distance_by_zip(zip1: str, zip2: str) -> Optional[float]:
    """
    Calculate distance between two ZIP codes in miles.
    
    Args:
        zip1: First ZIP code
        zip2: Second ZIP code
    
    Returns:
        Distance in miles, or None if either ZIP code is invalid
    """
    centroid1 = get_zip_centroid(zip1)
    centroid2 = get_zip_centroid(zip2)
    
    if not centroid1 or not centroid2:
        return None
    
    lat1, lng1 = centroid1
    lat2, lng2 = centroid2
    
    return haversine_distance(lat1, lng1, lat2, lng2)


def calculate_distance_from_coords(
    stylist_lat: float, 
    stylist_lng: float, 
    client_zip: str
) -> Optional[float]:
    """
    Calculate distance from stylist's coordinates to client's ZIP code.
    
    Args:
        stylist_lat: Stylist's latitude
        stylist_lng: Stylist's longitude
        client_zip: Client's ZIP code
    
    Returns:
        Distance in miles, or None if ZIP code is invalid
    """
    client_centroid = get_zip_centroid(client_zip)
    
    if not client_centroid:
        return None
    
    client_lat, client_lng = client_centroid
    return haversine_distance(stylist_lat, stylist_lng, client_lat, client_lng)
