#!/usr/bin/env python3
"""Real solar position for a site, emitted as Blender and Unreal rotations.

Sun placement is what separates a render that reads as a real building on a real
site from one that reads as a 3D exercise. Guessed sun angles produce shadows
that fall in impossible directions, and an architect notices immediately.

Usage:
  python sun.py --lat 15.35 --lon 44.21 --date 2026-06-21 --time 09:30 --tz 3
  python sun.py --lat 24.71 --lon 46.68 --date 2026-12-21 --time 15:00 --tz 3 --sweep

--sweep prints the whole day hour by hour, which is how you pick the hour that
lights the facade the architect cares about.

Algorithm: NOAA solar position equations. Accurate to well under a degree, which
is far below what any render can show.
"""

from __future__ import annotations

import argparse
import datetime as dt
import math


def solar_position(lat_deg, lon_deg, when_local, tz_offset_hours):
    """Return (azimuth_deg_from_north_clockwise, elevation_deg)."""
    utc = when_local - dt.timedelta(hours=tz_offset_hours)

    # Julian day, then Julian century.
    a = (14 - utc.month) // 12
    y = utc.year + 4800 - a
    m = utc.month + 12 * a - 3
    jdn = (utc.day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045)
    jd = jdn + (utc.hour - 12) / 24.0 + utc.minute / 1440.0 + utc.second / 86400.0
    t = (jd - 2451545.0) / 36525.0

    geom_mean_long = (280.46646 + t * (36000.76983 + t * 0.0003032)) % 360
    geom_mean_anom = 357.52911 + t * (35999.05029 - 0.0001537 * t)
    eccent = 0.016708634 - t * (0.000042037 + 0.0000001267 * t)

    m_rad = math.radians(geom_mean_anom)
    sun_eq_ctr = (math.sin(m_rad) * (1.914602 - t * (0.004817 + 0.000014 * t))
                  + math.sin(2 * m_rad) * (0.019993 - 0.000101 * t)
                  + math.sin(3 * m_rad) * 0.000289)
    true_long = geom_mean_long + sun_eq_ctr
    app_long = true_long - 0.00569 - 0.00478 * math.sin(math.radians(125.04 - 1934.136 * t))

    mean_obliq = (23 + (26 + ((21.448 - t * (46.815 + t * (0.00059 - t * 0.001813)))) / 60) / 60)
    obliq_corr = mean_obliq + 0.00256 * math.cos(math.radians(125.04 - 1934.136 * t))

    decl = math.degrees(math.asin(
        math.sin(math.radians(obliq_corr)) * math.sin(math.radians(app_long))))

    var_y = math.tan(math.radians(obliq_corr / 2)) ** 2
    eq_time = 4 * math.degrees(
        var_y * math.sin(2 * math.radians(geom_mean_long))
        - 2 * eccent * math.sin(m_rad)
        + 4 * eccent * var_y * math.sin(m_rad) * math.cos(2 * math.radians(geom_mean_long))
        - 0.5 * var_y * var_y * math.sin(4 * math.radians(geom_mean_long))
        - 1.25 * eccent * eccent * math.sin(2 * m_rad))

    minutes = when_local.hour * 60 + when_local.minute + when_local.second / 60.0
    true_solar_time = (minutes + eq_time + 4 * lon_deg - 60 * tz_offset_hours) % 1440
    hour_angle = true_solar_time / 4 - 180 if true_solar_time / 4 >= 0 else true_solar_time / 4 + 180

    lat_r = math.radians(lat_deg)
    decl_r = math.radians(decl)
    ha_r = math.radians(hour_angle)

    zenith = math.degrees(math.acos(max(-1.0, min(1.0,
        math.sin(lat_r) * math.sin(decl_r) + math.cos(lat_r) * math.cos(decl_r) * math.cos(ha_r)))))
    elevation = 90 - zenith

    denom = math.cos(lat_r) * math.sin(math.radians(zenith))
    if abs(denom) < 1e-9:
        azimuth = 180.0
    else:
        cos_az = ((math.sin(lat_r) * math.cos(math.radians(zenith)) - math.sin(decl_r)) / denom)
        az = math.degrees(math.acos(max(-1.0, min(1.0, cos_az))))
        azimuth = (az + 180) % 360 if hour_angle > 0 else (540 - az) % 360

    return azimuth, elevation


def emit(az, el, north_rot_deg):
    """Convert azimuth/elevation into engine rotations.

    Blender: a Sun lamp points down -Z at zero rotation. Rotate X by
    (90 - elevation) to lift it off the horizon, then Z by the azimuth, negated
    because Blender's Z rotation runs counter-clockwise while compass bearings
    run clockwise. north_rot accounts for a site model that is not aligned to
    true north.

    Unreal: a Directional Light shines along its forward vector, so the rotation
    describes where the light TRAVELS, not where the sun sits. Light from a sun
    at azimuth A travels toward bearing A+180, and with +X as north and +Y as
    east that bearing is the yaw directly. Using the azimuth itself (or the
    azimuth minus 90) lights the wrong facade - the error looks like a plausible
    late-afternoon scene, which is why it survives a casual look.
    """
    site_az = (az - north_rot_deg) % 360
    return {
        "azimuth_deg_from_north": round(az, 2),
        "elevation_deg": round(el, 2),
        "site_azimuth_after_north_rotation": round(site_az, 2),
        "above_horizon": el > 0,
        "blender_sun_rotation_euler_deg": [round(90 - el, 2), 0.0, round(-site_az, 2)],
        "unreal_light_rotation_deg": {
            "pitch": round(-el, 2),
            "yaw": round((site_az + 180) % 360, 2),
            "roll": 0.0,
        },
        "quality": (
            "sun is below the horizon - use dusk or interior lighting instead"
            if el <= 0 else
            "golden hour, long shadows, best for exteriors" if el < 15 else
            "good raking light, strong shadows and depth" if el <= 40 else
            "high sun, flatter facades but clean shadows - workable" if el <= 70 else
            "harsh overhead light, weak facade modelling - avoid for hero shots"
        ),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--date", required=True, help="YYYY-MM-DD")
    ap.add_argument("--time", default="12:00", help="HH:MM local")
    ap.add_argument("--tz", type=float, default=0.0, help="UTC offset in hours")
    ap.add_argument("--north", type=float, default=0.0,
                    help="model rotation of true north, degrees")
    ap.add_argument("--sweep", action="store_true", help="print the whole day hourly")
    args = ap.parse_args()

    d = dt.datetime.strptime(args.date, "%Y-%m-%d").date()

    if args.sweep:
        print(f"{'hour':>6} {'azimuth':>9} {'elev':>7}  note")
        for h in range(4, 21):
            when = dt.datetime.combine(d, dt.time(h, 0))
            az, el = solar_position(args.lat, args.lon, when, args.tz)
            info = emit(az, el, args.north)
            print(f"{h:02d}:00  {az:9.2f} {el:7.2f}  {info['quality']}")
        return

    hh, mm = (int(x) for x in args.time.split(":"))
    when = dt.datetime.combine(d, dt.time(hh, mm))
    az, el = solar_position(args.lat, args.lon, when, args.tz)

    import json
    print(json.dumps(emit(az, el, args.north), indent=2))


if __name__ == "__main__":
    main()
