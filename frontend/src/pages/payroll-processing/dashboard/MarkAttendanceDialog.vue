<template>
	<Dialog v-model:open="open" :title="`Mark attendance — ${employee?.employee_name || ''}`" size="xl">
		<div class="flex flex-col gap-3 text-[13px]">
			<p class="text-ch-ink-2">
				Working days of {{ cycleLabel(scope.from, scope.to) }} without attendance or marked Absent. Choose a status for the days to
				mark; a day marked Absent is amended to the new status. Days in a leave application or attendance request in approval wait
				for their approver and are not listed.
			</p>
			<div v-if="days.length" class="flex flex-wrap items-end gap-2">
				<FormControl v-model="every" type="select" label="Set every day to" :options="STATUS_OPTIONS" class="w-48" />
				<Button label="Apply" :disabled="!every" @click="applyEvery" />
				<Button v-if="days.some((d) => d.checkin)" label="Present where checked in" @click="presentWhereCheckedIn" />
			</div>

			<div v-if="loading" class="py-8 text-center text-ch-ink-3">Loading days…</div>
			<div v-else-if="!days.length" class="py-8 text-center text-ch-ink-3">Every working day of this cycle has attendance.</div>
			<div v-else class="max-h-[50vh] overflow-y-auto rounded-4 border border-ch-line">
				<div class="sticky top-0 grid grid-cols-[1fr_110px_100px_170px] gap-3 bg-ch-subtle px-3 py-1.5 text-[12px] text-ch-ink-3">
					<span>Date</span>
					<span>Now</span>
					<span>Check-in</span>
					<span>Mark as</span>
				</div>
				<div v-for="day in days" :key="day.date" class="grid grid-cols-[1fr_110px_100px_170px] items-center gap-3 border-t border-ch-line px-3 py-1.5">
					<span class="text-ch-ink">{{ weekday(day.date) }}, {{ formatDate(day.date) }}</span>
					<StatusBadge pill :tone="day.status ? 'red' : 'gray'" :status="day.status || 'Unmarked'" />
					<span :class="day.checkin ? 'text-ch-ink' : 'text-ch-ink-3'">{{ day.checkin ? formatTime(day.checkin.split(' ')[1]) : "—" }}</span>
					<FormControl v-model="choices[day.date]" type="select" :options="[{ label: 'Leave as it is', value: '' }, ...STATUS_OPTIONS]" />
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
import { Button, Dialog, FormControl, toast } from "frappe-ui"
import StatusBadge from "@/components/StatusBadge.vue"
import { cycleLabel } from "@/data/payroll"
import { getAttendanceDays, markEmployeeAttendance, type AttendanceDay, type AuditRow, type Scope } from "@/data/payrollDashboard"
import { formatDate, formatTime, parseDate } from "@/utils/format"

/** HR marks an employee's missing or absent days of the cycle, without leaving the audit. */
const props = defineProps<{ scope: Scope; employee: AuditRow | null }>()
const emit = defineEmits<{ saved: [] }>()
const open = defineModel<boolean>("open", { default: false })

const STATUS_OPTIONS = ["Present", "Absent", "Half Day", "Work From Home"].map((s) => ({ label: s, value: s }))

const days = ref<AttendanceDay[]>([])
// Date -> status chosen; empty leaves the day as it is
const choices = ref<Record<string, string>>({})
const every = ref("")
const loading = ref(false)
const saving = ref(false)

watch(open, async (value) => {
	if (!value || !props.employee) return
	days.value = []
	choices.value = {}
	every.value = ""
	loading.value = true
	try {
		days.value = await getAttendanceDays(props.employee.name, props.scope)
		presentWhereCheckedIn()
	} finally {
		loading.value = false
	}
})

// Only what differs from the day's attendance now is sent
const changes = computed(() =>
	days.value.filter((d) => choices.value[d.date] && choices.value[d.date] !== d.status).map((d) => ({ date: d.date, status: choices.value[d.date] }))
)

const weekday = (date: string) => parseDate(date)?.toLocaleDateString(undefined, { weekday: "short" }) || ""

function applyEvery() {
	for (const day of days.value) choices.value[day.date] = every.value
}

/** A check-in shows the employee was at work, so those days start as Present. */
function presentWhereCheckedIn() {
	for (const day of days.value) if (day.checkin) choices.value[day.date] = "Present"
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
