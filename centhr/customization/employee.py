import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_field
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

PREFERRED_CONTACT_EMAIL = "Company Email"

# Employee fields HR must fill. Reports To is handled apart: it is required only
# when No Line Manager is not ticked (see payroll.validate_line_manager).
MANDATORY_FIELDS = (
	"first_name",
	"gender",
	"date_of_birth",
	"date_of_joining",
	"status",
	"department",
	"designation",
	"employment_type",
	"grade",
	"cost_center",
	"channel",
	"company_email",
	"holiday_list",
	"default_shift",
	"salary_structure",
	"employee_base",
	"from_date",
	"payroll_payable_account",
	"marital_status",
)


def create_custom_fields():
	custom_fields = {
		"Employee": [
			{
				"fieldname": "territory",
				"fieldtype": "Link",
				"label": "Territory",
				"options": "Territory",
				"insert_after": "branch",
			},
			{
				"fieldname": "cost_center",
				"fieldtype": "Link",
				"label": "Cost Center",
				"options": "Cost Center",
				"insert_after": "grade",
			},
			{
				"fieldname": "channel",
				"fieldtype": "Link",
				"label": "Channel",
				"options": "Channel",
				"insert_after": "cost_center",
			},
			{
				"fieldname":"cross_company_reports",
				"fieldtype":"Check",
				"label":"Cross Company Reports",
				"insert_after":"reports_to",
				"description":"Check this box if the employee reports to employees from other company."
			},
			{
				"fieldname":"cross_company",
				"fieldtype":"Link",
				"label":"Cross Company",
				"options":"Company",
				"insert_after":"cross_company_reports",
				"depends_on":"eval:doc.cross_company_reports == 1",
				"mandatory_depends_on":"eval:doc.cross_company_reports == 1"
    
			},
			{
				"fieldname":"salary_structure",
				"fieldtype":"Link",
				"label":"Salary Structure",
				"options":"Salary Structure",
				"insert_after":"salary_mode",
					"reqd":1
			},
			{
				"fieldname":"employee_base",
				"fieldtype":"Float",
				"label":"Employee Base",
				"insert_after":"salary_structure",
				"reqd":1
			},
			{
				"fieldname":"from_date",
				"fieldtype":"Date",
				"label":"From Date",
				"insert_after":"employee_base",
				"reqd":1
			},
			{
				"fieldname":"payroll_payable_account",
				"fieldtype":"Link",
				"label":"Payroll Payable Account",
				"options":"Account",
				"insert_after":"from_date",
				"reqd":1,
				"link_filters": '[["Account","account_type","=","Payable"]]'
			},
			{
				"fieldname":"custom_no_line_manager",
				"fieldtype":"Check",
				"label":"No Line Manager",
				"insert_after":"cross_company",
				"description":"Check this box if the employee does not have a line manager."
			}
   
		]
	}

	for doctype, fields in custom_fields.items():
		for field in fields:
			if not frappe.db.exists("Custom Field", {"dt": doctype, "fieldname": field["fieldname"]}):
				create_custom_field(doctype, field)
				frappe.db.commit()
				frappe.clear_cache(doctype=doctype)

	set_mandatory_fields()
	set_preferred_contact_email()


def set_preferred_contact_email():
	make_property_setter(
		"Employee", "prefered_contact_email", "default", PREFERRED_CONTACT_EMAIL, "Text",
		validate_fields_for_doctype=False,
	)
	make_property_setter(
		"Employee", "prefered_contact_email", "read_only", "1", "Check", validate_fields_for_doctype=False
	)
	frappe.clear_cache(doctype="Employee")


def set_mandatory_fields():
	for fieldname in MANDATORY_FIELDS:
		make_property_setter("Employee", fieldname, "reqd", "1", "Check", validate_fields_for_doctype=False)
	frappe.clear_cache(doctype="Employee")


def delete_custom_fields():
	custom_fields_to_delete = {"Employee": ["territory", "cost_center", "channel", "cross_company_reports", "cross_company", "salary_structure", 
                                         "employee_base", "from_date", "payroll_payable_account", "custom_no_line_manager"]}

	for doctype, fields in custom_fields_to_delete.items():
		for field_name in fields:
			if frappe.db.exists("Custom Field", {"dt": doctype, "fieldname": field_name}):
				frappe.delete_doc("Custom Field", f"{doctype}-{field_name}", ignore_missing=True)
				frappe.db.commit()
				frappe.clear_cache(doctype=doctype)

	frappe.db.delete(
		"Property Setter",
		{"doc_type": "Employee", "field_name": ("in", MANDATORY_FIELDS), "property": "reqd"},
	)
	frappe.db.delete(
		"Property Setter",
		{
			"doc_type": "Employee",
			"field_name": "prefered_contact_email",
			"property": ("in", ["default", "read_only"]),
		},
	)
	frappe.clear_cache(doctype="Employee")


def enforce_preferred_contact_email(doc, method=None):
	# Preferred Contact Email is read only and always Company Email, also for API and import records
	doc.prefered_contact_email = PREFERRED_CONTACT_EMAIL
	doc.prefered_email = doc.company_email


def validate_cross_company(doc, method=None):
	if not doc.cross_company_reports:
		doc.cross_company = None
		return
	if doc.cross_company == doc.company:
		frappe.throw(_("Employee Company and Cross Reporting Company cannot be the same"))
