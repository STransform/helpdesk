{
    "name": "Employee Clearance",
    "version": "18.0.1.0",
    "depends": ["hr", "mail", "base", "user_group", "custom_notification", "web", "hr_contract","hr_recruitment_request"],
    "author": "Simon Temesgen",
    "category": "Human Resources",
    "summary": "Manage employee clearance workflows",
    "description": """
Employee Clearance Workflow:
- Multi-stage approval process: Manager, Department, Property, Finance, DCEO, CEO, HR.
- Archives employee and creates termination record upon final approval.
""",
    "license": "LGPL-3",
    "data": [
    
        "security/ir.model.access.csv",
        # "security/record_rule.xml",
        "views/clearance_views.xml",
        "views/menu.xml",
        "report/report.xml",
        "report/template.xml",
        "wizards/clearance_rejection_wizard.xml",
    ],
    "installable": True,
    "application": False,
}