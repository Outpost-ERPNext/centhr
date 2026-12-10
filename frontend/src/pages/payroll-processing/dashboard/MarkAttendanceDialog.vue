<template>
	<Dialog v-model:open="open" :title="`Mark attendance — ${employee?.employee_name || ''}`" size="xl">
		<div class="flex flex-col gap-3 text-[13px]">
			<p class="text-ch-ink-2">
				Working days of {{ cycleLabel(scope.from, scope.to) }} up to today without attendance or marked Absent. Choose a status for the days to
				mark; a day marked Absent is amended to the new status.
			</p>
			<div v-if="pending.leave || pending.request" class="flex flex-wrap items-center gap-2 rounded-4 bg-ch-amber-bg px-3 py-2 text-ch-amber-ink">
				<span class="lucide-lock size-4 shrink-0" aria-hidden="true" />
				<span class="min-w-0 flex-1">
					Waiting for approval: {{ [pending.leave && `${pending.leave} days of leave`, pending.request && `${pending.request} days in attendance requests`].filter(Boolean).join(", ") }}.
					Their approver decides these days, so they cannot be marked here.
				</span>
				<Button size="sm" icon-left="lucide-bell" label="Send reminders" tooltip="Remind the approver of the open requests, and the employee of unmarked days" :loading="reminding" @click="remindApprover" />
			</div>
			<div v-if="markable.length" class="flex flex-wrap items-end gap-2">
				<FormControl v-model="every" type="select" label="Set every day to" :options="STATUS_OPTIONS" class="w-48" />
				<Button label="Apply" :disabled="!every" @click="applyEvery" />
				<Button v-if="markable.some((d) => d.checkin)" label="Present where checked in" @click="presentWhereCheckedIn" />
				<Button label="Every working day Present" @click="presentEveryDay" />
				<label class="ml-auto flex items-center gap-2 pb-1 text-ch-ink-2"><Checkbox v-model="withHolidays" /> Show holidays</label>
			</div>

			<div v-if="loading" class="py-8 text-center text-ch-ink-3">Loading days…</div>
			<div v-else-if="!days.length" class="py-8 text-center text-ch-ink-3">Every working day of this cycle has attendance.</div>
			<div v-else class="max-h-[50vh] overflow-y-auto rounded-4 border border-ch-line">
				<div class="sticky top-0 grid grid-cols-[1fr_130px_100px_170px] gap-3 bg-ch-subtle px-3 py-1.5 text-[12px] text-ch-ink-3">
					<span>Date</span>
					<span>Now</span>
					<span>Check-in</span>
					<span>Mark as</span>
				</div>
				<div v-for="day in days" :key="day.date" class="grid grid-cols-[1fr_130px_100px_170px] items-center gap-3 border-t border-ch-line px-3 py-1.5" :class="{ 'opacity-60': day.pending }">
					<span class="text-ch-ink">{{ weekday(day.date) }}, {{ formatDate(day.date) }}</span>
					<StatusBadge pill :tone="dayTone(day)" :status="dayStatus(day)" />
					<span :class="day.checkin ? 'text-ch-ink' : 'text-ch-ink-3'">{{ day.checkin ? formatTime(day.checkin.split(" ")[1]) : "—" }}</span>
					<RouterLink v-if="day.pending" :to="routeFor(day.doctype, day.document) || ''" class="truncate text-ch-primary hover:underline" @click="open = false">
						{{ day.document }}
					</RouterLink>
					<FormControl v-else v-model="choices[day.date]" type="select" :options="[{ label: 'Leave as it is', value: '' }, ...STATUS_OPTIONS]" />
				</div>
			</div>
		</div>
		<template #actions>
			<div class="flex items-center justify-end gap-2">
				<span v-if="changes.length" class="mr-auto text-[13px] text-ch-ink-3">{{ changes.length }} days to mark</span>
				<Button label="Cancel" @click="open = false" />
				<Button variant="solid" label="Mark attendance" :disabled="!changes.length" :loading="saving" @click="save" />
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button, Checkbox, Dialog, FormControl, toast } from "frappe-ui"
import StatusBadge from "@/components/StatusBadge.vue"
import { cycleLabel } from "@/data/payroll"
import { getAttendanceDays, markEmployeeAttendance, sendReminders, type AttendanceDay, type Scope } from "@/data/payrollDashboard"
import { formatDate, formatTime, parseDate } from "@/utils/format"
import { routeFor } from "@/utils/routes"
import type { Tone } from "@/utils/status"

/** HR marks an employee's missing or absent days of the cycle, without leaving the audit. */
const props = defineProps<{ scope: Scope; employee: { name: string; employee_name: string } | null }>()
const emit = defineEmits<{ saved: [] }>()
const open = defineModel<boolean>("open", { default: false })

const STATUS_OPTIONS = ["Present", "Absent", "Half Day", "Work From Home"].map((s) => ({ label: s, value: s }))

const days = ref<AttendanceDay[]>([])
// Date -> status chosen; empty leaves the day as it is
const choices = ref<Record<string, string>>({})
const every = ref("")
const withHolidays = ref(false)
const loading = ref(false)
const saving = ref(false)
const reminding = ref(false)

watch(open, (value) => {
	if (!value || !props.employee) return
	// Each opening starts without holidays; turning them off loads the days through its own watcher
	if (withHolidays.value) withHolidays.value = false
	else load()
})
watch(withHolidays, () => open.value && load())

// The dialog may be reopened on another employee, or holidays toggled, before a slow answer comes back
let requestId = 0
async function load() {
	if (!props.employee) return
	const id = ++requestId
	days.value = []
	choices.value = {}
	every.value = ""
	loading.value = true
	try {
		const result = await getAttendanceDays(props.employee.name, props.scope, withHolidays.value)
		if (id !== requestId) return
		days.value = result
		presentWhereCheckedIn()
	} finally {
		if (id === requestId) loading.value = false
	}
}

// Days in a request wait for its approver; the rest can be marked
const markable = computed(() => days.value.filter((d) => !d.pending))
const pending = computed(() => ({
	leave: days.value.filter((d) => d.pending === "leave").length,
	request: days.value.filter((d) => d.pending === "request").length,
}))

// Only what differs from the day's attendance now is sent
const changes = computed(() =>
	markable.value.filter((d) => choices.value[d.date] && choices.value[d.date] !== d.status).map((d) => ({ date: d.date, status: choices.value[d.date] }))
)

const weekday = (date: string) => parseDate(date)?.toLocaleDateString(undefined, { weekday: "short" }) || ""

function dayStatus(day: AttendanceDay) {
	if (day.pending) return day.pending === "leave" ? "Leave in approval" : "Request in approval"
	if (day.status) return day.status
	return day.holiday ? "Holiday" : "Unmarked"
}

function dayTone(day: AttendanceDay): Tone {
	if (day.pending) return "blue"
	if (day.status) return "red"
	return day.holiday ? "green" : "gray"
}

function applyEvery() {
	for (const day of markable.value) choices.value[day.date] = every.value
}

/** A check-in shows the employee was at work, so those days start as Present. */
function presentWhereCheckedIn() {
	for (const day of markable.value) if (day.checkin) choices.value[day.date] = "Present"
}

/** Quicker, but it also turns recorded absences into Present: check the list before saving. */
function presentEveryDay() {
	for (const day of markable.value) if (!day.holiday) choices.value[day.date] = "Present"
}

async function remindApprover() {
	reminding.value = true
	try {
		const result = await sendReminders(props.scope, [props.employee!.name])
		if (result.no_approver.length) toast.warning("Nobody approves this employee's requests: set a leave approver or a line manager")
		else toast.success(result.sent ? `${result.sent} reminders sent` : "Nobody to remind")
	} finally {
		reminding.value = false
	}
}

async function save() {
	saving.value = true
	try {
		const result = await markEmployeeAttendance(props.employee!.name, props.scope, changes.value)
		const skipped = result.failed.length ? `; ${result.failed.length} not marked: ${result.failed[0].name} — ${result.failed[0].error}` : ""
		;(result.failed.length ? toast.warning : toast.success)(`${result.done.length} days marked${skipped}`)
		open.value = false
		emit("saved")
	} finally {
		saving.value = false
	}
}
</script>
