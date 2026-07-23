# Summetry — 5×5 Magic Sum Logic Puzzle

> A daily logic puzzle game where players fill a 5×5 grid so that every row, column, and diagonal sums to the same **Magic Number**. Built with a **SvelteKit** frontend and a **FastAPI** backend powered by Google OR-Tools.

---

## 1. What It Does

**Summetry** is a web-based puzzle game inspired by Wordle and KenKen. Each puzzle presents a 5×5 grid with some cells pre-filled. Players must fill in the remaining blank cells using digits **1–9** such that every row, every column, and both main diagonals all share the same sum — the **Magic Sum**.

### Key Features

| Feature | Description |
|---|---|
| **Daily Mode** | One curated puzzle per day, tied to a specific date. Same puzzle for all players worldwide. |
| **Past Games** | Replay any previous daily puzzle using the date navigator (`◀ / ▶` arrows). |
| **Practice Mode** | Unlimited randomly generated boards — no pressure, no streaks. |
| **Variables Mode** | Cells can hold algebraic formulas (e.g. `x+2`, `y-1`). Changing one variable updates all linked cells in real time. |
| **Live Sum Guides** | As you fill cells, the running partial sum is shown on each row/column/diagonal. |
| **Stats & Streaks** | Win streaks, games played, and solve time tracked per player in `localStorage`. |
| **Share Summary** | Generates a shareable emoji/text result card after winning. |
| **Anti-Cheat** | Solutions are **never sent to the browser**. Verification is strictly server-side. |
| **Rate Limiting** | Backend enforces 60 requests/min per IP to prevent abuse. |

---

## 2. How to Run It

### Prerequisites

- Python **3.9+**
- Node.js **18+**
- pip

### Step 1 — Clone the repo

```bash
git clone <your-repo-url>
cd summetry-5x5
```

### Step 2 — Set up environment variables

```bash
cp .env.example .env
# Edit .env if needed — defaults work for local development
```

### Step 3 — 1-Click Start (Recommended)

Run the included start script to automatically configure the virtual environment, install all dependencies, and boot both servers concurrently:

```bash
./start.sh
```

> The game will open automatically at **http://localhost:5173**.
> Backend interactive docs are available at **http://127.0.0.1:8000/docs**.

---

### Alternative: Manual Start

If you prefer to run the servers separately:

**1. Backend (Terminal 1)**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd backend
uvicorn app:app --reload --port 8000
```

**2. Frontend (Terminal 2)**
```bash
cd frontend
npm install
npm run dev -- --open
```

> The game will open automatically at: **http://localhost:5173**

### Step 5 — (Optional) Run the Streamlit Playtester UI

```bash
# From project root
streamlit run backend/summetry-UI.py
```

> Used internally by the team for playtesting and rating board difficulty.

---

## 3. Project Structure

```
summetry-5x5/
│
├── README.md                    # ← You are here
├── requirements.txt             # Python backend dependencies
├── package.json                 # Root-level npm proxy scripts
├── .env.example                 # Local environment variable template
│
├── backend/
│   ├── app.py                   # FastAPI server — all API routes, solver, validator
│   └── summetry-UI.py           # Streamlit playtester UI (internal tool)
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
│   ├── magic_boards_300.json    # 300-board daily puzzle queue
│   └── feedback.json            # Playtester notes (Streamlit UI only)
│
├── scripts/
│   ├── generate_boards.py       # CP-SAT puzzle generator script
│   └── validate_boards.py       # Heuristic difficulty checker
│
├── tests/
│   └── test_backend.py          # Backend unit tests (6 test cases)
│
└── docs/
    └── rules.md                 # Official game rules document
```

---

## 4. API Endpoints

All API routes are served from `http://localhost:8000`. Interactive docs: `/docs`.

> **Security note:** The `/solution` endpoint returns the answer. In production, protect this behind authentication or remove it entirely.

---

### `GET /api/board/daily`
Returns today's curated daily puzzle (clues only — no solution).

**Response:**
```json
{
  "board_id": "e6a8b51b-0c08-4a1a-c4b1-ba2af8c1b352",
  "difficulty": "Easy",
  "puzzle": [
    [null, 1, null, 2, 3],
    [1, null, 4, null, 5],
    [null, 2, 5, 1, null],
    [7, 1, null, 1, null],
    [null, null, 1, null, null]
  ],
  "variables": {}
}
```

---

### `GET /api/board/date/{year}/{month}/{day}`
Returns the daily puzzle for a specific past date. Rejects future dates with `400`.

**Example:** `GET /api/board/date/2026/7/20`

**Response:** Same shape as `/api/board/daily`, plus:
```json
{
  "date": "2026-07-20",
  "day_of_year": 201
}
```

---

### `GET /api/board/random`
Returns a randomly selected board for Practice Mode.

**Response:** Same shape as `/api/board/daily`.

---

### `GET /api/board/{board_id}`
Fetches a specific board by its UUID.

**Response:** Same shape as `/api/board/daily`.

**Errors:**
- `404` — Board ID not found.

---

### `GET /api/board/{board_id}/solution`
Returns the full solution matrix for a board.

**Response:**
```json
{
  "solution": [
    [2, 1, 8, 4, 3],
    [1, 9, 4, 6, 5],
    [7, 2, 5, 1, 3],
    [7, 1, 2, 1, 4],
    [1, 5, 1, 6, 3]
  ]
}
```

---

### `POST /api/board/check`
Verifies a player's completed grid against the server-side solution.

**Request body:**
```json
{
  "board_id": "e6a8b51b-0c08-4a1a-c4b1-ba2af8c1b352",
  "grid": [
    [2, 1, 8, 4, 3],
    [1, 9, 4, 6, 5],
    [7, 2, 5, 1, 3],
    [7, 1, 2, 1, 4],
    [1, 5, 1, 6, 3]
  ]
}
```

**Response (correct):**
```json
{ "correct": true, "magic_sum": 18 }
```

**Response (wrong):**
```json
{ "correct": false, "message": "Values do not match solution" }
```

---

### `POST /api/solver/solve`
Runs the CP-SAT constraint solver on a custom puzzle layout. Used by the Solver tool page.

**Request body:**
```json
{
  "puzzle": [
    [null, 1, null, 2, null],
    [null, null, 4, null, null],
    [null, 2, null, 1, null],
    [null, null, null, null, null],
    [null, null, 1, null, null]
  ]
}
```

**Response:**
```json
{
  "solutions_count": 1,
  "solutions": [[[2, 1, 8, 4, 3], ...]],
  "branches": 12,
  "conflicts": 0,
  "elapsed_ms": 4.2,
  "human_difficulty": "EASY"
}
```

---

### Rate Limiting

All endpoints enforce **60 requests per minute per IP**. Exceeding this returns:
```json
{ "detail": "Too many requests. Please try again later." }
```
HTTP status: `429 Too Many Requests`

---

## 5. Board & Model Logic

### Puzzle Generation (`scripts/generate_boards.py`)

1. Uses **Google OR-Tools CP-SAT** to generate valid 5×5 magic square grids.
2. Each cell is an integer variable with domain `[1, 9]`.
3. Enforces 12 sum constraints:
   - 5 row sums = Magic Sum (M)
   - 5 column sums = M
   - 2 diagonal sums = M
4. Randomly removes cells to create the puzzle (blank cells = challenge).
5. Verifies the remaining clues still produce **exactly one unique solution**.
6. Stores valid boards as JSON in `data/`.

### Solution Verification (`backend/app.py → check_solution`)

- The user's completed grid is sent to `POST /api/board/check`.
- The backend compares **every cell** against the stored server-side solution.
- No solution data is ever sent to the browser. The frontend only receives `correct: true/false`.

### Difficulty Heuristic (`calculate_difficulty_human`)

Difficulty is computed using a **cognitive subtraction simulation** that mimics how a human solves the puzzle step by step:

1. Scan all rows, columns, and diagonals.
2. If a line has **exactly 4 filled cells**, fill in the missing one (trivial step).
3. If **no** such line exists, the solver is "stuck" — this increments a deadlock counter.
4. Repeat until the board is solved or fully stuck.

**Scoring formula:**
```
score = (−2 × stuck_count) + (2 × initial_4_clue_lines) − (1 × diagonal_clues) − (0.1 × magic_sum)
```

| Score | Difficulty |
|---|---|
| score ≥ −6.0 | **MEDIUM** |
| score < −6.0 | **EASY** |

### Variables Mode (`SummetryGame.svelte`)

- A safe algebraic expression parser in JavaScript evaluates formulas like `x+2` or `y-1`.
- Only digits `0–9`, variables `x`, `y`, `z`, and operators `+`, `−` are permitted.
- Formulas are re-evaluated in real time whenever a variable's value changes.
- Out-of-bounds values (outside `[1–9]`) are rejected with a toast notification.

---

## 6. Future Improvements

| Idea | Why It Matters |
|---|---|
| **User Authentication** | Tie stats and streaks to an account rather than `localStorage`, so progress syncs across devices. |
| **Database (SQLite / Supabase)** | Replace flat JSON files for boards and feedback with a proper queryable database. |
| **Admin Dashboard** | A protected web UI to add new boards, review playtester feedback, and publish daily queues. |
| **Symmetry Visualizer** | Highlight which cells are algebraically linked when a variable cell is selected. |
| **Leaderboard** | Global solve-time leaderboard for daily puzzles — drives daily engagement. |
| **Mobile App** | Wrap the SvelteKit frontend in Capacitor or Tauri for native iOS/Android distribution. |
| **Accessibility** | Full keyboard navigation, screen reader support, and high-contrast mode. |

---

## Running Tests

```bash
# From project root
python3 -m unittest tests/test_backend.py
```

Expected output:
```
Ran 6 tests in 0.04s
OK
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | SvelteKit 5, Vite, TypeScript |
| Backend | FastAPI, Python 3.9, Pydantic |
| Solver | Google OR-Tools (CP-SAT) |
| Playtester UI | Streamlit |
| Storage | JSON flat files (local) |
| Styling | Vanilla CSS, Google Fonts (Outfit) |
