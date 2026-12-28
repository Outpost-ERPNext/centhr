app_name = "centhr"
app_title = "CentHR"
app_publisher = "Outpost Work LLP"
app_description = "centhr"
app_email = "harpreet@outpost.work"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
add_to_apps_screen = [
	{
		"name": "centhr",
		"logo": "/assets/centhr/images/centhr-logo.svg",
		"title": "CentHR",
		"route": "/centhr",
		"has_permission": "centhr.api.permission.has_app_permission",
	}
]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/centhr/css/centhr.css"
# app_include_js = "/assets/centhr/js/centhr.js"

# include js, css files in header of web template
# web_include_css = "/assets/centhr/css/centhr.css"
# web_include_js = "/assets/centhr/js/centhr.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "centhr/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
webform_include_js = {
	"Employee Checkin": "public/js/web_form_otp.js",
	"Leave Application": "public/js/web_form_otp.js",
	"Attendance Request": "public/js/web_form_otp.js",
	"Employee Advance": "public/js/web_form_otp.js",
	"Expense Claim": "public/js/web_form_otp.js",
}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "centhr/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# serve the frappe-ui frontend (frontend/) for every path under /centhr
website_route_rules = [
	{"from_route": "/centhr/<path:app_path>", "to_route": "centhr"},
]

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "centhr.utils.jinja_methods",
# 	"filters": "centhr.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "centhr.install.before_install"
after_install = [
	"centhr.customization.employee.create_custom_fields",
	"centhr.customization.leave_application.create_custom_fields",
	"centhr.customization.payroll_entry.create_custom_fields",
	"centhr.customization.payroll.create_custom_fields",
	"centhr.customization.employee_advance.create_custom_fields",
	"centhr.customization.expense_claim.create_custom_fields",
	"centhr.customization.leave_type.create_custom_fields",
	"centhr.customization.leave_policy.create_custom_fields",
	"centhr.leave_policy.setup.setup_leave_policy",
	"centhr.customization.attendance_request.setup_attendance_approval",
	"centhr.customization.employee_advance_workflow.setup_employee_advance_approval",
	"centhr.iou.setup.setup_iou",
	"centhr.customization.holiday_list.create_custom_fields",
	"centhr.customization.department.create_custom_fields",
	"centhr.customization.department_transfer.setup_department_transfer_approval",
	"centhr.pms.company_access.create_super_hr_role",
	"centhr.pms.company_access.grant_reference_access",
]
after_migrate = [
	"centhr.customization.employee.create_custom_fields",
	"centhr.customization.leave_application.create_custom_fields",
	"centhr.customization.payroll_entry.create_custom_fields",
	"centhr.customization.payroll.create_custom_fields",
	"centhr.customization.employee_advance.create_custom_fields",
	"centhr.customization.expense_claim.create_custom_fields",
	"centhr.customization.leave_type.create_custom_fields",
	"centhr.customization.leave_policy.create_custom_fields",
	"centhr.leave_policy.setup.setup_leave_policy",
	"centhr.customization.attendance_request.setup_attendance_approval",
	"centhr.customization.employee_advance_workflow.setup_employee_advance_approval",
	"centhr.iou.setup.setup_iou",
	"centhr.customization.holiday_list.create_custom_fields",
	"centhr.customization.department.create_custom_fields",
	"centhr.customization.department_transfer.setup_department_transfer_approval",
	"centhr.api.migrate.registry.ensure_standard_rows",
	"centhr.pms.company_access.create_super_hr_role",
	"centhr.pms.company_access.grant_reference_access",
	"centhr.customization.workspace_sidebar.add_department_transfer",
]

# Uninstallation
# ------------

# before_uninstall = "centhr.uninstall.before_uninstall"
after_uninstall = [
	"centhr.customization.employee.delete_custom_fields",
	"centhr.customization.holiday_list.delete_custom_fields",
	"centhr.customization.department.delete_custom_fields",
	"centhr.customization.leave_type.delete_custom_fields",
	"centhr.customization.leave_policy.delete_custom_fields",
	"centhr.customization.employee_advance.delete_custom_fields",
	"centhr.customization.expense_claim.delete_custom_fields",
]

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "centhr.utils.before_app_install"
# after_app_install = "centhr.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "centhr.utils.before_app_uninstall"
# after_app_uninstall = "centhr.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "centhr.build.after_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "centhr.notifications.get_notification_config"

# Awesome Bar
# -----------
# Extra search results: list of dicts with label, description, route, index.
# route: ["List", "ToDo"], "/desk/docs/some/page", or "https://example.com"
# awesomebar_search = ["centhr.search.awesomebar_results"]

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

doctype_js = {"Employee": "public/js/employee.js", "Holiday List": "public/js/holiday_list.js"}

# Payroll saves its journal entries as drafts, for Accounts to submit
override_doctype_class = {"Payroll Entry": "centhr.overrides.payroll_entry.CentHRPayrollEntry"}

doc_events = {
	# Tells requesters when a workflow approves or rejects their document (CentHR Notifications page)
	"*": {"on_change": "centhr.api.notifications.notify_workflow_change"},
	"Holiday List": {
		"validate": "centhr.api.holiday_list.validate_active",
		"on_update": [
			"centhr.api.holiday_list.apply_active_list",
			"centhr.api.holiday_list.sync_leave_period",
		],
	},
	"User": {"on_update": "centhr.pms.company_access.on_user_update"},
	"Employee": {
		"validate": [
			"centhr.customization.employee.validate_cross_company",
			"centhr.customization.employee.enforce_preferred_contact_email",
			"centhr.customization.payroll.validate_line_manager",
			"centhr.api.holiday_list.set_employee_holiday_list",
		],
		"after_insert": "centhr.api.post.employee.enqueue_employee_sync",
		"on_update": [
			"centhr.role_management.cross_company_role.sync_cross_company_permissions",
			"centhr.pms.company_access.on_employee_update",
			"centhr.api.employee_salary.sync_salary_structure_assignment",
			"centhr.api.update.employee.enqueue_employee_update",
		],
		"on_trash": [
			"centhr.role_management.cross_company_role.remove_cross_company_permissions",
			"centhr.api.delete.employee.enqueue_employee_delete",
		],
	},
	"Department": {
		"before_validate": "centhr.customization.department.allow_default_departments",
		"after_insert": "centhr.api.department.enqueue_department_sync",
		"on_update": "centhr.api.department.enqueue_department_update",
		"on_trash": "centhr.api.department.enqueue_department_delete",
	},
	"Leave Application": {
		"before_insert": "centhr.api.otp.web_form.validate_web_form_otp",
		"on_submit": "centhr.api.post.leave_application.enqueue_leave_application_sync",
		"on_cancel": "centhr.api.delete.leave_application.enqueue_leave_application_cancel",
		"on_trash": "centhr.api.delete.leave_application.enqueue_leave_application_delete",
	},
	"Attendance": {
		"on_submit": "centhr.api.post.attendance.enqueue_attendance_sync",
		"on_cancel": "centhr.api.delete.attendance.enqueue_attendance_cancel",
		"on_trash": "centhr.api.delete.attendance.enqueue_attendance_delete",
	},
	"Attendance Request": {
		"before_insert": [
			"centhr.api.otp.web_form.validate_web_form_otp",
			"centhr.api.web_form.attendance_request.before_insert",
		],
		"after_insert": "centhr.api.web_form.attendance_request.after_insert",
	},
	"Employee Advance": {
		"before_insert": "centhr.api.otp.web_form.validate_web_form_otp",
		"after_insert": "centhr.api.post.employee_advance.enqueue_employee_advance_sync",
		"on_update": "centhr.api.update.employee_advance.enqueue_employee_advance_update",
		"on_cancel": "centhr.api.update.employee_advance.enqueue_employee_advance_update",
		"on_update_after_submit": "centhr.api.update.employee_advance.enqueue_employee_advance_update",
		"on_trash": "centhr.api.delete.employee_advance.enqueue_employee_advance_delete",
	},
	"Expense Claim": {
		"before_insert": "centhr.api.otp.web_form.validate_web_form_otp",
		"after_insert": "centhr.api.post.expense_claim.enqueue_expense_claim_sync",
		"on_update": "centhr.api.update.expense_claim.enqueue_expense_claim_update",
		"on_cancel": "centhr.api.update.expense_claim.enqueue_expense_claim_update",
		"on_update_after_submit": "centhr.api.update.expense_claim.enqueue_expense_claim_update",
		"on_trash": "centhr.api.delete.expense_claim.enqueue_expense_claim_delete",
	},
	# Only payments of IOUs, see centhr.api.post.payment_entry.is_iou_payment
	"Payment Entry": {
		"after_insert": "centhr.api.post.payment_entry.enqueue_payment_entry_sync",
		"on_update": "centhr.api.update.payment_entry.enqueue_payment_entry_update",
		"on_cancel": "centhr.api.update.payment_entry.enqueue_payment_entry_update",
		"on_update_after_submit": "centhr.api.update.payment_entry.enqueue_payment_entry_update",
		"on_trash": "centhr.api.delete.payment_entry.enqueue_payment_entry_delete",
	},
	"Leave Policy": {"validate": "centhr.leave_policy.company.validate_leave_policy"},
	"Leave Policy Assignment": {"validate": "centhr.leave_policy.company.validate_leave_policy_assignment"},
	"Leave Allocation": {
		"validate": "centhr.leave_policy.company.validate_leave_allocation",
		"after_insert": "centhr.api.post.leave_allocation.enqueue_leave_allocation_sync",
		"on_update": "centhr.api.update.leave_allocation.enqueue_leave_allocation_update",
		"on_cancel": "centhr.api.update.leave_allocation.enqueue_leave_allocation_update",
		"on_update_after_submit": "centhr.api.update.leave_allocation.enqueue_leave_allocation_update",
		"on_trash": "centhr.api.delete.leave_allocation.enqueue_leave_allocation_delete",
	},
	"Employee Checkin": {
		"before_insert": "centhr.api.otp.web_form.validate_web_form_otp",
		"after_insert": [
			"centhr.api.post.employee_checkin.enqueue_employee_checkin_sync",
			"centhr.api.employee_checkin_attendance.mark_attendance_from_checkin",
		],
		"on_update": "centhr.api.update.employee_checkin.enqueue_employee_checkin_update",
		"on_trash": "centhr.api.delete.employee_checkin.enqueue_employee_checkin_delete",
	},
	"Shift Type": {
		"after_insert": "centhr.api.post.shift_type.enqueue_shift_type_sync",
		"on_update": "centhr.api.update.shift_type.enqueue_shift_type_update",
		"on_trash": "centhr.api.delete.shift_type.enqueue_shift_type_delete",
	},
	"Salary Component": {
		"after_insert": "centhr.api.post.salary_component.enqueue_salary_component_sync",
		"on_update": "centhr.api.update.salary_component.enqueue_salary_component_update",
		"on_trash": "centhr.api.delete.salary_component.enqueue_salary_component_delete",
	},
	"Salary Structure": {
		"after_insert": "centhr.api.post.salary_structure.enqueue_salary_structure_sync",
		"on_update": "centhr.api.update.salary_structure.enqueue_salary_structure_update",
		"on_cancel": "centhr.api.update.salary_structure.enqueue_salary_structure_update",
		"on_update_after_submit": "centhr.api.update.salary_structure.enqueue_salary_structure_update",
		"on_trash": [
			"centhr.api.delete.salary_structure.enqueue_salary_structure_delete",
			# Confidential rules name their structure (Payroll Structure Rule)
			"centhr.payroll_dashboard.confidential.on_structure_change",
		],
		"after_rename": "centhr.payroll_dashboard.confidential.on_structure_change",
	},
	"Salary Structure Assignment": {
		"after_insert": "centhr.api.post.salary_structure_assignment.enqueue_salary_structure_assignment_sync",
		"on_update": "centhr.api.update.salary_structure_assignment.enqueue_salary_structure_assignment_update",
		"on_cancel": "centhr.api.update.salary_structure_assignment.enqueue_salary_structure_assignment_update",
		"on_update_after_submit": "centhr.api.update.salary_structure_assignment.enqueue_salary_structure_assignment_update",
		"on_trash": "centhr.api.delete.salary_structure_assignment.enqueue_salary_structure_assignment_delete",
	},
	"Additional Salary": {
		"after_insert": "centhr.api.post.additional_salary.enqueue_additional_salary_sync",
		"on_update": "centhr.api.update.additional_salary.enqueue_additional_salary_update",
		"on_cancel": "centhr.api.update.additional_salary.enqueue_additional_salary_update",
		"on_update_after_submit": "centhr.api.update.additional_salary.enqueue_additional_salary_update",
		"on_trash": "centhr.api.delete.additional_salary.enqueue_additional_salary_delete",
	},
	"Payroll Entry": {
		"after_insert": "centhr.api.post.payroll_entry.enqueue_payroll_entry_sync",
		"on_update": "centhr.api.update.payroll_entry.enqueue_payroll_entry_update",
		"on_cancel": "centhr.api.update.payroll_entry.enqueue_payroll_entry_update",
		"on_update_after_submit": "centhr.api.update.payroll_entry.enqueue_payroll_entry_update",
		"on_trash": "centhr.api.delete.payroll_entry.enqueue_payroll_entry_delete",
	},
	# Only the roles CentHr Settings names may submit salary slips, wherever they are submitted
	"Salary Slip": {
		"before_submit": "centhr.payroll_dashboard.permissions.check_slip_submission",
	},
	# The PMS DocTypes are added below, see PMS_SYNC_EVENTS
	# A payment request is Paid once the bank entry made for it is submitted
	"Journal Entry": {
		# Payroll accrual entries are drafts here, and are made as drafts on the entity sites right away
		"after_insert": "centhr.api.post.journal_entry.enqueue_journal_entry_sync",
		"on_submit": [
			"centhr.centhr.doctype.payment_request_form.payment_request_form.follow_bank_entry",
			"centhr.api.post.journal_entry.enqueue_journal_entry_sync",
		],
		"on_cancel": "centhr.centhr.doctype.payment_request_form.payment_request_form.follow_bank_entry",
		"on_trash": "centhr.centhr.doctype.payment_request_form.payment_request_form.follow_bank_entry",
	},
}

# PMS records are copied to the company sites that take them (CentHr Settings > Send PMS Records)
PMS_SYNC_EVENTS = {
	"after_insert": "centhr.api.post.pms.enqueue_pms_sync",
	"on_update": "centhr.api.update.pms.enqueue_pms_update",
	"on_cancel": "centhr.api.update.pms.enqueue_pms_update",
	"on_update_after_submit": "centhr.api.update.pms.enqueue_pms_update",
	"on_trash": "centhr.api.delete.pms.enqueue_pms_delete",
}
doc_events.update(
	{
		doctype: PMS_SYNC_EVENTS
		for doctype in (
			"KPI UOM",
			"PMS Question Trait",
			"PMS Question",
			"PMS Settings",
			"PMS Employee Relationship",
			"KPI Template",
			"KPI Result",
			"PMS 360 Degree",
			"PMS Questionnaire",
			"PMS Form Allocation",
			"PMS Question Form",
			"PMS Score Sheet",
		)
	}
)

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"centhr.tasks.all"
# 	],
# 	"daily": [
# 		"centhr.tasks.daily"
# 	],
# 	"hourly": [
# 		"centhr.tasks.hourly"
# 	],
# 	"weekly": [
# 		"centhr.tasks.weekly"
# 	],
# 	"monthly": [
# 		"centhr.tasks.monthly"
# 	],
# }

scheduler_events = {
	"daily": [
		"centhr.leave_policy.allocation.allocate_yearly_leaves",
		"centhr.leave_policy.allocation.accrue_annual_leave",
		"centhr.iou.scheduler.send_due_reminders",
		"centhr.iou.scheduler.schedule_salary_recovery",
		"centhr.pms.kpi.copy_templates_to_current_month",
		"centhr.pms.reminders.send_todays_notices",
		"centhr.pms.peers.refresh_all_companies",
		"centhr.payroll_dashboard.auto_attendance.mark_current_cycles",
	],
	"hourly": [
		"centhr.iou.scheduler.escalate_to_proxies",
	],
}

# HR sees these for their own companies only, Super HR for all of them
COMPANY_DOCTYPES = (
	# PMS
	"PMS Settings",
	"PMS Employee Relationship",
	"PMS 360 Degree",
	"PMS Questionnaire",
	"PMS Form Allocation",
	"PMS Question Form",
	"PMS Score Sheet",
	# Payroll
	"Additional Salary",
	"Arrear",
	"Employee Incentive",
	"Gratuity",
	"Overtime Slip",
	"Payroll Correction",
	"Payroll Period",
	"Retention Bonus",
	"Salary Structure",
	# Leave, attendance and shifts
	"Attendance",
	"Attendance Request",
	"Leave Allocation",
	"Leave Application",
	"Leave Encashment",
	"Leave Period",
	"Shift Assignment",
	"Shift Request",
	# Other requests
	"Department Transfer",
	"Employee Advance",
	"Expense Claim",
)

# Records that may belong to no company, and then are shared by all of them
SHARED_COMPANY_DOCTYPES = (
	"Employee Promotion",
	"Employee Transfer",
	"Income Tax Slab",
	"Leave Adjustment",
	"Leave Policy Assignment",
	"Payroll Master Sheet",
	"Payroll Reminder",
	"Payroll Structure Rule",
	"Salary Withholding",
)

COMPANY = "centhr.pms.company_access."
# Salary slips, assignments and payroll entries also follow the confidential structure rules
CONFIDENTIAL_DOCTYPES = {
	"Salary Slip": "centhr.payroll_dashboard.confidential.get_structure_conditions",
	"Salary Structure Assignment": "centhr.payroll_dashboard.confidential.get_assignment_conditions",
	"Payroll Entry": "centhr.payroll_dashboard.confidential.get_entry_conditions",
}

permission_query_conditions = {
	"KPI Template": "centhr.pms.permissions.get_permission_query_conditions",
	"KPI Result": "centhr.pms.permissions.get_permission_query_conditions",
	"Employee": COMPANY + "get_employee_conditions",
	"PMS Question": COMPANY + "get_question_conditions",
	**{doctype: COMPANY + "get_company_conditions" for doctype in COMPANY_DOCTYPES},
	**{doctype: COMPANY + "get_optional_company_conditions" for doctype in SHARED_COMPANY_DOCTYPES},
	**{doctype: [COMPANY + "get_company_conditions", rule] for doctype, rule in CONFIDENTIAL_DOCTYPES.items()},
}

has_permission = {
	"KPI Template": "centhr.pms.permissions.has_permission",
	"KPI Result": "centhr.pms.permissions.has_permission",
	"Employee": COMPANY + "has_employee_permission",
	"PMS Question": COMPANY + "has_question_permission",
	**{doctype: COMPANY + "has_company_permission" for doctype in (*COMPANY_DOCTYPES, *SHARED_COMPANY_DOCTYPES)},
	"Salary Slip": [COMPANY + "has_company_permission", "centhr.payroll_dashboard.confidential.has_structure_permission"],
	"Salary Structure Assignment": [
		COMPANY + "has_company_permission",
		"centhr.payroll_dashboard.confidential.has_structure_permission",
	],
	"Payroll Entry": [COMPANY + "has_company_permission", "centhr.payroll_dashboard.confidential.has_entry_permission"],
}

# Testing
# -------

# before_tests = "centhr.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "centhr.custom.task.CustomTaskMixin"
# }
extend_doctype_class = {
	"Leave Application": ["centhr.overrides.leave_application.CentHRLeaveApplication"],
	"Attendance Request": ["centhr.overrides.attendance_request.CentHRAttendanceRequest"],
	"Employee Advance": ["centhr.overrides.employee_advance.CentHREmployeeAdvance"],
	"Expense Claim": ["centhr.overrides.expense_claim.CentHRExpenseClaim"],
}

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "centhr.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "centhr.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["centhr.utils.before_request"]
# after_request = ["centhr.utils.after_request"]

# Job Events
# ----------
# before_job = ["centhr.utils.before_job"]
# after_job = ["centhr.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"centhr.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []
