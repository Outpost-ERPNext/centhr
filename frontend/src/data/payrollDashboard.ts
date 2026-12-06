import { ref, watch, type InjectionKey, type Ref } from "vue"
import { api, downloadFile } from "@/data/api"
import { formatDateShort } from "@/utils/format"
import type { PayrollRun } from "@/data/payrollRun"
import type { SalaryRow } from "@/data/salaryOverview"
import type { Tone } from "@/utils/status"

export const METHOD = "centhr.payroll_dashboard.api"

/** The company (empty for all) and pay cycle every tab works on. */
export interface Scope {
	company: string
	from: string
	to: string
}

/** Opens an employee's quick view; the dashboard provides it to its tabs. */
export const OPEN_EMPLOYEE: InjectionKey<(employee: string) => void> = Symbol("openEmployee")

/** What a tab may ask of the dashboard around it. */
export interface DashboardActions {
	/** The audit says how many of its checks fail, for the badge on its tab. */
	setAuditIssues: (count: number | null) => void
	/** Count the advances and obligations again, after a tab changed them. */
	reloadCounts: () => void
	openSettings: () => void
}
export const DASHBOARD: InjectionKey<DashboardActions> = Symbol("payrollDashboard")

export const TABS = [
	{ key: "audit", label: "Pre-Check Audit", icon: "lucide-shield-check" },
	{ key: "employees", label: "Employees", icon: "lucide-users" },
	{ key: "attendance", label: "Attendance", icon: "lucide-calendar-check" },
	{ key: "processing", label: "Payroll Processing", icon: "lucide-banknote" },
	{ key: "analytics", label: "Analytics", icon: "lucide-chart-column" },
	{ key: "advances", label: "Advances & Deductions", icon: "lucide-hand-coins" },
	{ key: "reports", label: "Reports", icon: "lucide-file-text" },
	{ key: "compliance", label: "Compliance", icon: "lucide-landmark" },
] as const
export type TabKey = (typeof TABS)[number]["key"]

/** Counted for the tab badges: advances still to recover, and obligations past or near their deadline. */
export interface TabCounts {
	advances: number
	overdue: number
	due_soon: number
}

export interface AuditCard {
	key: string
	label: string
	count: number
	info?: boolean
}
export interface AuditRow extends SalaryRow {
	issues: Record<string, string>
	hold: string | null
	hold_reason: string | null
	hold_to?: string
	hold_cycles?: number
	/** Held for as long as HRMS allows, so until someone releases it. */
	hold_until_released?: boolean
	hold_by?: string
	/** When the last reminder of the cycle about this employee went out. */
	reminded_on: string | null
	attendance: AttendanceCounts
}
export interface AttendanceCounts {
	working_days: number
	present: number
	work_from_home: number
	half_day: number
	paid_leave: number
	unpaid_leave: number
	absent: number
	unmarked: number
	/** Days with a check-in and no attendance, or marked Absent. */
	checkin_mismatch: number
	/** Days without attendance in an open leave application or a draft attendance request. */
	pending_leave: number
	pending_request: number
	holidays: number
	paid_days: number
}
export interface Slip {
	name: string
	employee: string
	employee_name: string
	department: string | null
	status: string
	docstatus: number
	payroll_entry: string | null
	currency: string
	total_working_days: number
	payment_days: number
	absent_days: number
	leave_without_pay: number
	gross_pay: number
	total_deduction: number
	net_pay: number
	mode_of_payment: string | null
	bank_name: string | null
	bank_account_no: string | null
	/** Deducted to recover employee advances (IOUs). */
	iou_deduction: number
}
export interface Totals {
	headcount: number
	gross_pay: number
	total_deduction: number
	net_pay: number
}
export interface Obligation {
	name: string
	obligation_name: string
	company: string
	/** The company's currency; every amount of the obligation is in it. */
	currency: string
	frequency: string
	liability_account: string
	payment_account: string | null
	payable: number
	remitted: number
	balance: number
	accruals: Voucher[]
	payments: Voucher[]
	deadline: string
	/** Days until the deadline; negative once it has passed. */
	days_left: number
	status: "Settled" | "On Track" | "Due Soon" | "Overdue"
	requests: PaymentRequest[]
	/** A request that still waits to be approved or paid; a new one cannot be made meanwhile. */
	open_request: string | null
}
export interface Voucher {
	voucher_type: string
	voucher_no: string
	date: string
	amount: number
}
/** A Payment Request Form: Accounts approves it before the bank entry is made. */
export interface PaymentRequest {
	name: string
	status: "Pending Approval" | "Approved" | "Rejected" | "Paid"
	amount: number
	currency: string | null
	payment_account: string | null
	/** The challan or remittance number. */
	reference?: string | null
	journal_entry: string | null
	requested_by_name: string | null
	approved_by_name: string | null
	approved_on: string | null
	rejection_reason: string | null
	creation: string
	/** The user may approve or reject it now. */
	can_decide: boolean
}
export const REQUEST_TONES: Record<PaymentRequest["status"], Tone> = {
	"Pending Approval": "amber",
	Approved: "blue",
	Rejected: "red",
	Paid: "green",
}
export interface ObligationBreakdown {
	obligation_name: string
	/** The schedule's period. */
	from_date: string
	to_date: string
	components: string[]
	/** One per contributing employee, with each salary slip of the cycle that carried the components. */
	rows: {
		employee: string
		employee_name: string
		department: string | null
		designation: string | null
		salary_slips: string[]
		currency: string
		components: Record<string, number>
		amount: number
	}[]
	employees: number
	total: number
	payable: number
	/** Booked to the liability account without a salary slip. */
	difference: number
}
export interface PayoutList {
	payroll_entry: string
	rows: { name: string; employee: string; employee_name: string; department: string | null; status: string; currency: string; net_pay: number; paid_by: string | null; bank_name: string | null; bank_account_no: string | null; missing_account: boolean }[]
	total: number
	missing_accounts: number
}

export const args = (scope: Scope) => ({ company: scope.company || undefined, from_date: scope.from, to_date: scope.to })

export interface BulkResult {
	done: string[]
	failed: { name: string; error: string }[]
}
export const getAudit = (scope: Scope) =>
	api<{ cards: AuditCard[]; rows: AuditRow[]; auto_attendance: boolean }>(`${METHOD}.get_audit`, args(scope))
/** `cycles` pay cycles from this one on; 0 holds the salary until it is released. */
export const setHold = (employee: string, scope: Scope, reason: string, cycles = 1) =>
	api<string>(`${METHOD}.set_payroll_hold`, { employee, from_date: scope.from, to_date: scope.to, reason, cycles })
export const releaseHold = (withholding: string) => api(`${METHOD}.release_payroll_hold`, { withholding })
export const releaseHolds = (withholdings: string[]) => api<BulkResult>(`${METHOD}.release_payroll_holds`, { withholdings })
export const deleteNegativeSlips = (scope: Scope) => api<BulkResult>(`${METHOD}.delete_negative_salary_slips`, args(scope))
export const markAutoAttendance = (scope: Scope) =>
	api<{ employees: number; created: number; skipped: number }>(`${METHOD}.mark_auto_attendance`, args(scope))
/** A working day of the cycle without attendance, or marked Absent, that HR can mark. */
export interface AttendanceDay {
	date: string
	/** The attendance's status; none when the day is unmarked. */
	status: string | null
	attendance: string | null
	/** The first check-in of the day. */
	checkin: string | null
}
export const getAttendanceDays = (employee: string, scope: Scope) =>
	api<AttendanceDay[]>(`${METHOD}.get_attendance_days`, { employee, from_date: scope.from, to_date: scope.to })
export const markEmployeeAttendance = (employee: string, scope: Scope, days: { date: string; status: string }[]) =>
	api<{ done: string[]; failed: { name: string; error: string }[] }>(`${METHOD}.mark_employee_attendance`, {
		employee,
		from_date: scope.from,
		to_date: scope.to,
		days,
	})
/** Without `employees`, everyone in the cycle with something open. */
export const sendReminders = (scope: Scope, employees?: string[]) =>
	api<{ sent: number; recipients: string[] }>(`${METHOD}.send_payroll_reminders`, { ...args(scope), employees })
export const getPayoutList = (payrollEntry: string) => api<PayoutList>(`${METHOD}.get_payout_list`, { payroll_entry: payrollEntry })
export const exportPayoutList = (payrollEntry: string) => downloadFile(`${METHOD}.export_payout_list`, { payroll_entry: payrollEntry })
export const decidePaymentRequest = (name: string, approve: boolean, reason?: string) =>
	api<{ name: string; status: string }>(`${METHOD}.decide_payment_request`, { name, approve: approve ? 1 : 0, reason })
export const getObligationBreakdown = (obligation: string, scope: Scope) =>
	api<ObligationBreakdown>(`${METHOD}.get_obligation_breakdown`, { obligation, from_date: scope.from, to_date: scope.to })
export const exportObligationBreakdown = (obligation: string, scope: Scope) =>
	downloadFile(`${METHOD}.export_obligation_breakdown`, { obligation, from_date: scope.from, to_date: scope.to })
export const getAttendance = (scope: Scope) =>
	api<(AttendanceCounts & Record<string, any>)[]>(`${METHOD}.get_attendance`, args(scope))
export const getProcessing = (scope: Scope) =>
	api<{ totals: Totals; previous: Totals & { from_date: string; to_date: string }; runs: PayrollRun[]; slips: Slip[]; confidential_batches: Record<string, string> }>(
		`${METHOD}.get_processing`,
		args(scope)
	)
export const updateSlips = (action: "submit" | "recalculate" | "delete", names: string[]) =>
	api<BulkResult>(`${METHOD}.update_salary_slips`, { action, names })
export const getAnalytics = (view: string, scope: Scope) => api<Record<string, any>>(`${METHOD}.get_analytics`, { view, ...args(scope) })
/** A paid advance that is not settled yet, as the Advances tab lists it. */
export interface PendingAdvance {
	name: string
	employee: string
	employee_name: string
	department: string | null
	posting_date: string
	due_date: string | null
	purpose: string | null
	currency: string
	advance_amount: number
	paid_amount: number
	/** Settled so far by expense claims, returns and salary deductions. */
	recovered_amount: number
	pending_amount: number
	repay_unclaimed_amount_from_salary: 0 | 1
	/** Due on or before the end of the cycle. */
	overdue: boolean
	due_status: AdvanceDetails["due_status"]
	recovery_scheduled: boolean
}
/** An Additional Salary deduction that payroll takes in the cycle. */
export interface CycleDeduction {
	name: string
	employee: string
	employee_name: string
	salary_component: string
	amount: number
	currency: string
	kind: "Advance recovery" | "Recurring" | "One-time"
	ref_doctype: string | null
	ref_docname: string | null
	payroll_date: string | null
	is_recurring: 0 | 1
	from_date: string | null
	to_date: string | null
	/** The cycle's salary slip that carries it, once there is one. */
	salary_slip: string | null
}
/** The payroll date of a one-time deduction, or the period of a recurring one. */
export const deductionDates = (deduction: Pick<CycleDeduction, "is_recurring" | "from_date" | "to_date" | "payroll_date">) =>
	deduction.is_recurring ? `${formatDateShort(deduction.from_date)} → ${formatDateShort(deduction.to_date)}` : formatDateShort(deduction.payroll_date)
export const getAdvances = (scope: Scope) =>
	api<{ advances: PendingAdvance[]; deductions: CycleDeduction[]; auto_recovery: boolean; iou_component: string | null }>(`${METHOD}.get_advances`, args(scope))
/** Deduct once on `payroll_date`, or in every cycle from `from_date` to `to_date`. */
export const addDeduction = (deduction: { employee: string; salary_component: string; amount: number; payroll_date?: string; from_date?: string; to_date?: string }) =>
	api<string>(`${METHOD}.add_deduction`, deduction)
export const getTabCounts = (scope: Scope) => api<TabCounts>(`${METHOD}.get_tab_counts`, args(scope), { silent: true })
export const recoverOverdueAdvances = (scope: Scope) =>
	api<number>(`${METHOD}.recover_overdue_advances`, { company: scope.company, to_date: scope.to })
/** Without `amount`, all that is unrecovered. */
export const recoverAdvance = (advance: string, salaryComponent: string, payrollDate: string, amount?: number) =>
	api<string>(`${METHOD}.recover_advance`, { advance, salary_component: salaryComponent, payroll_date: payrollDate, amount })
export const getReports = () => api<Record<string, any>[]>(`${METHOD}.get_reports`)
export const getCompliance = (scope: Scope) =>
	api<{ obligations: Obligation[]; no_access?: boolean }>(`${METHOD}.get_compliance`, args(scope))
/** `period` is the dates the amount accrued in; `reference` the challan or remittance number. */
export const requestObligationPayment = (obligation: string, amount: number, paymentAccount: string | null, reference: string, period: Scope) =>
	api<string>(`${METHOD}.request_obligation_payment`, {
		obligation,
		amount,
		payment_account: paymentAccount || undefined,
		reference: reference || undefined,
		from_date: period.from,
		to_date: period.to,
	})

// Settings of the chosen company

export interface PayrollSettings {
	company: string
	/** Day of the month the pay cycle starts; 1 means calendar months (or the company's Payroll Period). */
	start_day: number
	auto_recover_advances: 0 | 1
	recovery_component: string | null
	can_edit: boolean
	frequency: string
	site: SiteSettings
}
/** The calculation rules of HRMS's Payroll Settings; they apply to every company of the site. */
export interface SiteSettings {
	payroll_based_on: "Leave" | "Attendance"
	include_holidays_in_total_working_days: 0 | 1
	consider_unmarked_attendance_as: "Present" | "Absent"
	process_payroll_accounting_entry_based_on_employee: 0 | 1
}
export const getPayrollSettings = (company: string) => api<PayrollSettings>(`${METHOD}.get_payroll_settings`, { company })
export const savePayrollSettings = (company: string, startDay: number, autoRecover: boolean, site?: SiteSettings) =>
	api<PayrollSettings>(`${METHOD}.save_payroll_settings`, { company, start_day: startDay, auto_recover_advances: autoRecover ? 1 : 0, site })

// Salary slip quick view

export interface SlipDetails extends Slip {
	designation: string | null
	company: string
	start_date: string
	end_date: string
	salary_structure: string | null
	journal_entry: string | null
	bank_name: string | null
	bank_account_no: string | null
	earnings: { salary_component: string; amount: number }[]
	deductions: { salary_component: string; amount: number }[]
	/** The salary component that recovers advances; its deduction is shown apart. */
	iou_component: string | null
}
export const getSlipDetails = (name: string) => api<SlipDetails>(`${METHOD}.get_salary_slip_details`, { name })

/** The cycle's salary slips as an Excel payroll sheet; `slips` keeps the rows and order the page shows. */
export const exportSlips = (scope: Scope, slips: string[]) => downloadFile(`${METHOD}.export_salary_slips`, { ...args(scope), slips })

/**
 * Data of one tab, loaded for the scope and reloaded when the company or cycle changes.
 * A slower, older response never replaces a newer one.
 */
export function useTabData<T>(scope: Scope, load: (scope: Scope) => Promise<T>) {
	const data = ref<T | null>(null) as Ref<T | null>
	const loading = ref(false)
	const error = ref<string | null>(null)
	let requestId = 0

	async function reload() {
		if (!scope.from || !scope.to) return
		const id = ++requestId
		loading.value = true
		error.value = null
		try {
			const result = await load({ ...scope })
			if (id === requestId) data.value = result
		} catch (e: any) {
			if (id === requestId) error.value = e?.messages?.[0] || e?.message || "Could not load this tab"
		} finally {
			if (id === requestId) loading.value = false
		}
	}

	watch(() => [scope.company, scope.from, scope.to], reload, { immediate: true })
	return { data, loading, error, reload }
}

/** "+12.5%" against the previous cycle, or null when there is nothing to compare. */
export function change(now: number, before: number): number | null {
	return before ? ((now - before) / before) * 100 : null
}

// Employee advance quick view

export interface AdvanceDetails {
	name: string
	employee: string
	employee_name: string
	department: string | null
	company: string
	status: string
	docstatus: number
	posting_date: string
	due_date: string | null
	purpose: string | null
	purpose_type: string | null
	currency: string
	advance_amount: number
	paid_amount: number
	claimed_amount: number
	return_amount: number
	outstanding_amount: number
	repay_unclaimed_amount_from_salary: 0 | 1
	recovery_scheduled: boolean
	deductions: { name: string; salary_component: string; amount: number; payroll_date: string; docstatus: number; salary_slip: string | null }[]
	claims: { parent: string; allocated_amount: number; docstatus: number }[]
	due_status: "Overdue" | "Due this cycle" | "Upcoming" | "No due date"
	/** Why the advance is, or is not, taken off a salary in the cycle. */
	recovery_note: string
}
export const ADVANCE_DUE_TONES: Record<AdvanceDetails["due_status"], Tone> = { Overdue: "red", "Due this cycle": "amber", Upcoming: "blue", "No due date": "gray" }
/** With a pay cycle, also where the advance's recovery stands in it. */
export const getAdvanceDetails = (name: string, scope?: Scope) =>
	api<AdvanceDetails>(`${METHOD}.get_advance_details`, { name, from_date: scope?.from || undefined, to_date: scope?.to || undefined })
