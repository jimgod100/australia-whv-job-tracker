from enum import StrEnum


class Status(StrEnum):
    NEW = "Not reviewed"
    INTERESTED = "Interested"
    PREPARING = "Preparing"
    APPLIED = "Applied"
    FOLLOW_UP = "Follow-up"
    INTERVIEW = "Interview"
    REJECTED = "Rejected"
    WITHDRAWN = "Withdrawn"
    OFFER = "Offer"
    ACCEPTED = "Accepted"
    EXPIRED = "Expired"


class Eligibility(StrEnum):
    CONFIRMED = "Confirmed eligible"
    LIKELY = "Likely eligible"
    UNCLEAR = "Unclear / requires verification"
    NO = "Not eligible"


class Suitability(StrEnum):
    EXCELLENT = "Excellent"
    GOOD = "Good"
    POSSIBLE = "Possible"
    POOR = "Poor"
    UNKNOWN = "Unknown"


class Priority(StrEnum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
