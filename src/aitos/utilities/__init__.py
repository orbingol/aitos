"""Shared functions that are not tied to one component.

Services call these helpers in the middle of a request: loading YAML, cleaning
text from Tika or from a model narrative, and splitting a completion into a
JSON object and the report that follows it.
"""
