"""Module for planning and evaluating a meet-up location."""

__author__ = "8990893, Wiesiollek, 32048032, Haderlein"
__credits__ = "gernerated with AI (ChatGBT), generated with the support of: <Gemini>"


import contextlib
import io
import math
import os
import tempfile
from unittest.mock import mock_open, patch
from xml.sax.saxutils import escape

EARTH_RADIUS_KM = 6371

# Assumptions for our bonus task
SPEED_KMH = {"walk": 6, "bike": 20, "car": 50}
DETOUR_FACTOR = {"walk": 1.2, "bike": 1.2, "car": 1.4}
BRIDGE_TIME_MIN = 7 # flat extra time for crossing Main

# Highly simplified approximation of Main: positions of bridges (lat, lon)
# from west to east and between two bridges the river is treated as a 
# straight line 
MAIN_BRIDGES = [
    (50.0937, 8.5762),  # Schwanheimer Brücke
    (50.0961, 8.6537),  # Main-Neckar-Brücke
    (50.1012, 8.6667),  # Friedensbrücke
    (50.1081, 8.6821),  # Eiserner Steg
    (50.1077, 8.6948),  # Flößerbrücke
    (50.1114, 8.7353),  # Kaiserleibrücke
]

# Markers for KML file: (color, icon)
# KML needs AABBGGRR not RGB!!!!
ICON_URL = "http://maps.google.com/mapfiles/kml/paddle/"
KML_STYLES = {
    "student": ("ffff0000", ICON_URL + "blue-circle.png"),
    "min_sum": ("ff0000ff", ICON_URL + "red-circle.png"),
    "minimax": ("ff00ff00", ICON_URL + "green-circle.png")
}

# a)
def load_data(path):
    """Load students and candidate locations from our CSV file.

    The values are seperated by semicolons and the file has the 
    sections [STUDENTS] and [CANDIDATES].
    Returns a tuple (studens, candidates)
    """

    with open(path, "r", encoding="utf-8") as file:
        section = None
        students = {}
        candidates = []
        for line in file: 
            line = line.strip() # to remove whitespace, tabs and line breaks
            if not line:
                continue
            if line == "[STUDENTS]":
                section = "students"
                continue # we only want the lines with values
            if line == "[CANDIDATES]":
                section = "candidates"
                continue

            # We have to strip the values... otherwise it breaks 
            data = [value.strip() for value in line.split(";")]

            name = data[0]
            lat = float(data[1])
            lon = float(data[2])
            start = data[3]
            end = data[4]

            if section == "students":
                students[name] = {
                    "lat": lat,
                    "lon": lon,
                    "time": (start, end)
                }
            elif section == "candidates":
                candidates.append((name, lat, lon, start, end))
    return students, candidates

# Helper funktion for bonus task
def _main_latitude(lon):
    """Return the approximate latitude of the Main at given longitude."""
    west_lat, west_lon = MAIN_BRIDGES[0]
    if lon <= west_lon:
        return west_lat

    for east_lat, east_lon in MAIN_BRIDGES[1:]:
        if lon <= east_lon:
            share = (lon - west_lon) / (east_lon - west_lon)
            return west_lat + share * (east_lat - west_lat)
        # lin. interpolation between thwo neighboring bridges
        west_lat, west_lon = east_lat, east_lon
    return west_lat # east of last bridge

def cross_main(lat1, lon1, lat2, lon2):
    """Chech two coordinates lie on opposite sides of Main."""
    # positive: right side, negative: left side
    s1 = lat1 - _main_latitude(lon1)
    s2 = lat2 - _main_latitude(lon2)
    return s1 * s2 < 0 # no extra time on the Main


# b)
def distance(lat1, lon1, lat2, lon2, mode="air"):
    """Calculate the distance or travel time beween two points.
    
    With ode "air" the result is the straight distance in km. 
    With "walk", "bike" or "car" it ist the travel in minute,
    including a detour factor and extra time for crossing the river.
    """
    crossing = cross_main(lat1, lon1, lat2, lon2)
    extra_time = BRIDGE_TIME_MIN if crossing else 0

    lat1 = math.radians(lat1)
    lat2 = math.radians(lat2)
    lon1 = math.radians(lon1)
    lon2 = math.radians(lon2)

    del_phi = lat2 - lat1
    del_lambda = lon2 -lon1

    # Harversine formula

    a = (math.sin(del_phi / 2)**2 + math.cos(lat1)
         * math.cos(lat2) * math.sin(del_lambda / 2)**2)
    c = 2 * math.asin(math.sqrt(a))
    d = EARTH_RADIUS_KM * c

    if mode == "air":
        return d # straight line in km!!!
    elif mode in SPEED_KMH:
        hours = d * DETOUR_FACTOR[mode] / SPEED_KMH[mode]
        return hours * 60 + extra_time # travel time in min
    else:
        raise ValueError("Invalide mode of transport")


# c)
def filter_by_time(candidates, students):
    """Filters candidates that are open while all students have time
    
    Assumptions:
    - If a place opens at a moment, we wanna leave, or closes at the 
    moment a person arrives, we can´t meet there. The task sheet 
    included these cases but in reality it doesent make sense, so we
    excluded them on purpose.
    - Opening hours do not go past midnight. Only then the times in 
    HH:MM can be compared as strings ... 
    """

    if not students:
        return []

    start_times = []
    end_times = []
    for student in students.values():
        start_times.append(student["time"][0])
        end_times.append(student["time"][1])
    late_start = max(start_times)
    early_end = min(end_times)
    if late_start >= early_end:
        return []

    valid_candidates = []
    for candidate in candidates:
        opening = candidate[3]
        closing = candidate[4]

        if opening < early_end and closing > late_start:
            valid_candidates.append(candidate)
    return valid_candidates


# d)
def find_min_sum(candidates, students, mode="air"):
    """Find the candidate that minimizes total distance or time
    
    Returns None if there aren´t any candates. If two are eaqually
    fitting, the first one is returned.
    """
    our_candidate = None
    min_distance = float("inf")
    for candidate in candidates:
        total_distance = 0
        for student in students.values():
            d = distance(candidate[1], candidate[2],
                         student["lat"], student["lon"], mode)
            total_distance += d

        if total_distance < min_distance:
            min_distance = total_distance
            our_candidate = candidate
    return our_candidate


# e)
def find_optimal(candidates, students, mode="air"):
    """Find the candidate minimizing max distance or travel time.
    
    Returns None if there aren´t candidates. If two candidates are
    both fine, the first one is returned.
    """
    if not candidates:
        return None
    # now we can be sure there is a candidate
    return _find_optimal_recrusive(candidates, students, mode)

def _find_optimal_recrusive(candidates, students, mode):
    """Recursively find the best candidate using divide and conquer."""

    # otherwise we split an empty list into emty lists forever ...
    if not candidates:
        return None

    # Base case 1: one candidate
    if len(candidates) == 1:
        return candidates[0]

    # Base case 2: two candidates
    if len(candidates) == 2:
        d1 = _max_distance(candidates[0], students, mode)
        d2 = _max_distance(candidates[1], students, mode)
        if d1 <= d2:
            return candidates[0]
        else:
            return candidates[1]

    # More than two candidates
    # Divide
    mid = len(candidates) // 2
    left = candidates[:mid]
    right = candidates[mid:]

    # Conquer
    best_left = _find_optimal_recrusive(left, students, mode)
    best_right = _find_optimal_recrusive(right, students, mode)

    # Combine
    d_left = _max_distance(best_left, students, mode)
    d_right = _max_distance(best_right, students, mode)

    if d_left <= d_right:
        return best_left
    else:
        return best_right

# Helper funcion
def _max_distance(candidate, students, mode):
    """Returns the maximum distance from a candidate to any student."""
    max_distance = 0
    for student in students.values():
        d = distance(candidate[1], candidate[2],
                     student["lat"], student["lon"], mode)
        max_distance = max(max_distance, d)
    return max_distance

# f)
def _kml_marker(name, lat, lon, style):
    """Retruns the KML code for a single marker"""
    # We need escape() because & and stuff is not allowed in XML
    # f""" Text darf über mehrere Zeilen
    # <> öffnet und </> schließt
    return f"""
    <Placemark>
        <name>{escape(name)}</name>
        <styleUrl>#{style}</styleUrl>
        <Point><coordinates>{lon},{lat},0</coordinates></Point>
    </Placemark>"""


def export_kml(filename, students, min_sum_candidate, minimax_candidate):
    """Save students and the two meeting points in KML file.

    Students have a blue marker, the candidate with the smallest total
    distance is red and the minimax candidate is green. We draw a line
    from every student to the minimax candidate. If d) and e) choose the
    same place, the red and green marker are overlapping and you see just
    one.
    """
    # <?> das hier ist eine XML
    # <kml> der Sorte KML
    content = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
    <Document>
    <Style id="line">
    <LineStyle><color>ff00ff00</color><width>2</width></LineStyle>
    </Style>"""


    for style, (color, icon) in KML_STYLES.items():
        content += f"""
    <Style id="{style}">
        <IconStyle>
        <color>{color}</color>
        <Icon><href>{icon}</href></Icon>
        </IconStyle>
    </Style>"""

    center_lat = minimax_candidate[1]
    center_lon = minimax_candidate[2]
    for name, student in students.items():
        lat = student["lat"]
        lon = student["lon"]
        km = distance(center_lat, center_lon, lat, lon)
        content += _kml_marker(name, lat, lon, "student")
        content += f"""
    <Placemark>
        <name>{escape(name)}: {km:.2f}km</name>
        <styleUrl>#line</styleUrl>
        <LineString>
            <tessellate>1</tessellate>
            <coordinates>{center_lon},{center_lat},0 {lon},{lat},0</coordinates>
        </LineString>
    </Placemark>"""

        content += _kml_marker(f"Min sum: {min_sum_candidate[0]}",
                               min_sum_candidate[1], min_sum_candidate[2],
                               "min_sum")
        content += _kml_marker(f"Minimax: {minimax_candidate[0]}",
                               center_lat, center_lon, "minimax")
        content +="""
    </Document>
</kml>
"""
    with open(filename, "w", encoding="utf-8") as file:
        file.write(content)


# g)
def run_planner(filepath, mode="air"):
    """Runs the whole planner and prints two best candidates.
    
    With mode "air" we min the disctance in km and with the 
    other three modes we minimize the travel time in minutes.
    The map is savd next to our CSV file.
    """
    try:
        students, candidates = load_data(filepath)
    except FileNotFoundError:
        print(f"The file {filepath} was not found.")
        return

    valid_candidates = filter_by_time(candidates, students)
    if not valid_candidates:
        print("Sry, no location fits in our time window.")
        return

    min_sum_place = find_min_sum(valid_candidates, students, mode)
    minimax_place = find_optimal(valid_candidates, students, mode)

    kml_path = os.path.splitext(filepath)[0] + "_result.kml"
    export_kml(kml_path, students, min_sum_place, minimax_place)

    # We only want to calculate the two output values for the loc

    total = 0
    for student in students.values():
        total += distance(min_sum_place[1], min_sum_place[2],
                          student["lat"], student["lon"], mode)
    maximum = _max_distance(minimax_place, students, mode)

    if mode == "air":
        quantity, unit = "distance", "km"
    else:
        quantity, unit = "travel time", "min"

    print(f"Minimizing the {quantity} in {unit} (mode: {mode})")
    print(f"Smallest total {quantity}: {min_sum_place[0]}")
    print(f"Sum for all students: {total:.2f} {unit}")
    print(f"Smallest maximum {quantity}: {minimax_place[0]}")
    print(f"Maximmum for one student: {maximum:.2f} {unit}")
    print(f"Map saved as {kml_path}")


# Tests... Ich will keine Doctests machen 
# Teststudenten sind KI generiert

TEST_STUDENTS ={
    "Anna": {"lat": 50.15, "lon": 8.60, "time": ("10:00", "18:00")},
    "Ben": {"lat": 50.15, "lon": 8.60, "time": ("10:00", "18:00")},
    "Cornelius": {"lat": 50.15, "lon": 8.60, "time": ("10:00", "18:00")},
    "Dana": {"lat": 50.15, "lon": 8.70, "time": ("10:00", "18:00")},
}
NEAR = ("Near the group", 50.15, 8.60, "08:00", "22:00")
MIDDLE = ("In the middle", 50.15, 8.65, "08:00", "22:00")
FAR = ("Far away", 50.15, 8.90, "08:00", "22:00")

def test_load_data():
    """Test load_data. mock_open replaces the real file."""
    cafe = ("Cafe", 50.12, 8.66, "08:00", "22:00")

    # both sections and empty line
    text = ("[STUDENTS]\nAnna;50.15;8.60;10:00;18:00\n"
            "[CANDIDATES]\nCafe;50.12;8.66;08:00;22:00\n")
    with patch("builtins.open", mock_open(read_data=text)):
        students, candidates = load_data("test.csv")
    assert students == {"Anna": TEST_STUDENTS["Anna"]}
    assert candidates == [cafe]
    # space after semicolon
    text = "[CANDIDATES]\nCafe; 50.12; 8.66; 08:00; 22:00\n"
    with patch("builtins.open", mock_open(read_data=text)):
        assert load_data("test.csv") == ({}, [cafe])
    # empty file
    with patch("builtins.open", mock_open(read_data="")):
        assert load_data("test.csv") ==({}, [])


def test_main_latitude():
    """Tests at, between and outside the bridges."""
    lat1, lon1 = MAIN_BRIDGES[0]
    lat2, lon2 = MAIN_BRIDGES[1]

    # at bridge
    assert math.isclose(_main_latitude(lon2), lat2)
    # halfway between bridges
    assert math.isclose(_main_latitude((lon1 + lon2) / 2), (lat1 + lat2) / 2)
    # more west than first bridge
    assert _main_latitude(8.0) == lat1
    # more east than last bridge
    assert _main_latitude(9.0) == MAIN_BRIDGES[-1][0]


def test_cross_main():
    """Tests cross_main with places in Frankfurt."""
    roemerberg = (50.1103, 8.6821)
    westhafen_tower = (50.1013, 8.6644)
    staedel = (50.1013, 8.6741)
    museum_angewandte_kunst = (50.1063, 8.6806)

    # opposite sides
    assert cross_main(*roemerberg, *museum_angewandte_kunst)
    # both north
    assert not cross_main(*roemerberg, *westhafen_tower)
    # both south
    assert not cross_main(*staedel, *museum_angewandte_kunst)


def test_distance():
    """Tests our distance function."""
    # approx. lat 111.2
    assert math.isclose(distance(50, 8, 51, 8), 111.2, abs_tol=0.1)
    # same point
    assert distance(50.15, 8.60, 50.15, 8.60) == 0
    # walking without Main
    km = distance(50.15, 8.60, 50.15, 8.70)
    walk = distance(50.15, 8.60, 50.15, 8.70, "walk")
    assert math.isclose(walk, km *1.2 / 6 * 60)
    # drivin with Main
    km = distance(50.1103, 8.621, 50.1063, 8.6806)
    car = distance(50.1103, 8.621, 50.1063, 8.6806, "car")
    assert math.isclose(car, km * 1.4 / 50 * 60 + 7)
    # invalide
    try:
        distance(50.15, 8.60, 50.15, 8.70, "teleport")
        assert False, "expected an ValueError"
    except ValueError:
        pass


def test_filter_by_time():
    """Testing filter_by_time."""
    students = {
        "Anna": {"lat": 50.15, "lon": 8.60, "time": ("10:00", "16:00")},
        "Ben": {"lat": 50.15, "lon": 8.70, "time": ("14:00", "18:00")}
    }
    cafe = ("Cafe", 50.12, 8.66, "08:00", "22:00")
    bar = ("Bar", 50.12, 8.66, "16:00", "23:00")
    bakery = ("Cafe", 50.12, 8.66, "06:00", "14:00")

    # open while everybody has time
    assert filter_by_time([cafe], students) == [cafe]
    # Anna has to leave, but opens
    assert filter_by_time([bar], students) == []
    # closes when Ben arrives
    assert filter_by_time([bakery], students) == []
    # two places 
    assert filter_by_time([bar, cafe], students) == [cafe]
    # Ben arrives but Anna has to go
    students["Ben"]["time"] = ("16:00", "18:00")
    assert filter_by_time([cafe], students) == []
    # no students
    assert filter_by_time([cafe], {}) == []
    


def test_find_min_sum():
    """Testing find_min_sum."""
    twin = ("Twin", 50.15, 8.60, "08:00", "22:00")

    # smallest sum next to group
    assert find_min_sum([FAR, MIDDLE, NEAR], TEST_STUDENTS) == NEAR
    # two good candidates and first one will be accepted
    assert find_min_sum([NEAR, twin], TEST_STUDENTS) == NEAR
    # no candidate 
    assert find_min_sum([], TEST_STUDENTS) is None


def test_find_optimal():
    """Testing find_optimal."""
    # middle is fair by didstance
    assert find_optimal([FAR, MIDDLE, NEAR], TEST_STUDENTS) == MIDDLE
    # same travle time 
    assert find_optimal([FAR, MIDDLE, NEAR], TEST_STUDENTS, "bike") == MIDDLE
    # no candidates
    assert find_optimal([], TEST_STUDENTS) is None


def test_find_optimal_recursive():
    """Testing _ind_optimal_recursive."""
    twin = ("Twin", 50.15, 8.65, "08:00", "22:00")
    # one candidate
    best = _find_optimal_recrusive([FAR], TEST_STUDENTS, "air")
    assert best == FAR
    # two good candidates and first wins
    best = _find_optimal_recrusive([MIDDLE, twin], TEST_STUDENTS, "air")
    assert best == MIDDLE
    # more candidates
    places = [FAR, NEAR, FAR, MIDDLE, NEAR]
    best = _find_optimal_recrusive(places, TEST_STUDENTS, "air")
    assert best == MIDDLE
    # empty 
    assert _find_optimal_recrusive([], TEST_STUDENTS, "air") is None


def test_max_distance():
    """Testing _max_distance"""
    farthest = distance(50.15, 8.60, 50.15, 8.70)
    # student furthest away counts
    assert math.isclose(_max_distance(NEAR, TEST_STUDENTS, "air"), farthest)
    # student at location
    only_anna = {"Anna": TEST_STUDENTS["Anna"]}
    assert _max_distance(NEAR, only_anna, "air") == 0
    # noone
    assert _max_distance([NEAR], {}, "air") == 0


def test_kml_marker():
    """Testing kml_marker."""
    marker = _kml_marker("Cafe", 50.12, 8.66, "min_sum")
    # lon for lat
    assert "<coordinates>8.66,50.12,0</coordinates>" in marker
    # use style
    assert "<styleUrl>#min_sum</styleUrl>" in marker
    # special char 
    marker = _kml_marker("Drinks & Bites", 50.12, 8.66, "min_sum")
    assert "<name>Drinks &amp; Bites</name>" in marker


def test_export_kml():
    """Testing export_kml"""
    fake_file = mock_open()
    with patch("builtins.open", fake_file):
        export_kml("test.kml", TEST_STUDENTS, NEAR, MIDDLE)
    kml = fake_file().write.call_args[0][0]

    # one blue per student 
    assert kml.count("<styleUrl>#student</styleUrl>") == 4
    # loc d) red
    red = _kml_marker("Min sum: Near the group", 50.15, 8.60, "min_sum")
    assert red in kml
    # loc e) green
    green = _kml_marker("Minimax: In the middle", 50.15, 8.65, "minimax")
    assert green in kml
    # one line per student starting at minimax can
    assert kml.count("<LineString>") == 4
    assert kml.count("<coordinates>8.65,50.15,0 ") == 4


def test_run_planer():
    "Testing run_planner"
    students = ("[STUDENTS]\n"
                "Anna;50.15;8.60;10:00;18:00\n"
                "Bernd;50.15;8.60;10:00;18:00\n"
                "Colin;50.15;8.60;10:00;18:00\n"
                "Dora;50.15;8.70;10:00;18:00\n")
    open_places = ("[CANDIDATES]\n"
                   "Near;50.15;8.60;08:00;22:00\n"
                   "Middle;50.15;8.65;08:00;22:00\n"
                   )
    closed_places = ("[CANDIDATES]\n"
                   "Bar;50.15;8.65;19:00;23:00\n"
                    )

    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "test.csv")
        kml_path = os.path.join(folder, "test_result.kml")

        # no candidate open - message no map
        with open(path, "w", encoding="utf-8") as file:
            file.write(students + closed_places)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            run_planner(path)
        assert "Sry, no location fits in our time window." in output.getvalue()
        assert not os.path.exists(kml_path)
        # two candidates, km and map
        with open(path, "w", encoding="utf-8") as file:
            file.write(students + open_places)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            run_planner(path)
        total = distance(50.15, 8.60, 50.15, 8.70)
        assert "Smallest total distance: Near" in output.getvalue()
        assert f"{total:.2f} km" in output.getvalue()
        assert "Smallest maximum distance: Middle" in output.getvalue()
        assert os.path.exists(kml_path)

        # we are using another transport mode
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            run_planner(path, "bike")
        total = distance(50.15, 8.60, 50.15, 8.70, "bike")
        assert f"{total:.2f} min" in output.getvalue()
        assert " km" not in output.getvalue()

        # CSV is not existend 
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            run_planner(os.path.join(folder, "missing.csv"))
        assert "not found" in output.getvalue()


def run_tests():
    """run all tests"""
    test_load_data()
    test_main_latitude()
    test_cross_main() 
    test_distance()
    test_filter_by_time()
    test_find_min_sum()
    test_find_optimal()
    test_find_optimal_recursive()
    test_max_distance()
    test_kml_marker()
    test_export_kml()
    test_run_planer()
    print("All tests passed.")


if __name__ == "__main__":
    run_tests()
    print()

    # wir finden immer meetup.csv
    folder = os.path.dirname(os.path.abspath(__file__))
    run_planner(os.path.join(folder, "meetup.csv"))





