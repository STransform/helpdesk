# Odoo Website Helpdesk Management System

A comprehensive helpdesk management system for Odoo 18 that supports multiple support types: NID Support, Cloud Support, Software Support, and Hardware Support. The system includes ticket management, assignment workflows, escalation processes, external system integrations, live chat, and automated user synchronization.

---

## Table of Contents

1. [Overview](#overview)
2. [Common Concepts](#common-concepts)
3. [NID Support](#nid-support)
4. [Cloud Support](#cloud-support)
5. [Software Support](#software-support)
6. [Hardware Support](#hardware-support)
7. [External System Integration](#external-system-integration)
8. [External User Synchronization](#external-user-synchronization)
9. [Live Chat](#live-chat)
10. [Customer Portal Features](#customer-portal-features)
11. [Configuration](#configuration)

---

## Overview

The Odoo Website Helpdesk Management System is designed to ensure:
- **Clear Responsibility**: Tickets are automatically assigned based on support type and role
- **Smooth Escalation**: Multi-level escalation paths for complex issues
- **Automatic Stage Transitions**: Tickets move through stages (Inbox → In Progress → Done) automatically
- **Seamless Integration**: Integration with external systems for task and product management
- **Real-time Communication**: Live chat between customers and service providers
- **Automated User Management**: Sync users from external systems automatically

---

## Common Concepts Across All Support Types

### Ticket Lifecycle

1. **Creation**: Tickets are created by portal users through the website
2. **Stages**: Tickets move through stages:
   - **Inbox**: New tickets awaiting assignment
   - **In Progress**: Tickets being actively worked on
   - **Done**: Resolved and closed tickets
3. **Assignment**: Tickets can be assigned, reassigned, or escalated based on roles
4. **Resolution**: When resolved, tickets automatically move to Done stage
5. **Customer Actions**:
   - Confirm resolution from the portal
   - Rate the service after resolution
   - Communicate via live chat

### External System Integration

- **Automatic Task Creation**: Tasks are created in the external system when tickets are assigned
- **Task Updates**: Tasks are automatically updated when tickets are reassigned or escalated
- **Product Integration**: Hardware support integrates with CRM and Sales Orders

---

## NID Support

### Workflow

1. **Ticket Creation**: Portal user creates and submits a NID Support ticket
2. **Initial Assignment**: Ticket is automatically assigned to the NID Support Team
3. **Processing**:
   - Support team receives ticket in Inbox
   - Moves ticket to In Progress
   - Can assign to specific team members
   - Can escalate to Team Leader or Manager
4. **Resolution**:
   - Support team resolves the ticket
   - Ticket automatically moves to Done stage
5. **Customer Confirmation**:
   - Customer confirms resolution from portal
   - Customer can rate the service

### Escalation Path

```
NID Support Team → Team Leader → Manager → CEO
```

---

## Cloud Support

### Support Types

Cloud Support tickets are categorized into three types:

#### 1. Technical Support

**Workflow:**

1. Portal user creates and submits ticket
2. Automatically assigned to **Cloud Engineer**
3. Cloud Engineer receives ticket in Inbox → moves to In Progress
4. Cloud Engineer can:
   - Resolve the ticket
   - Assign to another Cloud Engineer
   - Escalate to Cloud Department Manager

**Assignment Flow:**
- If assigned to another Cloud Engineer:
  - Assignee receives ticket and corresponding task in external system
  - Can resolve or escalate to Cloud Department Manager

**Escalation Flow:**
```
Cloud Engineer → Cloud Department Manager → CEO
```

#### 2. Financial Support

**Workflow:**

1. Ticket submitted to:
   - Cloud Department Manager, OR
   - Finance Team
2. Both roles can:
   - Resolve the ticket directly
   - Assign to one another
3. Once resolved → automatically moves to Done

#### 3. Management Support

**Workflow:**

1. Ticket submitted to **Cloud Department Manager**
2. Manager can:
   - Resolve the ticket
   - Escalate to CEO
3. If escalated, CEO resolves as final authority

### Customer Confirmation

- Customer confirms resolution from portal
- Upon confirmation:
  - Ticket automatically moves to Done
  - Customer can provide service rating

### External System Integration

- **Automatic Task Creation**: When assigned to Cloud Engineer
- **Task Updates**: When reassigned or escalated
- **Consistent Functionality**: Works for assignment, reassignment, and escalation

---

## Software Support

### Workflow

1. **Ticket Creation**: Portal user creates and submits Software Support ticket
2. **Initial Submission**: Automatically submitted to **Support Team**
3. **Support Team Actions** (In Progress):
   - Assign to another Support Team member
   - Escalate to Change Management
   - Assign to Subcontractor

### Assignment Scenarios

#### Assignment to Another Support Team Member

- Assignee receives ticket in "Assigned to Me" menu
- Can:
  - Resolve ticket (automatically moves to Done)
  - Escalate to Change Management

#### Escalation to Change Management

- Change Management team can:
  - Resolve ticket (automatically moves to Done)
  - Escalate to CEO
- If escalated to CEO:
  - CEO resolves by setting "Issue Resolved?" to Yes

#### Assignment to Subcontractor

- Subcontractor resolves by setting "Issue Resolved?" to Yes
- Ticket automatically moves to Done

### Escalation Path

```
Support Team → Change Management → CEO
```

### External System Integration

- **Initial Submission**: Task automatically created in external system
- **Reassignment**: Tasks automatically updated and assigned to new user
- **Works For**: Assignment and escalation scenarios

---

## Hardware Support

### Workflow

1. **Ticket Creation**: Portal user creates and submits Hardware Support ticket
2. **Sales Team Review**: Ticket submitted to Sales Team
3. **Assignment Based on Type**:
   - **Technical Support** → Maintenance Team
   - **Financial Support** → Finance Team
   - **Management Support** → Sales Department Manager
4. **Resolution**:
   - Assigned team/manager reviews and resolves
   - Ticket automatically moves to Done

### External System Integration

#### Task Management
- Task automatically assigned to respective user in external system

#### Product Integration (CRM & Sales Orders)
When a portal user creates a hardware ticket:
- **Automatic Product Fetch**: All products previously sold/purchased by customer are fetched from external system
- **Product Display** includes:
  - Product or item name
  - Purchase price
  - Customer-specific purchase history
- **Benefits**:
  - Accurate product selection
  - Faster issue identification
  - Improved customer experience

---

## External System Integration

### Overview

The helpdesk system integrates with an external Odoo instance running the `advanced_project_management_system` module for task management and CRM/Sales integration.

### Features

1. **Automatic Task Creation**:
   - Tasks created in external system when tickets are assigned
   - Tasks include ticket details, description, and customer information

2. **Task Synchronization**:
   - Tasks updated when tickets are reassigned
   - Tasks updated when tickets are escalated
   - Assignee changes reflected in external system

3. **Product Integration** (Hardware Support):
   - Fetches customer purchase history from external CRM
   - Displays products in portal for accurate issue reporting

### Configuration

External system connection is configured via System Parameters:
- `odoo_website_helpdesk.external_project_url`: External Odoo URL
- `odoo_website_helpdesk.external_project_db`: Database name
- `odoo_website_helpdesk.external_project_user`: API username
- `odoo_website_helpdesk.external_project_password`: API password

### Access External System

- **Website Menu**: "External System" menu item (visible to internal users only)
- **Location**: Website menu bar, next to FAQ
- **Functionality**: One-click redirect to external system in new tab

---

## External User Synchronization

### Overview

Automatically synchronize users from the external Odoo system to the local helpdesk system.

### Features

1. **Manual Synchronization**:
   - Menu: **Helpdesk > Configuration > Sync External Users**
   - Access: Helpdesk Manager and System Administrator only
   - **Sync Log Display**: Shows detailed log with success/error header
   - **Done Button**: Click to close with success animation after reviewing log

2. **Automatic Synchronization**:
   - **Scheduled Action**: Runs daily via cron job
   - **Automatic**: No manual intervention required
   - **Configurable**: Can adjust frequency in Scheduled Actions

### Sync Behavior

- **Fetches**: All active users from external system
- **Creates**: New users locally if they don't exist
- **Skips**: Existing users (prevents overwriting local data)
- **Password Sync**:
  - Attempts to fetch encrypted password from external system
  - Falls back to default password if access is restricted
  - Checks for `password_crypt` field availability
- **User Data Synced**:
  - Name
  - Login
  - Email
  - Mobile
  - Phone
  - Group: Internal User

### How to Use

1. **Configure External Connection**:
   - Go to **Settings > Technical > Parameters > System Parameters**
   - Set the four external connection parameters (URL, DB, User, Password)

2. **Manual Sync**:
   - Navigate to **Helpdesk > Configuration > Sync External Users**
   - Click "Start Synchronization"
   - Review the sync log
   - Click "Done" to close with success animation

3. **Automatic Sync**:
   - Verify scheduled action: **Settings > Technical > Automation > Scheduled Actions**
   - Look for "Sync External Users"
   - Runs daily by default

---

## Live Chat

### Overview

Real-time communication between customers and service providers directly from the ticket portal.

### Features

- **Customer Side**:
  - Access live chat from ticket details page
  - Send messages to assigned support staff
  - Receive real-time responses

- **Support Side**:
  - View chat messages in ticket form
  - Respond to customer inquiries
  - Chat history preserved with ticket

### Benefits

- Faster issue resolution
- Reduced back-and-forth emails
- Better customer experience
- Context preserved in ticket

---

## Customer Portal Features

### Ticket Management

- **Create Tickets**: Submit tickets for all support types
- **View Tickets**: See all submitted tickets in "My Tickets"
- **Track Status**: Monitor ticket progress through stages
- **Confirm Resolution**: Mark tickets as resolved from portal
- **Rate Service**: Provide feedback after resolution

### Live Chat

- Communicate with support staff in real-time
- Access from ticket details page

### Product Selection (Hardware Support)

- View previously purchased products
- See purchase history and prices
- Select accurate product for issue reporting

---

## Configuration

### System Parameters

Navigate to **Settings > Technical > Parameters > System Parameters**

#### External System Connection
- `odoo_website_helpdesk.external_project_url`
- `odoo_website_helpdesk.external_project_db`
- `odoo_website_helpdesk.external_project_user`
- `odoo_website_helpdesk.external_project_password`

### User Groups

#### Internal Users
- `helpdesk_user`: Basic helpdesk access
- `helpdesk_team_leader`: Team leader privileges
- `helpdesk_manager`: Manager privileges
- `helpdesk_ceo`: CEO/Executive access

#### Support-Specific Groups
- **Cloud Support**:
  - `helpdesk_cloud_engineer`
  - `helpdesk_cloud_manager`
  - `helpdesk_cloud_finance`
  
- **Software Support**:
  - `helpdesk_software_developer`
  - `helpdesk_software_scrum_master`
  - `helpdesk_software_manager`
  
- **Hardware Support**:
  - `helpdesk_hardware_sales`
  - `helpdesk_hardware_maintenance`
  - `helpdesk_hardware_manager`

#### Portal Users
- `group_nid_customer`: NID customer portal access
- `group_external_user_portal`: External user portal access

### Scheduled Actions

- **Sync External Users**: Daily synchronization of users from external system
  - Path: **Settings > Technical > Automation > Scheduled Actions**
  - Default: Runs daily
  - Customizable: Adjust frequency as needed

---

## Technical Details

### Module Information
- **Name**: Website Helpdesk Management
- **Version**: 18.0.1.0.21
- **Category**: Website
- **Author**: Simon Temesgen
- **License**: LGPL-3

### Dependencies
- base
- mail
- website
- project
- advanced_project_management_system
- portal
- sale_project
- hr_timesheet
- custom_notification
- contacts
- auth_signup
- web_login_styles

### Key Models
- `ticket.helpdesk`: Main ticket model
- `software.support`: Software support tickets
- `cloud.support`: Cloud support tickets
- `hardware.support`: Hardware support tickets
- `external.user.sync.wizard`: User synchronization wizard
- `res.users` (inherited): User sync logic and external system access

### Controllers
- `odoo_website_helpdesk`: Main helpdesk controller
- `software_controller`: Software support routes
- `cloud_controller`: Cloud support routes
- `hardware_controller`: Hardware support routes
- `website_ticket`: Portal ticket routes
- `external_link_controller`: External system redirect

---

## Support

For issues, questions, or feature requests, please contact the development team or submit a ticket through the helpdesk system.

---

**Last Updated**: January 28 2026 by Simon Temesgen
