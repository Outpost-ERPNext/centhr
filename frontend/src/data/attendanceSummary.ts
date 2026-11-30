import { computed, ref, watch } from "vue"
import { api } from "@/data/api"
import { getEmployeesWithPending } from "@/data/attendanceRequest"
import { getCount, getList, type Filter } from "@/data/list"
import { selectOptions } from "@/data/meta"
import { can } from "@/data/permissions"
import { formatDate, toISODate } from "@/utils/format"
import { routeFor } from "@/utils/routes"
import { ATTENDANCE_SUMMARY_STATUSES, PENDING_LEAVE, PENDING_REQUEST, toneFor } from "@/utils/status"

/** What the attendance cards count: the page's filters, as a period and the Attendance filters. */
export interface SummaryScope {
	company?: string | null
	department?: string | null
	employee?: string | null
	from?: string
	to?: string
	/** Attendance filters of the page, without its status filter. */
	filters: () => Promise<Filter[]>
	/** Count cancelled attendance too (the page's Document filter asks for it). */
	withCancelled?: boolean
}

export interface AttendanceCard {
	key: string
	label: string
	value: number | null
	sub: string
	title: string
	active: boolean
	onClick?: () => void
	tone?: string
	code?: string
	icon?: string
}

export const PENDING_KINDS = [
	{ value: "leave" as const, label: "Pending leave", code: PENDING_LEAVE.code, tone: PENDING_LEAVE.tone },
	{ value: "request" as const, label: "Pending attendance request", code: PENDING_REQUEST.code, tone: PENDING_REQUEST.tone },
]

/**
 * Employee counts for the attendance cards: per status, with any attendance, with pending leave (PLA)
 * or pending requests (ARR), not marked on a single day, and the holidays of the period.
 * `key` changes when the scope does, and reloads the counts.
 */
export function useAttendanceSummary(scope: () => SummaryScope, key: () => string) {
	const statusCounts = ref<Record<string, number>>({})
	const marked = ref<number | null>(null)
	const pending = ref<{ leave: number | null; request: number | null }>({ leave: null, request: null })
	const active = ref<number | null>(null)
	const holidays = ref<{ holiday_list: string; holidays: number; weekly_offs: number } | null>(null)

	const singleDay = computed(() => {
		const { from, to } = scope()
		return from && from === to ? from : null
	})
	const holidayRange = computed(() => {
		const { from, to } = scope()
		if (from && to) return { from, to, label: from === to ? formatDate(from) : `${formatDate(from)} – ${formatDate(to)}` }
		// No closed range: this month, so the card still means something
		const now = new Date()
		const first = toISODate(new Date(now.getFullYear(), now.getMonth(), 1))
		const last = toISODate(new Date(now.getFullYear(), now.getMonth() + 1, 0))
		return { from: first, to: last, label: "This month" }
	})

	let requestId = 0
	async function load() {
		const id = ++requestId
		const s = scope()
		const [counts, pendingCounts, activeCount, holidaySummary] = await Promise.all([
			loadStatusCounts(s),
			loadPending(s),
			loadActive(s, singleDay.value),
			loadHolidays(s, holidayRange.value),
		])
		if (id !== requestId) return
		statusCounts.value = counts.byStatus
		marked.value = counts.marked
		pending.value = pendingCounts
		active.value = activeCount
		holidays.value = holidaySummary
	}
	watch(key, load, { immediate: true })

	return { statusCounts, marked, pending, active, holidays, singleDay, holidayRange, reload: load }
}

/** Employees per status; an employee marked Present on some days and Absent on others counts under both. */
async function loadStatusCounts(s: SummaryScope) {
	try {
		const filters = await s.filters()
		if (!s.withCancelled) filters.push(["docstatus", "<", 2])
		const rows = await getList<{ status: string; employee: string }>({
			doctype: "Attendance",
			fields: ["status", "employee"],
			filters,
			group_by: "status, employee",
			limit: 0,
			silent: true,
		})
		const byStatus: Record<string, number> = {}
		for (const row of rows) byStatus[row.status] = (byStatus[row.status] || 0) + 1
		return { byStatus, marked: new Set(rows.map((r) => r.employee)).size as number | null }
	} catch {
		return { byStatus: {}, marked: null }
	}
}

/** The same employees that the PLA / ARR filters show. */
async function loadPending(s: SummaryScope) {
	const count = async (kind: "leave" | "request", doctype: string) => {
		if (!can(doctype).read) return null
		let names = await getEmployeesWithPending(kind, { from: s.from, to: s.to, company: s.company })
		if (s.employee) names = names.filter((n) => n === s.employee)
		return names.length
	}
	const [leave, request] = await Promise.all([count("leave", "Leave Application"), count("request", "Attendance Request")])
	return { leave, request }
}

async function loadActive(s: SummaryScope, day: string | null) {
	if (!day || !can("Employee").read) return null
	const filters: Filter[] = [["status", "=", "Active"]]
	if (s.company) filters.push(["company", "=", s.company])
	if (s.department) filters.push(["department", "=", s.department])
	if (s.employee) filters.push(["name", "=", s.employee])
	return getCount("Employee", filters, [], true).catch(() => null)
}

/** The employee's own holiday list, else the company's active one. */
async function loadHolidays(s: SummaryScope, range: { from: string; to: string }) {
	if (!s.employee && !s.company) return null
	return api<{ holiday_list: string; holidays: number; weekly_offs: number } | null>(
		"centhr.api.attendance.get_holiday_summary",
		{ from_date: range.from, to_date: range.to, company: s.company || null, employee: s.employee || null },
		{ silent: true }
	).catch(() => null)
}

/** Every attendance status, the summary ones first. */
export function attendanceStatuses() {
	const all = selectOptions("Attendance", "status").filter(Boolean)
	const first = ATTENDANCE_SUMMARY_STATUSES.filter((st) => all.includes(st))
	return [...first, ...all.filter((st) => !first.includes(st))]
}

const employeesText = (n: number | null) => (n === 1 ? "employee" : "employees")

/** The cards; the page decides what a click does, and which card is selected. */
export function buildCards(
	summary: ReturnType<typeof useAttendanceSummary>,
	scope: SummaryScope,
	page: {
		status?: string
		pending?: string
		onAll?: () => void
		onStatus?: (status: string) => void
		onPending?: (kind: "leave" | "request") => void
		onUnmarked?: () => void
		onHolidays?: (route: string) => void
	}
): AttendanceCard[] {
	const marked = summary.marked.value
	const day = summary.singleDay.value
	const period = day ? formatDate(day) : scope.from || scope.to ? "In the selected dates" : "All dates"
	const holidays = summary.holidays.value
	const activeCount = summary.active.value
	const unmarked = activeCount !== null && marked !== null && !page.pending ? Math.max(0, activeCount - marked) : null

	const cards: AttendanceCard[] = [
		{
			key: "all",
			label: "Employees marked",
			icon: "lucide-users",
			value: marked,
			sub: `With attendance · ${period}`,
			title: "Employees with any attendance",
			active: !page.status && !page.pending && !!page.onAll,
			onClick: page.onAll,
		},
		...attendanceStatuses().map((st) => ({
			key: st,
			label: st,
			tone: toneFor("Attendance", st),
			value: summary.statusCounts.value[st] || 0,
			sub: `${employeesText(summary.statusCounts.value[st] || 0)} · ${period}`,
			title: page.onStatus ? `Show the ${st} attendance` : `Employees marked ${st}`,
			active: page.status === st,
			onClick: page.onStatus && (() => page.onStatus!(st)),
		})),
	]
	if (unmarked !== null) {
		cards.push({
			key: "unmarked",
			label: "Not marked",
			icon: "lucide-circle-dashed",
			value: unmarked,
			sub: `of ${activeCount} active ${employeesText(activeCount)}`,
			title: "Active employees with no attendance on this day",
			active: false,
			onClick: page.onUnmarked,
		})
	}
	for (const p of PENDING_KINDS) {
		const value = summary.pending.value[p.value]
		cards.push({
			key: p.value,
			label: p.label,
			code: p.code,
			tone: p.tone,
			value,
			sub: `${employeesText(value)} · ${p.value === "leave" ? "open leave applications" : "draft requests"}`,
			title: `Employees with ${p.label.toLowerCase()} in the dates`,
			active: page.pending === p.value,
			onClick: page.onPending && (() => page.onPending!(p.value)),
		})
	}
	const holidayRoute = holidays ? routeFor("Holiday List", holidays.holiday_list) : null
	cards.push({
		key: "holidays",
		label: "Holidays",
		icon: "lucide-calendar-off",
		value: holidays ? holidays.holidays : null,
		sub: holidays
			? `${holidays.weekly_offs} weekly off${holidays.weekly_offs === 1 ? "" : "s"} · ${summary.holidayRange.value.label}`
			: "Pick a company or employee",
		title: holidays ? `Open ${holidays.holiday_list}` : "Holidays come from the company's active holiday list",
		active: false,
		onClick: holidayRoute && page.onHolidays ? () => page.onHolidays!(holidayRoute) : undefined,
	})
	return cards
}
