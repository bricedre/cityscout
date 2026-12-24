"""Extract CityScout's spots from an OpenStreetMap file (.osm.pbf) into osm_spots.csv.gz

Usage: python build_osm_spots.py france-latest.osm.pbf
Needs: pip install osmium
"""
import csv
import gzip
import json
import sys
from collections import Counter

import osmium
from osmium import osm

# Same list as osmTagMap in scripts/dbFunctions.js: keep both in sync
OSM_TAGS = {
    "drinkingFountain": {"amenity": "drinking_water"},
    "mailBox": {"amenity": "post_box"},
    "freeToilets": {"amenity": "toilets"},
    "table": {"leisure": "picnic_table"},
    "cityMap": {"tourism": "information", "information": "map"},
    "bikeParking": {"amenity": "bicycle_parking"},
    "shower": {"amenity": "shower"},
    "waste": {"amenity": "waste_basket"},
    "usedClothes": {"amenity": "recycling", "recycling:clothes": "yes"},
    "compost": {"amenity": "recycling", "recycling:food_waste": "yes"},
    "glass": {"amenity": "recycling", "recycling:glass_bottles": "yes"},
    "dogWasteBags": {"amenity": "vending_machine", "vending": "excrement_bags"},
    "streetArt": {"tourism": "artwork", "artwork_type": "mural"},
    "bikeRepairStation": {"amenity": "bicycle_repair_station"},
    "dryArea": {"amenity": "shelter"},
    "bookDepositBox": {"amenity": "public_bookcase"},
    "exerciseEquipment": {"leisure": "fitness_station"},
    "poopingArea": {"leisure": "dog_park"},
    "motoParking": {"amenity": "motorcycle_parking"},
    "birdHide": {"leisure": "bird_hide"},
    "freeMuseum": {"tourism": "museum", "fee": "no"},
    "historicalDisplay": {"tourism": "information", "board_type": "history"},
    "freeParkingSpot": {"amenity": "parking", "fee": "no", "access": "yes", "parking": "surface"},
}


def matching_types(tags):
    return [t for t, wanted in OSM_TAGS.items() if all(tags.get(k) == v for k, v in wanted.items())]


def main(source, target="osm_spots.csv.gz"):
    # The first tag of each type is enough to discard almost everything quickly
    main_tags = {next(iter(wanted.items())) for wanted in OSM_TAGS.values()}
    rows = []
    ways = {}  # first point of the shape -> [(types, name)]

    for obj in osmium.FileProcessor(source, osm.NODE | osm.WAY).with_filter(osmium.filter.TagFilter(*main_tags)):
        types = matching_types(obj.tags)
        if not types:
            continue
        name = " ".join(obj.tags.get("name", "").split())[:255]
        if obj.is_node():
            rows += [(t, round(obj.location.lat, 7), round(obj.location.lon, 7), name) for t in types]
        elif len(obj.nodes):
            ways.setdefault(obj.nodes[0].ref, []).append((types, name))

    # Second pass: positions of the shapes
    if ways:
        for node in osmium.FileProcessor(source, osm.NODE).with_filter(osmium.filter.IdFilter(ways)):
            for types, name in ways[node.id]:
                rows += [(t, round(node.location.lat, 7), round(node.location.lon, 7), name) for t in types]

    rows.sort()
    with gzip.open(target, "wt", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerows(rows)
        writer.writerow(["#end", len(rows)])  # lets the import check that the file is complete

    counts = Counter(r[0] for r in rows)
    with open("stats.json", "w") as f:
        json.dump({"total": len(rows), **dict(sorted(counts.items()))}, f, indent=2)
    print(f"{len(rows)} spots -> {target}")


if __name__ == "__main__":
    main(*sys.argv[1:])
