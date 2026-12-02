"""Industry playbooks: shared lead engine, industry-specific configuration."""
from copy import deepcopy

_BASE_FIELDS = [
    {"key": "full_name", "label": "Full name", "type": "text", "required": True},
    {"key": "phone", "label": "Phone", "type": "tel", "required": False},
    {"key": "email", "label": "Email", "type": "email", "required": False},
    {"key": "source", "label": "Lead source", "type": "text", "required": True},
    {"key": "consent_status", "label": "Contact permission", "type": "select", "required": True},
]

PLAYBOOKS = {
    "gym": {
        "label": "Gym & Fitness", "conversion": "membership",
        "stages": ["New enquiry", "Contacted", "Trial booked", "Trial attended", "Won", "Lost"],
        "fields": [{"key": "fitness_goal", "label": "Fitness goal", "type": "select", "required": False},
                   {"key": "preferred_branch", "label": "Preferred branch", "type": "text", "required": False},
                   {"key": "preferred_time", "label": "Preferred time", "type": "text", "required": False},
                   {"key": "membership_interest", "label": "Membership interest", "type": "text", "required": False}],
        "signals": {"has_contact": 15, "has_need": 20, "source_is_referral": 15, "has_preference": 10, "permission_granted": 20},
    },
    "salon": {
        "label": "Salon & Beauty", "conversion": "appointment",
        "stages": ["New enquiry", "Contacted", "Appointment booked", "Appointment completed", "Won", "Lost"],
        "fields": [{"key": "service", "label": "Requested service", "type": "text", "required": False},
                   {"key": "preferred_date", "label": "Preferred date", "type": "date", "required": False},
                   {"key": "preferred_stylist", "label": "Preferred stylist", "type": "text", "required": False}],
        "signals": {"has_contact": 15, "has_need": 20, "source_is_referral": 15, "has_preference": 10, "permission_granted": 20},
    },
    "coaching": {
        "label": "Coaching & Education", "conversion": "admission",
        "stages": ["New enquiry", "Contacted", "Counselling booked", "Counselling completed", "Won", "Lost"],
        "fields": [{"key": "course", "label": "Course", "type": "text", "required": False},
                   {"key": "grade_or_level", "label": "Grade / level", "type": "text", "required": False},
                   {"key": "learning_mode", "label": "Learning mode", "type": "select", "required": False}],
        "signals": {"has_contact": 15, "has_need": 20, "source_is_referral": 15, "has_preference": 10, "permission_granted": 20},
    },
    "clinic": {
        "label": "Clinic", "conversion": "appointment",
        "stages": ["New enquiry", "Contacted", "Appointment booked", "Attended", "Won", "Lost"],
        "fields": [{"key": "department", "label": "Department", "type": "text", "required": False},
                   {"key": "preferred_slot", "label": "Preferred slot", "type": "text", "required": False}],
        "signals": {"has_contact": 15, "has_need": 20, "source_is_referral": 15, "has_preference": 10, "permission_granted": 20},
    },
    "retail": {
        "label": "Retail & Shops", "conversion": "purchase",
        "stages": ["New enquiry", "Contacted", "Quote sent", "Won", "Lost"],
        "fields": [{"key": "product", "label": "Product", "type": "text", "required": False},
                   {"key": "quantity", "label": "Quantity", "type": "number", "required": False},
                   {"key": "fulfilment", "label": "Delivery / pickup", "type": "select", "required": False}],
        "signals": {"has_contact": 15, "has_need": 20, "source_is_referral": 15, "has_preference": 10, "permission_granted": 20},
    },
    "real_estate": {
        "label": "Real Estate", "conversion": "site_visit",
        "stages": ["New enquiry", "Contacted", "Site visit booked", "Offer", "Won", "Lost"],
        "fields": [{"key": "property_type", "label": "Property type", "type": "text", "required": False},
                   {"key": "preferred_area", "label": "Preferred area", "type": "text", "required": False},
                   {"key": "budget_range", "label": "Budget range", "type": "text", "required": False}],
        "signals": {"has_contact": 15, "has_need": 20, "source_is_referral": 15, "has_preference": 10, "permission_granted": 20},
    },
    "services": {
        "label": "Professional Services", "conversion": "consultation",
        "stages": ["New enquiry", "Contacted", "Consultation booked", "Proposal sent", "Won", "Lost"],
        "fields": [{"key": "service_needed", "label": "Service needed", "type": "text", "required": False},
                   {"key": "urgency", "label": "Urgency", "type": "select", "required": False}],
        "signals": {"has_contact": 15, "has_need": 20, "source_is_referral": 15, "has_preference": 10, "permission_granted": 20},
    },
    "general": {
        "label": "Other Local Business", "conversion": "sale",
        "stages": ["New enquiry", "Contacted", "Quote sent", "Won", "Lost"],
        "fields": [{"key": "requirement", "label": "Requirement", "type": "text", "required": False}],
        "signals": {"has_contact": 15, "has_need": 20, "source_is_referral": 15, "has_preference": 10, "permission_granted": 20},
    },
}


def get_playbook(industry_key: str) -> dict:
    """Return a defensive copy so callers cannot mutate global configuration."""
    key = industry_key.strip().lower()
    if key not in PLAYBOOKS:
        raise KeyError(f"Unsupported industry: {industry_key}")
    pack = deepcopy(PLAYBOOKS[key])
    pack["key"] = key
    pack["base_fields"] = deepcopy(_BASE_FIELDS)
    return pack


def list_playbooks() -> list[dict]:
    return [{"key": key, "label": value["label"], "conversion": value["conversion"]}
            for key, value in PLAYBOOKS.items()]
