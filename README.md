# Summetry

[Play the 5×5 puzzle in your browser](https://summetry-5x5-k6c3becbtopf5vwcshwmju.streamlit.app)

Fill the empty squares with digits **1 to 9**. Every row, every column and both long diagonals must add up to the same number. Digits can repeat.

**Try one row.** Suppose the target is 17 and a row reads `1  1  3  ?  7`. The visible digits add up to 12, so the missing number is **5**. That same 5 also helps you solve its column.

## Play your first board

1. Open the demo, enter a nickname and select **Continue**. If Streamlit says the app is asleep, select **Yes, get this app back up!** and wait for the name box.
2. Select a dot on the board, then choose a digit. Look for a line with just one empty square.
3. Select **Check** when the grid is full. **Show answer** reveals the solution, and **New puzzle** loads another board.

## How the puzzle works

A 5×5 board has **12 sums** to check. There are five rows, five columns and two diagonals. The generator starts with a complete grid that satisfies all 12 rules. It then hides one number at a time and asks a solver to look for a second solution. If the solver finds one, the generator puts that number back. This keeps the puzzle solvable with just one answer.

| Start here | What the code does |
| --- | --- |
| [Puzzle generator](scripts/generate_boards.py) | Builds grids and checks for a unique answer with Google OR-Tools. |
| [Streamlit demo](backend/summetry-UI.py) | Displays the board, checks all 12 sums and lets you reveal the answer. |
| [FastAPI backend](backend/app.py) | Serves puzzles and checks submitted answers for the separate web game. |
| [Svelte game](frontend/src/lib/components/SummetryGame.svelte) | Handles input, practice games and daily progress in the web game. |

## Run the demo locally

With Git and Python installed, run these commands in a macOS or Linux terminal.

```bash
git clone https://github.com/kesava-bobbili/summetry-5x5.git
cd summetry-5x5
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run summetry-UI.py
```

Open [localhost:8501](http://localhost:8501) if your browser does not open automatically. The Streamlit demo runs on its own.

## Developer guide

The repository also includes a SvelteKit game and a FastAPI server. Expand the sections below for that version.

<details>
<summary><strong>Web game features and setup</strong></summary>

### Key Features

| Feature | Description |
|---|---|
| **Daily Mode** | The server chooses a puzzle based on the day of the year. |
| **Past Games** | Replay any previous daily puzzle using the date navigator (`◀ / ▶` arrows). |
| **Practice Mode** | Play a board chosen at random from the stored puzzles. |
| **Variables Mode** | Cells can hold algebraic formulas (e.g. `x+2`, `y-1`). Changing one variable updates all linked cells in real time. |
| **Live Sum Guides** | As you fill cells, the running partial sum is shown on each row/column/diagonal. |
| **Stats & Streaks** | Win streaks, games played, and solve time tracked per player in `localStorage`. |
| **Share Summary** | Generates a shareable emoji/text result card after winning. |
| **Answer checking** | The board routes send clues. The server compares completed grids with the saved solution. |
| **Rate Limiting** | Backend enforces 60 requests/min per IP to prevent abuse. |

### Start the web game

Install Node.js and npm. From the repository root, run `bash start.sh` to install the dependencies and start both servers. The [game](http://localhost:5173) and [API documentation](http://127.0.0.1:8000/docs) run on different ports.

To start them separately, use the virtual environment from the demo setup. Run the following in the first terminal from the repository root.

```bash
source .venv/bin/activate
cd backend
python -m uvicorn app:app --reload --port 8000
```

In a second terminal, start from the same repository root.

```bash
cd frontend
npm install
npm run dev -- --open
```

</details>

<details>
<summary><strong>Project structure</strong></summary>

```
summetry-5x5/
│
├── README.md
├── summetry-UI.py               # Entry point for the public demo
├── requirements.txt             # Python backend dependencies
├── package.json                 # Root-level npm proxy scripts
├── .env.example                 # Local environment variable template
│
├── backend/
│   ├── app.py                   # FastAPI server — all API routes, solver, validator
│   └── summetry-UI.py           # Streamlit demo
│
├── frontend/
│   ├── src/
│   │   ├── routes/
│   │   │   ├── +page.svelte         # Main game page (Daily / Practice)
│   │   │   ├── solver/+page.svelte  # Standalone CP-SAT solver tool
│   │   │   └── api/                 # SvelteKit server-side proxy routes
│   │   └── lib/
│   │       └── components/
│   │           ├── SummetryGame.svelte   # Core game logic & UI (main component)
│   │           ├── HelpModal.svelte      # "How to play" modal
│   │           ├── StatsModal.svelte     # Player stats modal
│   │           └── ShareSummary.svelte   # Win share card component
│   ├── static/                  # favicon, global icons
│   ├── package.json             # Svelte/Vite dependencies
│   └── vite.config.ts           # Dev proxy: /api → http://localhost:8000
│
├── data/
│   ├── magic_boards2.json       # Base puzzle board database
│   ├── magic_boards_300.json    # Additional board collection
│   └── feedback.json            # Playtester notes (Streamlit UI only)
│
├── scripts/
│   ├── generate_boards.py       # CP-SAT puzzle generator script
│   └── validate_boards.py       # Heuristic difficulty checker
│
├── tests/
│   └── test_backend.py          # Backend unit tests (9 test cases)
│
└── docs/
    └── board_comparison_report.md  # Board comparison report
```

</details>

<details>
<summary><strong>API routes and a worked example</strong></summary>

See the [interactive API documentation](http://127.0.0.1:8000/docs) while the server is running.

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/api/board/daily` | Get today's clues, difficulty, ID and variable groups. |
| GET | `/api/board/date/{year}/{month}/{day}` | Get a past puzzle. Invalid and future dates return 400. |
| GET | `/api/board/random` | Pick a practice board. |
| GET | `/api/board/{board_id}` | Look up a board. Unknown IDs return 404. |
| POST | `/api/board/check` | Check a completed grid against its saved solution. |
| POST | `/api/solver/solve` | Send a 5×5 puzzle with `null` for blanks. The solver returns up to five solutions and search statistics. |

The API allows 60 requests per minute per IP address. Further requests within that window return 429.

### Check a real board

Fetch [the example puzzle](http://127.0.0.1:8000/api/board/9446574b-0355-d74f-29fc-b7bb99fcc93b) to see the first row from the introduction. Send the following JSON to `POST /api/board/check` to verify the completed board.

```json
{
  "board_id": "9446574b-0355-d74f-29fc-b7bb99fcc93b",
  "grid": [
    [1, 1, 3, 5, 7],
    [1, 7, 6, 2, 1],
    [5, 1, 6, 1, 4],
    [9, 1, 1, 2, 4],
    [1, 7, 1, 7, 1]
  ]
}
```

The expected response is `{"correct": true, "magic_sum": 17}`. Changing the 5 in the first row to a 4 makes the answer incorrect.

</details>

<details>
<summary><strong>Generation, difficulty and variables</strong></summary>

### Puzzle Generation (`scripts/generate_boards.py`)

1. Uses **Google OR-Tools CP-SAT** to generate valid 5×5 magic square grids.
2. Each cell is an integer variable with domain `[1, 9]`.
3. Enforces 12 sum constraints.
   - 5 row sums = Magic Sum (M)
   - 5 column sums = M
   - 2 diagonal sums = M
4. Randomly removes cells to create the puzzle (blank cells = challenge).
5. Verifies the remaining clues still produce **exactly one solution**.
6. Stores valid boards as JSON in `data/`.

### Difficulty Heuristic (`calculate_difficulty_human`)

Difficulty is computed using a **cognitive subtraction simulation** that mimics how a human solves the puzzle step by step.

1. Scan all rows, columns, and diagonals.
2. If a line has **four filled cells**, find the missing digit by subtraction.
3. If no such line exists, count one point where the solver got stuck.
4. If stuck, reveal one missing digit from the solution and keep going until the grid is full.

**Scoring formula**
```
score = (−2 × stuck_count) + (2 × initial_4_clue_lines) − (1 × diagonal_clues) − (0.1 × magic_sum)
```

| Score | Difficulty |
|---|---|
| score ≥ −6.0 | **MEDIUM** |
| score < −6.0 | **EASY** |

### Variables Mode (`SummetryGame.svelte`)

- A TypeScript parser evaluates formulas like `x+2` or `y-1`.
- Only digits `0–9`, variables `x`, `y`, `z`, and operators `+`, `−` are permitted.
- Formulas are re-evaluated in real time whenever a variable's value changes.
- Out-of-bounds values (outside `[1–9]`) are rejected with a toast notification.

</details>

<details>
<summary><strong>Running the backend tests</strong></summary>

Activate the Python environment from the demo setup and run these commands from the repository root.

```bash
python -m pip install httpx
python -m unittest discover -s tests -p 'test_backend.py'
```

The [tests](tests/test_backend.py) cover board shape, date handling, invalid IDs, solver output and response headers. They also check that the old solution route is unavailable.

</details>

<details>
<summary><strong>Tech stack and future ideas</strong></summary>

### Tech Stack

| Layer | Technology |
|---|---|
| Frontend | SvelteKit, Svelte 5, Vite, TypeScript |
| Backend | FastAPI, Python, Pydantic |
| Solver | Google OR-Tools (CP-SAT) |
| Live demo | Streamlit |
| Storage | JSON flat files (local) |
| Styling | Vanilla CSS, Google Fonts (Outfit) |

### Future Improvements

| Idea | Why It Matters |
|---|---|
| **User Authentication** | Sync stats and streaks across devices. |
| **Database (SQLite / Supabase)** | Replace flat JSON files for boards and feedback with a proper queryable database. |
| **Admin Dashboard** | A protected web UI to add new boards, review playtester feedback, and publish daily queues. |
| **Symmetry Visualizer** | Highlight which cells are algebraically linked when a variable cell is selected. |
| **Leaderboard** | Let players compare daily solve times. |
| **Mobile App** | Wrap the SvelteKit frontend in Capacitor or Tauri for native iOS/Android distribution. |
| **Accessibility** | Full keyboard navigation, screen reader support, and high-contrast mode. |

</details>
