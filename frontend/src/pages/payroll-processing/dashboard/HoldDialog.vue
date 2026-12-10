<template>
	<Dialog v-model:open="open" :title="employees.length > 1 ? `Hold ${employees.length} salaries` : 'Hold salary'">
		<div class="flex flex-col gap-3 text-[13px]">
			<p class="text-ch-ink-2">
				Hold {{ employees.length > 1 ? `the salaries of ${employees.length} employees` : `${employees[0]?.employee_name}'s salary` }} from
				{{ cycleLabel(scope.from, scope.to) }} on? Each salary slip of the hold is marked Withheld and left out of the payment until you
				release it.
			</p>
			<div v-if="employees.length > 1" class="flex flex-wrap gap-1">
				<span v-for="row in employees.slice(0, 12)" :key="row.name" class="rounded-full bg-ch-subtle px-2 py-0.5 text-[12px] text-ch-ink-2">{{ row.employee_name }}</span>
				<span v-if="employees.length > 12" class="px-1 text-[12px] text-ch-ink-3">and {{ employees.length - 12 }} more</span>
			</div>
			<p v-if="drafts.length" class="rounded-4 bg-ch-amber-bg px-3 py-2 text-ch-amber-ink">
				{{
					drafts.length === 1
						? `Draft salary slip ${drafts[0]} is saved again and marked Withheld. Saving recalculates it.`
						: `${drafts.length} draft salary slips are saved again and marked Withheld. Saving recalculates them.`
				}}
			</p>
			<FormControl v-model="length" type="select" label="Hold for" :options="LENGTHS" />
			<FormControl v-if="length === 'several'" v-model="cycles" type="number" label="Number of pay cycles" :min="2" :max="24" />
			<FormControl
				v-model="reason"
				type="textarea"
				label="Reason for the hold"
				:rows="3"
				placeholder="For example: disciplinary case open, bank details to confirm"
			/>
			<p class="text-ch-ink-3">The reason is kept on the hold and shown in this list.</p>
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="open = false" />
				<Button variant="solid" theme="red" :label="employees.length > 1 ? `Hold ${employees.length}` : 'Set hold'" :disabled="!reason.trim()" :loading="saving" @click="save" />
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button, Dialog, FormControl, toast } from "frappe-ui"
import { cycleLabel } from "@/data/payroll"
import { setHold, setHolds, type AuditRow, type Scope } from "@/data/payrollDashboard"

const LENGTHS = [
	{ label: "This pay cycle only", value: "one" },
	{ label: "Several pay cycles", value: "several" },
	{ label: "Until it is released", value: "open" },
]

/** Why and for how long one or several employees' salaries are held back. */
const props = defineProps<{ scope: Scope; employees: AuditRow[] }>()
const emit = defineEmits<{ saved: [] }>()
const open = defineModel<boolean>("open", { default: false })

const length = ref("one")
const cycles = ref(2)
const reason = ref("")
const saving = ref(false)
watch(open, (value) => {
	if (!value) return
	length.value = "one"
	cycles.value = 2
	reason.value = ""
})

// HRMS marks a slip Withheld when it is saved, so a draft made before the hold is saved again
const drafts = computed(() => props.employees.filter((e) => e.salary_slip && e.slip_status === "Draft").map((e) => e.salary_slip!))

async function save() {
	saving.value = true
	try {
		// 0 cycles holds the salary until someone releases it
		const count = length.value === "one" ? 1 : length.value === "open" ? 0 : Math.max(2, Number(cycles.value) || 2)
		if (props.employees.length === 1) await holdOne(count)
		else await holdMany(count)
		open.value = false
		emit("saved")
	} finally {
		saving.value = false
	}
}

async function holdOne(count: number) {
	const result = await setHold(props.employees[0].name, props.scope, reason.value.trim(), count)
	if (result.failed.length) toast.warning(`Salary on hold, but salary slip ${result.failed[0].name} could not be updated: ${result.failed[0].error}`)
	else toast.success(result.slips.length ? `Salary on hold; salary slip ${result.slips.join(", ")} is marked Withheld` : "Salary on hold")
}

async function holdMany(count: number) {
	const result = await setHolds(
		props.employees.map((e) => e.name),
		props.scope,
		reason.value.trim(),
		count
	)
	const skipped = result.failed.length ? `; ${result.failed.length} skipped: ${result.failed[0].name} — ${result.failed[0].error}` : ""
	;(result.failed.length ? toast.warning : toast.success)(`${result.done.length} salaries on hold${skipped}`)
}
</script>
