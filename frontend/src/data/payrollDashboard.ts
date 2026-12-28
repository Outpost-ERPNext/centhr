import { inject, onActivated, onDeactivated, ref, watch, type InjectionKey, type Ref } from "vue"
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
	/** Switch to another tab of the dashboard. */
	openTab?: (tab: TabKey) => void
}
export const DASHBOARD: InjectionKey<DashboardActions> = Symbol("payrollDashboard")

/** Refresh of the dashboard: each `signal` bump reloads the open tab, and the tabs kept in the
 * background when they are opened again. `track` lets the Refresh button wait for the loads. */
export interface DashboardRefresh {
	signal: Ref<number>
	/** Bumped every few seconds while a payroll entry of the cycle is queued, for what follows it. */
	poll: Ref<number>
	track: (load: Promise<unknown>) => void
}
export const REFRESH: InjectionKey<DashboardRefresh> = Symbol("payrollDashboardRefresh")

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
	/** Payroll entries of the cycle that HRMS is still processing; the dashboard polls while any are. */
	queued_runs: number
}

export interface AuditCard {
	key: string
	label: string
	count: number
	info?: boolean
}
export interface AuditRow extends SalaryRow {
	/** The bank or cash entry of the slip's payroll entry is submitted. */
	paid: boolean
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
	/** Open leave applications of the cycle, oldest first. */
	pending_leaves: PendingLeave[]
}
export interface PendingLeave {
	name: string
	leave_type: string
	from_date: string
	to_date: string
	total_leave_days: number
	half_day: 0 | 1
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
	// For the optional columns: from the slip, then from its employee
	designation?: string | null
	branch?: string | null
	salary_structure?: string | null
	posting_date?: string | null
	rounded_total?: number | null
	gross_year_to_date?: number | null
	employment_type?: string | null
	date_of_joining?: string | null
	relieving_date?: string | null
	grade?: string | null
	gender?: string | null
	payroll_cost_center?: string | null
	default_shift?: string | null
	/** Only on sites whose employees have a channel. */
	channel?: string | null
}
export interface Totals {
	/** Employees; one with several slips counts once. */
	headcount: number
	slips?: number
	/** The company's currency, which the amounts are in. */
	currency?: string | null
	gross_pay: number
	total_deduction: number
	net_pay: number
}
export interface Obligation {
	/** The obligation, or its liability account while it is only suggested. */
	name: string
	/** False for a component that payroll books and nobody set up; its deadline is the usual one. */
	saved: boolean
	obligation_name: string
	company: string
	/** The company's currency; every amount of the obligation is in it. */
	currency: string
	frequency: string
	/** "Day of month" or "Working days after cycle end", for a monthly obligation. */
	due_rule: string | null
	due_day: number | null
	due_months: string | null
	working_days: number | null
	/** The primary liability account: the first of `accounts`. */
	liability_account: string
	accounts: string[]
	/** What each liability account accrued, remitted and still holds in the period. */
	account_balances: { account: string; payable: number; remitted: number; balance: number }[]
	payment_account: string | null
	/** The account a new request starts with: its own, the last request's or the company's default bank. */
	pay_from: string | null
	payable: number
	remitted: number
	balance: number
	accruals: Voucher[]
	payments: Voucher[]
	/** None for an obligation without a deadline. */
	deadline: string | null
	/** Days until the deadline; negative once it has passed; none without a deadline. */
	days_left: number | null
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
	/** An accrual journal of the period's payroll. */
	payroll?: boolean
}
/** Which list of an obligation a dialog shows. */
export type VoucherList = "accruals" | "payments" | "requests"
/** Desk opens a voucher by the slug of its DocType. */
export const voucherRoute = (voucher: Voucher) => `/desk/${voucher.voucher_type.toLowerCase().replace(/ /g, "-")}/${encodeURIComponent(voucher.voucher_no)}`
/** A Payment Request Form: Accounts approves it before the bank entry is made. */
export interface PaymentRequest {
	name: string
	status: "Requested" | "Pending Approval" | "Approved" | "Rejected" | "Paid"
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
	/** The period a statutory remittance covers. */
	period_from?: string | null
	period_to?: string | null
	/** The employees the request names; 0 when it names none. */
	employee_count?: number
	/** The user may approve or reject it now. */
	can_decide: boolean
}
export const REQUEST_TONES: Record<PaymentRequest["status"], Tone> = {
	Requested: "blue",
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
	/** Booked to the liability accounts without a salary slip. */
	difference: number
	/** The vouchers that booked it: accruals outside the period's payroll journals. */
	direct_entries: Voucher[]
	accounts: string[]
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
/** Draft salary slips saved again when a hold is set or released, so HRMS marks them Withheld or not. */
export interface SlipUpdate {
	slips: string[]
	failed: { name: string; error: string }[]
}
/** `cycles` pay cycles from this one on; 0 holds the salary until it is released. */
export const setHold = (employee: string, scope: Scope, reason: string, cycles = 1) =>
	api<SlipUpdate & { name: string }>(`${METHOD}.set_payroll_hold`, { employee, from_date: scope.from, to_date: scope.to, reason, cycles })
/** Employees already on hold are skipped and come back in `failed`. */
export const setHolds = (employees: string[], scope: Scope, reason: string, cycles = 1) =>
	api<BulkResult>(`${METHOD}.set_payroll_holds`, { employees, from_date: scope.from, to_date: scope.to, reason, cycles })
export const releaseHold = (withholding: string) => api<SlipUpdate>(`${METHOD}.release_payroll_hold`, { withholding })
export const releaseHolds = (withholdings: string[]) => api<BulkResult>(`${METHOD}.release_payroll_holds`, { withholdings })
export const deleteNegativeSlips = (scope: Scope) => api<BulkResult>(`${METHOD}.delete_negative_salary_slips`, args(scope))
export const markAutoAttendance = (scope: Scope) =>
	api<{ employees: number; created: number; upgraded: number; skipped: number }>(`${METHOD}.mark_auto_attendance`, args(scope))
/** A working day of the cycle without attendance, or marked Absent, that HR can mark. */
export interface AttendanceDay {
	date: string
	/** The attendance's status; none when the day is unmarked. */
	status: string | null
	attendance: string | null
	/** The first check-in of the day. */
	checkin: string | null
	holiday?: boolean
	/** Set when the day is in an open leave application or attendance request: its approver decides it. */
	pending?: "leave" | "request"
	doctype?: string
	document?: string
}
export const getAttendanceDays = (employee: string, scope: Scope, includeHolidays = false) =>
	api<AttendanceDay[]>(`${METHOD}.get_attendance_days`, { employee, from_date: scope.from, to_date: scope.to, include_holidays: includeHolidays ? 1 : 0 })
/** What a day of the cycle that is not plainly worked is. */
export type AttendanceDayKind = "holiday" | "half_day" | "absent" | "unmarked" | "checkin_mismatch" | "pending_leave" | "pending_request"
export interface BreakdownDay extends AttendanceDay {
	kind: AttendanceDayKind
}
export const getAttendanceBreakdown = (employee: string, scope: Scope) =>
	api<BreakdownDay[]>(`${METHOD}.get_attendance_breakdown`, { employee, from_date: scope.from, to_date: scope.to })
/** Without `employees`, every employee of the cycle with check-ins and no attendance. */
export const syncCheckinAttendance = (scope: Scope, employees?: string[]) =>
	api<{ employees: number; days: number; failed: { name: string; error: string }[] }>(`${METHOD}.sync_checkin_attendance`, { ...args(scope), employees })
export const markEmployeeAttendance = (employee: string, scope: Scope, days: { date: string; status: string }[]) =>
	api<{ done: string[]; failed: { name: string; error: string }[] }>(`${METHOD}.mark_employee_attendance`, {
		employee,
		from_date: scope.from,
		to_date: scope.to,
		days,
	})
/** Without `employees`, everyone in the cycle with something open. */
export const sendReminders = (scope: Scope, employees?: string[]) =>
	api<{ sent: number; recipients: string[]; no_email: string[]; no_approver: string[] }>(`${METHOD}.send_payroll_reminders`, { ...args(scope), employees })

// Salary structure changes
export interface AssignableStructure {
	name: string
	company: string
	currency: string
}
export type BaseMode = "keep" | "percent" | "flat" | "fixed"
export const getAssignableStructures = (company?: string) =>
	api<AssignableStructure[]>(`${METHOD}.get_assignable_structures`, { company: company || undefined })
export const assignSalaryStructure = (employee: string, salaryStructure: string, fromDate: string, base: number) =>
	api<string>(`${METHOD}.assign_salary_structure`, { employee, salary_structure: salaryStructure, from_date: fromDate, base })
export const reviseSalaryStructures = (employees: string[], fromDate: string, salaryStructure: string | null, baseMode: BaseMode, value: number) =>
	api<BulkResult>(`${METHOD}.revise_salary_structures`, { employees, from_date: fromDate, salary_structure: salaryStructure || undefined, base_mode: baseMode, value })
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
	api<{
		totals: Totals
		previous: Totals & { from_date: string; to_date: string }
		runs: PayrollRun[]
		slips: Slip[]
		confidential_batches: Record<string, string>
		/** Submit permission on Salary Slip and the submitter roles of CentHr Settings; gates the Submit buttons. */
		can_submit_slips: boolean
		/** Employees on a payroll entry of the cycle already; generating again leaves them out. */
		listed_employees?: string[]
		/** Employee -> "account · currency" when not the company's own: each pair gets an entry of its own. */
		pay_groups?: Record<string, string>
	}>(
		`${METHOD}.get_processing`,
		args(scope)
	)
/** Every draft of the cycle worked out again; many are done in a background job (`queued`). */
export const recalculateDraftSlips = (scope: Scope) =>
	api<BulkResult & { queued: boolean; count: number }>(`${METHOD}.recalculate_draft_salary_slips`, args(scope))
/** The slips with a column per earning and deduction; `slips` keeps the rows and order the page shows. */
export const exportSalaryRegister = (scope: Scope, slips: string[]) => downloadFile(`${METHOD}.export_salary_register`, { ...args(scope), slips })
/** Employees whose check-ins of the cycle did not become attendance. */
export const getCheckinMismatch = (scope: Scope) =>
	api<{ employees: number; days: number; names: string[] }>(`${METHOD}.get_checkin_mismatch`, args(scope), { silent: true })
/** One day of the attendance register. */
export interface RegisterDay {
	/** P, WFH, HD, L (paid leave), LWP, A, PLA, ARR, WO (holiday) or - (unmarked). */
	code: string
	attendance: string | null
	/** Checked in, yet without attendance or marked Absent. */
	mismatch: boolean
}
export interface AttendanceRegister {
	dates: { date: string; weekday: string; is_off_for_all: boolean }[]
	rows: {
		name: string
		employee_name: string
		department: string | null
		/** By date; a date before joining, after leaving or still to come is missing. */
		days: Record<string, RegisterDay>
		totals: AttendanceCounts & { percent: number }
	}[]
}
export const getAttendanceRegister = (scope: Scope) => api<AttendanceRegister>(`${METHOD}.get_attendance_register`, args(scope))
/** The summary or the register as an Excel file; `employees` keeps the rows and order the page shows. */
export const exportAttendance = (scope: Scope, view: "summary" | "register", employees: string[]) =>
	downloadFile(`${METHOD}.export_attendance`, { ...args(scope), view, employees })
export const updateSlips = (action: "submit" | "recalculate" | "delete", names: string[]) =>
	api<BulkResult>(`${METHOD}.update_salary_slips`, { action, names })
/** `extra` holds a view's own options, such as `cycles` for the multi-month view. */
export const getAnalytics = (view: string, scope: Scope, extra: Record<string, any> = {}) =>
	api<Record<string, any>>(`${METHOD}.get_analytics`, { view, ...args(scope), ...extra })
/** One view of the Salary Register vs GL reco as an Excel file, with the rows the page shows. */
export const exportGlReco = (view: string, scope: Scope, status?: string, search?: string) =>
	downloadFile(`${METHOD}.export_gl_reco`, { view, ...args(scope), status: status && status !== "All" ? status : undefined, search: search || undefined })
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
	/** A deduction waits for payroll to take it. */
	recovery_scheduled: boolean
	scheduled_amount: number
	/** Unrecovered and not scheduled: what another deduction may take. */
	recoverable_amount: number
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
	api<{ obligations: Obligation[]; can_set_up?: boolean; no_access?: boolean }>(`${METHOD}.get_compliance`, args(scope))
/** Saves the suggested obligation of liability accounts that have none yet; returns their names. */
export const setUpObligations = (scope: Scope, accounts: string[]) => api<string[]>(`${METHOD}.set_up_obligations`, { ...args(scope), accounts })
/** `period` is the dates the amount accrued in; `reference` the challan or remittance number. */
/** With `schedule`, the request remits the chosen employees' share, and the unallocated amount when asked. */
export const requestObligationPayment = (
	obligation: string,
	amount: number,
	paymentAccount: string | null,
	reference: string,
	period: Scope,
	options: { purpose?: string; employees?: string[]; includeUnallocated?: boolean } = {}
) =>
	api<string>(`${METHOD}.request_obligation_payment`, {
		obligation,
		amount,
		payment_account: paymentAccount || undefined,
		reference: reference || undefined,
		from_date: period.from,
		to_date: period.to,
		purpose: options.purpose || undefined,
		employees: options.employees?.length ? options.employees : undefined,
		include_unallocated: options.includeUnallocated ? 1 : 0,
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
	/** Roles that may submit salary slips (CentHr Settings); empty lets the Salary Slip permissions decide. */
	submitter_roles: string[]
	can_edit_submitter_roles: boolean
	/** The cost centre the company's payroll is booked to (CentHr Settings). */
	cost_center: string | null
}
/** The calculation rules of HRMS's Payroll Settings; they apply to every company of the site. */
export interface SiteSettings {
	payroll_based_on: "Leave" | "Attendance"
	include_holidays_in_total_working_days: 0 | 1
	consider_unmarked_attendance_as: "Present" | "Absent"
	process_payroll_accounting_entry_based_on_employee: 0 | 1
}
export const getPayrollSettings = (company: string) => api<PayrollSettings>(`${METHOD}.get_payroll_settings`, { company })
export const savePayrollSettings = (
	company: string,
	startDay: number,
	autoRecover: boolean,
	site?: SiteSettings,
	submitterRoles?: string[],
	costCenter?: string | null
) =>
	api<PayrollSettings>(`${METHOD}.save_payroll_settings`, {
		company,
		start_day: startDay,
		auto_recover_advances: autoRecover ? 1 : 0,
		site,
		...(submitterRoles ? { submitter_roles: submitterRoles } : {}),
		...(costCenter ? { cost_center: costCenter } : {}),
	})
export const getPayrollCostCenter = (company: string) =>
	api<{ cost_center: string | null; can_edit: boolean }>(`${METHOD}.get_payroll_cost_center`, { company })
export const setPayrollCostCenter = (company: string, costCenter: string) =>
	api<null>(`${METHOD}.set_payroll_cost_center`, { company, cost_center: costCenter })

/** What the dashboard opens on: the user's default company (or their only one) and whether they may submit salary slips. */
export interface DashboardDefaults {
	company: string | null
	can_submit_slips: boolean
}
export const getDashboardDefaults = () => api<DashboardDefaults>(`${METHOD}.get_dashboard_defaults`, {}, { silent: true })
/** The audit's failing checks, for its badge while the Audit tab has not loaded. */
export const getAuditIssueCount = (scope: Scope) => api<number>(`${METHOD}.get_audit_issue_count`, args(scope), { silent: true })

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
	/** Days of the slip with submitted attendance other than Present. */
	irregular_days?: { name: string; attendance_date: string; status: string; leave_type: string | null }[]
}
export const getSlipDetails = (name: string) => api<SlipDetails>(`${METHOD}.get_salary_slip_details`, { name })

/** The cycle's salary slips as an Excel payroll sheet; `slips` keeps the rows and order the page shows. */
export const exportSlips = (scope: Scope, slips: string[]) => downloadFile(`${METHOD}.export_salary_slips`, { ...args(scope), slips })

/**
 * Data of one tab, loaded for the scope and reloaded when the company or cycle changes, and on the
 * dashboard's Refresh. A slower, older response never replaces a newer one.
 */
export function useTabData<T>(scope: Scope, load: (scope: Scope) => Promise<T>) {
	const data = ref<T | null>(null) as Ref<T | null>
	const loading = ref(false)
	const error = ref<string | null>(null)
	let requestId = 0
	const refreshed = onDashboardRefresh(() => reload())

	async function reload() {
		if (!scope.from || !scope.to) return
		refreshed.done()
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

/**
 * Runs `load` on each Refresh of the dashboard: now in the open tab, and once it is opened again in a tab
 * kept in the background. Call `done` when it loads for another reason, such as a new company or cycle,
 * so a Refresh it missed in the background does not load it a second time.
 */
export function onDashboardRefresh(load: () => Promise<unknown>) {
	const refresh = inject(REFRESH, null)
	let active = true
	let stale = false
	const run = () => {
		stale = false
		refresh?.track(load())
	}
	onActivated(() => {
		active = true
		if (stale) run()
	})
	onDeactivated(() => (active = false))
	if (refresh) watch(refresh.signal, () => (active ? run() : (stale = true)))
	return { done: () => (stale = false) }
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
	recoverable_amount: number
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
