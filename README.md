# Night Shift Handover
DGP1.eyJ2IjoxLCJyIjoiMjQxMjU4IiwibiI6Ik5hdGhhbiByYWp1IGRtZWxsbyIsInMiOjE3OTcyMjcyMDg0NDUsImEiOnsiYTEiOiIyNzMwNTEiLCJhMiI6IjY2NDI3Ljk2IiwiYTMiOiIyNCIsImE0IjoiNDIuMDUiLCJhNSI6Ik1IOTg4Ny0xLE1IMzc4MS0zLE1IMTkwMC0xLE1IOTMxNC0yIiwiYTYiOiI2NjQ0MC41MyIsImE3IjoiMjAifSwidCI6eyJhMSI6WzM0MDkxMzYsMzQwOTEzNl0sImEyIjpbMzQ4MTI0OCwzNDgxMjQ4XSwiYTMiOlszODk3MDMyLDM4OTcwMzJdLCJhNCI6WzM5MjgwNDYsMzkyODA0Nl0sImE1IjpbNDE5MjI2OSw0MTkyMjY5XSwiYTYiOls1OTk5MzMwLDU5OTkzMzBdLCJhNyI6WzYxOTQyNzUsNjE5NDQ5NV19LCJjciI6NTYwNzg0OSwiZyI6ODYwOTY1MH0.1oohrqz
## Run
Put kpi_5min.csv, cells.csv and maintenance.csv in data/ (not committed).

    pip install -r requirements.txt
    python backend/pipeline.py --workers 4
    python backend/calculate.py
    python backend/app.py

Open http://127.0.0.1:5000. Tests: python -m unittest discover -s tests

## Data findings
- 278,603 rows, 273,051 unique (cell_id, ts); highest ingest_seq kept.
- Rows arrive up to 115 minutes late.
- CHARLIE reports prb_util as 0-1, other vendors 0-100; CHARLIE is multiplied by 100.

## Assumptions
- An incident needs 3 down readings in a row.
- A missing record breaks a down run. Touching incidents stay separate.
- Sleeping: available, under 1% of same time on day 1 (at least 1 MB), 30+ minutes.

## Benchmark (rows/s)
1 worker: 24.32 s (11,457). 4 workers: 9.11 s (30,594).

## Limitations
- One process reads the CSV. The data has no coordinates, so the map is a cluster grid.
