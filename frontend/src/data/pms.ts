import { api, downloadFile } from "@/data/api"
import { getList } from "@/data/list"
import { toISODate } from "@/utils/format"

const METHOD = "centhr.pms.api"

export const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

/** What a PMS dashboard is filtered by. Empty means all; `quarter` applies in the Quarterly view. */
export interface DashboardFilters {
	company: string
	department: string
	designation: string
	employee: string
	fiscalYear: string
	view: "Monthly" | "Quarterly"
	month: string
	quarter: string
}

export interface FilterOptions {
	designations: string[]
	employees: { label: string; value: string }[]
}

const scopeOf = (filters: DashboardFilters) => ({
	fiscal_year: filters.fiscalYear,
	company: filters.company || undefined,
	department: filters.department || undefined,
	designation: filters.designation || undefined,
	employee: filters.employee || undefined,
})

export const getPmsFilterOptions = (filters: DashboardFilters) =>
	api<FilterOptions>(
		`${METHOD}.get_pms_filter_options`,
		{ company: filters.company || undefined, department: filters.department || undefined, designation: filters.designation || undefined },
		{ silent: true }
	).catch(() => ({ designations: [], employees: [] }))

/** An employee on the KPI Dashboard, with their KPI Result of the month. */
export interface KpiRow {
	employee: string
	employee_name: string
	department: string | null
	designation: string | null
	kpi_submitted: boolean
	/** Set once the result is submitted. */
	overall_score: number | null
	remark: string | null
	/** The month's result, draft or submitted; null before the template is submitted. */
	kpi_result_name: string | null
	kpi_modified: string | null
	kpi_template: string | null
}

export interface KpiOverview {
	rows: KpiRow[]
	summary: {
		total_employees: number
		kpi_submitted: number
		pending_reviews: number
		avg_score: number | null
		/** Against the month before; null when either month has no score. */
		avg_score_delta: number | null
	}
	distribution: Record<"excellent" | "good" | "average" | "needs_improvement", number>
	/** Oldest first, ending with the chosen month. */
	trend: { label: string; avg_score: number | null; submitted_count: number }[]
}

export const getKpiOverview = (filters: DashboardFilters, trendMonths: number) =>
	api<KpiOverview>(`${METHOD}.get_kpi_overview`, { ...scopeOf(filters), month: filters.month, trend_months: trendMonths })

export const exportKpiOverview = (filters: DashboardFilters, fileType: string) =>
	downloadFile(`${METHOD}.export_kpi_overview`, { ...scopeOf(filters), month: filters.month, file_type: fileType })

/** The month or the quarter the Overall Score Dashboard shows, as the server takes it. */
const periodOf = (filters: DashboardFilters) =>
	filters.view === "Quarterly" ? { quarter: filters.quarter } : { month: filters.month }

export interface OverallScoreRow {
	sl_no: number
	employee: string
	employee_name: string
	department: string | null
	designation: string | null
	kpi_score: number | null
	/** The 360 score, from the reviews that are in. */
	review_score: number | null
	reviews_done: number
	reviews_total: number
	overall_score: number | null
	overall_remark: string | null
}

export const getOverallScoreRows = (filters: DashboardFilters) =>
	api<OverallScoreRow[]>(`${METHOD}.get_overall_scores`, { ...scopeOf(filters), ...periodOf(filters) })

/** The average overall score of each month, oldest first, ending with the month or the quarter's last. */
export const getOverallTrend = (filters: DashboardFilters, trendMonths: number) =>
	api<{ label: string; avg_score: number | null; scored_count: number }[]>(`${METHOD}.get_overall_trend`, {
		...scopeOf(filters),
		...periodOf(filters),
		trend_months: trendMonths,
	})

export const exportOverallScores = (filters: DashboardFilters, fileType: string) =>
	downloadFile(`${METHOD}.export_overall_scores`, { ...scopeOf(filters), ...periodOf(filters), file_type: fileType })

export function createKpiTemplates(args: {
	fiscal_year: string
	month: string
	department: string
	designation?: string | null
	items: Record<string, any>[]
}) {
	return api<{ created: string[]; skipped: number }>(`${METHOD}.create_kpi_templates`, {
		...args,
		designation: args.designation || undefined,
	})
}

export function copyKpiTemplates(company: string) {
	return api<{ created: string[]; month: string; source: string }>(`${METHOD}.copy_kpi_templates`, { company })
}

/** The fiscal year today falls in, to open the KPI pages on the current month. */
/** The newest month that has KPI Templates, or null before the first one exists. */
export const getLatestKpiMonth = () => api<{ fiscal_year: string; month: string } | null>(`${METHOD}.get_latest_kpi_month`, {}, { silent: true }).catch(() => null)

export async function getCurrentFiscalYear(): Promise<string> {
	const today = toISODate(new Date())
	const rows = await getList<{ name: string }>({
		doctype: "Fiscal Year",
		fields: ["name"],
		filters: [
			["year_start_date", "<=", today],
			["year_end_date", ">=", today],
			["disabled", "=", 0],
		],
		order_by: "year_start_date desc",
		limit: 1,
		silent: true,
	}).catch(() => [])
	return rows[0]?.name || ""
}

export function currentMonth(): string {
	return MONTHS[new Date().getMonth()]
}

/** Where a PMS dashboard opens: everyone, in the newest month that has KPI Templates. That is the
 * current month in normal use, and an earlier one on a site whose KPI history was migrated. */
export async function getDefaultFilters(): Promise<DashboardFilters> {
	const latest = await getLatestKpiMonth()
	const month = latest?.month || currentMonth()
	return {
		company: "",
		department: "",
		designation: "",
		employee: "",
		fiscalYear: latest?.fiscal_year || (await getCurrentFiscalYear()),
		view: "Monthly",
		month,
		quarter: `Q${Math.floor(MONTHS.indexOf(month) / 3) + 1}`,
	}
}

export interface PeerMappingStats {
	employees: number
	created: number
	locked: number
	peers_added: number
	peers_removed: number
}

export function runPeerMapping(company: string) {
	return api<PeerMappingStats>(`${METHOD}.run_peer_mapping`, { company })
}

/** The peers a mapping run would pick for an employee who has none. */
export const suggestPeers = (employee: string) =>
	api<{ employee: string; employee_name: string; designation: string | null }[]>(`${METHOD}.suggest_peers`, { employee }, { silent: true }).catch(() => [])

/** Returns how many people the notice went to. */
export const sendNotice = (company: string, notice: string, fiscalYear: string, quarter: string) =>
	api<number>(`${METHOD}.send_notice`, { company, notice, fiscal_year: fiscalYear || undefined, quarter })

export function setPeerMappingLock(employee: string, locked: boolean) {
	return api<boolean>(`${METHOD}.set_peer_mapping_lock`, { employee, locked: locked ? 1 : 0 })
}
