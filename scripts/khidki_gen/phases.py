# -*- coding: utf-8 -*-
"""Phase specification helper P(...) used by dev4_phases.py."""

def P(pid, title, day, hours, goal, why, inputs, tasks, outputs, deps, verify, accept, fail):
    return {
        "id": pid,
        "title": title,
        "day": day,
        "hours": hours,
        "goal": goal,
        "why": why,
        "inputs": inputs,
        "tasks": tasks,
        "outputs": outputs,
        "deps": deps,
        "verify": verify,
        "accept": accept,
        "fail": fail,
    }
