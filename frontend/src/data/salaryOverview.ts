import type { Column } from "@/components/DataTable.vue"
import { api, downloadFile } from "@/data/api"
import { formatCurrency, formatDateShort } from "@/utils/format"
import type { Tone } from "@/utils/status"

const METHOD = "centhr.api.salary_overview"

/** One employee in the payroll period, from centhr.api.salary_overview.get_salary_overview. */
export interface SalaryRow {
	name: string
	employee_name: string
	company: string
	salary_mode: string | null
	bank_ac_no: string | null
	department: string | null
	designation: string | null
	status: string
	date_of_joining: string | null
	relieving_date: string | null
	assignment: string | null
	salary_structure: string | null
	structure_inactive: boolean
	base: number | null
	currency: string | null
	effective_from: string | null
	/** The assignment's payroll payable account, or else the company's. */
	payable_account: string | null
	salary_slip: string | null
	slip_status: string | null
	gross_pay: number | null
	total_deduction: number | null
	net_pay: number | null
}

export interface Period {
	from: string
	to: string
}

interface RowFilter {
	key: string
	label: string
	test: (row: SalaryRow, period: Period) => boolean
}

export interface Tile extends RowFilter {
	tone?: Tone
	/** A colour of its own for a figure that is neither good nor bad. */
	color?: "purple"
	icon: string
}

/** Without a company, every company the user can see. */
export function getSalaryOverview(company: string, period: Period) {
	return api<SalaryRow[]>(`${METHOD}.get_salary_overview`, { company, from_date: period.from, to_date: period.to })
}

/** The rows the page shows, in its order, as an Excel file. */
export function exportSalaryOverview(company: string, period: Period, employees: string[]) {
	return downloadFile(`${METHOD}.export_salary_overview`, { company, from_date: period.from, to_date: period.to, employees })
}

/** The stat tiles; each one also filters the table. */
export const TILES: Tile[] = [
	{ key: "active", label: "Total active", color: "purple", icon: "lucide-users", test: (r) => r.status === "Active" },
	{ key: "submitted", label: "Submitted", tone: "green", icon: "lucide-circle-check", test: (r) => r.slip_status === "Submitted" },
	{ key: "draft", label: "Draft", tone: "amber", icon: "lucide-file-pen", test: (r) => r.slip_status === "Draft" },
	{ key: "pending", label: "Pending", tone: "red", icon: "lucide-clock", test: (r) => r.status === "Active" && !r.salary_slip },
	{ key: "joined", label: "Joined this period", tone: "blue", icon: "lucide-user-plus", test: (r, p) => inPeriod(r.date_of_joining, p) },
	{ key: "exited", label: "Exited this period", tone: "gray", icon: "lucide-user-minus", test: (r, p) => inPeriod(r.relieving_date, p) },
]

/** The structure chips above the table. */
export const STRUCTURE_VIEWS: RowFilter[] = [
	{ key: "all", label: "All", test: () => true },
	{ key: "missing", label: "Missing structure", test: (r) => !r.assignment },
	{ key: "assigned", label: "Assigned", test: (r) => !!r.assignment },
	{ key: "inactive", label: "Inactive structure", test: (r) => r.structure_inactive },
]

/** Table columns the overview pages pick from; SalaryOverviewView renders the special cells. */
export const COLUMNS = {
	name: { key: "name", label: "Employee ID", width: "110px", sortable: true },
	employee_name: { key: "employee_name", label: "Employee name", width: "minmax(180px,1.8fr)", sortable: true, class: "font-medium" },
	company: { key: "company", label: "Company", width: "minmax(120px,1.2fr)", sortable: true, hideOnMobile: true },
	department: { key: "department", label: "Department", width: "minmax(130px,1.2fr)", sortable: true, hideOnMobile: true },
	designation: { key: "designation", label: "Designation", width: "minmax(130px,1.2fr)", sortable: true, hideOnMobile: true },
	salary_structure: { key: "salary_structure", label: "Current structure", width: "minmax(170px,1.6fr)", sortable: true },
	base: money("base", "Base salary"),
	gross_pay: money("gross_pay", "Gross pay"),
	total_deduction: money("total_deduction", "Deductions"),
	net_pay: money("net_pay", "Net pay"),
	effective_from: { key: "effective_from", label: "Effective since", width: "110px", sortable: true, format: (v) => formatDateShort(v) },
	date_of_joining: { key: "date_of_joining", label: "Joined", width: "110px", sortable: true, format: (v) => formatDateShort(v) },
	relieving_date: { key: "relieving_date", label: "Relieved", width: "110px", sortable: true, format: (v) => formatDateShort(v) },
	payable_account: { key: "payable_account", label: "Payable account", width: "minmax(150px,1.2fr)", sortable: true, hideOnMobile: true, format: (v) => accountLabel(v) },
	slip_status: { key: "slip_status", label: "Payroll status", width: "110px", sortable: true },
	actions: { key: "actions", label: "", width: "200px", align: "right" },
} satisfies Record<string, Column>

export function countBy(filters: RowFilter[], rows: SalaryRow[], period: Period): Record<string, number> {
	return Object.fromEntries(filters.map((f) => [f.key, rows.filter((r) => f.test(r, period)).length]))
}

export function compareRows(a: SalaryRow, b: SalaryRow, key: string): number {
	const x = a[key as keyof SalaryRow] ?? ""
	const y = b[key as keyof SalaryRow] ?? ""
	return typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y))
}

/** A right-aligned amount in the row's currency. */
function money(key: string, label: string): Column {
	return { key, label, width: "130px", align: "right", sortable: true, format: (v, r) => formatCurrency(v, r.currency) }
}

export interface DepartmentGroup {
	key: string
	label: string
	rows: SalaryRow[]
	submitted: number
	draft: number
	pending: number
}

/** Rows by department, in name order with employees without one last, each with its payroll progress. */
export function groupByDepartment(rows: SalaryRow[]): DepartmentGroup[] {
	const groups = new Map<string, SalaryRow[]>()
	for (const row of rows) groups.set(row.department || "", [...(groups.get(row.department || "") || []), row])
	return [...groups.entries()]
		.sort(([a], [b]) => (!a ? 1 : !b ? -1 : a.localeCompare(b)))
		.map(([department, members]) => ({
			key: department || "-",
			label: department || "No department",
			rows: members,
			submitted: members.filter((r) => r.slip_status === "Submitted").length,
			draft: members.filter((r) => r.slip_status === "Draft").length,
			pending: members.filter((r) => r.status === "Active" && !r.salary_slip).length,
		}))
}

/** The part of an account name people recognise it by: "2100 - Payroll Payable - AC" reads "Payroll Payable". */
export function accountLabel(account: string | null): string {
	if (!account) return ""
	const parts = account.split(" - ")
	return parts.length > 2 ? parts.slice(1, -1).join(" - ") : account
}

export function inPeriod(date: string | null, period: Period): boolean {
	return !!date && period.from <= date && date <= period.to
}
