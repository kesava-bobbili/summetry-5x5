import json
import os
import random
import time
from datetime import datetime
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import List, Optional
from collections import defaultdict
from ortools.sat.python import cp_model

import logging
logger = logging.getLogger("uvicorn.error")

is_production = os.environ.get("ENVIRONMENT") == "production"
app = FastAPI(
    title="Summetry Game API", 
    description="Secure Backend API for Summetry Puzzle Verification and Diagnostics",
    docs_url=None if is_production else "/docs",
    redoc_url=None if is_production else "/redoc"
)

# Configure CORS origins based on environment variable (secure defaults)
allowed_origins_env = os.environ.get("FRONTEND_URL")
allowed_origins = allowed_origins_env.split(",") if allowed_origins_env else ["http://localhost:5173", "http://127.0.0.1:5173"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; connect-src 'self' *"
    return response

# Custom IP-based Rate Limiting Middleware (60 requests per minute)
RATE_LIMIT_WINDOW = 60  # seconds
RATE_LIMIT_MAX_REQUESTS = 60
request_counts = defaultdict(list)

@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    client_ip = request.client.host if request.client else "unknown"
    now = time.time()
    
    # Clean up requests older than the time window
    request_counts[client_ip] = [t for t in request_counts[client_ip] if now - t < RATE_LIMIT_WINDOW]
    
    if len(request_counts[client_ip]) >= RATE_LIMIT_MAX_REQUESTS:
        return JSONResponse(
            status_code=429,
            content={"detail": "Too many requests. Please try again later."}
        )
        
    request_counts[client_ip].append(now)
    return await call_next(request)

N = 5

# ==========================================
# Database Loader
# ==========================================
def load_boards(filename):
    if not os.path.exists(filename):
        return []
    with open(filename, "r", encoding="utf-8") as f:
        data = json.load(f)
    for idx, b in enumerate(data):
        b["num"] = idx + 1
    return data

# Load datasets on startup
# Locate project root folder containing 'data'
_curr = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = _curr if os.path.exists(os.path.join(_curr, "data")) else os.path.dirname(_curr)
boards = load_boards(os.path.join(BASE_DIR, "data", "magic_boards2.json"))
boards_300 = load_boards(os.path.join(BASE_DIR, "data", "magic_boards_300.json"))

# Build unified fast-lookup dictionary
boards_by_id = {b["board_id"]: b for b in boards}
boards_300_by_id = {b["board_id"]: b for b in boards_300}

# ==========================================
# Schema Definitions
# ==========================================
class CheckRequest(BaseModel):
    board_id: str
    grid: List[List[Optional[int]]]

class SolveRequest(BaseModel):
    puzzle: List[List[Optional[int]]]



# ==========================================
# Human Cognitive Rating Heuristics
# ==========================================
def simulate_subtraction_solve(puzzle, solution):
    grid = [row[:] for row in puzzle]
    stuck_count = 0
    while True:
        empty_cells = [(r, c) for r in range(N) for c in range(N) if grid[r][c] is None]
        if not empty_cells:
            break
        found_line = None
        for r in range(N):
            if sum(1 for c in range(N) if grid[r][c] is not None) == 4:
                found_line = (r, next(i for i in range(N) if grid[r][i] is None))
                break
        if not found_line:
            for c in range(N):
                if sum(1 for r in range(N) if grid[r][c] is not None) == 4:
                    found_line = (next(i for i in range(N) if grid[i][c] is None), c)
                    break
        if not found_line:
            if sum(1 for i in range(N) if grid[i][i] is not None) == 4:
                found_line = (next(j for j in range(N) if grid[j][j] is None), next(j for j in range(N) if grid[j][j] is None))
        if not found_line:
            if sum(1 for i in range(N) if grid[i][4-i] is not None) == 4:
                found_line = (next(j for j in range(N) if grid[j][4-j] is None), 4 - next(j for j in range(N) if grid[j][4-j] is None))
                
        if found_line:
            r, c = found_line
            grid[r][c] = solution[r][c]
        else:
            stuck_count += 1
            r, c = empty_cells[0]
            grid[r][c] = solution[r][c]
    return stuck_count

def calculate_difficulty_human(puzzle, solution, target_sum):
    stuck_count = simulate_subtraction_solve(puzzle, solution)
    
    # 2. Count initial 4-clue lines
    row_clues = [sum(1 for val in row if val is not None) for row in puzzle]
    col_clues = [sum(1 for r in range(N) if puzzle[r][c] is not None) for c in range(N)]
    diag1 = sum(1 for i in range(N) if puzzle[i][i] is not None)
    diag2 = sum(1 for i in range(N) if puzzle[i][4-i] is not None)
    all_lines = row_clues + col_clues + [diag1, diag2]
    initial_4_clue_lines = sum(1 for count in all_lines if count == 4)
    
    # 3. Count diagonal clues
    diag_clues = sum(1 for i in range(N) if puzzle[i][i] is not None) + sum(1 for i in range(N) if puzzle[i][4-i] is not None)

    # 4. Cognitive load score (linear model derived from training accuracy on magic_boards_300.json)
    score = -2 * stuck_count + 2 * initial_4_clue_lines - 1 * diag_clues - 0.1 * target_sum
    return "MEDIUM" if score >= -6.0 else "EASY"

# ==========================================
# CP-SAT Solver Implementation
# ==========================================
class SolutionCounter(cp_model.CpSolverSolutionCallback):
    def __init__(self, variables, limit=5):
        cp_model.CpSolverSolutionCallback.__init__(self)
        self.__variables = variables
        self.__limit = limit
        self.__solutions = []

    def on_solution_callback(self):
        sol = []
        for r in range(N):
            sol.append([self.Value(self.__variables[r][c]) for c in range(N)])
        self.__solutions.append(sol)
        if len(self.__solutions) >= self.__limit:
            self.StopSearch()

    def solutions(self):
        return self.__solutions

def get_variables_for_board(puzzle, solution):
    if puzzle is None or solution is None:
        return {}
    
    empty_cells = [(r, c) for r in range(5) for c in range(5) if puzzle[r][c] is None]
    processed_cells = set()
    variables = {}
    
    var_names = ["x", "y", "z", "w", "p", "q"]
    var_idx = 0
    
    for r, c in empty_cells:
        if (r, c) in processed_cells:
            continue
            
        # Get all symmetric coordinates for this cell
        symmetry_group = {
            (r, c),
            (r, 4 - c),
            (4 - r, c),
            (4 - r, 4 - c)
        }
        
        # Keep only the ones that are actually empty (and not already processed)
        group_empty_cells = [
            (gr, gc) for gr, gc in symmetry_group 
            if puzzle[gr][gc] is None and (gr, gc) not in processed_cells
        ]
        
        if len(group_empty_cells) >= 2:
            var_name = var_names[var_idx % len(var_names)]
            var_idx += 1
            
            group_empty_cells.sort()
            base_r, base_c = group_empty_cells[0]
            base_val = solution[base_r][base_c]
            
            variables[var_name] = {
                "base_cell": [base_r, base_c],
                "cells": []
            }
            
            for gr, gc in group_empty_cells:
                offset = solution[gr][gc] - base_val
                variables[var_name]["cells"].append({
                    "r": gr,
                    "c": gc,
                    "offset": offset
                })
                processed_cells.add((gr, gc))
                
    return variables

# ==========================================
# API Routes
# ==========================================
@app.get("/api/board/daily")
def get_daily_board():
    if not boards:
        raise HTTPException(status_code=500, detail="Daily boards database is empty or missing")
    day_of_year = datetime.now().timetuple().tm_yday
    board = boards[day_of_year % len(boards)]
    return {
        "board_id": board["board_id"],
        "difficulty": board["difficulty"],
        "puzzle": board["puzzle"],
        "variables": get_variables_for_board(board["puzzle"], board["solution"])
    }

@app.get("/api/board/date/{year}/{month}/{day}")
def get_board_by_date(year: int, month: int, day: int):
    if not boards:
        raise HTTPException(status_code=500, detail="Daily boards database is empty or missing")
    try:
        dt = datetime(year, month, day)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format")
    
    if dt.date() > datetime.now().date():
        raise HTTPException(status_code=400, detail="Cannot play future daily games")
        
    day_of_year = dt.timetuple().tm_yday
    board = boards[day_of_year % len(boards)]
    return {
        "board_id": board["board_id"],
        "difficulty": board["difficulty"],
        "puzzle": board["puzzle"],
        "variables": get_variables_for_board(board["puzzle"], board["solution"]),
        "date": dt.strftime("%Y-%m-%d"),
        "day_of_year": day_of_year
    }

@app.get("/api/board/random")
def get_random_board():
    if not boards:
        raise HTTPException(status_code=500, detail="Daily boards database is empty or missing")
    board = random.choice(boards)
    return {
        "board_id": board["board_id"],
        "difficulty": board["difficulty"],
        "puzzle": board["puzzle"],
        "variables": get_variables_for_board(board["puzzle"], board["solution"])
    }

@app.get("/api/board/{board_id}")
def get_board_by_id(board_id: str):
    board = boards_by_id.get(board_id) or boards_300_by_id.get(board_id)
    if not board:
        raise HTTPException(status_code=404, detail="Board ID not found")
    return {
        "board_id": board["board_id"],
        "difficulty": board["difficulty"],
        "puzzle": board["puzzle"],
        "variables": get_variables_for_board(board["puzzle"], board["solution"])
    }


@app.post("/api/board/check")
def check_solution(req: CheckRequest):
    board = boards_by_id.get(req.board_id) or boards_300_by_id.get(req.board_id)
    if not board:
        raise HTTPException(status_code=404, detail="Board ID not found")

    solution = board["solution"]
    user_grid = req.grid

    # Validate row lengths and contents
    if len(user_grid) != N or any(len(row) != N for row in user_grid):
        return {"correct": False, "message": "Grid must be exactly 5x5"}

    # 1. Compare values directly against the server-side solution keys
    for r in range(N):
        for c in range(N):
            if user_grid[r][c] is None:
                return {"correct": False, "message": "Grid has empty cells"}
            if user_grid[r][c] != solution[r][c]:
                return {"correct": False, "message": "Values do not match solution"}

    # 2. Extract magic sum
    magic_sum = sum(solution[0])
    return {"correct": True, "magic_sum": magic_sum}

@app.post("/api/solver/solve")
def run_solver(req: SolveRequest):
    puzzle = req.puzzle
    if len(puzzle) != N or any(len(row) != N for row in puzzle):
         raise HTTPException(status_code=400, detail="Puzzle must be exactly 5x5")

    start_time = time.time()
    model = cp_model.CpModel()
    grid = [[model.NewIntVar(1, 9, f"cell_{r}_{c}") for c in range(N)] for r in range(N)]
    M = model.NewIntVar(5, 45, "M")

    # Connect clues
    for r in range(N):
        for c in range(N):
            if puzzle[r][c] is not None:
                model.Add(grid[r][c] == puzzle[r][c])

    # Sum constraints
    for r in range(N):
        model.Add(sum(grid[r][c] for c in range(N)) == M)
    for c in range(N):
        model.Add(sum(grid[r][c] for r in range(N)) == M)
    model.Add(sum(grid[i][i] for i in range(N)) == M)
    model.Add(sum(grid[i][N - 1 - i] for i in range(N)) == M)

    solver = cp_model.CpSolver()
    solver.parameters.enumerate_all_solutions = True
    solver.parameters.num_search_workers = 1

    cb = SolutionCounter(grid, limit=5)
    solver.Solve(model, cb)

    elapsed_ms = (time.time() - start_time) * 1000
    sols = cb.solutions()

    human_diff = "EASY"
    if sols:
        magic_sum = sum(sols[0][0])
        try:
            human_diff = calculate_difficulty_human(puzzle, sols[0], magic_sum)
        except Exception as e:
            logger.error(f"Error calculating human difficulty: {e}", exc_info=True)
            human_diff = "EASY"

    return {
        "solutions_count": len(sols),
        "solutions": sols,
        "branches": solver.NumBranches(),
        "conflicts": solver.NumConflicts(),
        "elapsed_ms": round(elapsed_ms, 2),
        "human_difficulty": human_diff
    }


