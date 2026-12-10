<template>
	<Dialog v-model:open="open" :title="`Attendance dates — ${employee?.employee_name || ''}`" size="2xl">
		<div class="flex flex-col gap-3 text-[13px]">
			<p class="text-ch-ink-2">
				The days of {{ cycleLabel(scope.from, scope.to) }} up to today that are not plainly worked. Select a kind to highlight only its days.
			</p>
			<div class="flex flex-wrap gap-1.5">
				<button
					v-for="kind in shownKinds"
					:key="kind.key"
					type="button"
					class="flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[12px] font-medium"
					:class="highlight === kind.key ? 'border-ch-ink-3 bg-ch-subtle text-ch-ink' : 'border-ch-line text-ch-ink-2'"
					@click="highlight = highlight === kind.key ? null : kind.key"
				>
					<span class="size-2.5 rounded-full" :class="`bg-ch-${kind.tone}-dot`" aria-hidden="true" />
					{{ kind.label }} · {{ counts[kind.key] }}
				</button>
			</div>

			<div v-if="loading" class="py-8 text-center text-ch-ink-3">Loading days…</div>
			<div v-else-if="!days.length" class="py-8 text-center text-ch-ink-3">Every working day of this cycle so far is worked or on approved leave.</div>
			<div v-else class="grid grid-cols-1 gap-3 sm:grid-cols-2">
				<section v-for="month in months" :key="month.key" class="rounded-4 border border-ch-line p-3">
					<h4 class="mb-2 text-[13px] font-medium text-ch-ink">{{ month.label }}</h4>
					<div class="grid grid-cols-7 gap-1 text-center text-[11.5px]">
						<span v-for="day in WEEKDAYS" :key="day" class="text-ch-ink-3">{{ day }}</span>
						<span
							v-for="(cell, index) in month.cells"
							:key="index"
							class="flex h-7 items-center justify-center rounded-3 tabular-nums"
							:class="cellClass(cell)"
							:title="cell?.entry ? describe(cell.entry) : undefined"
						>
							{{ cell?.day || "" }}
						</span>
					</div>
				</section>
			</div>
		</div>
		<template #actions>
			<div class="flex flex-wrap items-center justify-end gap-2">
				<span class="mr-auto text-ch-ink-3">{{ days.filter((d) => d.kind !== "holiday").length }} days need a look</span>
				<Button
					v-if="canMark && counts.checkin_mismatch"
					icon-left="lucide-fingerprint"
					:label="`Create attendance from check-ins (${counts.checkin_mismatch})`"
					:loading="syncing"
					@click="sync"
				/>
				<Button v-if="canMark && (counts.unmarked || counts.absent)" variant="solid" icon-left="lucide-calendar-check" label="Mark attendance" @click="mark" />
				<Button label="Close" @click="open = false" />
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button, Dialog, toast } from "frappe-ui"
import { cycleLabel } from "@/data/payroll"
import { getAttendanceBreakdown, syncCheckinAttendance, type AttendanceDayKind, type BreakdownDay, type Scope } from "@/data/payrollDashboard"
import { formatDate, formatTime, parseDate, toISODate } from "@/utils/format"
import type { Tone } from "@/utils/status"

/** An employee's attendance issues of the cycle, day by day on a calendar of each month. */
// Any row with the employee's ID and name will do, so the Attendance tab can open it too
const props = defineProps<{ scope: Scope; employee: { name: string; employee_name: string } | null; kind?: AttendanceDayKind | null; canMark?: boolean }>()
const emit = defineEmits<{ saved: []; mark: [] }>()
const open = defineModel<boolean>("open", { default: false })

const KINDS: { key: AttendanceDayKind; label: string; tone: Tone }[] = [
	{ key: "checkin_mismatch", label: "Check-in mismatch", tone: "amber" },
	{ key: "unmarked", label: "Unmarked", tone: "gray" },
	{ key: "absent", label: "Absent", tone: "red" },
	{ key: "half_day", label: "Half day", tone: "amber" },
	{ key: "pending_leave", label: "Leave in approval", tone: "blue" },
	{ key: "pending_request", label: "Request in approval", tone: "blue" },
	{ key: "holiday", label: "Holiday", tone: "green" },
]
const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

const days = ref<BreakdownDay[]>([])
const loading = ref(false)
const syncing = ref(false)
const highlight = ref<AttendanceDayKind | null>(null)

watch(open, (value) => {
	if (value) load()
})

// The dialog may be closed and opened on another employee before a slow answer comes back
let requestId = 0
async function load() {
	if (!props.employee) return
	const id = ++requestId
	days.value = []
	highlight.value = props.kind || null
	loading.value = true
	try {
		const result = await getAttendanceBreakdown(props.employee.name, props.scope)
		if (id === requestId) days.value = result
	} finally {
		if (id === requestId) loading.value = false
	}
}

const byDate = computed(() => new Map(days.value.map((d) => [d.date, d])))
const counts = computed(() => Object.fromEntries(KINDS.map((k) => [k.key, days.value.filter((d) => d.kind === k.key).length])) as Record<AttendanceDayKind, number>)
const shownKinds = computed(() => KINDS.filter((k) => counts.value[k.key]))
const tones = Object.fromEntries(KINDS.map((k) => [k.key, k.tone])) as Record<AttendanceDayKind, Tone>

/** One calendar per month the cycle touches; each cell a day of the cycle, or empty to fill the week. */
const months = computed(() => {
	const start = parseDate(props.scope.from)
	const end = parseDate(props.scope.to)
	if (!start || !end) return []
	const result: { key: string; label: string; cells: ({ day: number; entry?: BreakdownDay } | null)[] }[] = []
	let cursor = new Date(start.getFullYear(), start.getMonth(), 1)
	while (cursor <= end) {
		const year = cursor.getFullYear()
		const month = cursor.getMonth()
		const length = new Date(year, month + 1, 0).getDate()
		// Monday first
		const cells: ({ day: number; entry?: BreakdownDay } | null)[] = Array((cursor.getDay() + 6) % 7).fill(null)
		for (let day = 1; day <= length; day++) {
			const date = new Date(year, month, day)
			const inCycle = date >= start && date <= end
			cells.push(inCycle ? { day, entry: byDate.value.get(toISODate(date)) } : null)
		}
		result.push({ key: `${year}-${month}`, label: cursor.toLocaleDateString(undefined, { month: "long", year: "numeric" }), cells })
		cursor = new Date(year, month + 1, 1)
	}
	return result
})

function cellClass(cell: { day: number; entry?: BreakdownDay } | null) {
	if (!cell) return ""
	const entry = cell.entry
	if (!entry || (highlight.value && entry.kind !== highlight.value)) return "text-ch-ink-2"
	const tone = tones[entry.kind]
	return `bg-ch-${tone}-bg text-ch-${tone}-ink font-medium`
}

function describe(entry: BreakdownDay) {
	const label = KINDS.find((k) => k.key === entry.kind)?.label || entry.kind
	const parts = [`${formatDate(entry.date)}: ${label}`]
	if (entry.kind === "checkin_mismatch") {
		parts.push(`Check-in: ${entry.checkin ? formatTime(entry.checkin.split(" ")[1]) : "none"}`)
		parts.push(`Attendance: ${entry.status || "none"}`)
	}
	if (entry.document) parts.push(entry.document)
	return parts.join(" · ")
}

function mark() {
	open.value = false
	emit("mark")
}

async function sync() {
	syncing.value = true
	try {
		const result = await syncCheckinAttendance(props.scope, [props.employee!.name])
		const skipped = result.failed.length ? `; ${result.failed.length} not marked: ${result.failed[0].error}` : ""
		;(result.failed.length ? toast.warning : toast.success)(`${result.days} days marked Present from check-ins${skipped}`)
		emit("saved")
		await load()
	} finally {
		syncing.value = false
	}
}
</script>
