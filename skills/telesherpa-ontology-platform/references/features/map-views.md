# Karten (map block in a view)

A view can show a map. The map is **configuration, not code**: it lives in
`view_config.map` of an interface. Three things must be right, and all three fail
*silently* if you get them wrong — the map just stays empty.

## Rule 0 — the map must be listed in `elements`

`view_config.elements` decides what the view shows. A fully configured `map` block is
ignored when `"map"` is missing from `elements` — no error, no marker, the table just
runs alone. For map above table:

```json
"elements": ["map", "filter", "table"]
```

## The block

```json
"map": {
  "sql":     "SELECT ... AS udid, ... AS name, ... AS lat, ... AS lng ...",
  "lat":     "lat",
  "lng":     "lng",
  "label":   "registration",
  "popup":   ["model", "radarStatus"],
  "order_by": "o.modified_datetime DESC"
}
```

## Rule 1 — without `sql` the map shows nothing (on purpose)

There is no default query. An empty `map.sql` means: no markers, count 0.
Since 08.12.2026 the endpoint says so instead of staying silent:

```json
{"result":"OK","markers":[],"count":0,"hint":"view_config.map.sql fehlt — ..."}
```

Saving a view whose `map` has no `sql` now returns a `warnungen` array in the
response. Read it — it is not noise.

## Rule 2 — the SQL must return these column names

| Column | Meaning | Required |
|---|---|---|
| `udid` | object udid (binary or hex) | yes |
| `lat` | latitude as **number** | yes |
| `lng` | longitude as **number** | yes |
| `name` | marker label (fallback: udid) | recommended |
| `scope_name` | shown as the object's scope | optional |
| `pin_url` | icon per marker | optional |

The renderer reads `$row->lat` and `$row->lng` literally. Naming the columns
`latitude` / `longitude` gives `Undefined property: stdClass::$lat` → HTTP 500.

For the bounding box to work, the **latitude property must be joined under the
alias `pl`** and the longitude property under `pn` — that is what `{bbox}` expands to:

```sql
JOIN onto_properties pl ON pl.object_udid = o.udid AND pl.`key` = 'latitude'
JOIN onto_properties pn ON pn.object_udid = o.udid AND pn.`key` = 'longitude'
```

## Rule 3 — the SQL must contain `{scope_where}`

It is a form check, not decoration. Without the placeholder the query is not
executed at all (fail-closed) and the response is count 0 with a hint.
`{scope_where}` is the **read** scope set of the caller — the owner of a scope is
not automatically a reader of it. If a view must show exactly one scope, write it
yourself and keep the placeholder as a comment:

```sql
... WHERE o.status = 'active' AND o.scope_id = 92
      AND 'x' = 'x' /* {scope_where} */
      {filter_where} {bbox}
```

## Objects without coordinates: join the reference object

Many objects have no position of their own — a vehicle knows the airport it was
last seen at, not its coordinates. Do not store a copy: join the reference object
in the map SQL.

```sql
SELECT o.udid AS udid,
       MAX(pr.value) AS name,
       MAX(pr.value) AS registration,
       MAX(pl.value_float) AS lat,
       MAX(pn.value_float) AS lng,
       MAX(site.name) AS scope_name
  FROM onto_objects o
  JOIN onto_properties pr ON pr.object_udid = o.udid AND pr.`key` = 'registration'
  JOIN onto_properties pa ON pa.object_udid = o.udid AND pa.`key` = 'lastAirport'
  JOIN onto_properties si ON si.`key` = 'icao' AND si.value = pa.value
  JOIN onto_objects site ON site.udid = si.object_udid AND site.status = 'active'
  JOIN onto_properties pl ON pl.object_udid = site.udid AND pl.`key` = 'latitude'  AND pl.value_float IS NOT NULL
  JOIN onto_properties pn ON pn.object_udid = site.udid AND pn.`key` = 'longitude' AND pn.value_float IS NOT NULL
 WHERE o.status = 'active'
   AND 'x' = 'x' /* {scope_where} */
   {filter_where} {bbox}
 GROUP BY o.udid
```

`GROUP BY` + `MAX()` because a join over `onto_properties` multiplies rows. Use
`MAX()`, not `ANY_VALUE()` (not available on every MariaDB).

## Popup fields must be columns

`popup` lists **column names the query returns** — not field labels, not property
keys you forgot to select. Since 08.12.2026 the endpoint reports the difference:

```json
{"warnung":"Diese popup-Felder liefert die Abfrage nicht: betreiber"}
```

## Calling the endpoint

```bash
POST /de/ontouser/interface/map_markers?format=json
     {"name": "<interface name>", "bbox": "-180,-90,180,90", "limit": 2000}
```

`bbox` accepts a comma string or an array. A world bbox is the regression test:
with a small viewport, `count: 0` may simply mean "nothing there".

## Checklist

1. `map.sql` present, contains `{scope_where}`, `{filter_where}`, `{bbox}`.
2. `pl` / `pn` aliases for latitude / longitude.
3. Output columns `udid`, `lat`, `lng` (+ `name`).
4. Every `popup` entry is a selected column.
5. World bbox returns `count > 0`; a deliberately empty bbox returns 0.
