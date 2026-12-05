"""Readiness planner: hypothetical assumptions change the checklist. It never
produces demand, sales or revenue numbers."""
from __future__ import annotations

ASSUMPTIONS: dict[str, dict[str, list[str]]] = {
    "cultural": {
        "Celebration turnout is higher than usual": [
            "Add staff for peak festival days", "Confirm crowd-control arrangements"],
        "Public gatherings are restricted": [
            "Prepare home-delivery and pickup options", "Shift promotions to digital channels"],
        "Weather disrupts outdoor events": [
            "Hold covered-space alternatives", "Keep flexible rescheduling terms"],
    },
    "business": {
        "Holiday travel demand rises": [
            "Pre-book transport and delivery capacity", "Extend opening hours near peak days"],
        "Transport capacity is constrained": [
            "Stock earlier and in smaller regional batches", "Communicate delivery cut-off dates"],
        "Supplier delays occur": [
            "Identify a second supplier", "Set minimum safety stock for festival items"],
    },
    "harvesting": {
        "Procurement delays continue": [
            "Plan working-capital buffers", "Track procurement status weekly"],
        "Procurement normalises before the festival": [
            "Confirm supplier payment schedules", "Resume standard ordering cycles"],
        "Weather affects harvest timing": [
            "Diversify sourcing across districts", "Agree flexible delivery windows"],
    },
}


def assumptions_for(perspective: str) -> list[str]:
    return list(ASSUMPTIONS.get(perspective, {}))


def checklist(perspective: str, assumption: str) -> list[str]:
    try:
        return list(ASSUMPTIONS[perspective][assumption])
    except KeyError:
        raise ValueError(f"unknown perspective/assumption: {perspective!r}/{assumption!r}") from None
