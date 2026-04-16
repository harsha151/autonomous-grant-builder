"""
Grant Proposal Topics for Evaluation
"""

SCENARIOS = [
    {"id": 1, "name": "ai_healthcare", "topic": "Integrating AI for early detection of rare diseases in rural healthcare clinics."},
    {"id": 2, "name": "clean_water", "topic": "Implementing solar-powered water desalination in coastal drought-prone areas."},
    {"id": 3, "name": "stem_education", "topic": "Providing after-school STEM robotics programs for underprivileged middle school students."},
    {"id": 4, "name": "urban_farming", "topic": "Establishing vertical community gardens to reduce food deserts in metropolitan areas."},
    {"id": 5, "name": "ocean_cleanup", "topic": "Deploying autonomous drone fleets to map and collect microplastics in the Pacific Ocean."},
    {"id": 6, "name": "renewable_energy", "topic": "Subsidizing residential geothermal heating systems for low-income housing."},
    {"id": 7, "name": "mental_health", "topic": "Developing a peer-support mobile app for veterans with PTSD."},
    {"id": 8, "name": "wildlife_conservation", "topic": "Using sensor networks to track and prevent elephant poaching in national parks."},
    {"id": 9, "name": "financial_literacy", "topic": "Conducting nationwide financial literacy workshops for young adults."},
    {"id": 10, "name": "elderly_care", "topic": "Creating community-driven volunteer networks to support aging-in-place for the elderly."}
]

def get_scenario_by_name(name: str) -> dict:
    for s in SCENARIOS:
        if s["name"] == name:
            return s
    return None
