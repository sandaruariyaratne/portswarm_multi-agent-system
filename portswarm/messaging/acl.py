"""FIPA-ACL performatives and immutable Message dataclass."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from portswarm.ontology.port_ontology import ONTOLOGY_ID


class Performative(str, Enum):
    CFP = "cfp"                       # call for proposals
    PROPOSE = "propose"
    REFUSE = "refuse"
    ACCEPT_PROPOSAL = "accept-proposal"
    REJECT_PROPOSAL = "reject-proposal"
    INFORM = "inform"
    REQUEST = "request"
    AGREE = "agree"
    FAILURE = "failure"
    CANCEL = "cancel"
    SUBSCRIBE = "subscribe"


@dataclass(frozen=True)
class Message:
    performative: Performative
    sender: str                       # agent name, e.g. "ship-017"
    receiver: str | None              # None = broadcast
    content: dict                     # typed payload; validate with ontology models
    conversation_id: str
    ontology: str = ONTOLOGY_ID
    reply_by: int | None = None       # step number
    in_reply_to: str | None = None
    sent_at: int = 0                  # step number
