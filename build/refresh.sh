#!/usr/bin/env bash
# Pulls the newest public timetables and rebuilds app/data.json and app/bus.json. No keys or accounts are used.
set -euo pipefail
cd "$(dirname "$0")/.."; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
get(){ curl -fsSL --proto "=https" --tlsv1.2 --retry 3 --max-time 300 --max-filesize 200000000 "$@" || { echo "::warning::source failed: $*" >&2; return 1; }; }
S3=https://rrgtfsfeeds.s3.amazonaws.com
get $S3/gtfs_supplemented.zip -o "$W/s.zip"; unzip -qo "$W/s.zip" -d "$W/sup"
get https://content.njtransit.com/public/developers-resources/rail_data.zip -o "$W/n.zip"; unzip -qo "$W/n.zip" -d "$W/njt"
get $S3/gtfslirr.zip -o "$W/l.zip"; unzip -qo "$W/l.zip" -d "$W/lirr"
get $S3/gtfsmnr.zip -o "$W/r.zip"; unzip -qo "$W/r.zip" -d "$W/mnr"
# NYC Ferry only publishes over plain http, so rail.py treats it as untrusted: names and times are checked, nothing in it is run
curl -fsSL --proto "=http,https" --retry 3 --max-time 120 --max-filesize 20000000 http://nycferry.connexionz.net/rtt/public/resource/gtfs.zip -o "$W/f.zip"; unzip -qo "$W/f.zip" -d "$W/ferry"
get https://www.panynj.gov/path/en/schedules-maps.model.json -o "$W/path.json"
get https://gbfs.citibikenyc.com/gbfs/en/station_information.json -o "$W/bikes.json"
mkdir -p "$W/bus"
for b in m b q bx si busco; do get $S3/gtfs_$b.zip -o "$W/b.zip"; unzip -qo "$W/b.zip" -d "$W/bus/$b"; done
get 'https://data.ny.gov/resource/39hk-dx4f.json?$limit=1000' -o "$W/stations.json"
get 'https://data.ny.gov/resource/i9wp-a4ja.json?$limit=5000' -o "$W/entrances.json"
get 'https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fnyct_ene_equipments.json' -o "$W/nyct_ene_equipments.json"
get -G 'https://data.ny.gov/resource/6yjv-fk7g.json' --data-urlencode "\$where=amenity_type='PUBLIC_RESTROOM'" --data-urlencode '$limit=5000' -o "$W/amen.json"
get 'https://data.cityofnewyork.us/resource/i7jb-7jku.json?$limit=5000' -o "$W/wc.json"
for f in osm streets lifts extras counties pg; do gunzip -c raw/$f.json.gz > "$W/$f.json"; done
python3 build/region.py "$W" "$W/region.json" "$W/bus.json" "$W/w"
python3 build/rail.py "$W" "$W/rail.json" "$W/bk.json"
python3 build/build.py "$W" "$W/data.json"
# refuse a broken or half-empty build and keep the last good files
python3 - "$W" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]+'/data.json'));b=json.load(open(sys.argv[1]+'/bus.json'))
assert len(d['S'])>880 and len(d['P'])>5000 and len(d['E'])>1900 and len(d['L'])>600 and len(b['S'])>11000 and len(b['P'])>550,'build looks incomplete'
PY
mv "$W/data.json" app/data.json; mv "$W/bus.json" app/bus.json; mv "$W/bk.json" app/bikes.json; rm -rf app/njt; mv "$W/w" app/njt
