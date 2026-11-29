<template>
	<Dialog v-model:open="open" title="Add salary deduction">
		<div class="flex flex-col gap-3 text-[13px]">
			<p class="text-ch-ink-2">
				Takes an amount off an employee's salary, as an Additional Salary. Payroll deducts it when the salary slip of the cycle is made.
			</p>
			<LinkField v-model="employee" doctype="Employee" label="Employee" required size="md" :filters="employeeFilters" />
			<LinkField v-model="component" doctype="Salary Component" label="Deduction component" required size="md" :filters="{ type: 'Deduction', disabled: 0 }" />
			<FormControl v-model="amount" type="number" label="Amount" :min="0" />
			<label class="flex items-center gap-2 text-ch-ink-2"><Checkbox v-model="recurring" /> Deduct in every cycle of a period</label>
			<div v-if="recurring" class="grid grid-cols-1 gap-3 sm:grid-cols-2">
				<DatePicker v-model="from" label="From" :format="pickerDateFormat()" size="md" />
				<DatePicker v-model="to" label="To" :format="pickerDateFormat()" size="md" />
			</div>
			<DatePicker v-else v-model="payrollDate" label="Payroll date" :format="pickerDateFormat()" size="md" />
			<p class="text-ch-ink-3">
				{{ recurring ? "Every salary slip whose cycle falls in this period carries the deduction." : "The salary slip of the cycle that holds this date carries the deduction." }}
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
import { addDeduction, type Scope } from "@/data/payrollDashboard"
import { pickerDateFormat } from "@/utils/format"

/** A one-time or recurring deduction from an employee's salary, added without leaving the dashboard. */
const props = defineProps<{ scope: Scope }>()
const emit = defineEmits<{ saved: [] }>()
const open = defineModel<boolean>("open", { default: false })

const employee = ref<string | null>(null)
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
	employee.value = component.value = null
	amount.value = ""
	recurring.value = false
	payrollDate.value = to.value = props.scope.to
	from.value = props.scope.from
})

const employeeFilters = computed(() => ({ status: "Active", ...(props.scope.company ? { company: props.scope.company } : {}) }))
const complete = computed(
	() => !!(employee.value && component.value && Number(amount.value) > 0 && (recurring.value ? from.value && to.value && from.value <= to.value : payrollDate.value))
)

async function save() {
	saving.value = true
	try {
		const dates = recurring.value ? { from_date: from.value, to_date: to.value } : { payroll_date: payrollDate.value }
		const name = await addDeduction({ employee: employee.value!, salary_component: component.value!, amount: Number(amount.value), ...dates })
		toast.success(`Deduction ${name} added`)
		open.value = false
		emit("saved")
	} finally {
		saving.value = false
	}
}
</script>
