"""LangChain tools for free public weather, earthquake, and map data."""

from __future__ import annotations

import json
import logging
import math
import time
from typing import Any
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from langchain_core.tools import tool

logger = logging.getLogger(__name__)
OVERPASS_ENDPOINTS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
)
USER_AGENT = "DisasterMesh/0.1 (public emergency information prototype)"


def _get_json(url: str, *, data: bytes | None = None, retries: int = 2) -> Any:
    headers = {"User-Agent": USER_AGENT}
    if data is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    last: Exception | None = None
    for attempt in range(retries + 1):
        request = Request(url, data=data, headers=headers)
        try:
            with urlopen(request, timeout=20) as response:
                return json.loads(response.read().decode("utf-8"))
        except (URLError, TimeoutError, json.JSONDecodeError) as exc:
            last = exc
            logger.warning("Public data request failed (%s), attempt %d: %s", url, attempt + 1, exc)
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Public data request failed: {last}") from last


def _unavailable(source: str, exc: Exception) -> str:
    """Tool result telling the agent the source is down, so it reports a limitation."""
    return json.dumps(
        {"error": f"{source} data unavailable right now: {exc}", "results": []},
        ensure_ascii=False,
    )


@tool
def get_weather(latitude: float, longitude: float) -> str:
    """Get current weather and a short forecast from Open-Meteo for coordinates."""
    query = urlencode(
        {
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m",
            "daily": "precipitation_sum,wind_speed_10m_max",
            "forecast_days": 2,
            "timezone": "auto",
        }
    )
    try:
        payload = _get_json(f"https://api.open-meteo.com/v1/forecast?{query}")
    except RuntimeError as exc:
        return _unavailable("Open-Meteo weather", exc)
    return json.dumps(payload, ensure_ascii=False)


@tool
def get_recent_earthquakes(
    minimum_magnitude: float = 0.0, maximum_results: int = 10
) -> str:
    """Get recent earthquakes from the USGS past-day feed, optionally by magnitude."""
    if not 0 <= minimum_magnitude <= 10:
        raise ValueError("minimum_magnitude must be between 0 and 10")
    if not 1 <= maximum_results <= 50:
        raise ValueError("maximum_results must be between 1 and 50")
    url = (
        "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/"
        "all_day.geojson"
    )
    try:
        payload = _get_json(url)
    except RuntimeError as exc:
        return _unavailable("USGS earthquake", exc)
    results = []
    for feature in payload.get("features", []):
        properties = feature.get("properties", {})
        magnitude = properties.get("mag")
        if magnitude is None or magnitude < minimum_magnitude:
            continue
        coordinates = feature.get("geometry", {}).get("coordinates", [])
        results.append(
            {
                "magnitude": magnitude,
                "place": properties.get("place"),
                "time_ms": properties.get("time"),
                "longitude": coordinates[0] if len(coordinates) > 0 else None,
                "latitude": coordinates[1] if len(coordinates) > 1 else None,
                "url": properties.get("url"),
            }
        )
        if len(results) >= maximum_results:
            break
    return json.dumps(results, ensure_ascii=False)


def _facility_query(latitude: float, longitude: float, tags: str) -> str:
    query = (
        f"[out:json][timeout:15];"
        f"(node(around:10000,{latitude},{longitude}){tags};"
        f"way(around:10000,{latitude},{longitude}){tags};"
        f"relation(around:10000,{latitude},{longitude}){tags};);"
        "out center tags;"
    )
    body = urlencode({"data": query}).encode("utf-8")
    payload = None
    last_exc: Exception | None = None
    for endpoint in OVERPASS_ENDPOINTS:
        try:
            payload = _get_json(endpoint, data=body, retries=1)
            break
        except RuntimeError as exc:
            last_exc = exc
    if payload is None:
        return _unavailable("OpenStreetMap (Overpass)", last_exc or RuntimeError("unknown"))
    facilities = []
    for item in payload.get("elements", [])[:30]:
        item_tags = item.get("tags", {})
        center = item.get("center", {})
        item_lat = item.get("lat", center.get("lat"))
        item_lon = item.get("lon", center.get("lon"))
        distance = None
        if item_lat is not None and item_lon is not None:
            distance = _distance_m(latitude, longitude, item_lat, item_lon)
        facilities.append(
            {
                "name": item_tags.get("name", "Unnamed facility"),
                "facility_type": item_tags.get("amenity", item_tags.get("emergency", "facility")),
                "latitude": item_lat,
                "longitude": item_lon,
                "distance_m": round(distance, 1) if distance is not None else None,
            }
        )
    return json.dumps(facilities, ensure_ascii=False)


def _distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6_371_000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    haversine = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    return radius * 2 * math.atan2(math.sqrt(haversine), math.sqrt(1 - haversine))


@tool
def find_medical_facilities(latitude: float, longitude: float) -> str:
    """Find nearby hospitals and clinics listed in OpenStreetMap within 10 km."""
    return _facility_query(
        latitude, longitude, '["amenity"~"hospital|clinic|doctors"]'
    )


@tool
def find_emergency_shelters(latitude: float, longitude: float) -> str:
    """Find nearby shelters listed in OpenStreetMap within 10 km."""
    return _facility_query(
        latitude, longitude, '["emergency"="shelter"]'
    )
