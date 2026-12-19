#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Guard for model-rendered text: no numbers outside resolved facts.

Contract: the model receives spec + resolved_facts + tone_card + lexicon only.
Everything numeric in the rendered body must trace back to a resolved fact value
(clock times h:mm and calendar dates m/d, y-m-d are stripped before checking,
because dates/periods are metadata, not statistics).

Usage:
  check_text(body, allowed_values) -> list of unauthorized number tokens
Self-test: python render_guard.py
"""
import re


def _strip_dates_times(text):
    s = re.sub(r"\d{4}-\d{2}-\d{2}", " ", text)
    s = re.sub(r"\d{1,2}/\d{1,2}", " ", s)
    s = re.sub(r"\d{1,2}:\d{2}", " ", s)
    return s


def _numbers(text):
    return set(re.findall(r"\d+(?:\.\d+)?", text))


def check_text(body, allowed_values):
    allowed = set()
    for v in allowed_values:
        allowed.update(_numbers(str(v)))
    tokens = _numbers(_strip_dates_times(body))
    return sorted(tokens - allowed)


def self_test():
    facts = {"self_checkin_pct": 91, "price_cny": 359}
    good = "2/24 起前台改为预约制；2/26 起自助入住占比 91%。"
    bad = "自助入住占比升至 73%，房价 399 元。"
    allowed = list(facts.values())
    g = check_text(good, allowed)
    b = check_text(bad, allowed)
    assert g == [], "good sample flagged: %s" % g
    assert "73" in b and "399" in b, "bad sample not flagged: %s" % b
    print("render_guard self-test passed: good=%s bad=%s" % (g, b))


if __name__ == "__main__":
    self_test()
