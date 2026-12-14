"""GBNF grammar forcing a valid Conventional Commit header line."""
from nib.validate import TYPES

HEADER_GBNF = (
    'root ::= type scope? bang? ": " first rest\n'
    f'type ::= {" | ".join(chr(34) + t + chr(34) for t in TYPES)}\n'
    'scope ::= "(" [a-z0-9]+ ("-" [a-z0-9]+)* ")"\n'
    'bang ::= "!"\n'
    'first ::= [a-z0-9]\n'
    # printable ASCII, last one neither space nor "." (no trailing period). The cap only stops runaways:
    # shortcut: it does not count the prefix, so a header can pass 72 chars; validate() flags it
    'rest ::= ([ -~]{0,70} [!-\\-/-~])?\n'
)
