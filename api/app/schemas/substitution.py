"""Substitutions on the wire (services/substitutions.py)."""

from pydantic import BaseModel


class SubstitutionOption(BaseModel):
    name: str
    ratio: str
    note: str = ""
    #: The constraints this option would break — already filtered out when the
    #: request named any, and kept on the payload so a client can say why.
    avoid: list[str] = []


class SubstitutionOut(BaseModel):
    """`term` is null when the table has nothing for the name asked about; the
    options are then empty and the client offers the library instead."""

    term: str | None = None
    options: list[SubstitutionOption] = []
