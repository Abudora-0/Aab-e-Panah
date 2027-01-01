<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="frontend/assets/logo-dark.png">
    <img src="frontend/assets/logo-full.png" alt="Aab-e-Panah logo" width="360">
  </picture>
</p>

<h1 align="center">Aab-e-Panah</h1>

<p align="center">
  Flood help for the public, and an operations room for the people running the relief.<br>
  Data Structures and Algorithms term project, UET Lahore, Fall 2026.
</p>

<p align="center">
  <a href="https://aab-e-panah.vercel.app"><img src="https://img.shields.io/badge/live%20demo-aab--e--panah.vercel.app-0B3C5D?style=for-the-badge&logo=vercel&logoColor=white" alt="Live demo"></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Flask-backend-000000?logo=flask&logoColor=white" alt="Flask">
  <img src="https://img.shields.io/badge/MySQL-database-4479A1?logo=mysql&logoColor=white" alt="MySQL">
  <img src="https://img.shields.io/badge/TiDB%20Cloud-hosted%20DB-E30C34?logo=tidb&logoColor=white" alt="TiDB Cloud">
  <img src="https://img.shields.io/badge/JavaScript-vanilla-F7DF1E?logo=javascript&logoColor=black" alt="JavaScript">
  <img src="https://img.shields.io/badge/Leaflet-1.9-199900?logo=leaflet&logoColor=white" alt="Leaflet">
  <img src="https://img.shields.io/badge/OpenStreetMap-map%20data-7EBC6F?logo=openstreetmap&logoColor=white" alt="OpenStreetMap">
  <img src="https://img.shields.io/badge/GSAP-3.15-88CE02?logo=greensock&logoColor=black" alt="GSAP">
  <img src="https://img.shields.io/badge/Vercel-deployed-000000?logo=vercel&logoColor=white" alt="Vercel">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/course-Data%20Structures%20and%20Algorithms-1B7F9E" alt="Course">
  <img src="https://img.shields.io/badge/tests-20%20scripts-2E7D32" alt="Tests">
  <img src="https://img.shields.io/badge/SDG-1%20%7C%203%20%7C%2011%20%7C%2013-F2A33A" alt="Sustainable Development Goals">
</p>

<p align="center">
  <img src="https://skillicons.dev/icons?i=python,flask,mysql,js,html,css,vercel" alt="Tech stack icons">
</p>

## About

Aab-e-Panah (آبِ پناہ, roughly "shelter from the water") is a web app for coordinating flood relief in Pakistan. It has two sides:

- **The public page** needs no account. Anyone can see flooded areas and blocked roads on a real map, get a safe route to the nearest camp with room, and report flooding.
- **The operations room** is for signed-in admins. They check public reports, register camps, serve aid requests, issue supplies and block or reopen roads.

We built it for our DSA course, so the data structures are written by hand instead of coming from a library. The queue, stack, linked list, min heap, area tree and road graph live in `backend/structures/`, and each one drives a real part of the app. MySQL stores the data, and the app loads it into these structures when it needs them.

![The public page with a safe route on the map](docs/images/public.png)

![The area tree and flood map in the operations room](docs/images/overview.png)

## Live demo

The app runs on Vercel at **https://aab-e-panah.vercel.app**, backed by a free TiDB Cloud database that speaks the MySQL protocol. The public page is open to everyone. The operations room needs an admin account.

## What it does

On the public page:

| Section | What people can do |
| --- | --- |
| Find a safe camp | Pick an area or share a location, and get the shortest route over open roads from there to the nearest camp with room |
| Flood map | See flooded areas in red, watched areas in amber and clear ones in green, plus blocked roads and camps |
| Report flooding | Report a flooded area, a blocked road or people who need help |
| Follow my report | Check what happened to a report with its code |

In the operations room:

| Section | What admins can do |
| --- | --- |
| At a glance | Live counts of camps, sheltered people, free places, waiting requests, flooded roads and cut off areas |
| Reports to check | Confirm or reject public reports, most dangerous and best supported first |
| Relief camps | Register camps, sort them by name, capacity or free space, and search by name or minimum free places |
| Area tree | Follow the red branches from Pakistan down to the flooded tehsil, next to a map of the same areas |
| Road network | Block and reopen roads, compare the fewest-roads route with the shortest one, and list cut off areas |
| Aid request queue | Take aid calls in arrival order, see whether each came from the public page or was typed in, and view them ranked by severity without changing who is served next |
| Supply chain | Receive stock batches per camp, issue them soonest-expiry first, never issue expired stock, and see which camps are running short |
| Evacuee register | Record arrivals and departures, with camp capacity checks |
| Undo stack | Undo the latest camp, supply, area or road change |
| Black box recorder | Filter and read the audit log, with the name of the admin behind each action |
| Account | Change the password or make a new recovery code |

Signing in lasts until the browser closes, or 30 days with "Keep me signed in". A forgotten password is reset on the sign in page with the recovery code, and changing a password signs out every other device.

There is also a night theme, and the layout works on phones.

## How reports are checked

People in a flood should not have to remember a password, so reporting needs no account. False reports are handled in other ways:

1. Nothing a member of the public sends goes live by itself. An admin confirms or rejects it.
2. Each report gets a score from 0 to 100, with the reasons shown to the admin. Other people reporting the same place, a phone location near it, a phone number and past flooding in that district raise the score. A phone far from the place, or earlier false reports from the same source, lower it. The score only advises, the admin decides.
3. A min heap puts the most severe and best supported report first.
4. One connection can send 10 reports in 10 minutes, and repeats of the same report return the first code.

A confirmed call for help joins the aid request queue, a confirmed road report blocks the road, and a confirmed flood turns the area red until an admin closes it. A camp inside a flooded area is never offered as a safe camp, and closing the last report on a blocked road opens it again. The app stores a keyed hash of the sender's address, never the address itself, and rounds a shared location to about one kilometre.

## Where the data comes from

| Data | Source | Licence |
| --- | --- | --- |
| Provinces, districts and tehsils | [Pakistan administrative boundaries](https://data.humdata.org/dataset/cod-ab-pak), OCHA and WFP on HDX | CC BY-IGO |
| People exposed to floods, August 2025 to December 2026 | [FAO EVE flood exposure](https://data.humdata.org/dataset/fao-eve-flood-exposure) on HDX | CC BY 4.0 |
| Road distances and shapes | [OSRM](https://project-osrm.org) on [OpenStreetMap](https://www.openstreetmap.org/copyright) data | ODbL |
| Map background | [OpenStreetMap](https://www.openstreetmap.org/copyright) tiles | ODbL |

`scripts/build_flood_data.py` turns these into CSV files in `backend/database/data/`. It takes the five districts with the most people exposed in each of four provinces: 20 districts, 88 tehsils and 129 roads. FAO's numbers are satellite estimates that were not checked on the ground.

The files that start with `demo_` are made up: camps, supplies, aid requests, blocked roads and a few public reports. They exist so a fresh install has something to show. Admins replace them through the app.

## How rations are tracked

Nobody has to report that a camp has run out. The app compares the stock that is still in date with the number of people in each camp, and lists a camp when it has under 3 days of water or food, or medicine that does not cover everyone. A min heap puts the emptiest camp first. The planning figures are one litre of water or one meal for a third of a day per person, and they live with the item list in `backend/database/data/supply_items.csv`. They are assumptions for the demo, not a relief standard.

## Data structures and algorithms

| Structure or algorithm | Where it is used | File |
| --- | --- | --- |
| Queue (linked nodes) | Aid requests are served first come, first served, and a sliding window limits reports and failed sign ins | `backend/structures/simple_queue.py` |
| Stack | Undo always reverses the newest action first | `backend/structures/stack.py` |
| Singly linked list | Supply batches stay ordered by expiry date | `backend/structures/linked_list.py` |
| General tree | Country, province, district and tehsil hierarchy. Flood status climbs from each child to its parent | `backend/structures/area_tree.py` |
| Graph (adjacency list) | Two-way tehsil roads with distance and flood status | `backend/structures/road_graph.py` |
| Min heap | Priority queue inside Dijkstra, the order in which reports are checked, and the order of camps running short | `backend/structures/min_heap.py` |
| Merge sort and quick sort | Camp sorting (merge sort is stable, quick sort is not). Merge sort also ranks districts by flood exposure | `backend/algorithms/sorting.py` |
| Counting sort | Ranking requests by severity 1 to 5 | `backend/algorithms/sorting.py` |
| Binary search | Finding a camp by name or by free places | `backend/algorithms/searching.py` |
| Breadth first search | Route with the fewest roads, and cut off areas | `backend/algorithms/graph_search.py` |
| Dijkstra | Route with the shortest distance in km | `backend/algorithms/graph_search.py` |
| Prim's algorithm | Picks the roads that connect every tehsil when the data is built | `scripts/build_flood_data.py` |
| Douglas-Peucker and haversine | Shorter road lines for the map, and the distance between a phone and a reported place | `backend/algorithms/geometry.py` |
| Bubble and insertion sort | Baselines for the sorting benchmark | `backend/algorithms/slow_sorts.py` |

`scripts/sort_benchmark.py` times the slow sorts against merge sort and quick sort on random data.

## Tech stack

- Frontend: HTML, CSS and plain JavaScript, with Leaflet for the maps, GSAP and ScrollTrigger for motion, a Lucide SVG sprite for icons, and self-hosted Bricolage Grotesque, Instrument Sans and JetBrains Mono fonts. Every library is served from `frontend/vendor/`. Only the map background loads from OpenStreetMap.
- Backend: Python and Flask, organised into models, repositories, services and routes.
- Database: MySQL locally, TiDB Cloud in production.
- Hosting: Vercel, which runs the Flask app as a Python function.

## Project layout

```text
backend/
  algorithms/      sorting, searching and graph search
  structures/      queue, stack, linked list, min heap, area tree, road graph
  database/        schema.sql, data/, setup_db.py and repositories
  services/        camp, request, supply, area, road, report, sign in and undo logic
  routes/          sign in and report routes
  logging_tools/   app logger and audit logger
  app.py           the other routes and the access rules
frontend/          index.html (public), login.html, admin.html, css/, js/, data/, assets/ and vendor/
api/index.py       Vercel entry point
scripts/           sorting benchmark, flood data builder, database upgrade and admin accounts
tests/             test scripts
```

## Running it locally

You need Python 3.12 or newer and a MySQL server.

1. Create and activate a virtual environment, then install the requirements.

   ```powershell
   python -m venv venv
   venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

2. Create the database and a user for it.

   ```sql
   CREATE DATABASE aab_e_panah;
   CREATE USER 'aab_user'@'localhost' IDENTIFIED BY 'choose_a_password';
   GRANT ALL PRIVILEGES ON aab_e_panah.* TO 'aab_user'@'localhost';
   FLUSH PRIVILEGES;
   ```

3. Copy `.env.example` to `.env` and fill in your password. Never commit `.env`. `SECRET_KEY` signs the admin cookie, and this command makes a good one:

   ```powershell
   venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
   ```

4. Load the tables and data. The script asks you to type `YES` because it clears every table except the admin accounts first. To update an older database without losing anything, run `scripts\upgrade_db.py` instead.

   ```powershell
   venv\Scripts\python.exe backend\database\setup_db.py
   ```

5. Create an admin. The script asks for a username and a password, then prints a recovery code. Write it down, it is shown only once.

   ```powershell
   venv\Scripts\python.exe scripts\create_admin.py
   ```

6. Start the app and open http://localhost:5000. The public page is `/`, and admins sign in at `/login`. The map background needs an internet connection, everything else runs on your computer.

   ```powershell
   venv\Scripts\flask.exe --app backend.app run --debug
   ```

## Tests

Each file in `tests/` is a plain script that prints a PASS or FAIL line for every check. The database tests need MySQL running with the data loaded. To run them all:

```powershell
Get-ChildItem tests\test_*.py | ForEach-Object { venv\Scripts\python.exe $_.FullName }
```

## Deploying your own copy

1. Import the repository into Vercel. It detects Flask and uses `api/index.py`.
2. Create a free Serverless cluster on [TiDB Cloud](https://tidbcloud.com) and a database named `aab_e_panah`.
3. Add these environment variables to the Vercel project: `DB_HOST`, `DB_PORT` (4000 for TiDB), `DB_USER`, `DB_PASSWORD`, `DB_NAME`, and `DB_SSL_CA=/etc/pki/tls/certs/ca-bundle.crt` so the connection is verified over TLS. Add a long random `SECRET_KEY` too, or nobody can sign in.
4. Point a local `.env` at the cloud database, then run `setup_db.py` once to load the data and `create_admin.py` to make your admin account. After pulling a newer version, run `upgrade_db.py` against it.

Vercel functions can only write to `/tmp`, so the app logs go there when it runs on Vercel. Two things work differently online than on your own machine. The audit log and the undo history live with one running instance, and Vercel starts a fresh one after a quiet spell. That empties both lists, but the database keeps every camp, request and supply batch.

## Team

- Abdullah Akbar
- Sarim Sajjad

Instructor: Ma'am Muqaddas, University of Engineering and Technology, Lahore.

The project supports UN Sustainable Development Goals 1 (No poverty), 3 (Good health), 11 (Sustainable cities) and 13 (Climate action).
