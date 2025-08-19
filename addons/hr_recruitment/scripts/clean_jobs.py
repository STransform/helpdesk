# /home/simon/otech-erp/scripts/clean_jobs.py
from odoo import api, fields, models

def clean_jobs(env):
    try:
        domain = [('is_published', '=', True)]
        jobs = env['hr.job'].search(domain)
        print(f"Found {len(jobs)} published jobs: {jobs.ids}")

        fields_to_check = ['company_id', 'address_id', 'department_id', 'recruitment_request_id']
        for job in jobs:
            updates = {}
            for field in fields_to_check:
                value = getattr(job, field)
                if value and not value.exists():
                    print(f"Invalid {field} (ID: {value.id}) for job ID {job.id} ({job.name})")
                    updates[field] = False
            if updates:
                job.write(updates)
                print(f"Updated job ID {job.id}: {updates}")
            else:
                print(f"No invalid fields for job ID {job.id} ({job.name})")
        print("Data cleanup completed.")
    except Exception as e:
        print(f"Error during cleanup: {str(e)}")