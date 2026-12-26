import os
from client import ArenaClient

client = ArenaClient(
    base_url="http://localhost:8000",
    api_key= "rd_live_5fa4031075eca94b.GjU8dlZsg1Womu4kvle8trvC0uWreYFCYv92JdXS8io"
)

print(client.submit_query(game_id=9, seq=[1, 2, 3, 4, 5]))
