<template>
	<div class="flex flex-col gap-3 px-5 pt-3">
		<div class="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-7">
			<TintedStatCard
				v-for="card in cards"
				:key="card.key"
				clickable
				:active="filter === card.key"
				:label="card.label"
				:value="formatNumber(card.value)"
				:sub="card.sub"
				:tone="card.tone"
				:color="card.color"
				:icon="card.icon"
				:loading="loading"
				@click="filter = filter === card.key ? 'all' : card.key"
			/>
		</div>
		<div v-if="mismatchDays && canMark" class="flex flex-wrap items-center gap-2 rounded-4 bg-ch-amber-bg px-3 py-2 text-[13px] text-ch-amber-ink">
			<span class="lucide-fingerprint size-4 shrink-0" aria-hidden="true" />
			<span class="flex-1">
				{{ formatNumber(mismatchDays) }} {{ mismatchDays === 1 ? "day" : "days" }} with a check-in have no attendance, or are marked Absent
				({{ count("checkin_mismatch") }} employees). Half days are not counted here.
			</span>
			<Button size="sm" variant="solid" icon-left="lucide-refresh-cw" :label="`Sync ${formatNumber(mismatchDays)} days`" :loading="syncing" @click="confirmSync" />
		</div>
		<p v-if="view === 'summary'" class="text-[12.5px] text-ch-ink-3">
			Working days leave out holidays and days before joining or after leaving. Unmarked days are past working days with no
			attendance; payroll pays them only once attendance is marked. Days in a leave application or attendance request that is still
			open count as awaiting approval, not as unmarked.
		</p>
		<SegmentedTabs v-model="view" class="self-start" :tabs="VIEWS" />
	</div>

	<FilterBar v-model:search="search" :total="view === 'register' ? registerRows.length : filtered.length" :active="hasFilters" search-placeholder="Search name or ID" noun="employee" @clear="clear">
		<FilterLink v-model="department" doctype="Department" placeholder="Department" :filters="scope.company ? { company: scope.company } : undefined" />
		<Button icon-left="lucide-file-spreadsheet" label="Export (Excel)" :disabled="!exportNames.length" :loading="exporting" @click="exportRows" />
		<span v-if="view === 'register' && register" class="inline-flex h-7 items-center gap-1.5 rounded-3 bg-[#f4f3f8] px-2.5 text-[12.5px] font-medium text-[#4f4b72]">
			<span class="lucide-calendar-days size-3.5" aria-hidden="true" /> {{ register.dates.length }} cycle days
		</span>
	</FilterBar>

	<template v-if="view === 'register'">
		<AttendanceRegisterGrid :rows="registerPage" :dates="register?.dates || []" :loading="registerLoading" @open-day="openDay" />
		<Pager v-model:page="page" v-model:page-size="pageSize" :total="registerRows.length" />
	</template>
	<template v-else>
		<DataTable
			:columns="columns"
			:rows="pageRows"
			:loading="loading"
			:error="error"
			:show-clear="hasFilters"
			empty-icon="lucide-calendar-check"
			empty-message="No employees match these filters"
			mobile-aside="paid_days"
			min-width="1470px"
			@row-click="(row) => openEmployee?.(row.name)"
			@clear-filters="clear"
		>
			<template #cell-name="{ row }">
				<EmployeeCell :employee="row.name" :name="row.employee_name" :detail="[row.name, row.department].filter(Boolean).join(' · ')" />
			</template>
			<template #cell-absent="{ row }">
				<span :class="row.absent ? 'font-medium text-ch-red-ink' : 'text-ch-ink-3'">{{ formatNumber(row.absent) }}</span>
			</template>
			<template #cell-unpaid_leave="{ row }">
				<span :class="row.unpaid_leave ? 'font-medium text-ch-amber-ink' : 'text-ch-ink-3'">{{ formatNumber(row.unpaid_leave) }}</span>
			</template>
			<template #cell-unmarked="{ row }">
				<span :class="row.unmarked ? 'font-medium text-ch-amber-ink' : 'text-ch-ink-3'">{{ formatNumber(row.unmarked) }}</span>
			</template>
			<template #cell-checkin_mismatch="{ row }">
				<span :class="row.checkin_mismatch ? 'font-medium text-ch-amber-ink' : 'text-ch-ink-3'">{{ formatNumber(row.checkin_mismatch) }}</span>
			</template>
			<template #cell-paid_days="{ row }">
				<span class="font-medium text-ch-green-ink">{{ formatNumber(row.paid_days) }}</span>
			</template>
			<template #cell-slip_status="{ row }">
				<StatusBadge v-if="row.slip_status" pill doctype="Salary Slip" :status="row.slip_status" />
				<span v-else class="text-ch-ink-3">—</span>
			</template>
			<template #cell-actions="{ row }">
				<div class="flex justify-end gap-1" @click.stop>
					<Button v-if="needsLook(row)" size="sm" icon="lucide-calendar-search" aria-label="Attendance dates" tooltip="Attendance dates" @click="openDates(row)" />
					<Button size="sm" icon="lucide-list" aria-label="View attendance records" tooltip="View attendance records" @click="openRecords(row.name)" />
				</div>
			</template>
		</DataTable>
		<Pager v-model:page="page" v-model:page-size="pageSize" :total="filtered.length" />
	</template>

	<AttendanceDatesDialog
		v-model:open="datesOpen"
		:scope="scope"
		:employee="datesRow"
		:kind="datesKind"
		:can-mark="canMark"
		@saved="reloadAll"
		@mark="markOpen = true"
	/>
	<MarkAttendanceDialog v-model:open="markOpen" :scope="scope" :employee="datesRow" @saved="reloadAll" />
</template>

<script setup lang="ts">
import { computed, inject, ref, watch } from "vue"
import { useRouter } from "vue-router"
import { Button, dialog, toast } from "frappe-ui"
import DataTable, { type Column } from "@/components/DataTable.vue"
import FilterBar from "@/components/FilterBar.vue"
import FilterLink from "@/components/FilterLink.vue"
import Pager from "@/components/Pager.vue"
import SegmentedTabs from "@/components/SegmentedTabs.vue"
import TintedStatCard from "@/components/TintedStatCard.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import AttendanceDatesDialog from "./AttendanceDatesDialog.vue"
import AttendanceRegisterGrid from "./AttendanceRegisterGrid.vue"
import EmployeeCell from "./EmployeeCell.vue"
import MarkAttendanceDialog from "./MarkAttendanceDialog.vue"
import {
	OPEN_EMPLOYEE,
	exportAttendance,
	getAttendance,
	getAttendanceRegister,
	onDashboardRefresh,
	syncCheckinAttendance,
	useTabData,
	type AttendanceDayKind,
	type AttendanceRegister,
	type AuditRow,
	type RegisterDay,
	type Scope,
} from "@/data/payrollDashboard"
import { can } from "@/data/permissions"
import { formatNumber } from "@/utils/format"
import { routeFor } from "@/utils/routes"
import type { Tone } from "@/utils/status"

const props = defineProps<{ scope: Scope }>()
const router = useRouter()
const openEmployee = inject(OPEN_EMPLOYEE, null)
const { data, loading, error, reload } = useTabData(props.scope, getAttendance)
const canMark = computed(() => !!can("Attendance").create)

const VIEWS = [
	{ label: "Register", value: "register" },
	{ label: "Summary", value: "summary" },
]
const view = ref<"summary" | "register">("register")
// The register is loaded only while it is shown, and again when the company or cycle changes or on Refresh
const register = ref<AttendanceRegister | null>(null)
const registerLoading = ref(false)
let registerRequest = 0
const registerRefreshed = onDashboardRefresh(loadRegister)
async function loadRegister() {
	if (view.value !== "register" || !props.scope.from || !props.scope.to) return
	registerRefreshed.done()
	const id = ++registerRequest
	registerLoading.value = true
	try {
		const result = await getAttendanceRegister({ ...props.scope })
		if (id === registerRequest) register.value = result
	} finally {
		if (id === registerRequest) registerLoading.value = false
	}
}
watch(() => [view.value, props.scope.company, props.scope.from, props.scope.to], loadRegister, { immediate: true })

type Row = NonNullable<typeof data.value>[number]
const sum = (key: string) => (data.value || []).reduce((total, r) => total + (r[key] || 0), 0)
// Each card also filters the table to the employees it counts
const FILTERS: Record<string, (r: Row) => boolean> = {
	all: () => true,
	absent: (r) => r.absent > 0,
	unpaid_leave: (r) => r.unpaid_leave > 0,
	unmarked: (r) => r.unmarked > 0,
	paid_leave: (r) => r.paid_leave > 0,
	checkin_mismatch: (r) => r.checkin_mismatch > 0,
	complete: (r) => !r.absent && !r.unmarked && !r.unpaid_leave,
}
const mismatchDays = computed(() => sum("checkin_mismatch"))

const cards = computed(() => {
	const list: { key: string; label: string; value: number; sub: string; tone?: Tone; color?: "purple"; icon?: string }[] = [
		{ key: "all", label: "Employees", value: data.value?.length || 0, sub: `${formatNumber(sum("working_days"))} working days`, color: "purple", icon: "lucide-users" },
		{ key: "complete", label: "Full attendance", value: count("complete"), sub: "No absence, LWP or gaps", tone: "green", icon: "lucide-calendar-check" },
		{ key: "absent", label: "Absent", value: sum("absent"), sub: `${count("absent")} employees`, tone: "red", icon: "lucide-calendar-x" },
		{ key: "unpaid_leave", label: "Leave without pay", value: sum("unpaid_leave"), sub: `${count("unpaid_leave")} employees`, tone: "amber", icon: "lucide-calendar-minus" },
		{ key: "paid_leave", label: "Paid leave", value: sum("paid_leave"), sub: `${count("paid_leave")} employees`, tone: "blue", icon: "lucide-plane" },
		{ key: "unmarked", label: "Unmarked", value: sum("unmarked"), sub: `${count("unmarked")} employees`, tone: "amber", icon: "lucide-circle-help" },
	]
	// Shown only when some check-in did not become attendance
	if (mismatchDays.value) list.push({ key: "checkin_mismatch", label: "Check-in mismatch", value: mismatchDays.value, sub: `${count("checkin_mismatch")} employees`, tone: "amber", icon: "lucide-fingerprint" })
	return list
})

const filter = ref("all")
const search = ref("")
const department = ref("")
const page = ref(1)
const pageSize = ref(20)

const matches = (r: { name: string; employee_name?: string | null; department?: string | null }) => {
	const term = search.value.trim().toLowerCase()
	return (!term || r.name.toLowerCase().includes(term) || (r.employee_name || "").toLowerCase().includes(term)) && (!department.value || r.department === department.value)
}
const filtered = computed(() => (data.value || []).filter(FILTERS[filter.value] || FILTERS.all).filter(matches))
// The register shows the employees the card filter and the search leave
const shownNames = computed(() => new Set(filtered.value.map((r) => r.name)))
const registerRows = computed(() => (register.value?.rows || []).filter((r) => matches(r) && (filter.value === "all" || shownNames.value.has(r.name))))
const registerPage = computed(() => registerRows.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value))
const pageRows = computed(() => filtered.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value))
const hasFilters = computed(() => !!(search.value || department.value || filter.value !== "all"))
watch([view, filter, search, department, pageSize], () => (page.value = 1))

function count(key: string) {
	return (data.value || []).filter(FILTERS[key]).length
}

function clear() {
	search.value = department.value = ""
	filter.value = "all"
}

async function reloadAll() {
	await Promise.all([reload(), loadRegister()])
}

// The days of one employee that need a look, on a calendar; marking and syncing start from there
const datesOpen = ref(false)
const markOpen = ref(false)
const datesRow = ref<AuditRow | null>(null)
const datesKind = ref<AttendanceDayKind | null>(null)
const needsLook = (r: Row) => r.unmarked + r.absent + r.checkin_mismatch + r.half_day > 0
function openDates(row: { name: string; employee_name: string }, kind: AttendanceDayKind | null = null) {
	// The dialogs read only the employee's ID and name
	datesRow.value = { name: row.name, employee_name: row.employee_name } as AuditRow
	datesKind.value = kind
	datesOpen.value = true
}
const KIND_OF: Record<string, AttendanceDayKind> = { "-": "unmarked", A: "absent", HD: "half_day", PLA: "pending_leave", ARR: "pending_request" }
function openDay(row: AttendanceRegister["rows"][number], _date: string, day: RegisterDay) {
	if (day.mismatch) return openDates(row, "checkin_mismatch")
	if (KIND_OF[day.code]) return openDates(row, KIND_OF[day.code])
	if (day.attendance) window.open(router.resolve(routeFor("Attendance", day.attendance)!).href, "_blank")
}
/** The employee's attendance records of the cycle, in the Attendance list. */
function openRecords(employee: string) {
	router.push({ path: "/attendance", query: { employee, date_op: "between", date_from: props.scope.from, date_to: props.scope.to } })
}

// Check-ins that never became attendance, for everyone the tab shows with any
const syncing = ref(false)
function confirmSync() {
	const employees = (data.value || []).filter((r) => r.checkin_mismatch > 0).map((r) => r.name)
	dialog.confirm({
		title: "Sync attendance from check-ins",
		message: `Mark Present the ${mismatchDays.value} days on which ${employees.length} employees checked in but have no attendance, or are marked Absent? An Absent day is cancelled and amended, so its record shows the change.`,
		confirmLabel: "Sync",
		onConfirm: async () => {
			syncing.value = true
			try {
				const result = await syncCheckinAttendance(props.scope, employees)
				const skipped = result.failed.length ? `; ${result.failed.length} skipped: ${result.failed[0].error}` : ""
				;(result.failed.length ? toast.warning : toast.success)(`${result.days} days of ${result.employees} employees marked Present${skipped}`)
				await reloadAll()
			} finally {
				syncing.value = false
			}
		},
	})
}

const exporting = ref(false)
const exportNames = computed(() => (view.value === "register" ? registerRows.value : filtered.value).map((r) => r.name))
async function exportRows() {
	exporting.value = true
	try {
		await exportAttendance(props.scope, view.value, exportNames.value)
	} catch {
		// downloadFile already showed the server's message
	} finally {
		exporting.value = false
	}
}

const days = (label: string, key: string): Column => ({ key, label, width: "74px", align: "right", format: (v) => formatNumber(v) })
const columns: Column[] = [
	{ key: "name", label: "Employee", width: "minmax(200px,2fr)" },
	days("Working", "working_days"),
	days("Present", "present"),
	days("WFH", "work_from_home"),
	days("Half day", "half_day"),
	days("Paid leave", "paid_leave"),
	days("LWP", "unpaid_leave"),
	days("Absent", "absent"),
	days("Unmarked", "unmarked"),
	{ key: "checkin_mismatch", label: "Checked in, no att.", width: "110px", align: "right" },
	{ key: "pending_request", label: "Awaiting approval", width: "110px", align: "right", format: (_v, r) => formatNumber(r.pending_leave + r.pending_request) },
	days("Paid days", "paid_days"),
	{ key: "slip_status", label: "Salary slip", width: "110px" },
	{ key: "actions", label: "", width: "76px", align: "right" },
]
</script>
