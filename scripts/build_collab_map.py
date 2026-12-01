#!/usr/bin/env python3
"""Build _includes/collab-map.svg: world map of research collaborations.

Data: the public network-map JSON behind the UB Scholar profile's
"Collaborations" map. Land: Natural Earth via world-atlas (topojson).
Run:  python3 scripts/build_collab_map.py
"""
import html, json, math, re, urllib.parse, urllib.request

SCHOLAR = "https://scholar.ub.ac.id/en/persons/tirana-noor-fatyanosa/network-map-json/"
NODE = "https://scholar.ub.ac.id/en/persons/tirana-noor-fatyanosa/network-map-json-country/"
AUTHOR = "89359255-560c-41d9-bb17-07dbbe0afd15"  # Scholar person id
YEARS = range(2022, 2027)  # same window as the Scholar map ("last five years")
ATLAS = "https://cdn.jsdelivr.net/npm/world-atlas@2.0.2/countries-110m.json"
OUT = "_includes/collab-map.svg"  # inlined in the page so hover tooltips work
HOME = (-7.98, 112.63)  # Malang
W = 1000
LAT_MIN, LAT_MAX = -58.0, 82.0


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return json.load(urllib.request.urlopen(req, timeout=30))


def orgs_for(c):
    """Collaborating organisations (name, #outputs, id) behind one map dot."""
    q = {"country": c["countryId"]}
    if c["subdivisionId"]:
        q["subdivision"] = c["subdivisionId"]
    r = get(NODE + "?" + urllib.parse.urlencode(q))
    out = []
    for o in r["organisations"]:
        m = re.search(r"<span>([^<]*)</span>", o["rendering"])
        out.append((html.unescape(m.group(1)) if m else "?", o["familyToCounts"].get("researchoutput", 0), o["id"]))
    return sorted(out, key=lambda t: -t[1])


def papers_url(orgs):
    """Scholar publication list co-authored with these organisations."""
    q = [("externalOrganisationIds", i) for _, _, i in orgs] + [("author", AUTHOR)]
    q += [("publicationYear", y) for y in reversed(YEARS)]
    return "https://scholar.ub.ac.id/en/publications/?" + urllib.parse.urlencode(q)


def merc_y(lat):
    return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


Y0, Y1 = merc_y(LAT_MAX), merc_y(LAT_MIN)
H = round(W * (Y0 - Y1) / (2 * math.pi))


def proj(lon, lat):
    lat = max(min(lat, LAT_MAX), LAT_MIN)
    return ((lon + 180) / 360 * W, (Y0 - merc_y(lat)) / (Y0 - Y1) * H)


def decode_arcs(topo):
    sx, sy = topo["transform"]["scale"]
    tx, ty = topo["transform"]["translate"]
    arcs = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x += dx
            y += dy
            pts.append((x * sx + tx, y * sy + ty))
        arcs.append(pts)
    return arcs


def ring(arcs, idxs):
    pts = []
    for i in idxs:
        a = arcs[i] if i >= 0 else arcs[~i][::-1]
        pts.extend(a if not pts else a[1:])
    return pts


def land_path(topo):
    arcs = decode_arcs(topo)
    d = []
    for g in topo["objects"]["countries"]["geometries"]:
        if str(g.get("id")) in ("010", "10", "260"):  # Antarctica
            continue
        polys = g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]] if g["type"] == "Polygon" else []
        for poly in polys:
            for r in poly:
                raw = ring(arcs, r)
                # unwrap longitudes so rings crossing the antimeridian stay continuous
                un, off = [], 0.0
                for i, (lon, lat) in enumerate(raw):
                    if i and lon + off - un[-1][0] > 180:
                        off -= 360
                    elif i and lon + off - un[-1][0] < -180:
                        off += 360
                    un.append((lon + off, lat))
                lons = [lon for lon, _ in un]
                for shift in (-360, 0, 360):  # extra copies only where a ring leaves the map
                    if min(lons) + shift > 180 or max(lons) + shift < -180:
                        continue
                    pts = [proj(lon + shift, lat) for lon, lat in un]
                    d.append("M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + "Z")
    return "".join(d)


def main():
    data = get(SCHOLAR)["countries"]
    topo = get(ATLAS)
    dots = [c for c in data if not c["homeCountry"]]
    dots.sort(key=lambda c: -c["latitude"])  # draw north first so overlaps look tidy
    circles = []
    for c in dots:
        x, y = proj(c["longitude"], c["latitude"])
        r = 6 + 10 * math.sqrt(c["weight"])
        name = c["countryName"].replace(" (No State Affiliation Provided)", "").replace(
            " (No Province/Territory Affiliation Provided)", "")
        if c["subdivisionName"]:
            name += f", {c['subdivisionName']}"
        orgs = orgs_for(c)
        lines = [name] + [f"{n} ({k})" if k > 1 else n for n, k, _ in orgs[:6]]
        if len(orgs) > 6:
            lines.append(f"+{len(orgs) - 6} more")
        lines.append("Click to see the papers")
        tip = html.escape("\n".join(lines))
        circle = (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="#1f5280" fill-opacity="0.88" '
                  f'stroke="#fff" stroke-width="1.5"><title>{tip}</title></circle>')
        href = html.escape(papers_url(orgs), quote=True) if orgs else None
        circles.append(f'<a href="{href}" target="_blank" rel="noopener">{circle}</a>' if href else circle)
    hx, hy = proj(HOME[1], HOME[0])
    pin = (f'<g transform="translate({hx:.1f},{hy:.1f})"><path d="M0,0C-9,-12 -9,-22 0,-22S9,-12 0,0Z" '
           f'transform="translate(0,0)" fill="#111" stroke="#fff" stroke-width="1"/>'
           f'<circle cx="0" cy="-14" r="3.2" fill="#fff"/><title>Malang, Indonesia (home)</title></g>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" '
           f'aria-label="World map of research collaborations">'
           f'<path d="{land_path(topo)}" fill="#a6a6a6" stroke="#a6a6a6" stroke-width="0.4" stroke-linejoin="round"/>'
           + "".join(circles) + pin + "</svg>")
    open(OUT, "w", encoding="utf8").write(svg)
    print(f"{OUT}: {len(svg)//1024} KB, {len(dots)} markers, {len({c['countryId'] for c in dots})} countries")


main()
