"""
Durable state-graph engine (Phase 3) — a small, dependency-free
LangGraph-style runtime.

Concepts implemented:
  * StateGraph      nodes + edges + conditional edges, compiled & validated
  * Checkpointing   full state snapshot saved after EVERY node
  * Interrupt       a node raises ``Interrupt`` to pause for a human
                    (approval / clarification); the run resumes later by
                    re-entering that node with ``rt.resume`` set
  * Retry policy    per-node exponential backoff
  * Parallel nodes  ``parallel_node`` fans out branches with asyncio.gather
                    and joins before the next edge
  * Crash recovery  a failed node leaves a checkpoint whose ``next_node`` is
                    the failed node, so ``resume`` retries exactly there
"""

from __future__ import annotations

import asyncio
import copy
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.utils.hashing import to_jsonable

END = "__end__"

NodeFn = Callable[[dict, "NodeRuntime"], Awaitable[dict | None]]
Router = Callable[[dict], str]


class Interrupt(Exception):
    """Pause the workflow. ``updates`` are merged into state before saving."""

    def __init__(
        self, kind: str, payload: dict | None = None, updates: dict | None = None
    ):
        super().__init__(kind)
        self.kind = kind
        self.payload = payload or {}
        self.updates = updates or {}


class WorkflowAbort(Exception):
    """Stop the workflow cleanly with a terminal (non-error) status, e.g. 'blocked'."""

    def __init__(self, status: str, reason: str, updates: dict | None = None):
        super().__init__(reason)
        self.status = status
        self.reason = reason
        self.updates = updates or {}


@dataclass
class RetryPolicy:
    max_attempts: int = 1
    backoff_seconds: float = 0.0
    multiplier: float = 2.0
    retry_on: tuple[type[BaseException], ...] = (Exception,)


@dataclass
class NodeRuntime:
    run_id: Any = None
    workspace_id: Any = None
    user_id: Any = None
    db: Any = None
    resume: Any = None
    services: dict = field(default_factory=dict)
    events: list = field(default_factory=list)

    def __getattr__(self, item):
        services = self.__dict__.get("services", {})
        if item in services:
            return services[item]
        raise AttributeError(item)

    def emit(self, event: str, **data) -> None:
        self.events.append({"event": event, **data})


@dataclass
class Node:
    name: str
    fn: NodeFn
    retry: RetryPolicy = field(default_factory=RetryPolicy)


class StateGraph:
    def __init__(self, name: str, version: str = "1.0", description: str = ""):
        self.name = name
        self.version = version
        self.description = description
        self.nodes: dict[str, Node] = {}
        self.edges: dict[str, str] = {}
        self.conditional: dict[str, tuple[Router, dict[str, str] | None]] = {}
        self.entry: str | None = None

    def add_node(
        self, name: str, fn: NodeFn, retry: RetryPolicy | None = None
    ) -> "StateGraph":
        if name in self.nodes or name == END:
            raise ValueError(f"Duplicate/invalid node name '{name}'")
        self.nodes[name] = Node(name, fn, retry or RetryPolicy())
        return self

    def add_edge(self, source: str, target: str) -> "StateGraph":
        self.edges[source] = target
        return self

    def add_conditional_edges(
        self, source: str, router: Router, mapping: dict[str, str] | None = None
    ) -> "StateGraph":
        self.conditional[source] = (router, mapping)
        return self

    def set_entry_point(self, name: str) -> "StateGraph":
        self.entry = name
        return self

    def compile(self) -> "StateGraph":
        if self.entry not in self.nodes:
            raise ValueError("Entry point must be a registered node")
        for src, dst in self.edges.items():
            if src not in self.nodes or (dst != END and dst not in self.nodes):
                raise ValueError(f"Invalid edge {src} -> {dst}")
        for src, (_, mapping) in self.conditional.items():
            if src not in self.nodes:
                raise ValueError(f"Conditional edge from unknown node '{src}'")
            for dst in (mapping or {}).values():
                if dst != END and dst not in self.nodes:
                    raise ValueError(f"Conditional target '{dst}' is not a node")
        for name in self.nodes:
            if name not in self.edges and name not in self.conditional:
                raise ValueError(f"Node '{name}' has no outgoing edge")
        return self

    def next_node(self, current: str, state: dict) -> str:
        if current in self.conditional:
            router, mapping = self.conditional[current]
            key = router(state)
            target = mapping.get(key, key) if mapping else key
            if target != END and target not in self.nodes:
                raise ValueError(
                    f"Router of '{current}' returned unknown target '{target}'"
                )
            return target
        return self.edges[current]

    def describe(self) -> dict:
        edges = [{"from": s, "to": d} for s, d in self.edges.items()]
        for s, (_, mapping) in self.conditional.items():
            for label, d in (mapping or {}).items():
                edges.append({"from": s, "to": d, "condition": label})
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "entry": self.entry,
            "nodes": list(self.nodes),
            "edges": edges,
        }


def parallel_node(branches: dict[str, NodeFn]) -> NodeFn:
    """Fan out branches concurrently; join results into ``state['parallel'][branch]``.
    A failing branch records its error instead of failing the whole node."""

    async def _run(state: dict, rt: NodeRuntime) -> dict:
        names = list(branches)
        results = await asyncio.gather(
            *(branches[n](copy.deepcopy(state), rt) for n in names),
            return_exceptions=True,
        )
        joined = {}
        for name, res in zip(names, results):
            if isinstance(res, BaseException):
                joined[name] = {"error": f"{type(res).__name__}: {res}"}
            else:
                joined[name] = res or {}
        parallel = dict(state.get("parallel", {}))
        parallel.update(joined)
        return {"parallel": parallel}

    return _run


@dataclass
class Checkpoint:
    sequence: int
    node: str
    next_node: str | None
    status: str
    state: dict


class Checkpointer(Protocol):
    async def save(
        self,
        run_id,
        sequence: int,
        node: str,
        next_node: str | None,
        status: str,
        state: dict,
    ) -> None: ...

    async def latest(self, run_id) -> Checkpoint | None: ...


class InMemoryCheckpointer:
    def __init__(self):
        self.store: dict[Any, list[Checkpoint]] = {}

    async def save(self, run_id, sequence, node, next_node, status, state):
        self.store.setdefault(run_id, []).append(
            Checkpoint(sequence, node, next_node, status, copy.deepcopy(state))
        )

    async def latest(self, run_id):
        items = self.store.get(run_id)
        return items[-1] if items else None


@dataclass
class RunResult:
    status: str  # completed | interrupted | failed | blocked
    state: dict
    next_node: str | None = None
    current_node: str | None = None
    interrupt: dict | None = None
    error: str | None = None
    steps: int = 0
    sequence: int = 0


class GraphExecutor:
    def __init__(
        self, graph: StateGraph, checkpointer: Checkpointer, max_steps: int = 200
    ):
        self.graph = graph.compile()
        self.checkpointer = checkpointer
        self.max_steps = max_steps

    async def _call(self, node: Node, state: dict, rt: NodeRuntime) -> dict:
        attempt = 0
        delay = node.retry.backoff_seconds
        while True:
            attempt += 1
            try:
                return await node.fn(state, rt) or {}
            except (Interrupt, WorkflowAbort):
                raise
            except node.retry.retry_on:
                if attempt >= node.retry.max_attempts:
                    raise
                if delay:
                    await asyncio.sleep(delay)
                    delay *= node.retry.multiplier

    async def run(
        self,
        run_id,
        state: dict,
        rt: NodeRuntime,
        start_node: str | None = None,
        resume: Any = None,
        sequence: int = 0,
    ) -> RunResult:
        state = to_jsonable(state)
        state.setdefault("_trace", [])
        node_name = start_node or self.graph.entry
        rt.resume = resume
        steps = 0
        while node_name != END:
            if steps >= self.max_steps:
                return RunResult(
                    "failed",
                    state,
                    node_name,
                    node_name,
                    error="max_steps_exceeded",
                    steps=steps,
                    sequence=sequence,
                )
            node = self.graph.nodes[node_name]
            started = time.perf_counter()
            try:
                updates = await self._call(node, state, rt)
            except Interrupt as intr:
                state.update(to_jsonable(intr.updates))
                state["_trace"].append(
                    {
                        "node": node_name,
                        "status": "interrupted",
                        "ms": round((time.perf_counter() - started) * 1000, 2),
                    }
                )
                sequence += 1
                await self.checkpointer.save(
                    run_id, sequence, node_name, node_name, "interrupted", state
                )
                return RunResult(
                    "interrupted",
                    state,
                    node_name,
                    node_name,
                    interrupt={"kind": intr.kind, **to_jsonable(intr.payload)},
                    steps=steps,
                    sequence=sequence,
                )
            except WorkflowAbort as abort:
                state.update(to_jsonable(abort.updates))
                state["_trace"].append(
                    {
                        "node": node_name,
                        "status": abort.status,
                        "ms": round((time.perf_counter() - started) * 1000, 2),
                    }
                )
                sequence += 1
                await self.checkpointer.save(
                    run_id, sequence, node_name, None, abort.status, state
                )
                return RunResult(
                    abort.status,
                    state,
                    None,
                    node_name,
                    error=abort.reason,
                    steps=steps + 1,
                    sequence=sequence,
                )
            except Exception as exc:
                state["_trace"].append(
                    {
                        "node": node_name,
                        "status": "failed",
                        "error": f"{type(exc).__name__}: {exc}",
                        "ms": round((time.perf_counter() - started) * 1000, 2),
                    }
                )
                sequence += 1
                await self.checkpointer.save(
                    run_id, sequence, node_name, node_name, "failed", state
                )
                return RunResult(
                    "failed",
                    state,
                    node_name,
                    node_name,
                    error=f"{type(exc).__name__}: {exc}",
                    steps=steps,
                    sequence=sequence,
                )
            rt.resume = None  # resume value is consumed by the first node only
            state.update(to_jsonable(updates))
            state["_trace"].append(
                {
                    "node": node_name,
                    "status": "completed",
                    "ms": round((time.perf_counter() - started) * 1000, 2),
                }
            )
            steps += 1
            next_name = self.graph.next_node(node_name, state)
            sequence += 1
            await self.checkpointer.save(
                run_id,
                sequence,
                node_name,
                next_name,
                "completed" if next_name == END else "running",
                state,
            )
            node_name = next_name
        return RunResult("completed", state, None, None, steps=steps, sequence=sequence)
