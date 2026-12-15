"""Module for planning and evaluating a meet-up location."""

__author__ = "8990893, Wiesiollek, 32048032, Haderlein"
__credits__ = "gernerated with AI (ChatGBT), generated with the support of: <Gemini>"


import math
from unittest.mock import mock_open, patch

#Simplified approximation of the Main 
MAIN_M = 0.09285
MAIN_B = 49.298286

# a)
def load_data(path):
    """Load students and candidate location from a semicolon-seperated csv. file."""

    """Hier auch noch docstring ...
    Liest die csv Datei und legt dann ein Dictionary und eine Liste an.
    Und noch Testfälle ...
    """
    with open(path, "r", encoding="utf-8") as file:
        section = None
        students = {}
        candidates = []
        for line in file:
            # print(repr(line)) repr makes line breaks visible
            line = line.strip() # removes whitespace, tabs and line breaks
            if not line:
                continue
            # print(line)
            if line == "[STUDENTS]":
                section = "students"
                continue # We only want the lines containing the values 
            if line == "[CANDIDATES]":
                section = "candidates"
                continue
            data = line.split(";")
            # print(data)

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

# Helper funktion for the bonus task
def cross_main(lat1, lon1, lat2, lon2):
    """Check whether two coordinates lie on opposite sides of the Main river."""

    """ Die Funktion prüft, ob zwei Punkte auf unterschiedlichen
    Seiten des Mains liegen.
    Dabei nehmen wir an, dass der Main einfach eine Gerade ist.
    """
    s1 = lat1 - (MAIN_M * lon1 + MAIN_B)
    s2 = lat2 - (MAIN_M * lon2 + MAIN_B)
    return s1 * s2 < 0 # Important: no extra time right on the Main line
    
# b) mit Zusatzaufgabe
def distance(lat1, lon1, lat2, lon2, mode="air"):
    """ Calculate distance in kilometers on travel time in minutes between two points."""
    crossing = cross_main(lat1, lon1, lat2, lon2)
    extra_time = 7 if crossing else 0
    r = 6371 # km Erdradius
    lat1 = math.radians(lat1)
    lat2 = math.radians(lat2)
    lon1 = math.radians(lon1)
    lon2 = math.radians(lon2)

    del_phi = lat2 - lat1
    del_lambda = lon2 - lon1

    a = (math.sin(del_phi/2)**2 + math.cos(lat1) 
         * math.cos(lat2) * math.sin(del_lambda/2)**2)
    c = 2 * math.asin(math.sqrt(a))
    d = r * c

    if mode == "air":
        return d # important: straight-line distance in km 
    elif mode == "walk":
        return ((d * 1.2)/6) * 60 + extra_time # travel time in minutes
    elif mode == "bike":
        return ((d * 1.2)/20) * 60 + extra_time
    elif mode == "car":
        return ((d * 1.4)/50) * 60 + extra_time
    else:
        raise ValueError("Invalid mode of transport")


# c)
def filter_by_time(candidates, students):
    """Filter candidates whose opening hours overlap with all students' time window."""
    start_times = []
    end_times = []
    for student in students.values():
        start_times.append(student["time"][0])
        end_times.append(student["time"][1])
    late_start = max(start_times)
    early_end = min(end_times)
    if late_start >= early_end: # >= because sensible in practice
        return []

    valid_candidates = []
    for candidate in candidates:
        opening = candidate[3]
        closing = candidate[4]

        if opening < early_end and closing > late_start:
            valid_candidates.append(candidate)
    return valid_candidates

# d) TODO
def find_min_sum(candidates, students, mode="air"):
    """Find the candidate location that minimizes the total distance or time."""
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
    """Find the candidate minimizing the maximum distance or travel time."""
    if not candidates:
        return None
# internal helper function
# now we can be sure there is a candidate
    return _find_optimal_recursive(candidates, students, mode)


def _find_optimal_recursive(candidates, students, mode):
    """Recursevely find the best candidate using divide and conquer."""
    # Base case 1
    if len(candidates) == 1:
        return candidates[0]
    # Base case 2
    if len(candidates) == 2:
        d1 = _max_distance(candidates[0], students, mode)
        d2 = _max_distance(candidates[1], students, mode)
        if d1 < d2:
            return candidates[0]
        else:
            return candidates[1]
    # more than two candidates...
    mid = len(candidates) // 2
    left = candidates[:mid]
    right = candidates[mid:]
    best_left = _find_optimal_recursive(left, students, mode)
    best_right = _find_optimal_recursive(right, students, mode)
    # now we divided and conquered hopefully - lets combine
    d_left = _max_distance(best_left, students, mode)
    d_right = _max_distance(best_right, students, mode)

    if d_left < d_right: 
        return best_left
    else:
        return best_right



# helping funcition 
def _max_distance(candidate, students, mode):
    """Return the maximum distance from a candidate to any student."""
    max_distance = 0
    for student in students.values():
        d = distance(candidate[1], candidate[2], 
            student["lat"], student["lon"], mode)
        max_distance = max(max_distance, d)
    return max_distance
















#Test
students, candidates = load_data("meetup.csv")
print(students)
print(candidates)
print(distance(50.083, 8.583, 51.083, 7.583, "walk"))
print(distance(50.083, 8.583, 51.083, 7.583, "bike"))
print(distance(50.083, 8.583, 51.083, 7.583, "car"))
print(distance(50.083, 8.583, 51.083, 7.583))
print(candidates)
print(filter_by_time(candidates, students))
valid_candidates = filter_by_time(candidates, students)
print(find_min_sum(valid_candidates, students))
print(find_min_sum(valid_candidates, students, "walk"))
print(find_min_sum([], students))


        


