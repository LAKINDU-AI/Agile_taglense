"""Safe reading of JSON request bodies.

A client can send anything: a number where a name is expected, a list instead of an object, or null.
These helpers turn wrong types into empty values, so the normal "can't be empty" checks answer 400
instead of the endpoint crashing with a 500 error.
"""
from flask import request


def json_body():
    """The request's JSON as a dict, or {} if it is missing, broken, or not an object."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def text(value):
    """The value if it is a string, otherwise an empty string."""
    return value if isinstance(value, str) else ""
