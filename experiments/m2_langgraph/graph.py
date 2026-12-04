from functools import partial
from langgraph.graph import END, START, StateGraph
from .policy import State


def build_graph(workflow):
    graph = StateGraph(State)
    for name in ("normalize", "intent", "extract", "select", "correct", "validate",
                 "clarify", "execute", "verify", "render"):
        graph.add_node(name, partial(workflow.step, name))
    graph.add_edge(START,"normalize")
    for origin, next_name in (("normalize","intent"),("intent","extract"),("validate","execute")):
        graph.add_conditional_edges(origin, lambda state: state["action"] == "tools",
                                    {True: next_name, False: "clarify"})
    for origin,destination in (("extract","select"),("select","correct"),("correct","validate"),
                               ("clarify","render"),("execute","verify"),("verify","render"),("render",END)):
        graph.add_edge(origin,destination)
    return graph.compile()


def invocation(compiled):
    def invoke(state):
        return compiled.invoke(state, config={"recursion_limit": 14})
    return invoke
