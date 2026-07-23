import sys
import os
import unittest
from fastapi.testclient import TestClient

# Add backend directory to python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../backend')))
from app import app

class TestSummetryBackend(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_random_board(self):
        response = self.client.get("/api/board/random")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("board_id", data)
        self.assertIn("difficulty", data)
        self.assertIn("puzzle", data)
        self.assertEqual(len(data["puzzle"]), 5)
        self.assertEqual(len(data["puzzle"][0]), 5)

    def test_daily_board(self):
        response = self.client.get("/api/board/daily")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("board_id", data)
        self.assertIn("puzzle", data)

    def test_check_solution_invalid_id(self):
        grid = [[None] * 5 for _ in range(5)]
        response = self.client.post("/api/board/check", json={
            "board_id": "invalid-id-does-not-exist",
            "grid": grid
        })
        self.assertEqual(response.status_code, 404)

    def test_board_by_date_valid(self):
        response = self.client.get("/api/board/date/2026/7/20")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["date"], "2026-07-20")
        self.assertIn("board_id", data)
        self.assertIn("puzzle", data)

    def test_board_by_date_future(self):
        response = self.client.get("/api/board/date/2030/12/31")
        self.assertEqual(response.status_code, 400)
        self.assertIn("detail", response.json())

    def test_board_by_date_invalid(self):
        response = self.client.get("/api/board/date/2026/2/30")
        self.assertEqual(response.status_code, 400)



    def test_solution_endpoint_removed(self):
        # We removed the solution endpoint for anti-cheat purposes
        # Let's get a real board ID first
        resp = self.client.get("/api/board/random")
        board_id = resp.json()["board_id"]
        
        response = self.client.get(f"/api/board/{board_id}/solution")
        self.assertEqual(response.status_code, 404)

    def test_solver_endpoint(self):
        puzzle = [
            [None, 1, None, 2, 3],
            [1, None, 4, None, 5],
            [None, 2, 5, 1, None],
            [7, 1, None, 1, None],
            [None, None, 1, None, None]
        ]
        response = self.client.post("/api/solver/solve", json={"puzzle": puzzle})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("solutions_count", data)
        self.assertIn("human_difficulty", data)

    def test_security_headers(self):
        response = self.client.get("/api/board/random")
        self.assertEqual(response.headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(response.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertIn("Strict-Transport-Security", response.headers)

if __name__ == "__main__":
    unittest.main()
