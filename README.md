<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="frontend/assets/logo-dark.png">
    <img src="frontend/assets/logo-full.png" alt="Aab-e-Panah logo" width="360">
  </picture>
</p>

<h1 align="center">Aab-e-Panah</h1>

<p align="center">
  A flood relief operations room for camps, roads, aid requests and supplies.<br>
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
  <img src="https://img.shields.io/badge/GSAP-3.15-88CE02?logo=greensock&logoColor=black" alt="GSAP">
  <img src="https://img.shields.io/badge/Vercel-deployed-000000?logo=vercel&logoColor=white" alt="Vercel">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/course-Data%20Structures%20and%20Algorithms-1B7F9E" alt="Course">
  <img src="https://img.shields.io/badge/tests-17%20scripts-2E7D32" alt="Tests">
  <img src="https://img.shields.io/badge/SDG-1%20%7C%203%20%7C%2011%20%7C%2013-F2A33A" alt="Sustainable Development Goals">
</p>

<p align="center">
  <img src="https://skillicons.dev/icons?i=python,flask,mysql,js,html,css,vercel" alt="Tech stack icons">
</p>

## About

Aab-e-Panah (آبِ پناہ, roughly "shelter from the water") is a web app for coordinating flood relief in Pakistan. One screen lets a relief officer register camps, track how full they are, queue aid calls, manage supply batches, mark flooded roads and find a safe route to the nearest camp that still has room.

We built it for our DSA course, so the data structures are written by hand instead of coming from a library. The queue, stack, linked list, min heap, area tree and road graph each live in `backend/structures/`, and each one drives a real part of the app. MySQL stores the data, and the app loads it into these structures when it needs them.

![Aab-e-Panah overview screen](docs/images/overview.png)

## Live demo

The app runs on Vercel at **https://aab-e-panah.vercel.app**, backed by a free TiDB Cloud database that speaks the MySQL protocol. It holds the same sample data as a local install, so feel free to add camps, block roads and serve requests.

## What it does

| Section | What you can do |
| --- | --- |
| At a glance | Live counts of camps, sheltered people, free places, waiting requests, flooded roads and cut off areas |
| Relief camps | Register camps, sort them by name, capacity or free space, and search by name or minimum free places |
| Area tree | Browse Pakistan by province, district and tehsil, with occupancy totals, ranked child areas and breadcrumbs |
| Road network | Block and reopen roads, compare the fewest-roads route with the shortest-distance route, find the nearest camp with room, and list cut off areas |
| Aid request queue | Take aid calls in arrival order and view them ranked by severity without changing who is served next |
| Supply chain | Receive stock batches per camp and issue them soonest-expiry first |
| Evacuee register | Record arrivals and departures, with camp capacity checks |
| Undo stack | Undo the latest camp, supply, area or road change |
| Black box recorder | Filter and read the audit log of every action |

There is also a night theme, and the layout works on phones.

## Data structures and algorithms

| Structure or algorithm | Where it is used | File |
| --- | --- | --- |
| Queue (linked nodes) | Aid requests are served first come, first served | `backend/structures/simple_queue.py` |
| Stack | Undo always reverses the newest action first | `backend/structures/stack.py` |
| Singly linked list | Supply batches stay ordered by expiry date | `backend/structures/linked_list.py` |
| General tree | Country, province, district and tehsil hierarchy | `backend/structures/area_tree.py` |
| Graph (adjacency list) | Two-way tehsil roads with distance and flood status | `backend/structures/road_graph.py` |
| Min heap | Priority queue inside Dijkstra | `backend/structures/min_heap.py` |
| Merge sort and quick sort | Camp sorting (merge sort is stable, quick sort is not) | `backend/algorithms/sorting.py` |
| Counting sort | Ranking requests by severity 1 to 5 | `backend/algorithms/sorting.py` |
| Binary search | Finding a camp by name or by free places | `backend/algorithms/searching.py` |
| Breadth first search | Route with the fewest roads, and cut off areas | `backend/algorithms/graph_search.py` |
| Dijkstra | Route with the shortest distance in km | `backend/algorithms/graph_search.py` |
| Bubble and insertion sort | Baselines for the sorting benchmark | `backend/algorithms/slow_sorts.py` |

`scripts/sort_benchmark.py` times the slow sorts against merge sort and quick sort on random data.

## Tech stack

- Frontend: HTML, CSS and plain JavaScript, with GSAP and ScrollTrigger for motion, a Lucide SVG sprite for icons, and self-hosted Bricolage Grotesque, Instrument Sans and JetBrains Mono fonts. Everything is served from `frontend/vendor/`, so the page needs no CDN.
- Backend: Python and Flask, organised into models, repositories, services and routes.
- Database: MySQL locally, TiDB Cloud in production.
- Hosting: Vercel, which runs the Flask app as a Python function.

## Project layout

```text
backend/
  algorithms/      sorting, searching and graph search
  structures/      queue, stack, linked list, min heap, area tree, road graph
  database/        schema.sql, sample_data.sql, setup_db.py and repositories
  services/        camp, request, supply, area, road and undo logic
  logging_tools/   app logger and audit logger
  app.py           Flask routes and the JSON API
frontend/          index.html, css/, js/, assets/ and vendor/
api/index.py       Vercel entry point
scripts/           sorting benchmark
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

3. Copy `.env.example` to `.env` and fill in your password. Never commit `.env`.

4. Load the tables and sample data. The script asks you to type `YES` because it clears every table first.

   ```powershell
   venv\Scripts\python.exe backend\database\setup_db.py
   ```

5. Start the app and open the address Flask prints.

   ```powershell
   venv\Scripts\flask.exe --app backend.app run --debug
   ```

## Tests

Each file in `tests/` is a plain script that prints a PASS or FAIL line for every check. The database tests need MySQL running with the sample data loaded. To run them all:

```powershell
Get-ChildItem tests\test_*.py | ForEach-Object { venv\Scripts\python.exe $_.FullName }
```

## Deploying your own copy

1. Import the repository into Vercel. It detects Flask and uses `api/index.py`.
2. Create a free Serverless cluster on [TiDB Cloud](https://tidbcloud.com) and a database named `aab_e_panah`.
3. Add these environment variables to the Vercel project: `DB_HOST`, `DB_PORT` (4000 for TiDB), `DB_USER`, `DB_PASSWORD`, `DB_NAME`, and `DB_SSL_CA=/etc/pki/tls/certs/ca-bundle.crt` so the connection is verified over TLS.
4. Point a local `.env` at the cloud database and run `setup_db.py` once to load the sample data.

Vercel functions can only write to `/tmp`, so the app logs go there when it runs on Vercel. Two things work differently online than on your own machine. The audit log and the undo history live with one running instance, and Vercel starts a fresh one after a quiet spell. That empties both lists, but the database keeps every camp, request and supply batch.

## Team

- Abdullah Akbar
- Sarim Sajjad

Instructor: Sir Samyan Wahla, University of Engineering and Technology, Lahore.

The project supports UN Sustainable Development Goals 1 (No poverty), 3 (Good health), 11 (Sustainable cities) and 13 (Climate action).
