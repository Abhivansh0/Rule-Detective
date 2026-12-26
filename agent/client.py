import requests


class ArenaClient:

    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()

        self.session.headers.update({
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        })

    def get_game(self, game_id: int):
        response = self.session.get(
            f"{self.base_url}/games/{game_id}"
        )
        response.raise_for_status()
        return response.json()

    def submit_query(self, game_id: int, seq: list[int]):
        response = self.session.post(
            f"{self.base_url}/games/{game_id}/query",
            json={"sequence": seq}
        )
        response.raise_for_status()
        return response.json()

    def get_history(self, game_id: int):
        response = self.session.get(
            f"{self.base_url}/games/{game_id}/history"
        )
        response.raise_for_status()
        return response.json()

    def submit_solution(self, game_id: int, code: str):
        response = self.session.post(
            f"{self.base_url}/games/{game_id}/submit",
            json={"code": code}
        )
        response.raise_for_status()
        return response.json()