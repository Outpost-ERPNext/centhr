<template>
	<Dialog v-model:open="open" :title="preselected ? 'Recover advance in payroll' : 'Add salary deduction'">
		<div class="flex flex-col gap-3 text-[13px]">
			<SegmentedTabs v-if="!preselected" v-model="kind" :tabs="[{ label: 'Employee advance', value: 'advance', count: advances.length }, { label: 'Other deduction', value: 'other' }]" />
			<p class="text-ch-ink-2">
				{{
					kind === "advance"
						? "Recovers an unsettled advance (IOU) from the employee's salary. The deduction is linked to the advance, so it counts as a return on it."
						: "Takes an amount off an employee's salary, as an Additional Salary. Payroll deducts it when the salary slip of the cycle is made."
				}}
			</p>

			<template v-if="kind === 'advance'">
				<LinkField v-model="employee" doctype="Employee" label="Employee" size="md" placeholder="Any employee with an advance" :filters="advanceEmployeeFilters" />
				<FormControl v-model="advance" type="select" label="Advance" :options="advanceOptions" />
				<p v-if="!advances.length" class="text-ch-ink-3">No paid advance waits for recovery.</p>
				<p v-else-if="chosen?.recovery_scheduled" class="rounded-4 bg-ch-amber-bg px-3 py-2 text-ch-amber-ink">
					{{ formatCurrency(chosen.scheduled_amount, chosen.currency) }} of this advance is already scheduled{{ chosen.recoverable_amount ? "; this deduction can take what is left." : ", which is all of it." }}
				</p>
				<p v-if="chosen && !chosen.repay_unclaimed_amount_from_salary" class="rounded-4 bg-ch-amber-bg px-3 py-2 text-ch-amber-ink">
					This advance is not set to be recovered from salary. Tick Repay Unclaimed Amount from Salary on
					<a :href="`/desk/employee-advance/${encodeURIComponent(chosen.name)}`" target="_blank" class="underline">{{ chosen.name }}</a> first.
				</p>
			</template>
			<LinkField v-else v-model="employee" doctype="Employee" label="Employee" required size="md" :filters="employeeFilters" />

			<LinkField v-model="component" doctype="Salary Component" label="Deduction component" required size="md" :filters="{ type: 'Deduction', disabled: 0 }" />
			<FormControl
				v-model="amount"
				type="number"
				label="Amount"
				:min="0"
				:max="chosen?.recoverable_amount"
				:description="chosen ? `Up to ${formatCurrency(chosen.recoverable_amount, chosen.currency)}. Lower it to recover in parts; the rest stays on the advance for a later cycle.` : undefined"
			/>
			<label v-if="kind === 'other'" class="flex items-center gap-2 text-ch-ink-2"><Checkbox v-model="recurring" /> Deduct in every cycle of a period</label>
			<div v-if="kind === 'other' && recurring" class="grid grid-cols-1 gap-3 sm:grid-cols-2">
				<DatePicker v-model="from" label="From" :format="pickerDateFormat()" size="md" />
				<DatePicker v-model="to" label="To" :format="pickerDateFormat()" size="md" />
			</div>
			<DatePicker v-else v-model="payrollDate" label="Payroll date" :format="pickerDateFormat()" size="md" />
			<p class="text-ch-ink-3">
				{{ kind === "other" && recurring ? "Every salary slip whose cycle falls in this period carries the deduction." : "The salary slip of the cycle that holds this date carries the deduction." }}
			</p>
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="open = false" />
				<Button variant="solid" label="Add deduction" :disabled="!complete" :loading="saving" @click="save" />
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button, Checkbox, DatePicker, Dialog, FormControl, toast } from "frappe-ui"
import LinkField from "@/components/fields/LinkField.vue"
import SegmentedTabs from "@/components/SegmentedTabs.vue"
import { addDeduction, recoverAdvance, type PendingAdvance, type Scope } from "@/data/payrollDashboard"
import { formatCurrency, formatDateShort, pickerDateFormat } from "@/utils/format"

/**
 * A deduction from an employee's salary, added without leaving the dashboard: the recovery of an
 * advance, for all or part of what is unrecovered, or any other one-time or recurring deduction.
 */
const props = defineProps<{ scope: Scope; advances: PendingAdvance[]; iouComponent?: string | null; /** The advance to recover; HR picks one when it is empty. */ preselected?: string | null }>()
const emit = defineEmits<{ saved: [] }>()
const open = defineModel<boolean>("open", { default: false })

const kind = ref<"advance" | "other">("advance")
const employee = ref<string | null>(null)
const advance = ref("")
const component = ref<string | null>(null)
const amount = ref<string | number>("")
const recurring = ref(false)
const payrollDate = ref("")
const from = ref("")
const to = ref("")
const saving = ref(false)

// Starts empty each time, dated in the cycle the dashboard shows
watch(open, (value) => {
	if (!value) return
	kind.value = props.advances.length ? "advance" : "other"
	employee.value = null
	advance.value = ""
	amount.value = ""
	recurring.value = false
	payrollDate.value = to.value = props.scope.to
	from.value = props.scope.from
	component.value = kind.value === "advance" ? props.iouComponent || null : null
	if (props.preselected) advance.value = props.preselected
})
watch(kind, (value) => {
	advance.value = ""
	amount.value = ""
	component.value = value === "advance" ? props.iouComponent || null : null
})

const employeeFilters = computed(() => ({ status: "Active", ...(props.scope.company ? { company: props.scope.company } : {}) }))
const advanceEmployeeFilters = computed(() => ({ name: ["in", [...new Set(props.advances.map((a) => a.employee))]] }))

// The chosen employee's advances, or every advance while no employee is chosen
const shownAdvances = computed(() => props.advances.filter((a) => !employee.value || a.employee === employee.value))
const advanceOptions = computed(() => [
	{ label: shownAdvances.value.length ? "Choose the advance to recover" : "No unrecovered advance", value: "" },
	...shownAdvances.value.map((a) => ({
		label: `${employee.value ? "" : `${a.employee_name} · `}${a.name} · ${formatCurrency(a.pending_amount, a.currency)} pending${a.due_date ? ` · due ${formatDateShort(a.due_date)}` : ""}`,
		value: a.name,
	})),
])
const chosen = computed(() => props.advances.find((a) => a.name === advance.value) || null)

// An employee with a single advance has it chosen for them
watch(shownAdvances, (rows) => {
	if (kind.value !== "advance") return
	if (!rows.some((a) => a.name === advance.value)) advance.value = rows.length === 1 && employee.value ? rows[0].name : ""
})
// Picking an advance names its employee and offers all that is unrecovered, which HR can lower
watch(chosen, (row) => {
	if (!row) return
	employee.value = row.employee
	amount.value = row.recoverable_amount
})

const complete = computed(() => {
	const value = Number(amount.value)
	if (!(component.value && value > 0)) return false
	if (kind.value === "advance") return !!(chosen.value && chosen.value.repay_unclaimed_amount_from_salary && value <= chosen.value.recoverable_amount && payrollDate.value)
	return !!(employee.value && (recurring.value ? from.value && to.value && from.value <= to.value : payrollDate.value))
})

async function save() {
	saving.value = true
	try {
		const name = kind.value === "advance" ? await saveRecovery() : await saveDeduction()
		toast.success(`Deduction ${name} added`)
		open.value = false
		emit("saved")
	} finally {
		saving.value = false
	}
}

const saveRecovery = () => recoverAdvance(chosen.value!.name, component.value!, payrollDate.value, Number(amount.value))

function saveDeduction() {
	const dates = recurring.value ? { from_date: from.value, to_date: to.value } : { payroll_date: payrollDate.value }
	return addDeduction({ employee: employee.value!, salary_component: component.value!, amount: Number(amount.value), ...dates })
}
</script>
