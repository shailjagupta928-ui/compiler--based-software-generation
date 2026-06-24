"""
Evaluation dataset for the compiler. Run via eval/run_eval.py.
"""

REAL_PROMPTS = [
    "Build a CRM with login, contacts, dashboard, role-based access, and premium plan with payments. Admins can see analytics.",
    "Create a project management tool with tasks, projects, teams, and kanban boards. Managers can assign tasks to members.",
    "Build a simple e-commerce store with products, cart, checkout, and order history. Admins manage inventory.",
    "I need a booking system for a hair salon: services, stylists, appointments, and customer accounts.",
    "Build an internal HR tool for employee records, leave requests, and approval workflow by managers.",
    "Create a blog platform with posts, comments, authors, and an admin moderation panel.",
    "Build a SaaS helpdesk with tickets, agents, priority levels, and customer-facing portal.",
    "Make a learning management system with courses, lessons, quizzes, and student progress tracking.",
    "Build a real estate listing site with properties, agents, inquiries, and a premium 'featured listing' upsell.",
    "Create an event management app with events, ticket types, attendees, and check-in by staff.",
]

EDGE_CASES_VAGUE = [
    "Build me an app.",
    "I want something like Notion but better.",
    "Make a dashboard.",
]

EDGE_CASES_CONFLICTING = [
    "Build a public app with no login, but admins must approve every signup before login.",
    "Make it free for everyone, but gate the main feature behind a premium subscription.",
    "All users should have full access, except regular users shouldn't see other users' data, except admins who are also regular users.",
]

EDGE_CASES_INCOMPLETE = [
    "Build a CRM.",
    "Something for tracking stuff with roles.",
    "Add payments to my app.",
    "I want analytics for admins.",
]

EDGE_CASES = EDGE_CASES_VAGUE + EDGE_CASES_CONFLICTING + EDGE_CASES_INCOMPLETE  # 10 total

ALL_PROMPTS = [{"prompt": p, "category": "real"} for p in REAL_PROMPTS] + \
              [{"prompt": p, "category": "edge"} for p in EDGE_CASES]