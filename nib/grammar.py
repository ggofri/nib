"""GBNF grammar forcing a valid Conventional Commit header line (SPEC.md §3.3)."""
from nib.validate import TYPES

HEADER_GBNF = (
    'root ::= type scope? bang? ": " first rest\n'
    f'type ::= {" | ".join(chr(34) + t + chr(34) for t in TYPES)}\n'
    'scope ::= "(" [a-z0-9]+ ("-" [a-z0-9]+)* ")"\n'
    'bang ::= "!"\n'
    'first ::= [a-z0-9]\n'
    # printable ASCII, max 49 chars after the first, last one neither space nor "." (no trailing period)
    'rest ::= ([ -~]{0,48} [!-\\-/-~])?\n'
)
