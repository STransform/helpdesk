# NID Helpdesk Support Module

**NID Helpdesk Support Module** is a custom module that provides an efficient, transparent, and structured ticketing system for managing operational issues during National ID registration activities.

It supports a clear hierarchical workflow:  
**Registration Officer → Supervisor → Technical Support → Manager → CEO**,  
with automatic assignment, escalation rules, one-time forwarding, full audit trail, and comprehensive reporting.

---

## 🚀 Key Features

- Ticket creation with required fields (Issue Type, Category, Location, Description, Attachments)
- Automatic Supervisor assignment based on location
- Escalation to Technical Support, Manager, and CEO after 2 unsuccessful Supervisor attempts
- Role-based access control & status management
- Full audit trail (comments, history, attachments, timestamps)
- Dashboard with “My Tickets” & performance metrics
- Advanced reporting+ Dashboard + archived ticket search
- in-app notifications

---

## Workflow Summary

| Stage        | Actor                           | Action                                                   |
|--------------|----------------------------------|-----------------------------------------------------    |
| Creation     | Registration Officer             | Submit ticket → Auto-assigned to Supervisor             |
| Handling     | Supervisor                       | Set In Progress → Resolve or Forward (once only)        |
| Forwarding   | Supervisor                       | Forward with comment & attachment                       |
| Escalation   | System                           | Auto-escalate after second Supervisor failure           |
| Resolution   | Tech Support / Manager / CEO     | Review → Switch to Resolved then automatic move to done |
| Closure      | Technical Support                | Final review → Close & archive                          |

---

## Technology Stack

- **Framework:** Odoo 
- **Backend:** Python 3.8+
- **Frontend:** JavaScript, OWL, QWeb, Bootstrap
- **Database:** PostgreSQL
- **Reporting:** wkhtmltopdf
- **Server:** Werkzeug
---

## ⚙️ Installation (Production Server)

### 1. Create a system user

```bash
sudo useradd -m -d /home/nid-helpdesk -s /bin/bash nidhelpdesk
sudo passwd nidhelpdesk

2. Install system dependencies
sudo apt update
sudo apt install -y python3-pip python3-dev python3-venv git postgresql wkhtmltopdf

3. Create PostgreSQL user
sudo -u postgres createuser --createdb --username postgres --no-createrole --pwprompt nidhelpdesk
# OR (superuser)
# sudo -u postgres createuser -s nidhelpdesk

4. Clone repository
sudo mkdir -p /home/nid-helpdesk
sudo chown nidhelpdesk:nidhelpdesk /home/nid-helpdesk

git clone http://172.10.10.73/nid_helpdesk_system/nid_helpdesk_system/custom_addons/odoo_website_helpdesk.git

5. Setup Python virtual environment
sudo -u nidhelpdesk python3 -m venv /home/nid-helpdesk/venv
sudo -u nidhelpdesk /home/nid-helpdesk/venv/bin/pip install --upgrade pip wheel
sudo -u nidhelpdesk /home/nid-helpdesk/venv/bin/pip install -r /home/nid-helpdesk/helpdesk/requirements.txt

6. Create Configuration File

Create the file:

/etc/nid-helpdesk.conf

[options]
admin_passwd = password
db_host = False
db_port = False
db_user = nidhelpdesk
db_password = password
addons_path = /home/nid-helpdesk/helpdesk,/home/nid-helpdesk/custom_addons
logfile = /var/log/nid-helpdesk/odoo.log
xmlrpc_port = 8383

7. Create systemd Service File

Create the file:

/etc/systemd/system/nid-helpdesk.service

[Unit]
Description=NID Helpdesk Support
Requires=postgresql.service
After=network.target postgresql.service

[Service]
Type=simple
User=nidhelpdesk
Group=nidhelpdesk
ExecStart=/home/nid-helpdesk/venv/bin/python3 /home/nid-helpdesk/helpdesk/odoo-bin -c /etc/nid-helpdesk.conf
Restart=on-failure
StandardOutput=journal+console

[Install]
WantedBy=multi-user.target

8. Start the service
sudo systemctl daemon-reload
sudo systemctl enable nid-helpdesk
sudo systemctl start nid-helpdesk

9. Check service status and logs
sudo systemctl status nid-helpdesk
journalctl -u nid-helpdesk -f

🔗 Access it via

http://localhost:8383


Then:

Activate Developer Mode

Go to Apps

Click Update Apps List

Search for Helpdesk

Install

👤 Author

Simon Temesgen