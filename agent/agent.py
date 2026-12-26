from typing import TypedDict
import os
import requests
from getpass import getpass
from typing import TypedDict
from langchain_groq import ChatGroq
from langgraph.graph import StateGraph
from langgraph.graph import START
from langgraph.graph import END
from langgraph.graph import MessagesState
from langchain_core.messages import HumanMessage
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_core.tools import tool
from dotenv import load_dotenv
from pathlib import Path
from client import ArenaClient
import random
from functools import partial
import json
from budget import GlobalBudget

budget = GlobalBudget()

class observation(TypedDict):
    sequence : list[int]
    sequence_result : str

class hypothesis(TypedDict):
    code : str
    code_description : str

class agent_state(TypedDict):
    game_id : int
    game_tier : int
    current_sequence : list[int]
    current_result : str | None
    initial_accepted_query : bool
    initial_observations_collected : int
    observations_accumulated : list[observation]
    hypothesis_pool : list[hypothesis]
    queries_used : int
    remaining_queries : int
    validation_attempts : int
    validation_passed : bool | None
    final_solution : str | None
    status : str

load_dotenv(Path(__file__).parent / ".env", override=True)

llm = ChatGroq(
    model="openai/gpt-oss-20b",
    temperature=0,
)
def call_llm(prompt):
    if not budget.can_call_llm():
        raise RuntimeError("LLM budget exhausted")

    budget.record_call()

    return llm.invoke(prompt)

# response = llm.invoke("Explain llm in one sentence")
# print(response.content)

TIER_DESCRIPTIONS = {
    1: "Easy: Basic rules such as all numbers being even or sequences being strictly ascending.",
    2: "Medium: Combined conditions involving arithmetic properties and sequence length. Example: sum % 7 == 0 AND len >= 3.",
    3: "Hard: Stateful or positional rules. Example: each element is larger than the previous unless the previous element was prime.",
    4: "Nasty: Rules may involve noisy feedback, with approximately 3 percent Label noise."
}

def game_initialization(state : agent_state, client : ArenaClient):
    game_id = state["game_id"]
    game = client.get_game(game_id)
    game_tier = game['tier']

    if game["status"] != "active":
        raise ValueError(
            f"Game with id {game_id} is not active. "
            f"Current status : {game['status']}"
        )

    return {
        "observations_accumulated": [],
        "hypothesis_pool": [],
        "game_tier" : game_tier,
        "current_sequence" : [],
        "current_result" : None,
        "initial_observations_collected" : 0,
        "queries_used": game["queries_used"],
        "remaining_queries": 25 - game["queries_used"],
        "validation_attempts": 0,
        "validation_passed": None,
        "final_solution": None,
        "status": game["status"],
        "initial_accepted_query" : False
    }

def initial__random_query_generator(state : agent_state):
    tier = state['game_tier']
    observations = state["observations_accumulated"]

    prompt = f"""
        You are exploring an unknown sequence classification rule.

        GAME DIFFICULTY TIER:{tier}
        TIER DESCRIPTION : {TIER_DESCRIPTIONS[tier]}
        PREVIOUS OBSERVATIONS : {json.dumps(observations, indent=2)}

        Generate ONE new integer sequence to investigate the hidden rule.

        Requirements:
        1. Sequence length must be between 1 and 8.
        2. Every integer must be between 0 and 99.
        3. Do not repeat a previously tested sequence.
        4. Consider the tier description when choosing the sequence.
        5. Use previous observations to guide your next query.
        6. Explore patterns that could help distinguish possible rules.

        Return ONLY valid JSON:

        {{
            "sequence": [1, 2, 3]
        }}
    """
    response = call_llm(prompt)
    result = json.loads(response.content)

    return {
        "current_sequence":result['sequence']
    }

def submit_query(state : agent_state, client : ArenaClient):
    response = client.submit_query(state["game_id"], state["current_sequence"])

    new_observation : observation = {
        "sequence": state["current_sequence"],
        "sequence_result" : response["result"]
    }

    return {
        "observations_accumulated" : (
            state["observations_accumulated"] + [new_observation]
        ),
        "queries_used" : response["queries_used"],
        "remaining_queries" : response["remaining_queries"],
        "current_result" : response["result"],
        "initial_observations_collected" : min( state["initial_observations_collected"] + 1, 3),
        "initial_accepted_query" : (
            True
            if response["result"] == "accepted"
            else state["initial_accepted_query"]
        )
    }

def initial_exploration_router(state : agent_state, client : ArenaClient):
    if state["initial_accepted_query"] == True and state["initial_observations_collected"] >= 3:
        return "finish"

    return "continue"

def hypothesis_generation(state : agent_state):
    observations = state["observations_accumulated"]
    prompt = f"""
        You are trying to discover an unknown rule.

        You are given observations from a game.
        Each observation contains a sequence of integers and the result returned by the game.

        Observations:
        {json.dumps(observations, indent=2)}

        Generate 3-5 distinct hypotheses that could explain these observations.

        Each hypothesis must:
        1. Be a possible rule governing the sequences.
        2. Include executable Python code.
        3. Define a function named check_sequence(seq).
        4. Return True or False.
        5. Be consistent with ALL the observations.

        Return ONLY valid JSON in this format:

        {{
            "hypotheses" : [
                {{
                    "code": "def check_sequence(seq): ...",
                    "code_description": "Explanation of the rule"
                }}
            ]
        }}
    """
    response = call_llm(prompt)
    result = json.loads(response.content)

    return {
        "hypothesis_pool" : (
            state["hypothesis_pool"] + result["hypotheses"]
        )
    }

def verify_hypothesis(state : agent_state):
    surviving_hypothesis = []

    for hypothesis in state["hypothesis_pool"]:
        namespace = {}
        exec(hypothesis["code"], namespace)
        isvalid = True

        for observation in state["observations_accumulated"]:
            predicted_result = namespace["check_sequence"](observation["sequence"])
            actual_result = observation["sequence_result"] == "accepted"
            if predicted_result != actual_result:
                isvalid = False
                break

        if isvalid:
            surviving_hypothesis.append(hypothesis)

    return {
        "hypothesis_pool" : surviving_hypothesis
    }



builder = StateGraph(agent_state, ArenaClient)
builder.add_node("game_initialize", game_initialization)
builder.add_node("initial_random_query", initial__random_query_generator)
builder.add_node("submit_query", submit_query)
builder.add_edge(START, "game_initialize")
builder.add_edge("game_initialize", "initial_random_query")
builder.add_edge("initial_random_query", "submit_query")
builder.add_conditional_edges("submit_query", initial_exploration_router, {
    "continue":"initial_random_query",
    "finish": END
})

graph = builder.compile()