<template>
	<div class="flex flex-col gap-3 px-5 pt-3">
		<!-- Eleven cards: compact, six to a row, so the employees start high on the page -->
		<div class="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6">
			<TintedStatCard
				v-for="card in data?.cards || []"
				:key="card.key"
				clickable
				compact
				outlined
				:active="check === card.key"
				:label="card.label"
				:value="cardValue(card)"
				:tone="cardTone(card)"
				:icon="cardIcon(card)"
				:loading="loading"
				@click="check = check === card.key ? 'status' : card.key"
			/>
		</div>
		<div class="flex flex-wrap items-center gap-2">
			<h3 class="text-[14px] font-medium text-ch-ink">{{ cardLabel }} — Details</h3>
			<SegmentedTabs v-model="view" :tabs="VIEWS.map((v) => ({ label: v.label, value: v.key, count: viewCounts[v.key] }))" />
			<!-- What can be done about the card that is open -->
			<div class="ml-auto flex flex-wrap items-center gap-2">
				<span v-if="NOTIFY_CHECKS.includes(check) && lastReminded" class="text-[12px] text-ch-ink-3" :title="formatDateTime(lastReminded)">
					Last sent {{ timeAgo(lastReminded) }}
				</span>
				<Button
					v-if="NOTIFY_CHECKS.includes(check) && checked.length"
					icon-left="lucide-bell"
					:label="lastReminded ? 'Notify all again' : 'Notify all'"
					tooltip="Remind employees of unmarked attendance and approvers of open leave and attendance requests"
					:loading="busy === 'notify'"
					@click="confirmNotify(checked)"
				/>
				<Button
					v-if="check === 'checkin' && canMarkAttendance && checked.length"
					icon-left="lucide-fingerprint"
					:label="`Create attendance from check-ins (${checked.length})`"
					:loading="busy === 'sync'"
					@click="confirmSync(checked)"
				/>
				<Button
					v-if="check === 'negative' && negativeDrafts"
					theme="red"
					icon-left="lucide-trash-2"
					:label="`Delete ${negativeDrafts} negative drafts`"
					:loading="busy === 'negative'"
					@click="confirmDeleteNegative"
				/>
				<Button
					v-if="data?.auto_attendance"
					icon-left="lucide-calendar-check"
					label="Mark auto attendance"
					tooltip="Mark Present on the unmarked working days of employees whose salary structure asks for it"
					:loading="busy === 'attendance'"
					@click="confirmAutoAttendance"
				/>
				<Button icon-left="lucide-rotate-ccw" label="Re-run audit" :tooltip="`Audit ${cycleLabel(scope.from, scope.to)} of ${scope.company || 'all companies'} again`" :loading="loading" @click="reload" />
			</div>
		</div>
	</div>

	<div v-if="selected.length" class="mx-5 mt-3 flex flex-wrap items-center gap-2 rounded-4 bg-ch-subtle px-3 py-2 text-[13px]">
		<span class="font-medium">{{ selected.length }} selected</span>
		<Button v-if="canAssign" size="sm" icon-left="lucide-user-plus" label="Assign salary structure" @click="assignStructure" />
		<Button v-if="revisable.length" size="sm" icon-left="lucide-layers" :label="`Change structure / base (${revisable.length})`" @click="reviseOpen = true" />
		<Button size="sm" icon-left="lucide-bell" label="Notify" :loading="busy === 'notify'" @click="confirmNotify(selectedRows)" />
		<Button
			v-if="canMarkAttendance && syncable.length"
			size="sm"
			icon-left="lucide-fingerprint"
			:label="`Create attendance from check-ins (${syncable.length})`"
			:loading="busy === 'sync'"
			@click="confirmSync(syncable)"
		/>
		<Button v-if="holdable.length" size="sm" theme="red" icon-left="lucide-ban" :label="`Hold ${holdable.length}`" @click="openHold(holdable)" />
		<Button v-if="selectedHolds.length" size="sm" icon-left="lucide-play" :label="`Release ${selectedHolds.length} holds`" :loading="busy === 'release'" @click="confirmReleaseSelected" />
		<Button size="sm" variant="ghost" label="Clear selection" class="ml-auto" @click="selected = []" />
	</div>

	<FilterBar v-model:search="search" :total="filtered.length" :active="hasFilters" search-placeholder="Search name, ID, department…" noun="employee" @clear="clear">
		<FilterLink v-model="department" doctype="Department" placeholder="Department" :filters="companyFilter" />
		<FilterLink v-model="structure" doctype="Salary Structure" placeholder="Salary structure" :filters="companyFilter" />
		<FilterSelect v-model="payroll" :options="payrollOptions" placeholder="Payroll status" />
	</FilterBar>

	<DataTable
		v-model:selected="selected"
		selectable
		:columns="columns"
		:rows="pageRows"
		:loading="loading"
		:error="error"
		:show-clear="hasFilters"
		empty-icon="lucide-shield-check"
		:empty-message="check === 'status' ? 'No employees match these filters' : 'No employee fails this check'"
		mobile-aside="payroll"
		:min-width="minWidth"
		@row-click="(row) => openEmployee(row.name)"
		@clear-filters="clear"
	>
		<template #cell-name="{ row }">
			<span class="font-medium text-ch-primary">{{ row.name }}</span>
		</template>
		<template #cell-salary_structure="{ row }">
			<RouterLink
				v-if="row.salary_structure"
				:to="routeFor('Salary Structure Assignment', row.assignment)!"
				class="flex min-w-0 items-center gap-1.5"
				:title="`Open assignment ${row.assignment}`"
				@click.stop
			>
				<span class="truncate rounded-full bg-ch-subtle px-2 py-0.5 text-[12px] font-medium text-ch-ink-2 hover:text-ch-ink">{{ row.salary_structure }}</span>
				<StatusBadge v-if="row.structure_inactive" pill tone="red" status="Inactive" />
			</RouterLink>
			<StatusBadge v-else tone="amber" status="Missing" />
		</template>
		<template #cell-salary_slip="{ row }">
			<RouterLink v-if="row.salary_slip" :to="routeFor('Salary Slip', row.salary_slip)!" class="truncate text-ch-primary hover:underline" @click.stop>
				{{ row.salary_slip }}
			</RouterLink>
		</template>
		<template #cell-leaves="{ row }">
			<div class="flex min-w-0 flex-col gap-0.5" @click.stop>
				<RouterLink
					v-for="leave in (row as AuditRow).pending_leaves"
					:key="leave.name"
					:to="routeFor('Leave Application', leave.name)!"
					class="truncate text-[12.5px] hover:underline"
					:title="`Open ${leave.name}`"
				>
					<span class="font-medium text-ch-ink">{{ leave.leave_type }}</span>
					<span class="text-ch-ink-2"> · {{ formatDateShort(leave.from_date) }} – {{ formatDateShort(leave.to_date) }} · {{ leave.total_leave_days }} days</span>
				</RouterLink>
			</div>
		</template>
		<template #cell-issues="{ row }">
			<div class="flex min-w-0 flex-wrap gap-1">
				<component
					:is="chip.day ? 'button' : 'span'"
					v-for="chip in issueChips(row as AuditRow)"
					:key="chip.label"
					:type="chip.day ? 'button' : undefined"
					:title="chip.day ? 'See the dates' : chip.detail"
					class="rounded-full px-2 py-0.5 text-[11.5px] font-medium"
					:class="[`bg-ch-${chip.tone}-bg text-ch-${chip.tone}-ink`, chip.day ? 'hover:underline' : '']"
					@click.stop="chip.day && openDates(row as AuditRow, chip.day)"
				>
					{{ chip.label }}
				</component>
				<StatusBadge v-if="!Object.keys(row.issues).length" pill tone="green" status="Clear" />
				<span v-if="row.reminded_on" class="text-[12px] text-ch-ink-3" :title="formatDateTime(row.reminded_on)">Reminded {{ timeAgo(row.reminded_on) }}</span>
			</div>
		</template>
		<template #cell-payroll="{ row }">
			<div class="min-w-0">
				<div class="flex flex-wrap items-center gap-1">
					<StatusBadge pill :tone="ELIGIBILITY_TONES[eligibility(row)]" :status="eligibility(row)" />
					<StatusBadge v-if="slipStatus(row)" pill :tone="PAYROLL_TONES[slipStatus(row)!] || 'gray'" :status="slipStatus(row)!" />
				</div>
				<div v-if="row.hold" class="truncate text-[12px] text-ch-ink-3" :title="holdNote(row)">{{ holdNote(row) }}</div>
			</div>
		</template>
		<template #cell-actions="{ row }">
			<div class="flex justify-end gap-1.5" @click.stop>
				<Button
					v-if="canMarkAttendance && 'attendance' in row.issues && ['status', 'attendance'].includes(check)"
					size="sm"
					icon-left="lucide-calendar-check"
					label="Mark attendance"
					@click="markAttendance(row as AuditRow)"
				/>
				<Button
					v-if="canMarkAttendance && check === 'checkin'"
					size="sm"
					icon-left="lucide-fingerprint"
					label="Sync"
					tooltip="Mark Present the days this employee checked in on"
					:loading="acting === row.name"
					@click="confirmSync([row as AuditRow])"
				/>
				<Button
					v-if="NOTIFY_CHECKS.includes(check)"
					size="sm"
					icon="lucide-bell"
					:aria-label="row.reminded_on ? 'Notify again' : 'Notify'"
					:tooltip="row.reminded_on ? `Notify again. Last reminded ${formatDateTime(row.reminded_on)}` : 'Notify the employee, or the approver of their open requests'"
					:loading="acting === row.name"
					@click="notifyOne(row as AuditRow)"
				/>
				<Button
					v-if="canEditStructure && STRUCTURE_CHECKS.includes(check)"
					size="sm"
					:icon-left="row.assignment ? 'lucide-pencil' : 'lucide-plus'"
					:label="row.assignment ? 'Change structure' : 'Assign structure'"
					@click="editStructure(row as AuditRow)"
				/>
				<Button v-if="row.hold" size="sm" icon-left="lucide-play" label="Release" :loading="acting === row.name" @click="release(row as AuditRow)" />
				<Button
					v-else-if="row.status === 'Active'"
					size="sm"
					theme="red"
					icon="lucide-ban"
					aria-label="Set hold"
					tooltip="Set hold: do not pay this salary"
					:loading="acting === row.name"
					@click="openHold([row as AuditRow])"
				/>
			</div>
		</template>
	</DataTable>
	<Pager v-model:page="page" v-model:page-size="pageSize" :total="filtered.length" />

	<HoldDialog v-model:open="holdOpen" :scope="scope" :employees="holding" @saved="afterHold" />
	<MarkAttendanceDialog v-model:open="markOpen" :scope="scope" :employee="marking" @saved="reload" />
	<AttendanceDatesDialog
		v-model:open="datesOpen"
		:scope="scope"
		:employee="datesRow"
		:kind="datesKind"
		:can-mark="canMarkAttendance"
		@saved="reload"
		@mark="datesRow && markAttendance(datesRow)"
	/>
	<SalaryStructureDialog v-model:open="structureOpen" :employee="structureRow" :default-date="scope.from" @saved="reload" />
	<SalaryStructureBulkDialog v-model:open="reviseOpen" :employees="revisable" :default-date="scope.from" @saved="reload" />
</template>

<script setup lang="ts">
import { computed, inject, ref, watch } from "vue"
import { useRouter } from "vue-router"
import { Button, dialog, toast } from "frappe-ui"
import DataTable, { type Column } from "@/components/DataTable.vue"
import FilterBar from "@/components/FilterBar.vue"
import FilterLink from "@/components/FilterLink.vue"
import FilterSelect from "@/components/FilterSelect.vue"
import Pager from "@/components/Pager.vue"
import SalaryStructureBulkDialog from "@/components/SalaryStructureBulkDialog.vue"
import SalaryStructureDialog from "@/components/SalaryStructureDialog.vue"
import SegmentedTabs from "@/components/SegmentedTabs.vue"
import TintedStatCard from "@/components/TintedStatCard.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import { cycleLabel } from "@/data/payroll"
import {
	DASHBOARD,
	OPEN_EMPLOYEE,
	deleteNegativeSlips,
	getAudit,
	markAutoAttendance,
	releaseHold,
	releaseHolds,
	sendReminders,
	syncCheckinAttendance,
	useTabData,
	type AttendanceCounts,
	type AttendanceDayKind,
	type AuditCard,
	type AuditRow,
	type Scope,
} from "@/data/payrollDashboard"
import { can, loadPermissions } from "@/data/permissions"
import { COLUMNS } from "@/data/salaryOverview"
import { formatDateShort, formatDateTime, timeAgo } from "@/utils/format"
import { routeFor } from "@/utils/routes"
import type { Tone } from "@/utils/status"
import AttendanceDatesDialog from "./AttendanceDatesDialog.vue"
import HoldDialog from "./HoldDialog.vue"
import MarkAttendanceDialog from "./MarkAttendanceDialog.vue"

const props = defineProps<{ scope: Scope }>()
const openEmployee = inject(OPEN_EMPLOYEE)!
const { data, loading, error, reload } = useTabData(props.scope, getAudit)

// The tab's badge counts the checks that found something; the employee count and holds are not checks
const dashboard = inject(DASHBOARD, null)
watch(data, (audit) => dashboard?.setAuditIssues(audit ? audit.cards.filter((c) => !c.info && c.key !== "hold" && c.count).length : null))

const ISSUE_LABELS: Record<string, string> = {
	structure_missing: "No structure",
	structure_inactive: "Inactive structure",
	joiners: "New joiner",
	leave: "Pending leave",
	attendance: "Attendance",
	checkin: "Check-in mismatch",
	negative: "Negative pay",
	dimensions: "Dimensions",
	bank: "Bank details",
}
// The Attendance card breaks the check down by what each day waits for; each chip opens its dates
const ATTENDANCE_CHIPS: { key: keyof AttendanceCounts & AttendanceDayKind; label: string; tone: Tone }[] = [
	{ key: "checkin_mismatch", label: "Check-in mismatch", tone: "amber" },
	{ key: "unmarked", label: "Unmarked", tone: "gray" },
	{ key: "absent", label: "Absent", tone: "red" },
	{ key: "half_day", label: "Half day", tone: "gray" },
	{ key: "pending_leave", label: "Leave in approval", tone: "blue" },
	{ key: "pending_request", label: "Request in approval", tone: "blue" },
]
// A held salary is not paid this cycle, so what its employee still lacks does not count as action needed
const VIEWS = [
	{ key: "all", label: "All employees", test: () => true },
	{ key: "ready", label: "Ready to process", test: (r: AuditRow) => !r.hold && !Object.keys(r.issues).length },
	{ key: "hold", label: "On hold", test: (r: AuditRow) => !!r.hold },
	{ key: "action", label: "Action needed", test: (r: AuditRow) => !r.hold && !!Object.keys(r.issues).length },
]

const check = ref("status")
const view = ref("all")
const search = ref("")
const department = ref("")
const structure = ref("")
const payroll = ref("")
const page = ref(1)
const pageSize = ref(20)
const acting = ref<string | null>(null)
const router = useRouter()
// Employee IDs ticked in the table, and the bulk action that is running
const selected = ref<string[]>([])
const busy = ref<string | null>(null)
// Cards whose employees, or their approvers, can be reminded
const NOTIFY_CHECKS = ["attendance", "leave"]
const STRUCTURE_CHECKS = ["structure_missing", "structure_inactive", "joiners"]

const cardLabel = computed(() => data.value?.cards.find((c) => c.key === check.value)?.label || "Employee Status")
const companyFilter = computed(() => (props.scope.company ? { company: props.scope.company } : undefined))
// The selected card narrows to employees failing that check, leaving out held salaries as the card count does
const checked = computed(() =>
	(data.value?.rows || []).filter((r) => {
		if (check.value === "status") return true
		if (check.value === "hold") return !!r.hold
		return check.value in r.issues && !r.hold
	})
)
const viewCounts = computed(() => Object.fromEntries(VIEWS.map((v) => [v.key, checked.value.filter(v.test).length])))
const filtered = computed(() => {
	const term = search.value.trim().toLowerCase()
	const test = VIEWS.find((v) => v.key === view.value)!.test
	return checked.value
		.filter(test)
		.filter((r) => !term || searchText(r).includes(term))
		.filter((r) => !department.value || r.department === department.value)
		.filter((r) => !structure.value || r.salary_structure === structure.value)
		.filter((r) => !payroll.value || payrollMatches(r, payroll.value))
})
const pageRows = computed(() => filtered.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value))
const hasFilters = computed(() => !!(search.value || department.value || structure.value || payroll.value || view.value !== "all"))
watch([check, view, search, department, structure, payroll, pageSize], () => (page.value = 1))
watch([check, data], () => (selected.value = []))

/** What the search box looks in: who, where, the structure, the hold's reason and the leave applications. */
function searchText(row: AuditRow) {
	return [row.name, row.employee_name, row.department, row.designation, row.salary_structure, row.hold_reason, ...(row.pending_leaves || []).map((l) => l.name)]
		.filter(Boolean)
		.join(" ")
		.toLowerCase()
}

const selectedRows = computed(() => (data.value?.rows || []).filter((r) => selected.value.includes(r.name)))
const selectedHolds = computed(() => selectedRows.value.filter((r) => r.hold).map((r) => r.hold!))
const holdable = computed(() => selectedRows.value.filter((r) => !r.hold && r.status === "Active"))
const syncable = computed(() => selectedRows.value.filter((r) => "checkin" in r.issues))
const canAssign = computed(() => can("Bulk Salary Structure Assignment").write && selectedRows.value.some((r) => STRUCTURE_CHECKS.some((key) => key in r.issues)))
// The assignment is submitted as it is made
const canEditStructure = computed(() => !!(can("Salary Structure Assignment").create && can("Salary Structure Assignment").submit))
// Employees who have a structure can have it changed, or their base revised, together
const revisable = computed(() => (canEditStructure.value ? selectedRows.value.filter((r) => r.assignment) : []))
const negativeDrafts = computed(() => (data.value?.rows || []).filter((r) => r.slip_status === "Draft" && (r.net_pay || 0) < 0).length)
// The last reminder about anyone on the card
const lastReminded = computed(() => checked.value.reduce<string | null>((last, r) => (r.reminded_on && (!last || r.reminded_on > last) ? r.reminded_on : last), null))

// What each check is about; a passed check shows a tick in its place
const CHECK_ICONS: Record<string, string> = {
	structure_missing: "lucide-file-x",
	structure_inactive: "lucide-file-question",
	joiners: "lucide-user-plus",
	leave: "lucide-calendar-clock",
	attendance: "lucide-calendar-off",
	checkin: "lucide-fingerprint",
	negative: "lucide-circle-alert",
	dimensions: "lucide-network",
	bank: "lucide-landmark",
}

function cardTone(card: AuditCard): Tone | undefined {
	if (card.info) return "blue"
	if (card.key === "hold") return card.count ? "red" : undefined
	return card.count ? "amber" : "green"
}

function cardIcon(card: AuditCard) {
	if (card.info) return "lucide-users"
	if (card.key === "hold") return "lucide-ban"
	return card.count ? CHECK_ICONS[card.key] || "lucide-triangle-alert" : "lucide-circle-check"
}

function cardValue(card: AuditCard) {
	if (card.info) return `${card.count} Active`
	if (card.key === "hold") return card.count ? `${card.count} On hold` : "None"
	return card.count ? `${card.count} Issues` : "Passed"
}

// Each check shows what it is about; every check keeps who, the audit status and the actions
const plain = (column: Column): Column => ({ ...column, sortable: false })
const CHECK_COLUMNS: Record<string, Column[]> = {
	// Without a structure there is no base or start date to show
	structure_missing: [COLUMNS.salary_structure].map(plain),
	structure_inactive: [COLUMNS.salary_structure, COLUMNS.base, COLUMNS.effective_from].map(plain),
	joiners: [COLUMNS.date_of_joining, COLUMNS.salary_structure, COLUMNS.base].map(plain),
	leave: [{ key: "leaves", label: "Leave applications", width: "minmax(260px,2.2fr)" }],
	negative: [
		{ key: "salary_slip", label: "Salary slip", width: "minmax(150px,1.1fr)" },
		...[COLUMNS.gross_pay, COLUMNS.total_deduction, COLUMNS.net_pay].map(plain),
	],
}
const columns = computed<Column[]>(() => [
	{ key: "name", label: "Employee ID", width: "105px" },
	{ key: "employee_name", label: "Employee name", width: "minmax(140px,1.6fr)", class: "font-medium" },
	{ key: "department", label: "Department", width: "minmax(110px,1.1fr)", hideOnMobile: true },
	...(CHECK_COLUMNS[check.value] || [{ key: "salary_structure", label: "Salary structure", width: "minmax(130px,1.2fr)" }]),
	// A check's card lists what is wrong with each employee, as Omnibiz's Issue column does
	check.value === "status"
		? { key: "issues", label: "Audit status", width: "minmax(160px,1.6fr)" }
		: { key: "issues", label: "Issue", width: "minmax(220px,2.2fr)" },
	{ key: "payroll", label: "Payroll status", width: "125px" },
	// Room for one labelled button and two icons
	{ key: "actions", label: "", width: "212px", align: "right" },
])
// Each check has its own columns, so the table is as wide as their least widths, the gaps and the padding
const minWidth = computed(() => {
	const least = (width = "") => Number((width.match(/(\d+)px/) || [])[1] || 80)
	const widths = columns.value.reduce((sum, column) => sum + least(column.width), 20)
	return `${widths + columns.value.length * 12 + 24}px`
})

/** Employee Status lists every check the employee fails; a check's own card says what is wrong with it. */
function issueChips(row: AuditRow): { label: string; detail?: string; tone: Tone; day?: AttendanceDayKind }[] {
	const days = (count: number) => `${count} day${count === 1 ? "" : "s"}`
	if (check.value === "attendance") {
		return ATTENDANCE_CHIPS.filter((c) => row.attendance[c.key]).map((c) => ({ label: `${c.label} ${days(row.attendance[c.key])}`, tone: c.tone, day: c.key }))
	}
	if (check.value === "checkin") {
		return [{ label: `Check-in mismatch ${days(row.attendance.checkin_mismatch)}`, tone: "amber", day: "checkin_mismatch" }]
	}
	if (check.value in ISSUE_LABELS) {
		const detail = row.issues[check.value]
		return detail ? [{ label: detail, tone: "amber" }] : []
	}
	return Object.entries(row.issues).map(([key, detail]) => ({ label: ISSUE_LABELS[key] || key, detail, tone: "amber" }))
}

function holdNote(row: AuditRow) {
	const until = row.hold_until_released ? "until released" : `until ${formatDateShort(row.hold_to)}`
	return `${row.hold_reason} · ${until} · by ${row.hold_by}`
}

/** Opens the bulk assignment with the ticked employees chosen, dated from the cycle's start. */
function assignStructure() {
	router.push({
		name: "BulkSalaryStructureAssignment",
		query: { employees: selected.value.join(","), from_date: props.scope.from, ...(props.scope.company ? { company: props.scope.company } : {}) },
	})
}

/** "Ann, Ben, Cal and 4 more", for the employees a toast talks about. */
function namesOf(employees: string[]) {
	const rows = data.value?.rows || []
	const names = employees.map((e) => rows.find((r) => r.name === e)?.employee_name || e)
	return names.length > 3 ? `${names.slice(0, 3).join(", ")} and ${names.length - 3} more` : names.join(", ")
}

type Outcome = { message: string; warn?: boolean }

/** What was sent, and who could not be reminded and why. */
function reminderOutcome(result: { sent: number; no_email: string[]; no_approver: string[] }): Outcome {
	const parts = [result.sent ? `${result.sent} reminders sent` : "No reminder sent"]
	if (result.no_email.length) parts.push(`${result.no_email.length} without an email address (${namesOf(result.no_email)})`)
	if (result.no_approver.length) parts.push(`${result.no_approver.length} without an approver (${namesOf(result.no_approver)})`)
	if (!result.sent && parts.length === 1) parts[0] = "Nobody to remind: nothing is open"
	return { message: parts.join("; "), warn: parts.length > 1 }
}

function confirmNotify(rows: AuditRow[]) {
	dialog.confirm({
		title: "Send reminders",
		message: `Remind ${rows.length} employees about ${cycleLabel(props.scope.from, props.scope.to)}? Each one with unmarked attendance gets an email with the dates, and each approver one email listing the open leave applications and attendance requests they have to decide.`,
		confirmLabel: "Send",
		onConfirm: () => run("notify", async () => reminderOutcome(await sendReminders(props.scope, rows.map((r) => r.name)))),
	})
}

function notifyOne(row: AuditRow) {
	return act(row, async () => reminderOutcome(await sendReminders(props.scope, [row.name])))
}

function confirmSync(rows: AuditRow[]) {
	const days = rows.reduce((total, r) => total + (r.attendance.checkin_mismatch || 0), 0)
	dialog.confirm({
		title: "Create attendance from check-ins",
		message: `Mark Present ${days} days on which ${rows.length === 1 ? rows[0].employee_name : `${rows.length} employees`} checked in without attendance, or were marked Absent? The first and last check-in of each day become the in and out time. Holidays and days in a request that waits for approval are left alone.`,
		confirmLabel: "Create attendance",
		onConfirm: () =>
			run("sync", async () => {
				const result = await syncCheckinAttendance(props.scope, rows.map((r) => r.name))
				const skipped = result.failed.length ? `; ${result.failed.length} not marked: ${result.failed[0].name} — ${result.failed[0].error}` : ""
				return { message: `${result.days} days marked Present for ${result.employees} employees${skipped}`, warn: !!result.failed.length }
			}),
	})
}

function confirmDeleteNegative() {
	dialog.confirm({
		title: "Delete negative draft slips",
		message: `Delete the ${negativeDrafts.value} draft salary slips of this cycle whose net pay is below zero? Correct their cause, then generate them again. Submitted slips and slips of exactly zero are kept.`,
		confirmLabel: "Delete",
		theme: "red",
		onConfirm: () => run("negative", async () => summary(await deleteNegativeSlips(props.scope), "salary slips deleted")),
	})
}

function confirmReleaseSelected() {
	dialog.confirm({
		title: "Release holds",
		message: `Release the hold on ${selectedHolds.value.length} salaries? They are paid with the next payment of their payroll run.`,
		confirmLabel: "Release",
		onConfirm: () => run("release", async () => summary(await releaseHolds(selectedHolds.value), "holds released")),
	})
}

function confirmAutoAttendance() {
	dialog.confirm({
		title: "Mark auto attendance",
		message: `Mark Present on every unmarked working day of ${cycleLabel(props.scope.from, props.scope.to)}, up to today, for employees whose salary structure has automatic attendance? Holidays, leave, open requests and days that have attendance are left alone, unless the structure's rule also marks Absent and Half Day as Present.`,
		confirmLabel: "Mark attendance",
		onConfirm: () =>
			run("attendance", async () => {
				const result = await markAutoAttendance(props.scope)
				const upgraded = result.upgraded ? `, ${result.upgraded} absences amended to Present` : ""
				return `${result.created} days marked for ${result.employees} employees${upgraded}`
			}),
	})
}

const summary = (result: { done: string[]; failed: { error: string }[] }, done: string): Outcome => ({
	message: `${result.done.length} ${done}${result.failed.length ? `; ${result.failed.length} skipped: ${result.failed[0].error}` : ""}`,
	warn: !!result.failed.length,
})

function notify(outcome: string | Outcome) {
	const { message, warn } = typeof outcome === "string" ? { message: outcome, warn: false } : outcome
	;(warn ? toast.warning : toast.success)(message)
}

/** Runs a bulk action, says what it did and audits again. */
async function run(action: string, call: () => Promise<string | Outcome>) {
	busy.value = action
	try {
		notify(await call())
		await reload()
	} finally {
		busy.value = null
	}
}

function clear() {
	search.value = department.value = structure.value = payroll.value = ""
	view.value = "all"
}

/** Whether the employee is paid in this cycle: an active salary structure and no hold. What the audit
 * found is in the audit status; it needs a look, but does not keep the employee out of payroll. */
const ELIGIBILITY_TONES: Record<string, Tone> = { Eligible: "green", "Not eligible": "gray", "On hold": "red" }
// Loosely typed: the table's cell slot gives the row as a plain record
function eligibility(row: AuditRow | Record<string, any>) {
	if (row.hold) return "On hold"
	return row.assignment && !row.structure_inactive ? "Eligible" : "Not eligible"
}

/** Where the salary slip stands, once there is one. */
const PAYROLL_TONES: Record<string, Tone> = { Draft: "amber", Submitted: "blue", Paid: "green", Withheld: "red" }
function slipStatus(row: AuditRow | Record<string, any>): string | null {
	if (row.paid) return "Paid"
	return row.slip_status || null
}

/** The filter matches either: eligible employees, or those whose slip is a draft, and so on. */
const payrollMatches = (row: AuditRow, value: string) => eligibility(row) === value || slipStatus(row) === value
const payrollOptions = computed(() =>
	[...Object.keys(ELIGIBILITY_TONES), ...Object.keys(PAYROLL_TONES)].map((label) => ({
		label: `${label} (${checked.value.filter((r) => payrollMatches(r, label)).length})`,
		value: label,
	}))
)

// HR marks the days the Attendance check found, one employee at a time
loadPermissions(["Attendance", "Salary Structure Assignment"])
const canMarkAttendance = computed(() => can("Attendance").create)
const markOpen = ref(false)
const marking = ref<AuditRow | null>(null)

function markAttendance(row: AuditRow) {
	marking.value = row
	markOpen.value = true
}

// The dates behind an attendance chip, on a calendar
const datesOpen = ref(false)
const datesRow = ref<AuditRow | null>(null)
const datesKind = ref<AttendanceDayKind | null>(null)

function openDates(row: AuditRow, kind: AttendanceDayKind) {
	datesRow.value = row
	datesKind.value = kind
	datesOpen.value = true
}

// One employee's structure assigned or changed, or several revised together
const structureOpen = ref(false)
const structureRow = ref<AuditRow | null>(null)
const reviseOpen = ref(false)

function editStructure(row: AuditRow) {
	structureRow.value = row
	structureOpen.value = true
}

// The employees whose hold is being set, and why
const holdOpen = ref(false)
const holding = ref<AuditRow[]>([])

function openHold(rows: AuditRow[]) {
	holding.value = rows
	holdOpen.value = true
}

function afterHold() {
	selected.value = []
	reload()
}

function release(row: AuditRow) {
	return act(row, async () => {
		const result = await releaseHold(row.hold!)
		if (result.failed.length) return { message: `Hold released, but salary slip ${result.failed[0].name} could not be updated: ${result.failed[0].error}`, warn: true }
		return result.slips.length ? `Hold released; salary slip ${result.slips.join(", ")} is no longer withheld` : "Hold released"
	})
}

async function act(row: AuditRow, call: () => Promise<string | Outcome>) {
	acting.value = row.name
	try {
		notify(await call())
		await reload()
	} finally {
		acting.value = null
	}
}
</script>
